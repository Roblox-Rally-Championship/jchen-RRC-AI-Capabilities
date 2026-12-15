# patches for real plan-view holes (realholes.pkl from the fine probe): ground-textured mesh + collision triangles
import numpy as np, shapely, trimesh, sys, pickle, triangle
from shapely.ops import unary_union
from scipy.spatial import cKDTree
st=sys.argv[1]; sys.argv=['x',st]
exec(open('gapscan.py').read().split('# (1) plan holes')[0])
real=pickle.load(open(D+'realholes.pkl','rb'))
allT=np.concatenate([T for T in layers.values() if len(T)])
tris_out=[]
sc=trimesh.Scene()
for hi_,(c,n,pts) in enumerate(real):
    poly=unary_union([shapely.box(x-0.3,z-0.3,x+0.3,z+0.3) for x,z in pts]).buffer(1.5,join_style=2).buffer(0)
    polys=list(poly.geoms) if hasattr(poly,'geoms') else [poly]
    for pi_,pg in enumerate(polys):
        pg=pg.simplify(0.3)
        b=shapely.segmentize(pg.exterior,3.0); ring=np.asarray(b.coords)[:-1]
        # boundary heights: surfaces just outside the ring
        cen=np.array(pg.centroid.coords[0])
        out=ring+(ring-cen)/np.linalg.norm(ring-cen,axis=1,keepdims=True)*1.0
        hh,_=height_at(allT,out)
        if not np.isfinite(hh).any(): continue
        ok=np.isfinite(hh); kd=cKDTree(ring[ok])
        hh[~ok]=hh[ok][kd.query(ring[~ok])[1]]
        mn=np.array(pg.bounds[:2]); mx=np.array(pg.bounds[2:])
        g=np.mgrid[mn[0]:mx[0]:4,mn[1]:mx[1]:4].reshape(2,-1).T
        g=g[shapely.contains_xy(pg.buffer(-1),g[:,0],g[:,1])]
        V2=np.vstack([ring,g]) if len(g) else ring
        segs=np.stack([np.arange(len(ring)),(np.arange(len(ring))+1)%len(ring)],1)
        Tr=triangle.triangulate(dict(vertices=V2,segments=segs),'p')
        V2=Tr['vertices']; F=Tr['triangles']
        # height: inverse-distance from boundary samples, minus 0.15 so it tucks under the neighbours
        d=np.linalg.norm(V2[:,None,:]-ring[None,:,:],axis=2); w=1/np.maximum(d,0.5)**2
        y=(w*hh[None,:]).sum(1)/w.sum(1)-0.15
        V=np.stack([V2[:,0],y,V2[:,1]],1)
        nn=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])[:,1]; F[nn<0]=F[nn<0][:,[0,2,1]]
        m=trimesh.Trimesh(vertices=V,faces=F,process=False)
        m.visual=trimesh.visual.TextureVisuals(uv=np.stack([V[:,0]/90,V[:,2]/90],1))
        nm=f'HoleFix_{hi_}_{pi_}'; sc.add_geometry(m,node_name=nm,geom_name=nm)
        tris_out.extend(V[F])
        print(nm,'area',round(pg.area),'tris',len(F),'y range',y.min().round(1),y.max().round(1))
for mn_,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=mn_,geom_name=mn_)
sc.export(D+'holefill_0.glb')
np.savetxt(D+'holefill_tris.txt',np.array(tris_out).reshape(-1,9),fmt='%.3f',delimiter=',')
print('patch tris',len(tris_out))
