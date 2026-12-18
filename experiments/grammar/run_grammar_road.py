import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),".."))
import canlib,loaders,grammar,json,os,numpy as np,pandas as pd
D=os.path.expanduser('~/Downloads/road'); L=lambda sub,n: loaders.load(f'{D}/{sub}/{n}.log')
FIT=['ambient_dyno_drive_basic_long','ambient_dyno_exercise_all_bits']; THR='ambient_dyno_drive_extended_long'
g=grammar.StateGrammar([L('ambient',n) for n in FIT]).calibrate(L('ambient',THR))
print('states',len(g.protos),'sizes',g.size.tolist(),'IDs per state',g.protos.sum(1).tolist())
print('transitions\n',g.trans.astype(int)); print('start',g.start.tolist()); print('thresholds lex %.2f ham %.1f'%(g.t_lex,g.t_ham))
v2=canlib.V2(L('ambient',FIT[0])).calibrate(L('ambient',THR))
meta=json.load(open(f'{D}/attacks/capture_metadata.json')); rows=[]
for n,m in meta.items():
    d=L('attacks',n); p=g.alerts(d); a=p['alert']; nw=len(a); w=np.arange(nw); iv=m.get('injection_interval')
    att=np.ones(nw,bool) if iv is None else (w+1>iv[0])&(w<iv[1])
    inj=m.get('injection_id'); ii=int(inj,16) if inj and inj!='XXX' else None
    a2=v2.alerts(d)[0]
    fam='Masquerade' if n.endswith('masquerade') else ('Accelerator' if n.startswith('accel') else 'Injection')
    rows.append(dict(capture=n,fam=fam,attack_windows=int(att.sum()),g_det=int((a&att).sum()),g_false=int((a&~att).sum()),normal=int((~att).sum()),
        g_named=int(((p['top']==ii)&a&att).sum()) if ii else None,v2_det=int((a2&att).sum()),
        why_lex=int(((p['lex']>g.t_lex)&att).sum()),why_ham=int(((p['ham']>g.t_ham)&att).sum()),why_trans=int((p['bad_trans']&att).sum())))
R=pd.DataFrame(rows); R.to_csv('grammar_road_attacks.csv',index=False)
print(R.groupby('fam')[['attack_windows','g_det','v2_det','g_false','normal','g_named','why_lex','why_ham','why_trans']].sum().to_string())
print(R[R.fam=='Masquerade'][['capture','attack_windows','g_det','v2_det','why_lex','why_ham','why_trans']].to_string())
B=[]
for f in sorted(os.listdir(D+'/ambient')):
    n=f[:-4]
    if not f.endswith('.log') or n in FIT+[THR]: continue
    d=L('ambient',n); p=g.alerts(d); a2=v2.alerts(d)[0]
    B.append(dict(capture=n,windows=len(p['alert']),g_alerts=int(p['alert'].sum()),lex=int((p['lex']>g.t_lex).sum()),ham=int(((p['ham']>g.t_ham)&~p['transitional']).sum()),trans_windows=int(p['transitional'].sum()),trans=int(p['bad_trans'].sum()),v2_alerts=int(a2.sum()),states=np.bincount(p['state'],minlength=len(g.protos)).tolist()))
B=pd.DataFrame(B); B.to_csv('grammar_road_benign.csv',index=False); print(B.to_string())
