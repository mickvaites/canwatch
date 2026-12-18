#!/usr/bin/env python3
"""canwatch: a listen-only CAN intrusion detector for a Raspberry Pi (thesis Section 9.3).

  record  Record traffic for learning, tagged with the operating state you are in.
  build   Learn the per-ID model (and the operating states) and set the alert threshold.
  watch   Watch the bus (or replay a log) and raise alerts that name the responsible ID.

Examples
  python3 canwatch.py record --tag idle --minutes 10
  python3 canwatch.py build --learn learn/*.log --calibrate learn/drive_long__*.log -o model.json
  python3 canwatch.py watch --model model.json --channel can0 --leds --web 8080
  python3 canwatch.py watch --model model.json --replay some_capture.log --summary
"""
import argparse, collections, datetime, glob, json, os, sys, threading, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model import Model, Detector, read_candump


# ------------------------------------------------------------------ frame sources
def live_frames(channel):
    """Frames from SocketCAN via python-can. The interface must already be up,
    in listen-only mode (see setup/can0-listen-only.sh); this program never sends."""
    import can
    bus = can.Bus(interface='socketcan', channel=channel, receive_own_messages=False)
    try:
        while True:
            msg = bus.recv(1.0)
            if msg is None or msg.is_error_frame:
                yield None, None, None; continue
            line = f'({msg.timestamp:.6f}) {channel} {msg.arbitration_id:03X}#{msg.data.hex().upper()}'
            yield msg.timestamp, msg.arbitration_id, line
    finally:
        bus.shutdown()


def replay_frames(path, realtime=False):
    t_first = w_first = None
    with open(path, errors='replace') as f:
        for line in f:
            try:
                a, _, fr = line.split(); ts = float(a[1:-1]); cid = int(fr.split('#', 1)[0], 16)
            except ValueError:
                continue
            if realtime:
                if t_first is None: t_first, w_first = ts, time.time()
                d = (ts - t_first) - (time.time() - w_first)
                if d > 0: time.sleep(d)
            yield ts, cid, line.rstrip('\n')


# ------------------------------------------------------------------ outputs
class Leds:
    """Uses the Pi's own LEDs: green ACT blinks once a second while watching,
    red PWR flashes for 10 s after an alert. Needs root."""
    def __init__(self):
        base = '/sys/class/leds'
        self.g = next((f'{base}/{n}' for n in ('ACT', 'led0') if os.path.exists(f'{base}/{n}')), None)
        self.r = next((f'{base}/{n}' for n in ('PWR', 'led1') if os.path.exists(f'{base}/{n}')), None)
        for p in (self.g, self.r):
            if p: self._w(p, 'trigger', 'none')
        self.alert_until = 0; self.tick = False

    def _w(self, p, f, v):
        try:
            with open(f'{p}/{f}', 'w') as h: h.write(v)
        except OSError:
            pass

    def update(self, alert):
        if alert: self.alert_until = time.time() + 10
        self.tick = not self.tick
        if self.g: self._w(self.g, 'brightness', '1' if self.tick else '0')
        if self.r:
            if time.time() < self.alert_until: self._w(self.r, 'trigger', 'timer')
            else: self._w(self.r, 'trigger', 'none'); self._w(self.r, 'brightness', '0')


