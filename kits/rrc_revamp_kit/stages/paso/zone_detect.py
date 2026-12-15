"""Find every spot near a road that needs a clean rebuild: holes seen at an angle (gap_fill leak points), road covered
by other ground, and vertical jumps / walls (> JUMP studs between 3-stud cells) within NEAR studs of a road.
Prints windows 'x0,x1,z0,z1;...' to stdout file."""
import sys, os, numpy as np, trimesh, json
from trimesh.ray.ray_pyembree import RayMeshIntersector
from scipy import ndimage
from scipy.spatial import cKDTree
HERE=os.path.dirname(os.path.abspath(__file__))
files=sys.argv[1].split(','); leakf=sys.argv[2]; out=sys.argv[3]; NEAR=60.0; JUMP=5.0; S=3.0
G=[];R=[]
for f in files:
    s=trimesh.load(os.path.join(HERE,f))
    for node in s.graph.nodes_geometry:
        T,gn=s.graph[node]
        if gn.startswith(('Boulder','Marker')) or '_b_' in gn: continue
        g=s.geometry[gn]; t=trimesh.transform_points(g.vertices,T)[g.faces]
        (R if gn.startswith(('Road','ExtRoad')) else G).append(t)
G=np.concatenate(G); R=np.concatenate(R)
mk=lambda A: RayMeshIntersector(trimesh.Trimesh(A.reshape(-1,3),np.arange(len(A)*3).reshape(-1,3),process=False))
IG=mk(G); IR=mk(R)
rc=R.mean(1)[:,[0,2]]; rt=cKDTree(rc)
mn=rc.min(0)-NEAR-10; mx=rc.max(0)+NEAR+10
xs=np.arange(mn[0],mx[0],S); zs=np.arange(mn[1],mx[1],S); X,Z=np.meshgrid(xs,zs,indexing='ij'); P=np.stack([X.ravel(),Z.ravel()],1)
near=(rt.query(P)[0]<NEAR).reshape(X.shape)
def top(I,P):
    h=np.full(len(P),np.nan)
    for i in range(0,len(P),1000000):
        p=P[i:i+1000000]; o=np.stack([p[:,0],np.full(len(p),3000.),p[:,1]],1)
        loc,ri,ti=I.intersects_location(o,np.tile([0,-1.,0],(len(p),1)),multiple_hits=False); h[i+ri]=loc[:,1]
    return h
sel=near.ravel()
hg=np.full(len(P),np.nan); hr=np.full(len(P),np.nan)
hg[sel]=top(IG,P[sel]); hr[sel]=top(IR,P[sel])
Hg=hg.reshape(X.shape); Hr=hr.reshape(X.shape)
top_=np.fmax(Hg,Hr)
flag=np.zeros(X.shape,bool)
# road covered
flag|=(~np.isnan(Hr))&(~np.isnan(Hg))&(Hg>Hr+0.3)
# holes straight down
flag|=near&np.isnan(top_)
# vertical jumps
for ax in (0,1):
    d=np.abs(np.diff(top_,axis=ax)); j=np.nan_to_num(d)>JUMP
    if ax==0: flag[:-1,:]|=j; flag[1:,:]|=j
    else: flag[:,:-1]|=j; flag[:,1:]|=j
flag&=near
# oblique leaks
L=np.load(leakf)
if L.ndim==2 and len(L):
    i=np.clip(((L[:,0]-mn[0])/S).astype(int),0,X.shape[0]-1); k=np.clip(((L[:,1]-mn[1])/S).astype(int),0,X.shape[1]-1)
    m=near[i,k]; flag[i[m],k[m]]=True
print('flagged cells',int(flag.sum()))
flag=ndimage.binary_dilation(flag,iterations=4)
lab,n=ndimage.label(flag)
wins=[]
for sl in ndimage.find_objects(lab):
    x0,x1=xs[sl[0].start]-15,xs[sl[0].stop-1]+15; z0,z1=zs[sl[1].start]-15,zs[sl[1].stop-1]+15
    wins.append([x0,x1,z0,z1])
# merge overlaps
ch=True
while ch:
    ch=False
    for a in range(len(wins)):
        for b in range(a+1,len(wins)):
            A,B=wins[a],wins[b]
            if A[0]<B[1] and B[0]<A[1] and A[2]<B[3] and B[2]<A[3]:
                wins[a]=[min(A[0],B[0]),max(A[1],B[1]),min(A[2],B[2]),max(A[3],B[3])]; wins.pop(b); ch=True; break
        if ch: break
area=sum((w[1]-w[0])*(w[3]-w[2]) for w in wins)
print('windows',len(wins),'area',int(area),'biggest',max((w[1]-w[0])*(w[3]-w[2]) for w in wins))
open(out,'w').write(';'.join(','.join('%.0f'%v for v in w) for w in wins))
