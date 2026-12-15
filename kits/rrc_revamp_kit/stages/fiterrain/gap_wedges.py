"""Triangles near the road (d<13) that no collision plate covers (convex corners, road ends, fans) ->
col/gap_tris.txt; Studio builds them as invisible wedge pairs (exact surface). Run after collision.py."""
import numpy as np,pickle,shapely,os
OUT=os.environ.get('POLAND_OUT','.')
M=pickle.load(open('tin.pkl','rb'));H=pickle.load(open('heights.pkl','rb'))
tv,tt=M['tv'],M['tt'];y=H['y'];d=H['d']
P3=np.stack([tv[:,0],y,tv[:,1]],1)
ar=np.linalg.norm(np.cross(P3[tt[:,1]]-P3[tt[:,0]],P3[tt[:,2]]-P3[tt[:,0]]),axis=1)/2
tt=tt[ar>=1e-3]
R=np.vstack([np.loadtxt(OUT+f'/col/plates_{k}.txt',delimiter=',',ndmin=2) for k in range(4)])
c=R[:,0:3];ax=R[:,3:6];n=R[:,6:9];sx=R[:,9];sz=R[:,11]
az=np.cross(ax,n)
top=c+n*0.5
corners=[top+ax*(sx/2)[:,None]*a+az*(sz/2)[:,None]*b for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
Q=np.stack(corners,1)[:,:,[0,2]]
U=shapely.union_all(shapely.polygons(Q)).buffer(0.02)
dc=d[tt].mean(1)
cand=np.where(dc<13)[0]
BU=M.get('BANDU')
if BU is not None:
    cc=tv[tt[cand]].mean(1); cand=cand[shapely.contains_xy(BU.buffer(0.05),cc[:,0],cc[:,1])]
T=tv[tt[cand]]
pts=np.concatenate([T, T.mean(1,keepdims=True), (T+T.mean(1,keepdims=True))/2],1)  # 3 verts, centroid, 3 mids
inside=shapely.contains_xy(U,pts[...,0],pts[...,1])
gap=cand[~inside.all(1)]
# keep only triangles with a real uncovered part (> 0.1 studs^2)
tp=shapely.polygons(tv[tt[gap]])
un=shapely.area(shapely.difference(tp,U))
gap=gap[un>0.1]
print('uncovered area total',round(un.sum(),1))
np.save(OUT+'/col/gap_idx.npy',gap)
G=P3[tt[gap]].reshape(-1,9)
np.savetxt(OUT+'/col/gap_tris.txt',G,fmt='%.3f',delimiter=',')
print('gap triangles',len(gap),'of near',len(cand),'area',round(ar[ar>=1e-3][gap].sum(),1))
