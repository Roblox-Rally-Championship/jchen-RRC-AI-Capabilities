import json,numpy as np,sys
from scipy.spatial import cKDTree
st=sys.argv[1]
T=np.array(json.load(open(f'out_{st}/fringe.json')))
d=np.load(f'out_{st}/raster.npz'); lo=d['lo']; CS=float(d['CS']); dout=d['dout']
ix=np.clip(((T[:,[0,2]]-lo)/CS).astype(int),0,[dout.shape[1]-1,dout.shape[0]-1]); do=dout[ix[:,1],ix[:,0]]
rng=np.random.default_rng(2); out=[]
for row,spc,lim in ((0,26,1e9),(1,52,1e9),(2,38,1400),(3,0,1e9),(4,0,1e9)):
    S=T[(T[:,3]==row)&(do<lim)]
    if spc>0 and len(S):
        S=S[rng.permutation(len(S))]; kd=cKDTree(S[:,[0,2]]); bl=np.zeros(len(S),bool); tk=np.zeros(len(S),bool)
        for i in range(len(S)):
            if bl[i]: continue
            tk[i]=True
            for j in kd.query_ball_point(S[i,[0,2]],spc): bl[j]=True
        S=S[tk]
    out.append(S)
O=np.concatenate(out); json.dump(O.round(1).tolist(),open(f'out_{st}/fringe_thin.json','w'))
print(st,len(O),[len(o) for o in out])
