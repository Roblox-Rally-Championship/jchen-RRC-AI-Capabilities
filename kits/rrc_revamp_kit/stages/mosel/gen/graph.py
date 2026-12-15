import json, math, numpy as np, networkx as nx
from geo import *
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
rd=json.load(open('/home/claude/kit/stages/mosel/geo/osm_roads.json'))['elements']
lc=json.load(open('/home/claude/kit/stages/mosel/geo/osm_lc.json'))['elements']
res=[]
for e in lc:
    t=e.get('tags',{})
    if t.get('landuse') in ('residential','military') and e['type']=='way' and len(e['geometry'])>3:
        try: res.append(Polygon([en(p['lat'],p['lon']) for p in e['geometry']]).buffer(60))
        except: pass
RES=unary_union(res)
G=nx.Graph(); NODEPOS={}
W={'track':1.0,'unclassified':1.0,'service':1.6,'residential':3.0,'tertiary':2.2,'secondary':6,'primary':9}
for e in rd:
    h=e['tags']['highway']; nodes=e['nodes']; geom=e['geometry']
    if e['tags'].get('access') in ('private','no') and h!='track': continue
    for a,b,pa,pb in zip(nodes,nodes[1:],geom,geom[1:]):
        A=en(pa['lat'],pa['lon']); B=en(pb['lat'],pb['lon']); NODEPOS[a]=A; NODEPOS[b]=B
        L=math.dist(A,B); mid=Point((A[0]+B[0])/2,(A[1]+B[1])/2)
        pen=4.0 if RES.contains(mid) else 1.0
        G.add_edge(a,b,length=L,w=L*W[h]*pen,hw=h)
P=np.array(list(NODEPOS.values())); IDS=list(NODEPOS.keys())
def nearest(E,N):
    i=np.argmin(((P-[E,N])**2).sum(1)); return IDS[i]
