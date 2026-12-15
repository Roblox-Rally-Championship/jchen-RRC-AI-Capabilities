from graph import *
import sys
T=[]
for l in open('/home/claude/kit/stages/mosel/tris.txt'):
    p=l.split(); t=np.array(p[1:],float).reshape(3,3); E,N=map2en(t[:,0],t[:,2]); T.append(Polygon(list(zip(E,N))).buffer(1))
FOOT=unary_union(T).buffer(120)
def blocked(Gs, poly):
    H=Gs.copy()
    rm=[n for n in H.nodes if poly.contains(Point(NODEPOS[n]))]
    H.remove_nodes_from(rm); return H
def path_through(H, pts):
    ids=list(H.nodes); PP=np.array([NODEPOS[n] for n in ids]); nodes=[ids[int(np.argmin(((PP-p)**2).sum(1)))] for p in pts]; full=[nodes[0]]; used=set()
    for a,b in zip(nodes,nodes[1:]):
        prevline=LineString([NODEPOS[n] for n in full]).buffer(180) if len(full)>3 else None
        def wf(u,v,d):
            m=1.0
            if (min(u,v),max(u,v)) in used: m=8
            elif prevline is not None and prevline.contains(Point(NODEPOS[u])): m=6
            return d['w']*m
        sp=nx.shortest_path(H,a,b,weight=wf)
        for u,v in zip(sp,sp[1:]): used.add((min(u,v),max(u,v)))
        full+=sp[1:]
    return full
def length(p): return sum(math.dist(NODEPOS[a],NODEPOS[b]) for a,b in zip(p,p[1:]))
