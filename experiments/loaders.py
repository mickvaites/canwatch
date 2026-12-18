"""Readers for ROAD (.log, candump format) and can-train-and-test (.csv). Results are cached as .npz."""
import numpy as np, pandas as pd, os, hashlib
import canlib
CACHE=os.environ.get('CAN_CACHE',os.path.expanduser('~/work/cache')); os.makedirs(CACHE,exist_ok=True)
def load(path):
    c=os.path.join(CACHE,hashlib.md5(path.encode()).hexdigest()[:16]+'.npz')
    if os.path.exists(c):
        z=np.load(c); return {k:z[k] for k in z.files}
    if path.endswith('.log'):
        ts=[];ids=[]
        for ch in pd.read_csv(path,sep=' ',header=None,names=['t','i','f'],usecols=[0,2],dtype=str,chunksize=2_000_000):
            ts.append(ch['t'].str.slice(1,-1).astype(float).values)
            ids.append(ch['f'].str.split('#',n=1).str[0].apply(lambda x:int(x,16)).values)
        d=canlib.make(np.concatenate(ts),np.concatenate(ids),np.zeros(sum(map(len,ts))))
    else:
        df=pd.read_csv(path,usecols=['timestamp','arbitration_id','attack'],dtype={'arbitration_id':str})
        d=canlib.make(df.timestamp.values,df.arbitration_id.apply(lambda x:int(x,16)).values,df.attack.values)
    np.savez(c,**d); return d
