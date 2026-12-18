"""Re-run of Chapter 5 (ROAD) plus every other ROAD ambient capture as a false-alarm test.
Usage: ROAD_DIR=~/Downloads/road python3 run_road.py [budget, default 0.01]"""
import canlib,loaders,json,os,sys,numpy as np,pandas as pd
D=os.path.expanduser(os.environ.get('ROAD_DIR','~/Downloads/road')); L=lambda sub,n: loaders.load(f'{D}/{sub}/{n}.log')
BUD=float(sys.argv[1]) if len(sys.argv)>1 else 0.01
meta=json.load(open(f'{D}/attacks/capture_metadata.json'))
fit=L('ambient','ambient_dyno_drive_basic_long'); thr=L('ambient','ambient_dyno_drive_extended_long')
v1=canlib.V1(fit).calibrate(thr,BUD); v2=canlib.V2(fit).calibrate(thr,BUD)
print('thresholds v1 id %.3f pair %.3f v2 %.2f'%(v1.ta,v1.tb,v2.t))
def fam(n):
    if n.startswith('accelerator'): return 'Accelerator (no injection)'
    if n.endswith('masquerade'): return 'Masquerade'
    return n.rsplit('_attack',1)[0]
rows=[]
for n,m in meta.items():
    d=L('attacks',n); a1=v1.alerts(d); a2,top,un=v2.alerts(d); nw=len(a1); w=np.arange(nw)
    iv=m.get('injection_interval'); att=np.ones(nw,bool) if iv is None else (w+1>iv[0])&(w<iv[1])
    inj=m.get('injection_id'); injint=int(inj,16) if inj and inj!='XXX' else None
    hits=np.where(a2&att)[0]
    rows.append(dict(capture=n,family=fam(n),windows=nw,attack_windows=int(att.sum()),normal_windows=int((~att).sum()),
      v1_detected=int((a1&att).sum()),v2_detected=int((a2&att).sum()),v1_false=int((a1&~att).sum()),v2_false=int((a2&~att).sum()),
      v2_named=int(((top==injint)&a2&att&~un).sum()) if injint is not None else None,
      v2_delay=(hits[0]+1-iv[0]) if (iv is not None and len(hits)) else None))
R=pd.DataFrame(rows); R.to_csv(f'road_results_{BUD}.csv',index=False)
print(R.groupby('family')[['attack_windows','v1_detected','v2_detected','v2_false','normal_windows','v2_named']].sum())
B=[]
for f in sorted(os.listdir(f'{D}/ambient')):
    n=f[:-4]
    if not f.endswith('.log') or n in ('ambient_dyno_drive_basic_long','ambient_dyno_drive_extended_long'): continue
    d=L('ambient',n); a1=v1.alerts(d); a2,top,un=v2.alerts(d)
    B.append(dict(capture=n,windows=len(a1),v1_alerts=int(a1.sum()),v2_alerts=int(a2.sum()),v2_unseen=int(un.sum())))
B=pd.DataFrame(B); B.to_csv(f'road_benign_{BUD}.csv',index=False); print(B)
