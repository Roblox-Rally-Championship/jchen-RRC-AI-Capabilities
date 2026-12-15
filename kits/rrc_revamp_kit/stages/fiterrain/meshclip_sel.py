import numpy as np, shapely, sys, json
st=sys.argv[1]; D=st+'/'
L=lambda f: np.loadtxt(D+f,delimiter=',').reshape(-1,3,3)
E=L('ext_tris.txt'); R=L('road_tris.txt')
P=shapely.polygons(np.concatenate([E,R])[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]
RD=shapely.union_all(shapely.buffer(P,0.03))
keys=[]
for line in open(D+'meshlist.txt'):
    k,cf,s=line.strip().split('|'); c=np.array(cf.split(','),float); s=np.array(s.split(','),float)
    pos=c[:3]; Rm=c[3:].reshape(3,3)
    corners=np.array([[sx,sy,sz] for sx in (-.5,.5) for sy in (-.5,.5) for sz in (-.5,.5)])*s
    w=corners@Rm.T+pos
    box=shapely.box(w[:,0].min(),w[:,2].min(),w[:,0].max(),w[:,2].max())
    if box.intersects(RD) and not k.startswith('FillNear'): keys.append(k)
print(st,len(keys)); json.dump(keys,open(D+'meshkeys.json','w'))
from collections import Counter; print(Counter(k.split('/')[0] for k in keys))
