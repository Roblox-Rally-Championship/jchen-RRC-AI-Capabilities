import numpy as np, triangle, pickle, time
from shapely.geometry import Polygon, LineString, MultiLineString, Point
from shapely.ops import unary_union
import shapely
from load import tris, union
t0=time.time()
R=tris('road'); G=tris('ground')
RU=union(R,0.02).buffer(0)          # road
import os
BAND=float(os.environ.get('BAND','40'))
gp=shapely.polygons(G[:,:,[0,2]])
near=shapely.dwithin(gp,RU,BAND)
# also take any ground triangle that touches a taken one's footprint gap? no: outer edge = edges of kept old wedges
sel=np.where(near)[0]
ok=np.load(os.environ.get('POLAND_OUT','.')+'/ground_ok.npy')
orig_idx=np.where(ok)[0][sel]            # index into the dump order (1-based in Studio = +1)
np.savetxt(os.environ.get('POLAND_OUT','.')+'/retire_idx.txt',orig_idx+1,fmt='%d')
print('ground tris in band',len(sel),'of',len(G))
FULL=os.environ.get('FULL','0')=='1'
BANDU=union(G[sel],0.02).buffer(0).difference(RU).buffer(0)   # where new collision replaces the old wedges
if not FULL: G=G[sel]
GU=union(G,0.02).buffer(0)
DOM=GU.difference(RU).buffer(0)
print('FULL' if FULL else 'BAND','domain from',len(G),'ground tris')
# drop tiny slivers
parts=[p for p in (DOM.geoms if DOM.geom_type=='MultiPolygon' else [DOM]) if p.area>50]
DOM=unary_union(parts)
# Finland overlay maps: the fill around the old ground stops ~0.3 studs short of it (hairline crack, owner 2026-12-10).
# Extend the TIN outward under the fill; heights.py drops the extension 0.2 below the fill so the fill draws on top.
EXT=float(os.environ.get('EXT','0'))
if EXT>0:
    DOM0=DOM
    DOM=DOM.buffer(EXT,join_style=2,mitre_limit=2.0).difference(RU).buffer(0)
    parts=[p for p in (DOM.geoms if DOM.geom_type=='MultiPolygon' else [DOM]) if p.area>50]; DOM=unary_union(parts)
    pickle.dump(DOM0,open('dom0.pkl','wb'))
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
# v2: old ground triangle edges are constraints, so every TIN triangle lies inside one old triangle
# and the base height (old ground) is reproduced exactly away from the road profiles
E=[]
for t in G:
    for i in range(3):
        a=t[i,[0,2]]; b=t[(i+1)%3,[0,2]]
        if np.hypot(*(a-b))>0.05: E.append(LineString([a,b]))
# (as points only: segments crossing the ring constraints made triangle fail)
EU=shapely.segmentize(shapely.MultiLineString([list(e.coords) for e in E]),4.0)
EP=shapely.get_coordinates(EU)
EP=np.unique(np.round(EP,2),axis=0)
keep=shapely.contains_xy(DOM.buffer(-0.4),EP[:,0],EP[:,1])
EP=EP[keep]
# not too close to ring constraints near the road
dR=shapely.distance(RU,shapely.points(EP))
EP=EP[dR>30.0]
print('old-edge points',len(EP))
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
for x,y in EP: vid(x,y)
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
pickle.dump(dict(tv=tv,tt=tt,RU=RU,GU=GU,DOM=DOM,BANDU=BANDU),open('tin.pkl','wb'))
