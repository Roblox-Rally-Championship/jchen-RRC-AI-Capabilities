# FillNear (old kit fill with hitboxes) near the roads: faces that cross a road or stand above the road next to it are
# re-triangulated and eased onto the road (blendfill.py). Writes fillfix_tris.txt / fillfix_idx.txt (hitbox swap, used by
# T.fixFill) and fillnear_0.glb (whole FillNear visual).
import numpy as np, shapely, trimesh, sys, time
from roadh import RoadH
from blendfill import Blender, BAND
t0=time.time()
st=sys.argv[1]; D=st+'/'
L=lambda f: np.loadtxt(D+f,delimiter=',').reshape(-1,3,3)
FA=L('fill_tris.txt'); E=L('ext_tris.txt'); R=L('road_tris.txt'); nE=len(E); F=FA[nE:]
T=np.concatenate([E,R]); P=shapely.polygons(T[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]
RD=shapely.union_all(shapely.buffer(P,0.03)).buffer(0)
rh=RoadH(T); B=Blender(RD,rh)
FP=shapely.polygons(F[:,:,[0,2]]); ok=shapely.area(FP)>1e-4
tr=shapely.STRtree(FP); q=tr.query(B.B,predicate='intersects'); q=np.unique(q[1] if q.ndim==2 else q)
q=q[ok[q]]
# which of them need it: cross the road, or any point of the face (sampled) higher than the eased target
need=np.zeros(len(F),bool)
for i in q:
    t=F[i]
    if shapely.intersects(FP[i],RD): need[i]=True; continue
    c=t[:,[0,2]]; s=np.vstack([c,(c[0]+c[1])/2,(c[1]+c[2])/2,(c[0]+c[2])/2,c.mean(0)])
    P0=c[0]; M=np.array([[c[1,0]-c[0,0],c[2,0]-c[0,0]],[c[1,1]-c[0,1],c[2,1]-c[0,1]]])
    if abs(np.linalg.det(M))<1e-6: continue
    bc=(s-P0)@np.linalg.inv(M).T; w=np.stack([1-bc.sum(1),bc[:,0],bc[:,1]],1); yp=w@t[:,1]
    if (yp-B.target(s,yp)>0.25).any() or (B.target(s,yp)-yp>0.6).any(): need[i]=True
print(st,'fill faces in band',len(q),'need easing',need.sum(),'t',round(time.time()-t0,1))
# closure: neighbours sharing an edge with an eased face must be eased too (identical edge points) -> include faces in band
# that share a vertex with a needed face
from collections import defaultdict
key=lambda p: (round(p[0],2),round(p[2],2))
vmap=defaultdict(set)
for i in q:
    for v in F[i]: vmap[key(v)].add(i)
for _ in range(2):
    add=set()
    for i in np.where(need)[0]:
        for v in F[i]: add|=vmap[key(v)]
    need[list(add)]=True
print('with neighbours',need.sum())
new=[]
for i in np.where(need)[0]:
    r=B.face(F[i])
    if r is None: continue
    V,_,Fc=r
    for f in Fc: new.append(V[f])
new=np.array(new)
np.savetxt(D+'fillfix_tris.txt',new.reshape(-1,9),fmt='%.3f',delimiter=',')
np.savetxt(D+'fillfix_idx.txt',np.where(need)[0]+nE+1,fmt='%d')
c=F[need].mean(1); np.savetxt(D+'fillfix_cent.txt',c[:,[0,2]],fmt='%.1f',delimiter=',')
print('replacement tris',len(new),'t',round(time.time()-t0,1))
VT=np.concatenate([F[~need & ok],new])
V=VT.reshape(-1,3); Fc=np.arange(len(V)).reshape(-1,3)
n=np.cross(V[Fc[:,1]]-V[Fc[:,0]],V[Fc[:,2]]-V[Fc[:,0]]); fl=n[:,1]<0; Fc[fl]=Fc[fl][:,[0,2,1]]
cen=VT.mean(1)[:,[0,2]]; keys=(np.floor(cen[:,0]/256)*10000+np.floor(cen[:,1]/256)).astype(int)
sc=trimesh.Scene()
for kk in np.unique(keys):
    sel=np.where(keys==kk)[0]; f=Fc[sel]; vid,inv=np.unique(f,return_inverse=True)
    m=trimesh.Trimesh(vertices=V[vid],faces=inv.reshape(-1,3),process=False); m.merge_vertices()
    m.visual=trimesh.visual.TextureVisuals(uv=np.stack([m.vertices[:,0]/90,m.vertices[:,2]/90],1))
    nm=f'FillNear_{kk}'; sc.add_geometry(m,node_name=nm,geom_name=nm)
for mn,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=mn,geom_name=mn)
sc.export(D+'fillnear_0.glb'); print('visual done t',round(time.time()-t0,1))
