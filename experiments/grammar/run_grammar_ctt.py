import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),".."))
import canlib,loaders,grammar,os,numpy as np,pandas as pd
B=os.path.expanduser('~/Downloads/24805533/cantrainandtest/can-train-and-test')
VEH={'set_01':('Chevrolet Impala','1','2'),'set_02':('Chevrolet Traverse','1','2'),'set_03':('Chevrolet Silverado','3','4'),'set_04':('Subaru Forester','3','4')}
C=pd.read_csv('../results/ctt_catalogue.csv'); C['paths']=C.paths.apply(eval)
def concat(ds):
    ts=[];ids=[];lab=[];off=0
    for d in ds: ts.append(d['ts']+off); ids.append(d['id']); lab.append(d['label']); off=ts[-1][-1]+1.0
    return {'ts':np.concatenate(ts),'id':np.concatenate(ids),'label':np.concatenate(lab)}
rows=[];summ=[]
for s,(veh,a,b) in VEH.items():
    L=lambda n: loaders.load(f'{B}/{s}/train_01/{n}.csv')
    accs=sorted(f[:-4] for f in os.listdir(f'{B}/{s}/train_01') if f.startswith('accessory'))
    fit=[L(f'attack-free-{a}'),L(accs[0])]; thr=L(f'attack-free-{b}')
    import sys
    g=grammar.StateGrammar(fit,mode=sys.argv[1] if len(sys.argv)>1 else 'presence').calibrate(thr)
    v2=canlib.V2(fit[0]).calibrate(thr)          # thesis configuration
    v2b=canlib.V2(concat(fit)).calibrate(thr)    # v2 also given the accessory capture
    used={f'{s}/train_01/attack-free-{a}',f'{s}/train_01/{accs[0]}',f'{s}/train_01/attack-free-{b}'}
    summ.append(dict(vehicle=veh,states=len(g.protos),sil=getattr(g,'sil',None),sizes=g.size.tolist(),ids_per_state=g.protos.sum(1).tolist(),t_lex=round(g.t_lex,2),t_ham=g.t_ham))
    for _,r in C[C.vehicle==veh].iterrows():
        if used & set(r.paths): continue
        d=loaders.load(os.path.expanduser('~/Downloads/')+r.file.split('/mnt/Downloads/',1)[1]); p=g.alerts(d); a1=p['alert']; att=p['att']; a2=v2.alerts(d)[0]; a3=v2b.alerts(d)[0]
        w,i,lab,n=canlib.windows(d); ai=np.unique(i[lab==1])
        kind='benign' if r.capture.startswith(('accessory','attack-free')) else 'attack'
        rows.append(dict(vehicle=veh,capture=r.capture,kind=kind,in_thesis=r.in_thesis,attack_windows=int(att.sum()),normal_windows=int((~att).sum()),
          g_det=int((a1&att).sum()),g_false=int((a1&~att).sum()),v2_det=int((a2&att).sum()),v2_false=int((a2&~att).sum()),v2acc_det=int((a3&att).sum()),v2acc_false=int((a3&~att).sum()),
          g_named=int(((p['top']==ai[0])&a1&att).sum()) if len(ai)==1 else None,
          why_lex=int(((p['lex']>g.t_lex)&a1).sum()),why_ham=int(((p['ham']>g.t_ham)&~p['transitional']&a1).sum()),why_trans=int((p['bad_trans']&a1).sum())))
R=pd.DataFrame(rows); R.to_csv('grammar_ctt_%s.csv'%(sys.argv[1] if len(sys.argv)>1 else 'presence'),index=False)
print(pd.DataFrame(summ).to_string())
for k,sub in [('benign',R[R.kind=='benign']),('attack all',R[R.kind=='attack'])]:
    print(k); g_=sub.groupby('vehicle')[['attack_windows','g_det','v2_det','v2acc_det','normal_windows','g_false','v2_false','v2acc_false','why_lex','why_ham','why_trans']].sum(); g_.loc['Total']=g_.sum(); print(g_.to_string())
x=R[(R.kind=='attack')&R.g_named.notna()]; print('named',x.g_named.sum(),'of',x[x.g_named.notna()].g_det.sum())
