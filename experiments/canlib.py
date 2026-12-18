import numpy as np, pandas as pd

def make(ts,ids,lab):
    o=np.argsort(ts,kind='stable'); ts=np.asarray(ts,float)[o]; return {'ts':ts-ts[0],'id':np.asarray(ids,np.int64)[o],'label':np.asarray(lab,np.int8)[o]}

def windows(d,wl=1.0):
    w=np.floor(d['ts']/wl).astype(np.int64); n=int(np.floor(d['ts'][-1]/wl))
    keep=w<n
    return w[keep], d['id'][keep], d['label'][keep], n

class V1:
    """Proportion divergence: Jensen-Shannon divergence of ID and ID-pair shares per window."""
    def __init__(s,fit,wl=1.0):
        s.wl=wl; w,i,_,n=windows(fit,wl)
        s.q=s._dist(i); s.q2=s._dist(s._pairs(i))
    @staticmethod
    def _pairs(i):
        p=np.empty(len(i),np.int64); p[0]=-1; p[1:]=i[:-1]*(1<<30)+i[1:]; return p
    @staticmethod
    def _dist(keys):
        u,c=np.unique(keys,return_counts=True); return dict(zip(u.tolist(),(c/c.sum()).tolist()))
    @staticmethod
    def _jsd(w,keys,q,n):
        df=pd.DataFrame({'w':w,'k':keys}).value_counts().reset_index(name='c')
        tot=df.groupby('w')['c'].transform('sum').values
        P=df['c'].values/tot
        Q=df['k'].map(q).fillna(0).values
        M=(P+Q)/2
        t1=P*np.log2(P/M)
        t2=np.where(Q>0,Q*np.log2(np.where(Q>0,Q,1)/M)-Q,0)
        s=np.bincount(df['w'].values,weights=t1+t2,minlength=n)
        has=np.bincount(df['w'].values,minlength=n)>0
        return np.where(has,0.5*(s+1),np.nan)
    def score(s,d):
        w,i,_,n=windows(d,s.wl)
        a=s._jsd(w,i,s.q,n)
        p=s._pairs(i); same=np.r_[False,w[1:]==w[:-1]]
        b=s._jsd(w[same],p[same],s.q2,n)
        return a,b
    def calibrate(s,d,budget=0.01):
        a,b=s.score(d); s.ta=np.nanquantile(a,1-budget/2); s.tb=np.nanquantile(b,1-budget/2); return s
    def alerts(s,d):
        a,b=s.score(d); return (np.nan_to_num(a)>s.ta)|(np.nan_to_num(b)>s.tb)

class V2:
    """Per-ID rate: largest rise of any ID's count above its median, in units of its upward spread."""
    def __init__(s,fit,wl=1.0):
        s.wl=wl; w,i,_,n=windows(fit,wl)
        s.ids=np.unique(i); C=s._counts(w,i,n)[0]
        s.m=np.median(C,axis=0); s.s=np.maximum(1,np.quantile(C,0.99,axis=0)-s.m)
    def _counts(s,w,i,n):
        idx=np.searchsorted(s.ids,i); ok=(idx<len(s.ids))&(s.ids[np.minimum(idx,len(s.ids)-1)]==i)
        C=np.zeros((n,len(s.ids))); np.add.at(C,(w[ok],idx[ok]),1)
        return C, np.bincount(w[~ok],minlength=n)>0
    def score(s,d):
        w,i,_,n=windows(d,s.wl); C,un=s._counts(w,i,n)
        R=np.maximum(0,C-s.m)/s.s
        return R.max(1), s.ids[R.argmax(1)], un
    def calibrate(s,d,budget=0.01):
        S,_,_=s.score(d); s.t=np.quantile(S,1-budget); return s
    def alerts(s,d):
        S,top,un=s.score(d); return (S>s.t)|un, top, un

class V2Two(V2):
    """Two-sided variant: also scores each ID's drop below its median, in units of its downward spread."""
    def __init__(s,fit,wl=1.0):
        super().__init__(fit,wl); w,i,_,n=windows(fit,wl); C=s._counts(w,i,n)[0]
        s.sl=np.maximum(1,s.m-np.quantile(C,0.01,axis=0))
    def score(s,d):
        w,i,_,n=windows(d,s.wl); C,un=s._counts(w,i,n)
        R=np.maximum(np.maximum(0,C-s.m)/s.s,np.maximum(0,s.m-C)/s.sl)
        return R.max(1), s.ids[R.argmax(1)], un
