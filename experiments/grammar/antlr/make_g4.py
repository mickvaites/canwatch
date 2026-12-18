"""Generate one ANTLR4 grammar per vehicle from the learned state grammar (grammar_export.json).
Each state is a token; each state is a parser rule  x : X+ (successor rules)? ;
Rule counts and state durations from the training data are kept as comments, because ANTLR4 has no probabilities."""
import json,sys,os
E=json.load(open(sys.argv[1])); out=sys.argv[2]
def names(v,d):
    S=d['n_states']; ids=d['ids_per_state']; rate=d['msgs_per_s']
    if v=='ROAD': return ['RUNNING' if i==max(ids) else 'OFF' if i==0 else f'PARTIAL_{i}' for i in ids]
    if v=='Subaru Forester': return ['ACCESSORY' if r==min(rate) else 'RUNNING' for r in rate]
    if S==1: return ['NORMAL']
    return [f'CYCLE_{chr(65+k)}' for k in range(S)]
GNAME={'ROAD':'RoadVehicle','Chevrolet Impala':'Impala','Chevrolet Traverse':'Traverse','Chevrolet Silverado':'Silverado','Subaru Forester':'Forester'}
for v,d in E.items():
    N=names(v,d); S=d['n_states']; T=d['trans']; r=[n.lower() for n in N]
    L=[f'grammar {GNAME[v]};','',f'// State grammar for {v}, learned from attack-free traffic with no labels.',
       f'// States found by message {"presence" if d["mode"]=="presence" else "rates"}; one token per 1-second window.',
       '// Numbers in comments are counts from the training captures: ANTLR4 cannot hold probabilities,',
       '// so the stochastic part of the grammar is kept here for reference only.','']
    st=[i for i in range(S) if d['start'][i]>0]; tot=sum(d['start'])
    L.append('trip : ( '+' | '.join(r[i] for i in st)+' ) EOF ;   // start: '+', '.join(f'{N[i]} {d["start"][i]}/{tot}' for i in st))
    L.append('resume : ( '+' | '.join(r)+' ) EOF ;   // restart point after an illegal transition')
    L.append('')
    for i in range(S):
        nxt=[j for j in range(S) if T[i][j]>0]; n=sum(T[i])
        du=d['dur'].get(str(i)); 
        L.append(f'// {N[i]}: {d["ids_per_state"][i]} IDs, {d["msgs_per_s"][i]:.0f} frames/s'+(f', lasts {du[0]}-{du[2]} s (median {du[1]})' if du else ''))
        if nxt:
            L.append(f'{r[i]} : {N[i]}+ ( '+' | '.join(r[j] for j in nxt)+' )? ;   // '+', '.join(f'-> {N[j]} {T[i][j]}/{n}' for j in nxt))
        else:
            L.append(f'{r[i]} : {N[i]}+ ;')
        L.append('')
    for i in range(S): L.append(f"{N[i]} : '{N[i]}' ;")
    L.append("WS : [ \\t\\r\\n]+ -> skip ;")
    open(os.path.join(out,GNAME[v]+'.g4'),'w').write('\n'.join(L)+'\n')
    json.dump(N,open(os.path.join(out,GNAME[v]+'.states.json'),'w'))
print('ok')
