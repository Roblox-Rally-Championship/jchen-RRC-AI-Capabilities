# a dirt "apron" under every road (main + ExtRoad), 0.08 below the road surface: where the old road visual mesh is a
# little narrower than the road hitboxes (the new ground is cut exactly at the hitboxes) it closes the sky slivers
import numpy as np, shapely, trimesh, sys
from roadh import RoadH
st=sys.argv[1]; D=st+'/'
L=lambda f: np.loadtxt(D+f,delimiter=',').reshape(-1,3,3)
E=L('ext_tris.txt'); R=L('road_tris.txt'); T=np.concatenate([E,R])
P=shapely.polygons(T[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]
RD=shapely.union_all(shapely.buffer(P,0.03)).buffer(0)
rh=RoadH(T)
sc=trimesh.Scene(); n=0
parts=list(RD.geoms) if hasattr(RD,'geoms') else [RD]
for i,g in enumerate(parts):
    g=shapely.segmentize(g,5.0)
    # interior points so long thin triangles follow the road surface
    tris=[]
    for p in shapely.constrained_delaunay_triangles(g).geoms:
        c=np.asarray(p.exterior.coords)[:3]
        if shapely.area(p)<0.01: continue
        tris.append(c)
    if not tris: continue
    C=np.array(tris); V2=C.reshape(-1,2)
    y=rh(V2)-0.08
    V=np.stack([V2[:,0],y,V2[:,1]],1); F=np.arange(len(V)).reshape(-1,3)
    nn=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fl=nn[:,1]<0; F[fl]=F[fl][:,[0,2,1]]
    # split big parts into 256-stud cells
    cen=V2.reshape(-1,3,2).mean(1); key=(np.floor(cen[:,0]/256)*10000+np.floor(cen[:,1]/256)).astype(int)
    for k in np.unique(key):
        s=np.where(key==k)[0]; f=F[s]; vid,inv=np.unique(f,return_inverse=True)
        m=trimesh.Trimesh(vertices=V[vid],faces=inv.reshape(-1,3),process=False); m.merge_vertices()
        m.visual=trimesh.visual.TextureVisuals(uv=np.stack([m.vertices[:,0]/40,m.vertices[:,2]/40],1))
        nm=f'Apron_{i}_{k}'; sc.add_geometry(m,node_name=nm,geom_name=nm); n+=1
for mn,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=mn,geom_name=mn)
sc.export(D+'apron_0.glb'); print(st,'apron parts',n,'area',round(RD.area))
