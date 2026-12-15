import numpy as np
class Grid:
    def __init__(s,T,cs=8.0):
        s.T=T; s.cs=cs; xz=T[:,:,[0,2]]; lo=np.floor(xz.min(1)/cs).astype(np.int64); hi=np.floor(xz.max(1)/cs).astype(np.int64)
        s.o=lo.min(0)-1; lo-=s.o; hi-=s.o; s.W=int(hi[:,0].max()+3)
        nx=hi[:,0]-lo[:,0]+1; nz=hi[:,1]-lo[:,1]+1; n=nx*nz
        ti=np.repeat(np.arange(len(T)),n); k=np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n)
        cx=np.repeat(lo[:,0],n)+k%np.repeat(nx,n); cz=np.repeat(lo[:,1],n)+k//np.repeat(nx,n)
        key=cz*s.W+cx; o=np.argsort(key,kind='stable'); s.key=key[o]; s.ti=ti[o]
    def query(s,P):  # P: (n,2) xz -> height of highest covering triangle, or nan
        c=np.floor(P/s.cs).astype(np.int64)-s.o; key=c[:,1]*s.W+c[:,0]
        a=np.searchsorted(s.key,key,'left'); b=np.searchsorted(s.key,key,'right'); n=b-a
        qi=np.repeat(np.arange(len(P)),n); idx=np.repeat(a,n)+np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n)
        t=s.T[s.ti[idx]]; p=P[qi]
        A=t[:,0,[0,2]];B=t[:,1,[0,2]];C=t[:,2,[0,2]]
        v0=B-A;v1=C-A;v2=p-A; d=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; ok=np.abs(d)>1e-12
        u=np.where(ok,(v2[:,0]*v1[:,1]-v1[:,0]*v2[:,1])/np.where(ok,d,1),-1); v=np.where(ok,(v0[:,0]*v2[:,1]-v2[:,0]*v0[:,1])/np.where(ok,d,1),-1)
        e=-1e-4; hit=(u>=e)&(v>=e)&(u+v<=1-e)&ok
        h=t[:,0,1]+u*(t[:,1,1]-t[:,0,1])+v*(t[:,2,1]-t[:,0,1])
        out=np.full(len(P),np.nan); hh=np.where(hit,h,-np.inf); np.maximum.at(out:=np.full(len(P),-np.inf),qi,hh)
        out[~np.isfinite(out)]=np.nan; return out
