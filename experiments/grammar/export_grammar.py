import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),".."))
"""Export the learned state grammars (states, rules, durations) and parsed state sequences
to JSON, for generating ANTLR4 grammars. Writes to ../results/grammar_export.json"""
import canlib,loaders,grammar,json,os,sys,numpy as np,pandas as pd
OUT=sys.argv[1] if len(sys.argv)>1 else 'grammar_export.json'
def runs(seq):
    r=[]
    for x in seq:
        x=int(x)
        if r and r[-1][0]==x: r[-1][1]+=1
        else: r.append([x,1])
    return r
def info(g,extra):
    S=len(g.protos)
    d=dict(n_states=S,ids_per_state=g.protos.sum(1).astype(int).tolist(),size=g.size.astype(int).tolist(),
      msgs_per_s=g.m.sum(1).round(1).tolist(),trans=g.trans.astype(int).tolist(),start=g.start.astype(int).tolist(),
      dur={int(k):[int(min(v)),int(np.median(v)),int(max(v))] for k,v in g.dur.items()},t_lex=float(g.t_lex),t_ham=float(g.t_ham))
    d.update(extra); return d
def parsed(g,d,name):
    p=g.alerts(d)
    return dict(capture=name,runs=runs(p['state']),transitional=[int(i) for i in np.where(p['transitional'])[0]],
      bad_trans=[int(i) for i in np.where(p['bad_trans'])[0]],alerts=[int(i) for i in np.where(p['alert'])[0]],
      att=[int(i) for i in np.where(p['att'])[0]] if 'att' in p else [])
E={}
D=os.path.expanduser('~/Downloads/road'); L=lambda sub,n: loaders.load(f'{D}/{sub}/{n}.log')
FIT=['ambient_dyno_drive_basic_long','ambient_dyno_exercise_all_bits']; THR='ambient_dyno_drive_extended_long'
g=grammar.StateGrammar([L('ambient',n) for n in FIT]).calibrate(L('ambient',THR))
seqs=[parsed(g,L('ambient',n),n) for n in FIT+[THR,'ambient_highway_street_driving_long','ambient_dyno_drive_benign_anomaly']]
for n in ['correlated_signal_attack_1','max_speedometer_attack_1']:
    try: seqs.append(parsed(g,L('attacks',n),n))
    except Exception as e: print('skip',n,e)
E['ROAD']=info(g,dict(mode='presence',sequences=seqs))
B=os.path.expanduser('~/Downloads/24805533/cantrainandtest/can-train-and-test')
VEH={'set_01':('Chevrolet Impala','1','2'),'set_02':('Chevrolet Traverse','1','2'),'set_03':('Chevrolet Silverado','3','4'),'set_04':('Subaru Forester','3','4')}
for s,(veh,a,b) in VEH.items():
    Lc=lambda n: loaders.load(f'{B}/{s}/train_01/{n}.csv')
    accs=sorted(f[:-4] for f in os.listdir(f'{B}/{s}/train_01') if f.startswith('accessory'))
    fit=[Lc(f'attack-free-{a}'),Lc(accs[0])]; thr=Lc(f'attack-free-{b}')
    g=grammar.StateGrammar(fit,mode='rate').calibrate(thr)
    seqs=[parsed(g,x,n) for x,n in zip(fit+[thr],[f'attack-free-{a}',accs[0],f'attack-free-{b}'])]
    if len(accs)>1: seqs.append(parsed(g,Lc(accs[1]),accs[1]))
    E[veh]=info(g,dict(mode='rate',sil=g.sil,sequences=seqs))
json.dump(E,open(OUT,'w'))
for k,v in E.items(): print(k,v['n_states'],v['ids_per_state'],v['msgs_per_s'],v['trans'],v['start'],[ (q['capture'],len(q['runs'])) for q in v['sequences']])
