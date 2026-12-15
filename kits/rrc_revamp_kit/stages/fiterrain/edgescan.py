# fine scan of the band within BANDW studs of every road edge: plan holes at 0.5 studs, and pits (top surface more than
# 1.5 below the road surface at the nearest road edge) -> clusters
import numpy as np, shapely, sys, os, pickle, collections
from shapely.ops import unary_union
st=sys.argv[1]; sys.argv=['x',st]
exec(open('gapscan.py').read().split('# (1) plan holes')[0])
from roadh import RoadH
from scipy.spatial import cKDTree
BANDW=float(os.environ.get('BANDW','6'))
Tr=np.concatenate([np.loadtxt(D+f,delimiter=',').reshape(-1,3,3) for f in ['road_tris.txt','ext_tris.txt']])
P=shapely.polygons(Tr[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]
RD=shapely.union_all(shapely.buffer(P,0.03)).buffer(0); rh=RoadH(Tr)
extra=[]
for f in sorted(glob.glob(D+'holefill_*.glb')+glob.glob(D+'edgepatch_*.glb')): extra.append(glbtris(f))
if extra: layers['holefix']=np.concatenate(extra)
B=RD.buffer(BANDW).difference(RD.buffer(-0.2))
B=B.intersection(ZONE)
mn=np.array(B.bounds[:2]); mx=np.array(B.bounds[2:]); S=0.5
pts=[]
for x in np.arange(mn[0],mx[0],S):
    z=np.arange(mn[1],mx[1],S); c=np.stack([np.full(len(z),x),z],1)
    pts.append(c[shapely.contains_xy(B,c[:,0],c[:,1])])
G=np.concatenate(pts); print(st,'band samples',len(G))
top=np.full(len(G),-np.inf)
for k,T in layers.items():
    if not len(T): continue
    hi,lo=height_at(T,G); top=np.maximum(top,hi)
bp=shapely.get_coordinates(shapely.segmentize(RD.boundary,1.0)); by=rh(bp); kd=cKDTree(bp)
dd,ii=kd.query(G)
hole=~np.isfinite(top)
pit=np.isfinite(top)&(top<by[ii]-1.5)&(dd<2.5)
# local pits: much lower than the samples around them (narrow slits down to a far layer)
kg=cKDTree(G); nb=kg.query(G,k=25,distance_upper_bound=3.2)[1]
tt=np.append(np.where(np.isfinite(top),top,np.nan),np.nan)
med=np.nanmedian(tt[nb],axis=1)
pit|=np.isfinite(top)&(top<med-1.0)
print('holes',hole.sum(),'pits near edge',pit.sum())
def clusters(pts,r=1.0):
    if not len(pts): return []
    U=unary_union([shapely.Point(*p).buffer(r) for p in pts]); return list(U.geoms) if hasattr(U,'geoms') else [U]
res={}
for name,m in [('hole',hole),('pit',pit)]:
    cl=clusters(G[m]); cl.sort(key=lambda g:-g.area)
    res[name]=cl
    print(name,'clusters',len(cl))
    for g in cl[:25]:
        c=g.centroid; b=g.bounds; print('  ',round(c.x),round(c.y),'area',round(g.area,1),'size',round(b[2]-b[0],1),round(b[3]-b[1],1))
pickle.dump(dict(G=G,hole=hole,pit=pit,clusters=res,top=top),open(D+'edgescan.pkl','wb'))
