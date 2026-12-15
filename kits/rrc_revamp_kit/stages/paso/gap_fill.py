"""Paso gap fill (2026-12-06, owner: 'look for every hole and fix'). Finds every place where an oblique view ray passes
through the visible ground (terrain + skirt + shell) without stopping, then lays a continuous envelope mesh just under the
top surface around those places. Where the top surface has a gap or a vertical step with no wall, the envelope is what
you see (ground texture) instead of the sky. Non-colliding visual mesh, painted as Patch layers (G grass, R rock, P road).
usage: python gap_fill.py <tag> <glb,glb,...>"""
import sys, os, numpy as np, trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
from scipy.spatial import cKDTree
from scipy import ndimage
HERE=os.path.dirname(os.path.abspath(__file__)); KIT=os.path.abspath(os.path.join(HERE,'..','..')); sys.path.insert(0,KIT)
from rrk.common import add_chunks, markers, write_glb, normals
tag=sys.argv[1]; glbs=sys.argv[2].split(','); STEP=3.0; DROP=0.45
tris=[]; kind=[]; dsided=[]
for f in glbs:
    s=trimesh.load(os.path.join(HERE,f))
    for node in s.graph.nodes_geometry:
        T,gn=s.graph[node]
        if gn.startswith(('Boulder','Marker')) or '_b_' in gn: continue
        g=s.geometry[gn]; v=trimesh.transform_points(g.vertices,T); tris.append(v[g.faces])
        k='P' if gn.startswith(('Road','ExtRoad','PatchP','ShellP')) else 'X'
        kind.append(np.full(len(g.faces),k)); dsided.append(np.full(len(g.faces),gn.startswith('Steep')))
A=np.concatenate(tris); KIND=np.concatenate(kind); DS=np.concatenate(dsided)
M=trimesh.Trimesh(A.reshape(-1,3),np.arange(len(A)*3).reshape(-1,3),process=False); N=M.face_normals; I=RayMeshIntersector(M)
b=np.load(os.path.join(HERE,'base.npz')); V,F,K=b['V'],b['F'],b['K']
oc=cKDTree(V[F].mean(1)[:,[0,2]]); grassK=np.array(['Grass' in str(k) for k in K])
def top(P):
    o=np.stack([P[:,0],np.full(len(P),3000.0),P[:,1]],1); loc,ri,ti=I.intersects_location(o,np.tile([0,-1.0,0],(len(P),1)),multiple_hits=False)
    H=np.full(len(P),np.nan); KK=np.full(len(P),'X'); H[ri]=loc[:,1]; KK[ri]=KIND[ti]; return H,KK
# ---- 1. leak search: oblique rays at 36 directions onto points just under the top surface near the old map ----
mn=V[:,[0,2]].min(0)-60; mx=V[:,[0,2]].max(0)+60
X,Z=np.meshgrid(np.arange(mn[0],mx[0],6.0),np.arange(mn[1],mx[1],6.0),indexing='ij'); P=np.stack([X.ravel(),Z.ravel()],1)
P=P[oc.query(P)[0]<120]; H,_=top(P); ok=~np.isnan(H)
leak=list(P[~ok])                      # no surface at all straight below: a hole
P=P[ok]; H=H[ok]
for az in range(0,360,30):
    for el in (20,35,55):
        a,e=np.radians(az),np.radians(el); d=np.array([np.cos(a)*np.cos(e),-np.sin(e),np.sin(a)*np.cos(e)])
        tg=np.stack([P[:,0],H-0.8,P[:,1]],1); org=tg-d*400
        loc,ri,ti=I.intersects_location(org,np.tile(d,(len(P),1)),multiple_hits=False)
        hit=np.zeros(len(P),bool); dist=np.full(len(P),1e9); back=np.zeros(len(P),bool)
        hit[ri]=True; dist[ri]=np.linalg.norm(loc-org[ri],axis=1); back[ri]=((N[ti]@d)>0)&~DS[ti]
        bad=(~hit)|(dist>401.0)|back; leak+=list(P[bad])
