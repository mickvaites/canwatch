# Two-sided rate detector test (report section 'New test 5'). Run from this folder on your Mac.
import canlib,loaders,os,json,glob,numpy as np,pandas as pd
D=os.path.expanduser('~/Downloads/road'); L=lambda sub,n: loaders.load(f'{D}/{sub}/{n}.log')
fit=L('ambient','ambient_dyno_drive_basic_long'); thr=L('ambient','ambient_dyno_drive_extended_long')
v=canlib.V2Two(fit).calibrate(thr); print('ROAD two-sided threshold %.2f'%v.t)
tot=0;nw=0
for n in sorted(os.listdir(D+'/ambient')):
    if not n.endswith('.log') or 'basic_long' in n or 'extended_long' in n: continue
    a=v.alerts(L('ambient',n[:-4]))[0]; tot+=a.sum(); nw+=len(a); print(' benign',n[:-4],int(a.sum()),'/',len(a))
print('ROAD benign total',tot,'/',nw)
meta=json.load(open(D+'/attacks/capture_metadata.json')); det=0;aw=0
for n,m in meta.items():
    if not n.endswith('masquerade'): continue
    a=v.alerts(L('attacks',n))[0]; w=np.arange(len(a)); iv=m['injection_interval']; att=(w+1>iv[0])&(w<iv[1]); det+=(a&att).sum(); aw+=att.sum()
print('ROAD masquerade two-sided',det,'/',aw)
B=os.path.expanduser('~/Downloads/24805533/cantrainandtest/can-train-and-test')
VEH={'set_01':('Chevrolet Impala','1','2'),'set_02':('Chevrolet Traverse','1','2'),'set_03':('Chevrolet Silverado','3','4'),'set_04':('Subaru Forester','3','4')}
R=None; C=pd.read_csv('results/ctt_catalogue.csv')
for s,(veh,a,b) in VEH.items():
    v=canlib.V2Two(loaders.load(f'{B}/{s}/train_01/attack-free-{a}.csv')).calibrate(loaders.load(f'{B}/{s}/train_01/attack-free-{b}.csv'))
    acc=[loaders.load(f'{B}/{s}/train_01/{f}') for f in sorted(os.listdir(f'{B}/{s}/train_01')) if f.startswith('accessory')]
    al=sum(int(v.alerts(d)[0].sum()) for d in acc); n=sum(int(np.floor(d['ts'][-1])) for d in acc)
    # attacks in thesis set
    det=0;aw=0;fa=0;nn=0
    for _,r in C[(C.vehicle==veh)&C.in_thesis].iterrows():
        if r.capture.startswith(('accessory','attack-free')): continue
        d=loaders.load(os.path.expanduser('~/Downloads/')+r.file.split('/mnt/Downloads/',1)[1]); al2=v.alerts(d)[0]; w,i,lab,k=canlib.windows(d); att=np.bincount(w,weights=lab,minlength=k)>0
        det+=(al2&att).sum(); aw+=att.sum(); fa+=(al2&~att).sum(); nn+=(~att).sum()
    print(veh,'accessory alerts',al,'/',n,'| attacks',det,'/',aw,'false',fa,'/',nn)