STATUS = dict(started=None, last=None, history=collections.deque(maxlen=300), alerts=collections.deque(maxlen=50))
PAGE = """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><title>canwatch</title>
<style>body{font:16px system-ui;margin:1em;background:#0d1b2a;color:#e0e1dd}h1{font-size:1.3em}
#s{font-size:2em;font-weight:700}.ok{color:#2ec4b6}.al{color:#ff6b6b}canvas{width:100%;height:160px;background:#1b263b}
td{padding:.2em .6em;border-bottom:1px solid #415a77}</style>
<h1>canwatch &mdash; listen-only CAN monitor</h1><div id=s>&hellip;</div><div id=d></div>
<canvas id=c width=600 height=160></canvas><h2>Recent alerts</h2><table id=a></table>
<script>
async function f(){const r=await fetch('status');const j=await r.json();const L=j.last||{};
const s=document.getElementById('s');s.textContent=L.alert?'ALERT':(L.window===undefined?'waiting for traffic':'normal');
s.className=L.alert?'al':'ok';document.getElementById('d').textContent=L.window===undefined?'':
`state: ${L.state||'-'} | score ${L.score} (threshold ${L.threshold}) | ${L.frames} frames/s | top ID ${L.top_id}`;
const c=document.getElementById('c').getContext('2d'),H=j.history,W=600;c.clearRect(0,0,W,160);
const mx=Math.max(1,...H.map(h=>h[1]),L.threshold||1)*1.1;c.strokeStyle='#ff6b6b';c.beginPath();
const ty=160-160*(L.threshold||0)/mx;c.moveTo(0,ty);c.lineTo(W,ty);c.stroke();c.strokeStyle='#2ec4b6';c.beginPath();
H.forEach((h,i)=>{const x=W*i/300,y=160-160*h[1]/mx;i?c.lineTo(x,y):c.moveTo(x,y)});c.stroke();
document.getElementById('a').innerHTML=j.alerts.slice().reverse().map(a=>`<tr><td>${new Date(a.t*1000).toLocaleTimeString()}</td><td>${a.state||''}</td><td>${a.reason}</td></tr>`).join('');}
setInterval(f,1000);f();</script>"""


