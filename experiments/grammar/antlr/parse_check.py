"""Parse each exported state sequence with the generated ANTLR4 parser and compare
syntax errors with the prototype's illegal-transition flags."""
import json,sys,importlib,threading,os
sys.setrecursionlimit(200000); threading.stack_size(512*1024*1024)
from antlr4 import InputStream,CommonTokenStream
from antlr4.error.ErrorListener import ErrorListener
E=json.load(open(sys.argv[1])); GEN=sys.argv[2]; sys.path.insert(0,GEN)
GNAME={'ROAD':'RoadVehicle','Chevrolet Impala':'Impala','Chevrolet Traverse':'Traverse','Chevrolet Silverado':'Silverado','Subaru Forester':'Forester'}
class L(ErrorListener):
    def __init__(s): s.e=[]
    def syntaxError(s,r,sym,line,col,msg,e): s.e.append((sym.tokenIndex if sym else None,msg))
rows=[]
def main():
    for v,d in E.items():
        g=GNAME[v]; N=json.load(open(f'{GEN}/{g}.states.json'))
        Lx=getattr(importlib.import_module(g+'Lexer'),g+'Lexer'); P=getattr(importlib.import_module(g+'Parser'),g+'Parser')
        for q in d['sequences']:
            toks=[N[s] for s,n in q['runs'] for _ in range(n)]
            errs=[]; pos=0; rule='trip'
            while True:
                p=P(CommonTokenStream(Lx(InputStream(' '.join(toks[pos:]))))); p.removeErrorListeners(); el=L(); p.addErrorListener(el); getattr(p,rule)()
                if not el.e: break
                k=el.e[0][0]; errs.append((pos+k,el.e[0][1]))
                if k==0 and rule=='resume': break
                pos=pos+k if k>0 else pos; rule='resume'
            ill=[i for i,m in errs if not (i==0)]
            rows.append(dict(vehicle=v,capture=q['capture'],windows=len(toks),runs=len(q['runs']),prototype_illegal=len(q['bad_trans']),antlr_errors=len(errs),
                 antlr_illegal_transitions=len(ill),start_state_error=any(i==0 for i,_ in errs),same_positions=sorted(ill)==sorted(q['bad_trans']),first_error=errs[0][1] if errs else ''))
t=threading.Thread(target=main); t.start(); t.join()
import pandas as pd; R=pd.DataFrame(rows); print(R.drop(columns='first_error').to_string()); R.to_csv('antlr_parse_check.csv',index=False)
for r in rows:
    if r['first_error']: print(r['capture'],'::',r['first_error'])
json.dump(rows,open('parse_check.json','w'))
