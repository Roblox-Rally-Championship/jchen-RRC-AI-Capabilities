import pickle,numpy as np,shapely,sys
M=pickle.load(open('tin.pkl','rb')); DOM,RU=M['DOM'],M['RU']
ob=DOM.boundary.difference(RU.buffer(0.5))
s=shapely.segmentize(ob,6.0)
gs=list(s.geoms) if hasattr(s,'geoms') else [s]
out=[]
for g in gs:
    c=np.asarray(g.coords)
    if len(c)<2: continue
    tg=np.gradient(c,axis=0); tg/=np.linalg.norm(tg,axis=1,keepdims=True)+1e-9
    nr=np.stack([-tg[:,1],tg[:,0]],1); pr=c+nr*1.0
    inside=shapely.contains_xy(DOM,pr[:,0],pr[:,1]); nr[inside]*=-1   # point outward
    for p,n in zip(c,nr): out.append(f"{p[0]:.1f},{p[1]:.1f},{n[0]:.3f},{n[1]:.3f}")
open('edge_pts.txt','w').write('\n'.join(out)); print(len(out))
