# any non-road visual surface above the road surface (ground, verge/soil overlay, fill, far meshes) -> listed by cell
import numpy as np, shapely, trimesh, sys, glob, collections
from roadh import RoadH
st=sys.argv[1]; D=st+'/'
L=lambda f: np.loadtxt(D+f,delimiter=',').reshape(-1,3,3)
T=np.concatenate([L('road_tris.txt'),L('ext_tris.txt')])
P=shapely.polygons(T[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]
RD=shapely.union_all(shapely.buffer(P,0.03)).buffer(0)
rh=RoadH(T)
tris=[];src=[]
for f in sorted(glob.glob(D+'ground_*.glb')+glob.glob(D+'overlay_*.glb')+[D+'fillnear_0.glb']+glob.glob(D+'meshclip_*.glb')):
    sc=trimesh.load(f,force='scene')
    for name,g in sc.geometry.items():
        if name.startswith('Mark'): continue
        # node transform
        nodes=sc.graph.geometry_nodes.get(name,[name])
        M=sc.graph.get(nodes[0])[0]
        v=trimesh.transform_points(g.vertices,M)
        tris.append(v[g.faces]); src+= [f.split('/')[-1]+':'+name]*len(g.faces)
TT=np.concatenate(tris); src=np.array(src)
print(st,'surface tris',len(TT))
# sample grid inside the road
R2=RD.buffer(-0.4)
mn=np.array(RD.bounds[:2]); mx=np.array(RD.bounds[2:])
xs=np.arange(mn[0],mx[0],2.0); zs=np.arange(mn[1],mx[1],2.0)
pts=[]
for x in xs:
    col=np.stack([np.full(len(zs),x),zs],1)
    m=shapely.contains_xy(R2,col[:,0],col[:,1]); pts.append(col[m])
pts=np.concatenate(pts); print('road samples',len(pts))
yr=rh(pts)
FP=shapely.polygons(TT[:,:,[0,2]]); ok=shapely.area(FP)>1e-6
idx=np.where(ok)[0]; tree=shapely.STRtree(FP[idx])
pi,ti=tree.query(shapely.points(pts),predicate='intersects'); ti=idx[ti]
a=TT[ti,0];b=TT[ti,1];c=TT[ti,2];p=pts[pi]
v0=c[:,[0,2]]-a[:,[0,2]];v1=b[:,[0,2]]-a[:,[0,2]];v2=p-a[:,[0,2]]
d00=(v0*v0).sum(1);d01=(v0*v1).sum(1);d11=(v1*v1).sum(1);d20=(v2*v0).sum(1);d21=(v2*v1).sum(1)
den=d00*d11-d01*d01; den[den==0]=1e-9
u=(d11*d20-d01*d21)/den; v=(d00*d21-d01*d20)/den
y=a[:,1]+u*(c[:,1]-a[:,1])+v*(b[:,1]-a[:,1])
dy=y-yr[pi]
bad=dy>0.03
print('samples with a surface above the road:',len(np.unique(pi[bad])),'of',len(pts),' worst %.2f'%(dy.max() if len(dy) else 0))
srcs=collections.Counter(s.split(':')[0] for s in src[ti[bad]])
print(' by file',srcs.most_common())
cells=collections.Counter(map(tuple,np.round(pts[pi[bad]]/50).astype(int)))
print(' cells',[(x*50,z*50,n) for (x,z),n in cells.most_common(30)])
np.save(D+'poke.npy',np.c_[pts[pi[bad]],dy[bad],ti[bad]])
