import json,numpy as np,trimesh,glob,sys
from scipy.spatial import cKDTree
st=sys.argv[1]
T=np.array(json.load(open(f'out_{st}/fringe_thin.json')))
RV=[]
for g in sorted(glob.glob(f'out_{st}/far_*.glb')):
    s_=trimesh.load(g,force='scene')
    for node in s_.graph.nodes_geometry:
        if not node.startswith('FRoad'): continue
        M,gn=s_.graph[node]; RV.append(trimesh.transform_points(s_.geometry[gn].vertices,M)[:,[0,2]])
RV=np.concatenate(RV)
# densify: road vertices every 8 along, 7 across -> fine
d,_=cKDTree(RV).query(T[:,[0,2]])
H=np.array([[h[0],h[2]] for h in json.load(open(f'out_{st}/houses.json'))])
dh,_=cKDTree(H).query(T[:,[0,2]]) if len(H) else (np.full(len(T),1e9),None)
keep=np.where(T[:,3]>=3, d>3.5, d>9)&(dh>24)
print(st,'trees',len(T),'removed on roads',int((d<=9).sum()),'near houses',int(((d>9)&(dh<=24)).sum()))
json.dump(T[keep].round(1).tolist(),open(f'/mnt/user-data/outputs/far/{st}/fringe.json','w'))
