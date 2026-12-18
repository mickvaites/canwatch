"""Re-run of Chapter 6 (can-train-and-test), extended to every distinct attack capture in the release.
Captures are de-duplicated by content (the same recording appears in several sub-datasets).
in_thesis=True marks the 88 known-vehicle test captures used in Chapter 6.
Usage: CTT_DIR=~/Downloads/24805533/cantrainandtest/can-train-and-test python3 run_ctt.py [budget]"""
import canlib,loaders,os,glob,hashlib,sys,numpy as np,pandas as pd
B=os.path.expanduser(os.environ.get('CTT_DIR','~/Downloads/24805533/cantrainandtest/can-train-and-test'))
BUD=float(sys.argv[1]) if len(sys.argv)>1 else 0.01
VEH={'set_01':('Chevrolet Impala','1','2'),'set_02':('Chevrolet Traverse','1','2'),'set_03':('Chevrolet Silverado','3','4'),'set_04':('Subaru Forester','3','4')}
UNK={'set_01':{'test_02':'Chevrolet Silverado','test_04':'Chevrolet Traverse'},'set_02':{'test_02':'Subaru Forester','test_04':'Subaru Forester'},
     'set_03':{'test_02':'Subaru Forester','test_04':'Subaru Forester'},'set_04':{'test_02':'Chevrolet Traverse','test_04':'Chevrolet Traverse'}}
cat={}
for s,(veh,a,b) in VEH.items():
    for f in sorted(glob.glob(f'{B}/{s}/*/*.csv')):
        sub=f.split('/')[-2]; v=next((u for k,u in UNK[s].items() if sub.startswith(k)),veh)
        h=hashlib.md5(open(f,'rb').read()).hexdigest(); rel=f'{s}/{sub}/'+os.path.basename(f)[:-4]; kn=sub.startswith(('test_01','test_03'))
        if h not in cat: cat[h]=dict(vehicle=v,file=f,capture=os.path.basename(f)[:-4],paths=[rel],in_thesis=kn)
        else: cat[h]['paths'].append(rel); cat[h]['in_thesis']|=kn
C=pd.DataFrame(cat.values())
dets={}
for s,(veh,a,b) in VEH.items():
    fit=loaders.load(f'{B}/{s}/train_01/attack-free-{a}.csv'); thr=loaders.load(f'{B}/{s}/train_01/attack-free-{b}.csv')
    dets[veh]=(canlib.V1(fit).calibrate(thr,BUD),canlib.V2(fit).calibrate(thr,BUD),f'{s}/train_01/attack-free-{a}',f'{s}/train_01/attack-free-{b}')
rows=[]
for _,r in C.iterrows():
    v1,v2,fn,tn=dets[r.vehicle]
    if fn in r.paths or tn in r.paths: continue
    d=loaders.load(r.file); a1=v1.alerts(d); a2,top,un=v2.alerts(d)
    w,i,lab,n=canlib.windows(d); att=np.bincount(w,weights=lab,minlength=n)>0
    ai=np.unique(i[lab==1]); hits=np.where(a2&att)[0]
    rows.append(dict(vehicle=r.vehicle,capture=r.capture,paths=';'.join(r.paths),in_thesis=r.in_thesis,
      kind='benign' if r.capture.startswith(('accessory','attack-free')) else 'attack',windows=n,attack_windows=int(att.sum()),normal_windows=int((~att).sum()),
      v1_detected=int((a1&att).sum()),v2_detected=int((a2&att).sum()),v1_false=int((a1&~att).sum()),v2_false=int((a2&~att).sum()),v2_unseen=int(un.sum()),
      injected_id=('%X'%ai[0] if len(ai)==1 else 'many') if len(ai) else '',
      v2_named=int(((top==ai[0])&a2&att&~un).sum()) if len(ai)==1 else None,
      v2_first_alert_in_first_attack_window=(bool(hits[0]==np.where(att)[0][0]) if len(hits) else None)))
pd.DataFrame(rows).to_csv(f'ctt_results_{BUD}.csv',index=False)
