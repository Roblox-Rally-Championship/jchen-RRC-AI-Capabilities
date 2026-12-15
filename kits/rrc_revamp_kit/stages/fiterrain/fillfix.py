# Owner 2026-12-11 "you did not clean this up yet ... other junctions scattered across": the side roads looked broken
# (grass patches across them, ragged edges) because the old kit fill (Hitboxes.FillNear + MapMeshes.FillNear) was built
# before the extension roads and still runs across them, up to 9 studs above the road in places.
# Fix: every fill triangle is clipped against the road (main road + ExtRoad). The parts on the road are dropped, the parts
# off the road are re-triangulated on the old triangle's plane. Writes
#   fillfix_tris.txt  new triangles for the clipped hitboxes (one line per triangle)
#   fillfix_idx.txt   1-based indices (Hitboxes WedgePart dump order) of the old fill wedges they replace
#   fillnear_*.glb    a new visual mesh for all of FillNear (same forest scan, UV = xz/90 like the new ground)
import numpy as np, shapely, trimesh, sys, os, time
from roadh import RoadH, under_road
from shapely.ops import unary_union
t0=time.time()
st=sys.argv[1]; D=st+'/'
L=lambda f: np.loadtxt(D+f,delimiter=',').reshape(-1,3,3)
FA=L('fill_tris.txt'); E=L('ext_tris.txt'); R=L('road_tris.txt')
nE=len(E); F=FA[nE:]
def U(T): P=shapely.polygons(T[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]; return shapely.union_all(shapely.buffer(P,0.03))
RD=unary_union([U(E),U(R)]).buffer(0)
FP=shapely.polygons(F[:,:,[0,2]])
ok=shapely.area(FP)>1e-4
tree=shapely.STRtree(FP)
hit=np.zeros(len(F),bool)
cand=tree.query(RD,predicate='intersects')
cand=np.unique(cand[1] if cand.ndim==2 else cand)
# only triangles that overlap the road by a real area
inter=shapely.area(shapely.intersection(FP[cand],RD))
hit[cand[inter>0.05]]=True
print(st,'fill tris',len(F),'overlapping road',hit.sum(),'area',round(inter[inter>0.05].sum()),'t',round(time.time()-t0,1))
def plane(t):
    a,b,c=t; n=np.cross(b-a,c-a)
    return a,n
new=[]
for i in np.where(hit)[0]:
    t=F[i]; a,n=plane(t)
    if abs(n[1])<1e-9: continue
    g=FP[i].difference(RD)
    if g.is_empty or g.area<0.05: continue
    tr=shapely.constrained_delaunay_triangles(g)
    for p in tr.geoms:
        c=np.asarray(p.exterior.coords)[:3]
        if shapely.area(p)<0.02: continue
        y=a[1]-(n[0]*(c[:,0]-a[0])+n[2]*(c[:,1]-a[2]))/n[1]
        new.append(np.stack([c[:,0],y,c[:,1]],1))
new=np.array(new).reshape(-1,3,3)
# visual: the on-road part of each clipped face stays, pushed under the road (closes the edge slivers)
rh=RoadH(np.concatenate([E,R])); under=[]
for i in np.where(hit)[0]:
    t=F[i]; a,n=plane(t)
    if abs(n[1])<1e-9: continue
    py=lambda c,a=a,n=n: a[1]-(n[0]*(c[:,0]-a[0])+n[2]*(c[:,1]-a[2]))/n[1]
    for c,y in under_road(FP[i].intersection(RD),py,rh): under.append(np.stack([c[:,0],y,c[:,1]],1))
under=np.array(under).reshape(-1,3,3); print('under-road fill tris',len(under))
np.savetxt(D+'fillfix_tris.txt',new.reshape(-1,9),fmt='%.3f',delimiter=',')
np.savetxt(D+'fillfix_idx.txt',np.where(hit)[0]+nE+1,fmt='%d')
print('replacement tris',len(new))
# visual: untouched fill + clipped
VT=np.concatenate([F[~hit & ok],new,under])
V=VT.reshape(-1,3); Fc=np.arange(len(V)).reshape(-1,3)
n=np.cross(V[Fc[:,1]]-V[Fc[:,0]],V[Fc[:,2]]-V[Fc[:,0]])
flip=n[:,1]<0; Fc[flip]=Fc[flip][:,[0,2,1]]
cen=VT.mean(1)[:,[0,2]]
cx=np.floor(cen[:,0]/256).astype(int); cz=np.floor(cen[:,1]/256).astype(int)
keys=cx*10000+cz
sc=trimesh.Scene(); files=[]; k=0; nparts=0
uk=np.unique(keys)
for j,kk in enumerate(uk):
    sel=np.where(keys==kk)[0]
    f=Fc[sel]; vid,inv=np.unique(f,return_inverse=True); vv=V[vid]
    m=trimesh.Trimesh(vertices=vv,faces=inv.reshape(-1,3),process=False)
    m.merge_vertices(); m.visual=trimesh.visual.TextureVisuals(uv=np.stack([m.vertices[:,0]/90,m.vertices[:,2]/90],1))
    nm=f'FillNear_{kk}'; sc.add_geometry(m,node_name=nm,geom_name=nm); nparts+=1
    if j==len(uk)-1:
        for mn,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
            bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=mn,geom_name=mn)
        fn=D+f'fillnear_{k}.glb'; sc.export(fn); files.append(fn); k+=1; sc=trimesh.Scene(); nparts=0
print('visual parts',len(uk),'files',files,'t',round(time.time()-t0,1))
