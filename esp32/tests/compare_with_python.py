"""Check that the ESP32 detector core (C++) gives the same result as the Python
detector, window by window, on synthetic traffic with injections and an unknown ID.
Usage: python3 compare_with_python.py   (needs g++ and numpy)"""
import os, sys, subprocess, tempfile, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'canwatch'))
from model import Model, Detector, read_candump

rng = np.random.default_rng(1)
IDS = sorted(rng.choice(np.arange(0x080, 0x700), 90, replace=False).tolist())
PER = {i: rng.choice([0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0]) for i in IDS}   # periods in s

def capture(path, seconds, inject=None, unseen_at=None, t0=1.7e9):
    rows = []
    for i in IDS:
        p = PER[i]; t = rng.uniform(0, p)
        while t < seconds:
            rows.append((t0 + t + rng.normal(0, 0.0005), i)); t += p * rng.uniform(0.97, 1.03)
    if inject:                                       # (id, start, stop, extra per second)
        cid, a, b, r = inject
        rows += [(t0 + t, cid) for t in np.arange(a, b, 1.0 / r)]
    if unseen_at: rows += [(t0 + unseen_at, 0x7DF)]
    rows.sort()
    with open(path, 'w') as f:
        for t, i in rows: f.write(f'({t:.6f}) can0 {i:03X}#0011223344556677\n')

tmp = tempfile.mkdtemp()
P = lambda n: os.path.join(tmp, n)
capture(P('learn.log'), 600); capture(P('cal.log'), 300)
M = Model.learn([('drive', *read_candump(P('learn.log')))], use_states=False)
M.calibrate([read_candump(P('cal.log'))], 0.01); M.save(P('model.json'))
subprocess.run([sys.executable, os.path.join(HERE, '..', 'tools', 'export_model_h.py'), P('model.json')],
               stdout=open(P('model.h'), 'w'), check=True)
exe = P('core_test')
subprocess.run(['g++', '-O2', '-std=c++17', f'-I{tmp}', f'-I{os.path.join(HERE, "..", "canwatch_esp32")}',
                os.path.join(HERE, 'core_test.cpp'), '-o', exe], check=True)
M = Model.load(P('model.json')); bad = 0; total = 0; alerts = 0
tests = [('normal', None, None), ('injection', (IDS[10], 40, 70, 60), None), ('flood', (IDS[3], 10, 15, 400), None),
         ('unknown_id', None, 33.2), ('slow_injection', (IDS[50], 20, 80, 4), None)]
for name, inj, un in tests:
    capture(P(name + '.log'), 120, inj, un)
    det = Detector(M); py = []
    ts, ids = read_candump(P(name + '.log'))
    for t, i in zip(ts, ids): py += det.push(float(t), int(i))
    cc = subprocess.run([exe], stdin=open(P(name + '.log')), capture_output=True, text=True).stdout.split('\n')
    cc = [l.split() for l in cc if l]
    n = min(len(py), len(cc)); total += n
    for r, c in zip(py[:n], cc[:n]):
        same = (int(c[0]) == r['window'] and abs(float(c[1]) - r['score']) < 0.01 and c[2] == r['top_id']
                and bool(int(c[3])) == r['alert'])
        bad += not same; alerts += r['alert']
    print(f'{name:15s} windows py={len(py)} c++={len(cc)}  alerts py={sum(r["alert"] for r in py)} '
          f'c++={sum(int(c[3]) for c in cc)}  first alert window={next((r["window"] for r in py if r["alert"]), "-")}')
print(f'{total} windows compared, {bad} differ, threshold {M.t:.2f}')
sys.exit(1 if bad else 0)
