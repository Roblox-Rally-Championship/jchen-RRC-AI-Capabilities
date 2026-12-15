import numpy as np, triangle, pickle, time
from shapely.geometry import Polygon, LineString, MultiLineString, Point
from shapely.ops import unary_union
import shapely
from load import tris, union
t0=time.time()
R=tris('road'); G=tris('ground')
RU=union(R,0.02).buffer(0)          # road
GU=union(G,0.02).buffer(0)
DOM=GU.difference(RU).buffer(0)
# drop tiny slivers
parts=[p for p in (DOM.geoms if DOM.geom_type=='MultiPolygon' else [DOM]) if p.area>50]
DOM=unary_union(parts)
print('domain parts',len(parts),'area',round(DOM.area),'t',round(time.time()-t0,1))
RINGS=[0.6,1.6,2.6,3.6,4.6,6.0,8.0,10.5,14.0,18.5,24.0,34.0,48.0]
SP={0.6:2.0,1.6:2.0,2.6:2.0,3.6:2.0,4.6:2.0,6.0:2.4,8.0:2.8,10.5:3.2,14.0:4.0,18.5:5.0,24.0:6.0,34.0:9.0,48.0:13.0}
lines=[]
for d in RINGS:
    b=RU.buffer(d,resolution=8).boundary
    b=b.intersection(DOM)
    if b.is_empty: continue
    b=shapely.segmentize(b,SP[d])
    lines.append(b)
# domain boundary: densify near road (road edge) and coarser outer
db=DOM.boundary
near=db.intersection(RU.buffer(0.3)); far=db.difference(RU.buffer(0.3))
lines.append(shapely.segmentize(near,1.5)); lines.append(shapely.segmentize(far,12.0))
noded=unary_union(lines)
segs=[];verts={};V=[]
def vid(x,y):
    k=(round(x,3),round(y,3))
    if k not in verts: verts[k]=len(V); V.append(k)
    return verts[k]
geoms=noded.geoms if hasattr(noded,'geoms') else [noded]
for g in geoms:
    c=np.asarray(g.coords)
    for i in range(len(c)-1):
        a=vid(*c[i]); b=vid(*c[i+1])
        if a!=b: segs.append((a,b))
V=np.array(V); S=np.array(segs)
print('constraint verts',len(V),'segs',len(S),'t',round(time.time()-t0,1))
# holes: one point inside each road polygon and each interior hole of domain
holes=[]
for rp in (RU.geoms if RU.geom_type=='MultiPolygon' else [RU]):
    holes.append(rp.representative_point().coords[0])
for p in parts:
    for ir in p.interiors:
        hp=Polygon(ir)
        holes.append(hp.representative_point().coords[0])
A=dict(vertices=V,segments=S,holes=np.array(holes))
import sys
T=triangle.triangulate(A,sys.argv[1] if len(sys.argv)>1 else 'pa900')
tv=T['vertices']; tt=T['triangles']
# remove triangles outside domain (safety) by centroid
cen=tv[tt].mean(1)
inside=shapely.contains_xy(DOM.buffer(0.05),cen[:,0],cen[:,1])
tt=tt[inside]
print('TIN verts',len(tv),'tris',len(tt),'removed',(~inside).sum(),'t',round(time.time()-t0,1))
pickle.dump(dict(tv=tv,tt=tt,RU=RU,GU=GU,DOM=DOM),open('tin.pkl','wb'))