def start_web(port):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            if self.path.startswith('/status'):
                body = json.dumps(dict(last=STATUS['last'], history=list(STATUS['history']),
                                       alerts=list(STATUS['alerts']))).encode(); ct = 'application/json'
            else:
                body = PAGE.encode(); ct = 'text/html'
            self.send_response(200); self.send_header('Content-Type', ct); self.end_headers(); self.wfile.write(body)
    srv = ThreadingHTTPServer(('0.0.0.0', port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f'dashboard on http://<pi-address>:{port}/', file=sys.stderr)


# ------------------------------------------------------------------ commands
def cmd_record(a):
    os.makedirs(a.out, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    path = os.path.join(a.out, f'{a.tag}__{stamp}.log'); end = time.time() + a.minutes * 60; n = 0
    print(f'recording "{a.tag}" to {path} for {a.minutes} min; Ctrl-C to stop early', file=sys.stderr)
    with open(path, 'w') as f:
        try:
            for ts, cid, line in live_frames(a.channel):
                if line: f.write(line + '\n'); n += 1
                if time.time() > end: break
        except KeyboardInterrupt:
            pass
    print(f'{n} frames written', file=sys.stderr)


def tag_of(path):
    b = os.path.basename(path); return b.split('__')[0] if '__' in b else os.path.splitext(b)[0]


def cmd_build(a):
    files = sorted(set(sum([glob.glob(p) for p in a.learn], [])))
    cal = sorted(set(sum([glob.glob(p) for p in a.calibrate], [])))
    files = [f for f in files if f not in cal]
    if not files or not cal: sys.exit('need at least one learning log and one (different) calibration log')
    caps = []
    for f in files:
        ts, ids = read_candump(f)
        if len(ts) > 100: caps.append((tag_of(f), ts, ids)); print(f'learn  {f}: {len(ts)} frames', file=sys.stderr)
    M = Model.learn(caps, use_states=not a.no_states)
    M.calibrate([read_candump(f) for f in cal], a.budget); M.info['calibration'] = cal; M.save(a.o)
    print(f'model: {len(M.ids)} IDs, {M.info["learn_windows"]} learning windows, threshold {M.t:.2f}', file=sys.stderr)
    if M.protos is not None:
        print(f'states (threshold {M.st:.2f}):', file=sys.stderr)
        for n, p, w in zip(M.names, M.protos, M.info['state_windows']):
            print(f'  {n:30s} {p.sum():4d} IDs present, {w} s seen', file=sys.stderr)
    print(f'saved {a.o}', file=sys.stderr)


def cmd_watch(a):
    M = Model.load(a.model); D = Detector(M, use_states=a.states)
    leds = Leds() if a.leds else None
    if a.web: start_web(a.web)
    log = open(a.alerts, 'a') if a.alerts else None
    if a.evidence: os.makedirs(a.evidence, exist_ok=True)
    ring = collections.deque(maxlen=a.ring)        # last frames, saved as evidence on an alert
    pending = []                                   # evidence files still collecting the frames after an alert
    src = replay_frames(a.replay, a.realtime) if a.replay else live_frames(a.channel)
    n_w = n_a = 0; firsts = []
    try:
        for ts, cid, line in src:
            if ts is None: continue
            ring.append(line)
            for p in pending: p[1].write(line + '\n')
            for r in D.push(ts, cid):
                n_w += 1; STATUS['last'] = r; STATUS['history'].append((r['t'], r['score']))
                if leds: leds.update(r['alert'])
                for p in pending: p[2] -= 1
                for p in [p for p in pending if p[2] <= 0]: p[1].close(); pending.remove(p)
                if r['alert']:
                    n_a += 1; STATUS['alerts'].append(r); firsts.append(r['window'])
                    if log: log.write(json.dumps(r) + '\n'); log.flush()
                    if not a.quiet:
                        print(f"ALERT t={r['t']:.0f} w={r['window']} state={r['state']} score={r['score']} {r['reason']}")
                    if pending: pending[0][2] = a.after          # attack still going: keep extending the same file
                    elif a.evidence:
                        f = open(os.path.join(a.evidence, f"alert_{int(r['t'])}_{r['top_id']}.log"), 'w')
                        f.writelines(l + '\n' for l in ring); pending.append([r, f, a.after])
                elif a.verbose:
                    print(f"ok    w={r['window']} state={r['state']} score={r['score']} top={r['top_id']}")
    except KeyboardInterrupt:
        pass
    if a.summary:
        print(json.dumps(dict(windows=n_w, alerts=n_a, alert_windows=firsts[:200])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    r = sp.add_parser('record'); r.add_argument('--tag', required=True, help='operating state, e.g. idle, urban, motorway')
    r.add_argument('--minutes', type=float, default=10); r.add_argument('--channel', default='can0'); r.add_argument('--out', default='learn')
    b = sp.add_parser('build'); b.add_argument('--learn', nargs='+', required=True); b.add_argument('--calibrate', nargs='+', required=True)
    b.add_argument('--budget', type=float, default=0.001, help='share of normal seconds allowed to alert (0.001 = about one per 17 min; the thesis used 0.01)')
    b.add_argument('--no-states', action='store_true'); b.add_argument('-o', default='model.json')
    w = sp.add_parser('watch'); w.add_argument('--model', default='model.json'); w.add_argument('--channel', default='can0')
    w.add_argument('--replay', help='candump -L log to replay instead of the live bus'); w.add_argument('--realtime', action='store_true')
    w.add_argument('--states', action='store_true', help='use the operating-state models (experimental)')
    w.add_argument('--alerts', default=None, help='append alerts as JSON lines to this file')
    w.add_argument('--evidence', default=None, help='folder for raw frames around each alert')
    w.add_argument('--ring', type=int, default=20000, help='frames kept before an alert'); w.add_argument('--after', type=int, default=5, help='seconds kept after')
    w.add_argument('--leds', action='store_true'); w.add_argument('--web', type=int, default=0)
    w.add_argument('--verbose', action='store_true'); w.add_argument('--quiet', action='store_true'); w.add_argument('--summary', action='store_true')
    a = ap.parse_args(); dict(record=cmd_record, build=cmd_build, watch=cmd_watch)[a.cmd](a)


if __name__ == '__main__':
    main()
