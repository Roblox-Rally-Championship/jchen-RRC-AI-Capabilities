# patches for every hole / pit cluster in the road-edge band (edgescan.pkl): ground-textured, heights from the surfaces
# around (inverse-distance of the nearest good samples), 0.08 under them so they only show where nothing else draws
import numpy as np, shapely, trimesh, sys, pickle, triangle
from shapely.ops import unary_union
from scipy.spatial import cKDTree
st=sys.argv[1]; D=st+'/'
E=pickle.load(open(D+'edgescan.pkl','rb'))
G=E['G']; bad=E['hole']|E['pit']
# top heights again (stored? recompute cheaply from the scan file is not stored) -> store in edgescan next time
top=E.get('top')
good=~bad
kd=cKDTree(G[good])
polys=[]
npit=0; kinds=[]
for name in ('hole','pit'):
    for g in E['clusters'][name]:
        if name=='pit':
            # only narrow slits down to a far layer; wide low areas are real ditches / drops
            r=g.minimum_rotated_rectangle; c=np.asarray(r.exterior.coords)
            sides=sorted([np.hypot(*(c[i+1]-c[i])) for i in range(2)])
            if sides[0]>3.0: continue
            gb=g.bounds; m=(G[:,0]>gb[0]-4)&(G[:,0]<gb[2]+4)&(G[:,1]>gb[1]-4)&(G[:,1]<gb[3]+4)
            inside=shapely.contains_xy(g,G[m,0],G[m,1])
            tt=top[m]; ring_=tt[~inside & np.isfinite(tt)]; core=tt[inside & np.isfinite(tt)]
            if not len(ring_) or not len(core) or np.median(ring_)-core.min()<2.5: continue
            npit+=1
        polys.append(g.buffer(0.6,join_style=2)); kinds.append(name)
print('narrow pits patched',npit,'of',len(E['clusters']['pit']))
Upit=unary_union([p for p,k in zip(polys,kinds) if k=='pit']) if 'pit' in kinds else shapely.Polygon()
U=unary_union(polys)
parts=list(U.geoms) if hasattr(U,'geoms') else [U]
print(st,'patch polygons',len(parts),'area',round(U.area))
tris=[]
for pg in parts:
    pg=pg.simplify(0.15)
    if pg.is_empty or pg.area<0.05: continue
    for poly in (pg.geoms if hasattr(pg,'geoms') else [pg]):
        ring=np.asarray(shapely.segmentize(poly.exterior,1.5).coords)[:-1]
        mn=np.array(poly.bounds[:2]); mx=np.array(poly.bounds[2:])
        g=np.mgrid[mn[0]:mx[0]:2,mn[1]:mx[1]:2].reshape(2,-1).T
        g=g[shapely.contains_xy(poly.buffer(-0.5),g[:,0],g[:,1])] if len(g) else g
        V2=np.vstack([ring,g]) if len(g) else ring
        segs=np.stack([np.arange(len(ring)),(np.arange(len(ring))+1)%len(ring)],1)
        holes=[np.array(shapely.Polygon(r).representative_point().coords[0]) for r in poly.interiors]
        A=dict(vertices=V2,segments=segs)
        try: Tq=triangle.triangulate(A,'p')
        except Exception: continue
        V2=Tq['vertices']; F=Tq['triangles']
        cen=V2[F].mean(1); F=F[shapely.contains_xy(poly.buffer(0.05),cen[:,0],cen[:,1])]
        d,i=kd.query(V2,k=12)
        ymed=np.median(top[good][i],axis=1)
        w=1/np.maximum(d[:,:6],0.3)**2; yidw=(w*top[good][i[:,:6]]).sum(1)/w.sum(1)
        inpit=shapely.contains_xy(Upit.buffer(0.7),V2[:,0],V2[:,1]) if not Upit.is_empty else np.zeros(len(V2),bool)
        y=np.where(inpit,ymed,yidw)-0.08
        V=np.stack([V2[:,0],y,V2[:,1]],1)
        tris.extend(V[F])
T=np.array(tris); print('patch tris',len(T))
nn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])[:,1]; T[nn<0]=T[nn<0][:,[0,2,1]]
cen=T.mean(1)[:,[0,2]]; key=(np.floor(cen[:,0]/512)*10000+np.floor(cen[:,1]/512)).astype(int)
sc=trimesh.Scene()
for kk in np.unique(key):
    s=np.where(key==kk)[0]; V=T[s].reshape(-1,3); F=np.arange(len(V)).reshape(-1,3)
    m=trimesh.Trimesh(vertices=V,faces=F,process=False); m.merge_vertices()
    m.visual=trimesh.visual.TextureVisuals(uv=np.stack([m.vertices[:,0]/90,m.vertices[:,2]/90],1))
    nm=f'EdgePatch_{kk}'; sc.add_geometry(m,node_name=nm,geom_name=nm)
for mn_,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=mn_,geom_name=mn_)
sc.export(D+'edgepatch_0.glb'); np.savetxt(D+'edgepatch_tris.txt',T.reshape(-1,9),fmt='%.3f',delimiter=',')
