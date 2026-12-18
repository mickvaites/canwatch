import canlib,os,numpy as np,pandas as pd,sys
BUD=float(sys.argv[1]) if len(sys.argv)>1 else 0.01
def syn(f):
    df=pd.read_csv(f,header=None,usecols=[0,1,2],names=['Label','Time','ID'],dtype=str)
    df=df[df.Label!='Label']
    return canlib.make(df.Time.astype(float).values/1000,df.ID.str.strip().str[2:].astype(int).values,df.Label.astype(int).values)
def gem(f):
    df=pd.read_csv(f); lab=df['label'].values if 'label' in df else np.zeros(len(df))
    return canlib.make(df.timestamp.values/1000,df.arbitration_id.astype(str).apply(lambda x:int(x,16)).values,lab)
def evalcap(name,v1,v2,d,ds,v3=None):
    a1=v1.alerts(d); a2,top,un=v2.alerts(d); a3=v3.alerts(d)[0] if v3 else None; w,i,lab,n=canlib.windows(d)
    att=np.bincount(w,weights=lab,minlength=n)>0
    ai=np.unique(i[lab==1])
    named=int(((top==ai[0])&a2&att&~un).sum()) if len(ai)==1 else None
    return dict(dataset=ds,capture=name,windows=n,attack_windows=int(att.sum()),normal_windows=int((~att).sum()),v1_detected=int((a1&att).sum()),v2_detected=int((a2&att).sum()),
                v1_false=int((a1&~att).sum()),v2_false=int((a2&~att).sum()),v2_unseen=int(un.sum()),attack_ids=len(ai),v2_named=named,v2two_detected=int((a3&att).sum()) if v3 else None,v2two_false=int((a3&~att).sum()) if v3 else None)
rows=[]
S=os.path.expanduser(os.environ.get('SYNCAN_DIR','~/Downloads/SynCAN'))+'/'
fit=syn(S+'train_1.csv'); thr=syn(S+'train_2.csv')
v1=canlib.V1(fit).calibrate(thr,BUD); v2=canlib.V2(fit).calibrate(thr,BUD); v3=canlib.V2Two(fit).calibrate(thr,BUD)
print('SynCAN thresholds v1 %.4f %.3f v2 %.2f; fit %.0fs thr %.0fs'%(v1.ta,v1.tb,v2.t,fit['ts'][-1],thr['ts'][-1]),flush=True)
for t in ['normal','flooding','suppress','plateau','continuous','playback']:
    rows.append(evalcap(t,v1,v2,syn(S+f'test_{t}.csv'),'SynCAN',v3)); print(rows[-1],flush=True)
G=os.path.expanduser(os.environ.get('GEMCAN_DIR','~/Downloads/GEM_CAN_Dataset_R2'))+'/'
nd=gem(G+'GEM_Normal_Driving_Raw_Labeled.csv'); half=nd['ts'][-1]/2
sel=lambda m:canlib.make(nd['ts'][m],nd['id'][m],nd['label'][m])
fit=sel(nd['ts']<half); thr=sel(nd['ts']>=half)
v1=canlib.V1(fit).calibrate(thr,BUD); v2=canlib.V2(fit).calibrate(thr,BUD)
print('GEM normal %.0fs, thresholds v1 %.4f %.3f v2 %.2f ids %d'%(nd['ts'][-1],v1.ta,v1.tb,v2.t,len(v2.ids)),flush=True)
ad=gem(G+'GEM_Attack_Scenario_Raw_Labeled.csv'); rows.append(evalcap('attack scenario (DoS + brake + steering tampering)',v1,v2,ad,'GEM-CAN')); print(rows[-1])
pd.DataFrame(rows).to_csv(f'ext_results_{BUD}.csv',index=False)
