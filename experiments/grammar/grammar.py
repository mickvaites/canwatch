"""State grammar for CAN traffic.
Terminals: per-window ID counts. Non-terminals: vehicle states, discovered from which IDs are present.
Grammar: start state probabilities, state-transition rules (after merging repeated states), per-state durations.
Lexicon: per state, each ID's median count with upward and downward spreads (a two-sided v2 inside each state)."""
import numpy as np, collections, canlib

def counts(d,ids,wl=1.0):
    w,i,lab,n=canlib.windows(d,wl)
    idx=np.searchsorted(ids,i); ok=(idx<len(ids))&(ids[np.minimum(idx,len(ids)-1)]==i)
    C=np.zeros((n,len(ids))); np.add.at(C,(w[ok],idx[ok]),1)
    un=np.bincount(w[~ok],minlength=n)>0
    att=np.bincount(w,weights=lab,minlength=n)>0
    return C,un,att

class StateGrammar:
    def __init__(s,fits,min_frac=0.005,merge_h=3,min_state=20,mode='presence',kmax=5):
        allids=np.unique(np.concatenate([f['id'] for f in fits])); s.ids=allids; s.mode=mode
        Cs=[counts(f,allids)[0] for f in fits]; C=np.vstack(Cs); P=C>0
        if mode=='rate': return s._init_rate(C,Cs,kmax,min_state)
        # 1. prototypes: frequent presence patterns, merged when within merge_h IDs
        pat=collections.Counter(map(bytes,P.astype(np.uint8)))
        cand=[np.frombuffer(p,np.uint8).astype(bool) for p,c in pat.most_common() if c>=max(5,min_frac*len(P))]
        protos=[]
        for c in cand:
            if all((c!=p).sum()>merge_h for p in protos): protos.append(c)
        protos=np.array(protos)
        lab=s._nearest(P,protos)[0]
        # 2. fold small states into the nearest large one
        sizes=np.bincount(lab,minlength=len(protos)); big=np.where(sizes>=min_state)[0]
        remap={k:(k if k in big else big[np.argmin([(protos[k]!=protos[b]).sum() for b in big])]) for k in range(len(protos))}
        lab=np.array([remap[k] for k in lab]); keep=sorted(set(remap.values()))
        s.protos=protos[keep]; lab=np.searchsorted(keep,lab)
        S=len(keep); s.m=np.zeros((S,len(allids))); s.up=np.ones_like(s.m); s.dn=np.ones_like(s.m)
        for k in range(S):
            X=C[lab==k]; s.m[k]=np.median(X,0); s.up[k]=np.maximum(1,np.quantile(X,.99,0)-s.m[k]); s.dn[k]=np.maximum(1,s.m[k]-np.quantile(X,.01,0))
        s.size=np.bincount(lab,minlength=S)
        # 3. grammar rules: transitions between merged states, start states, durations
        s.trans=np.zeros((S,S)); s.start=np.zeros(S); s.dur=collections.defaultdict(list); o=0
        for Cf in Cs:
            seq=lab[o:o+len(Cf)]; o+=len(Cf)
            runs=[(seq[0],1)]
            for x in seq[1:]:
                if x==runs[-1][0]: runs[-1]=(x,runs[-1][1]+1)
                else: runs.append((x,1))
            s.start[runs[0][0]]+=1
            for (a,_),(b,_) in zip(runs,runs[1:]): s.trans[a,b]+=1
            for a,l in runs: s.dur[a].append(l)
    def _init_rate(s,C,Cs,kmax,min_state):
        X=np.log1p(C); rng=np.random.default_rng(0); best=(None,-1,1)
        for k in range(2,kmax+1):
            cen=X[rng.choice(len(X),k,replace=False)]
            for _ in range(50):
                lab=((X[:,None,:]-cen[None])**2).sum(2).argmin(1)
                cen=np.array([X[lab==j].mean(0) if (lab==j).any() else cen[j] for j in range(k)])
            sz=np.bincount(lab,minlength=k)
            if sz.min()<min_state: continue
            D=np.sqrt(((X[:,None,:]-cen[None])**2).sum(2)); a=D[np.arange(len(X)),lab]; D[np.arange(len(X)),lab]=np.inf; b=D.min(1)
            sil=np.mean((b-a)/np.maximum(a,b))
            if sil>best[1]: best=(cen,sil,k)
        if best[0] is None or best[1]<0.5: cen=X.mean(0,keepdims=True); s.sil=None
        else: cen=best[0]; s.sil=round(best[1],2)
        s.cen=cen; lab=((X[:,None,:]-cen[None])**2).sum(2).argmin(1); S=len(cen)
        s.m=np.zeros((S,C.shape[1])); s.up=np.ones_like(s.m); s.dn=np.ones_like(s.m)
        for k in range(S):
            Y=C[lab==k]; s.m[k]=np.median(Y,0); s.up[k]=np.maximum(1,np.quantile(Y,.99,0)-s.m[k]); s.dn[k]=np.maximum(1,s.m[k]-np.quantile(Y,.01,0))
        s.protos=s.m>0; s.size=np.bincount(lab,minlength=S)
        s.trans=np.zeros((S,S)); s.start=np.zeros(S); s.dur=collections.defaultdict(list); o=0
        for Cf in Cs:
            seq=lab[o:o+len(Cf)]; o+=len(Cf); s.start[seq[0]]+=1
            for a_,b_ in zip(seq[:-1],seq[1:]):
                if a_!=b_: s.trans[a_,b_]+=1
    @staticmethod
    def _nearest(P,protos):
        H=(P[:,None,:]!=protos[None,:,:]).sum(2); return H.argmin(1),H.min(1)
    def parse(s,d):
        C,un,att=counts(d,s.ids); P=C>0
        if s.mode=='rate':
            st=((np.log1p(C)[:,None,:]-s.cen[None])**2).sum(2).argmin(1); h=(P!=s.protos[st]).sum(1)
        else: st,h=s._nearest(P,s.protos)
        M=s.m[st]
        # common-mode drop (many IDs low together) is a state change in progress, not suppression of one ID
        on=M>=5; rel=np.where(on,C/np.maximum(M,1),np.nan); level=np.nanmedian(np.where(on,rel,np.nan),1)
        level=np.nan_to_num(level,nan=1.0); s.transitional=level<0.9
        Dn=np.maximum(0,M-C)/s.dn[st]; Dn[s.transitional]=0
        R=np.maximum(np.maximum(0,C-M)/s.up[st],Dn)
        # a state's lexicon only judges IDs that state normally carries, plus any ID it never carries appearing
        lex=R.max(1); top=s.ids[R.argmax(1)]
        bad_t=np.zeros(len(st),bool)
        for t in range(1,len(st)):
            if st[t]!=st[t-1] and s.trans[st[t-1],st[t]]==0: bad_t[t]=True
        return dict(transitional=s.transitional,state=st,ham=h,lex=lex,top=top,unseen=un,bad_trans=bad_t,att=att)
    def calibrate(s,d,budget=0.01):
        p=s.parse(d); s.t_lex=np.quantile(p['lex'],1-budget/2); s.t_ham=np.quantile(p['ham'][~p['transitional']],1-budget/2); return s
    def alerts(s,d):
        p=s.parse(d); a=(p['lex']>s.t_lex)|((p['ham']>s.t_ham)&~p['transitional'])|p['unseen']|p['bad_trans']; p['alert']=a; return p
