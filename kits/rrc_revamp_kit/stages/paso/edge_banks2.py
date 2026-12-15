"""Edge banks v2 (2026-12-06): a steep old-ground triangle is a 'bank wall' when there is NO old ground just uphill of its
top edge (an open top edge), wherever that is: the outer edge of the old map, the rim of a hole or a ledge (owner's bank at
(1540,-2140) was a slab on the inside of a bend). v1 only took tops on the outer ring. Road triangles are never taken.
Writes tris_nobank2.txt and bank_pts2.txt (centroids of the dropped triangles)."""
import sys, os, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(HERE,'..','..'))
from rrk.load import read_dump
from scipy.spatial import cKDTree
lines=[l for l in open(os.path.join(HERE,'tris.txt')).read().split('\n') if len(l.split())==10]
K,T=read_dump(os.path.join(HERE,'tris.txt'))
road=np.array(['Pebble' in k for k in K])
n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); n/=np.linalg.norm(n,axis=1)[:,None]+1e-12; n=np.where(n[:,1:2]<0,-n,n)
cen=T.mean(1); ct=cKDTree(cen[:,[0,2]])
def h_at(P,alive):
    out=np.full(len(P),np.nan); _,cand=ct.query(P,k=16)
    for q in range(16):
        c=cand[:,q]; t=T[c]; a,b,cc=t[:,0],t[:,1],t[:,2]
        v0,v1,v2=(b-a)[:,[0,2]],(cc-a)[:,[0,2]],P-a[:,[0,2]]; den=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; den=np.where(abs(den)<1e-9,1e-9,den)
        u=(v2[:,0]*v1[:,1]-v1[:,0]*v2[:,1])/den; w=(v0[:,0]*v2[:,1]-v2[:,0]*v0[:,1])/den
        ins=(u>=-1e-3)&(w>=-1e-3)&(u+w<=1+1e-3)&alive[c]; y=a[:,1]+u*(b[:,1]-a[:,1])+w*(cc[:,1]-a[:,1])
        out=np.where(ins&(np.isnan(out)|(y>out)),y,out)
    return out
RISE=float(sys.argv[1]) if len(sys.argv)>1 else 5.0; BEHIND=float(sys.argv[2]) if len(sys.argv)>2 else 3.0
drop=np.zeros(len(T),bool)
for it in range(6):
    alive=~drop
    steep=(~drop)&(~road)&(np.ptp(T[:,:,1],axis=1)>=RISE)&(n[:,1]<=0.75)
    idx=np.where(steep)[0]
    # uphill direction in xz = horizontal part of the normal, reversed (normal points away from the slope, i.e. downhill)
    up=-n[idx][:,[0,2]]; up/=np.linalg.norm(up,axis=1)[:,None]+1e-9
    t=T[idx]; hiy=t[:,:,1].max(1)
    # the top edge: vertices within 1.5 studs of the highest one; probe beyond each of them
    open_=np.zeros(len(idx),bool)
    for k in range(3):
        topk=t[:,k,1]>hiy-1.5
        P=t[:,k][:,[0,2]]+up*BEHIND
        hb=h_at(P,alive)
        open_|=topk&(np.isnan(hb)|(hb<t[:,k,1]-RISE))   # nothing behind, or the ground behind drops away again: a free-standing slab
    new=idx[open_]
    if not len(new): break
    drop[new]=True; print('pass',it,'dropped',len(new))
print('total dropped',int(drop.sum()),'of',len(T))
open(os.path.join(HERE,'tris_nobank2.txt'),'w').write('\n'.join(l for j,l in enumerate(lines) if not drop[j]))
np.savetxt(os.path.join(HERE,'bank_pts2.txt'),cen[drop],fmt='%.2f')
b1=np.loadtxt(os.path.join(HERE,'bank_pts.txt')); d1=cKDTree(cen).query(b1)[1]; v1=np.zeros(len(T),bool); v1[d1]=True
print('v1 dropped',int(v1.sum()),'both',int((v1&drop).sum()),'v1 only',int((v1&~drop).sum()))
m=np.hypot(cen[:,0]-1540,cen[:,2]+2140)<60; print('near owner bank (1540,-2140): steep',int((m&(np.ptp(T[:,:,1],axis=1)>=RISE)&(n[:,1]<=0.75)).sum()),'dropped v2',int((m&drop).sum()),'v1',int((m&v1).sum()))