leak=np.unique(np.array(leak).round(),axis=0); print('leak points',len(leak))
# ---- 2. envelope grid around the leaks ----
lt=cKDTree(leak); gmn=leak.min(0)-20; gmx=leak.max(0)+20
xs=np.arange(gmn[0],gmx[0]+STEP,STEP); zs=np.arange(gmn[1],gmx[1]+STEP,STEP)
X,Z=np.meshgrid(xs,zs,indexing='ij'); G=np.stack([X.ravel(),Z.ravel()],1)
near=lt.query(G)[0]<14.0
Hg=np.full(len(G),np.nan); Kg=np.full(len(G),'X')
h,k=top(G[near]); Hg[near]=h; Kg[near]=k
Hg=Hg.reshape(X.shape); Kg=Kg.reshape(X.shape); near=near.reshape(X.shape)
# fill missing heights inside the region (real holes) from the nearest known heights, then smooth only those
miss=near&np.isnan(Hg); known=~np.isnan(Hg)
if miss.any():
    idx=ndimage.distance_transform_edt(~known,return_distances=False,return_indices=True)
    Hf=Hg[tuple(idx)]
    for _ in range(20):
        sm=ndimage.uniform_filter(Hf,3); Hf=np.where(miss,sm,Hf)
    Hg=np.where(miss,Hf,Hg)
print('grid',X.shape,'cells near',int(near.sum()),'holes straight down',int(miss.sum()))
drop=np.where(Kg=='P',0.9,DROP)
# lower envelope: each vertex takes the lowest top height within one cell, so at a step the slope runs UNDER the high
# side (hidden behind the step) instead of in front of it over the low ground
Hm=np.where(np.isnan(Hg),np.inf,Hg); Hm=ndimage.minimum_filter(Hm,size=3,mode='nearest'); Hm=np.where(np.isinf(Hm),np.nan,Hm)
Y=np.fmin(Hg,Hm)-drop
# keep a cell when its corners jump (gap / step) or it is a hole, then grow the selection 2 cells so the patch reaches round it
c00,c10,c01,c11=Y[:-1,:-1],Y[1:,:-1],Y[:-1,1:],Y[1:,1:]
cs=np.stack([c00,c10,c01,c11]); rng=np.nanmax(cs,0)-np.nanmin(cs,0)
nr=near[:-1,:-1]&near[1:,:-1]&near[:-1,1:]&near[1:,1:]
holec=miss[:-1,:-1]|miss[1:,:-1]|miss[:-1,1:]|miss[1:,1:]
keep=nr&((rng>2.2)|holec)
keep=ndimage.binary_dilation(keep,iterations=2)&nr&~np.isnan(cs).any(0)
print('cells kept',int(keep.sum()))
# vertices
vid=-np.ones(X.shape,int); used=np.zeros(X.shape,bool)
ii,jj=np.where(keep)
for di,dj in ((0,0),(1,0),(0,1),(1,1)): used[ii+di,jj+dj]=True
vid[used]=np.arange(int(used.sum()))
Vx=np.stack([X[used],Y[used],Z[used]],1)
Fq=[]
for i,j in zip(ii,jj):
    a,b_,c,d=vid[i,j],vid[i+1,j],vid[i,j+1],vid[i+1,j+1]
    # split along the shorter 3D diagonal
    if abs(Y[i,j]-Y[i+1,j+1])<=abs(Y[i+1,j]-Y[i,j+1]): Fq+=[[a,c,d],[a,d,b_]]
    else: Fq+=[[a,c,b_],[b_,c,d]]
Fx=np.array(Fq); nrm=np.cross(Vx[Fx[:,1]]-Vx[Fx[:,0]],Vx[Fx[:,2]]-Vx[Fx[:,0]]); fl=nrm[:,1]<0; Fx[fl]=Fx[fl][:,[0,2,1]]
# class per face: road (P) if any corner sits under road, grass (G) in the green zone or over old grass, else rock (R)
Kv=Kg[used]; cen=Vx[Fx].mean(1)
isP=(Kv[Fx]=='P').any(1)
og=grassK[oc.query(cen[:,[0,2]])[1]]&(oc.query(cen[:,[0,2]])[0]<12)
isG=((cen[:,0]<900)&(cen[:,2]<-5150))|og
C=np.where(isP,'P',np.where(isG,'G','R'))
meshes=[]
for c,nm,sc in (('G','PatchG',100.0),('R','PatchR',90.0),('P','PatchP',40.0)):
    f=Fx[C==c]
    if len(f): add_chunks(meshes,nm,Vx,normals(Vx,Fx),Vx[:,[0,2]]/sc,np.ones((len(Vx),3)),f,tile=1500.0); print(nm,len(f))
markers(meshes)
meta,size=write_glb(os.path.join(HERE,f'gapfill_{tag}.glb'),meshes,'rrc paso gap fill')
import json; json.dump(meta,open(os.path.join(HERE,f'meta_gapfill_{tag}.json'),'w'))
np.save(os.path.join(HERE,f'gapfill_{tag}_leaks.npy'),leak)
print('tris',len(Fx),'meshes',len(meshes),'MB',round(size/1e6,2))
