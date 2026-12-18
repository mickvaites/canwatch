"""Check canwatch on the ROAD dataset, the way Chapter 5 of the thesis does:
learn on ambient_dyno_drive_basic_long, calibrate on ambient_dyno_drive_extended_long,
then replay every attack capture and every other normal capture through the
streaming detector (the same code path the Pi runs).
Usage: python3 test_on_road.py ~/Downloads/road [--states] [--budget 0.01]"""
import sys, os, json, time, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'canwatch'))
from model import Model, Detector, read_candump
from canwatch import replay_frames
D = os.path.expanduser(sys.argv[1]); states = '--states' in sys.argv
BUD = float(sys.argv[sys.argv.index('--budget') + 1]) if '--budget' in sys.argv else 0.01
L = lambda sub, n: read_candump(f'{D}/{sub}/{n}.log')
ts, ids = L('ambient', 'ambient_dyno_drive_basic_long')
M = Model.learn([('drive', ts, ids)], use_states=states)
M.calibrate([L('ambient', 'ambient_dyno_drive_extended_long')], BUD); M.save('road_model.json')
M = Model.load('road_model.json')
print(f'IDs {len(M.ids)}  threshold {M.t:.2f}' + (f'  states {len(M.names)} threshold {M.st:.2f}' if states else ''))
meta = json.load(open(f'{D}/attacks/capture_metadata.json'))
def run(path):
    det = Detector(M, use_states=states); out = []; n = 0; t0 = time.time()
    for ts, cid, _ in replay_frames(path):
        out += det.push(ts, cid); n += 1
    return out, n / (time.time() - t0)
rows = []; speeds = []
for name, m in meta.items():
    R, fps = run(f'{D}/attacks/{name}.log'); speeds.append(fps)
    a = np.array([r['alert'] for r in R]); w = np.arange(len(a)); iv = m.get('injection_interval')
    att = np.ones(len(a), bool) if iv is None else (w + 1 > iv[0]) & (w < iv[1])
    inj = m.get('injection_id'); inj = None if inj in (None, 'XXX') else inj.upper().lstrip('0X').zfill(3)
    named = sum(1 for r, at in zip(R, att) if r['alert'] and at and not r['unseen'] and r['top_id'] == inj)
    fam = 'accelerator (no injection)' if name.startswith('accel') else ('masquerade' if name.endswith('masquerade') else name.rsplit('_attack', 1)[0])
    rows.append((fam, int(att.sum()), int((a & att).sum()), int((~att).sum()), int((a & ~att).sum()), named))
fams = sorted(set(r[0] for r in rows))
print(f'{"family":28s} attack_s detected normal_s false named')
for f in fams:
    s = np.array([r[1:] for r in rows if r[0] == f]).sum(0); print(f'{f:28s} {s[0]:8d} {s[1]:8d} {s[2]:8d} {s[3]:5d} {s[4]:5d}')
tot = np.array([r[1:] for r in rows if r[0] not in ('masquerade', 'accelerator (no injection)')]).sum(0)
print(f'{"INJECTION TOTAL":28s} {tot[0]:8d} {tot[1]:8d} {tot[2]:8d} {tot[3]:5d} {tot[4]:5d}  detection {tot[1]/tot[0]:.1%}, named {tot[4]/max(1,tot[1]):.1%}')
print('benign captures (alerts / seconds):')
for f in sorted(os.listdir(f'{D}/ambient')):
    if not f.endswith('.log') or f[:-4] in ('ambient_dyno_drive_basic_long', 'ambient_dyno_drive_extended_long'): continue
    R, fps = run(f'{D}/ambient/{f}'); speeds.append(fps)
    print(f'  {f[:-4]:45s} {sum(r["alert"] for r in R):4d} / {len(R)}')
print(f'replay speed: median {np.median(speeds):,.0f} frames/s on this machine')
