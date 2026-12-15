import numpy as np, json
from graph import G, NODEPOS
from geo import *
R=json.load(open('osm_routes.json'))
def tomap(p): x,z=en2map(p[0],p[1]); return np.array([float(x),float(z)])
def find(sec, C):
    ids=R[sec+'_ids'] if sec=='post' else R['pre_ids']
    if sec=='pre': ids=ids  # already reversed? osm_routes pre_ids saved in driving order
    on=set(ids); out=[]
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(C,axis=0),axis=1))]
    for k,n in enumerate(ids):
        if n not in G: continue
        for nb in G.neighbors(n):
            if nb in on: continue
            hw=G[n][nb]['hw']
            if hw in ('primary','secondary') and False: pass
            # walk the side way ~110 m
            path=[n,nb]; L=G[n][nb]['length']
            while L<110:
                nxt=[q for q in G.neighbors(path[-1]) if q not in path and q not in on]
                if len(nxt)!=1: break
                L+=G[path[-1]][nxt[0]]['length']; path.append(nxt[0])
            P=np.array([tomap(NODEPOS[q]) for q in path])
            i=int(np.argmin(np.linalg.norm(C-P[0],axis=1)))
            out.append(dict(i=i,s=float(s[i]),hw=hw,pts=P,dist=float(np.linalg.norm(C[i]-P[0]))))
    return out
