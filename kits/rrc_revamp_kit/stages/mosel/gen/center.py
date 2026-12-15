import numpy as np, json, math
from scipy.ndimage import gaussian_filter1d
from geo import *
from dem import demm
R=json.load(open('osm_routes.json'))
# ---- old road boundary: open end edges of the road strip near the stub ends
T=[];K=[]
for l in open('/home/claude/kit/stages/mosel/tris.txt'):
    p=l.split(); T.append(np.array(p[1:],float).reshape(3,3)); K.append(p[0])
T=np.array(T); road=np.array([k.startswith('Concrete') for k in K])
def end_edge(tgt):
    from collections import Counter
    Tr=T[road]; c=Counter(); 
    def key(a,b): 
        a=tuple(np.round(a,2)); b=tuple(np.round(b,2)); return (a,b) if a<b else (b,a)
    for t in Tr:
        for i in range(3): c[key(t[i],t[(i+1)%3])]+=1
    best=None
    for (a,b),n in c.items():
        if n!=1: continue
        a=np.array(a); b=np.array(b); L=np.hypot(*(a-b)[[0,2]])
        if 18<L<45:
            d=np.hypot(*((a+b)/2-[tgt[0],0,tgt[1]])[[0,2]])
            if best is None or d<best[0]: best=(d,a,b)
    return best
def resample(P,step):
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; s=np.arange(0,d[-1],step)
    return np.stack([np.interp(s,d,P[:,i]) for i in range(P.shape[1])],1)
def exaggerate(P, base=420, k=1.5, smooth=30):
    Q=resample(P,4.0)
    Q=np.stack([gaussian_filter1d(Q[:,i],smooth/4,mode='nearest') for i in (0,1)],1)   # remove OSM node kinks
    B=np.stack([gaussian_filter1d(Q[:,i],base/4,mode='nearest') for i in (0,1)],1)
    return B+(Q-B)*k
def min_radius_fix(Q, rmin=34, it=400):
    Q=Q.copy()
    for _ in range(it):
        a,b,c=Q[:-2],Q[1:-1],Q[2:]
        ab=np.linalg.norm(b-a,axis=1); bc=np.linalg.norm(c-b,axis=1); ac=np.linalg.norm(c-a,axis=1)
        cr=np.abs((b-a)[:,0]*(c-a)[:,1]-(b-a)[:,1]*(c-a)[:,0])
        R_=ab*bc*ac/np.maximum(2*cr,1e-9)
        bad=np.where(R_<rmin)[0]+1
        if len(bad)==0: break
        bad=bad[(bad>8)&(bad<len(Q)-9)]
        for i in bad: Q[i]=0.5*Q[i]+0.25*(Q[i-1]+Q[i+1])
    return Q
