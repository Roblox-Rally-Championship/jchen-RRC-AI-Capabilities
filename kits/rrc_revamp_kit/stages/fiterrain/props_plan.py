import numpy as np, pickle, shapely, math, sys, os
from shapely.ops import unary_union
stage=sys.argv[1]
M=pickle.load(open(f'{stage}/tin.pkl','rb')); RU=M['RU']
E=np.loadtxt(f'{stage}/ext_tris.txt',delimiter=',').reshape(-1,3,3)
EP=shapely.polygons(E[:,:,[0,2]]); EU=unary_union(EP[shapely.area(EP)>1e-3]).buffer(0.3)
ALL=unary_union([RU,EU])
PT=np.loadtxt(f'{stage}/path.txt',delimiter=',')[:,[0,2]]
PL=shapely.LineString(PT)
SIDE=ALL.difference(PL.buffer(17)).buffer(0)
def reach(p):
    c=shapely.get_coordinates(shapely.segmentize(p.exterior,4.0)); return shapely.distance(shapely.points(c),PL).max()
pieces=[p for p in (SIDE.geoms if hasattr(SIDE,'geoms') else [SIDE]) if p.area>250 and p.distance(PL)<19 and reach(p)>55]
# merge junctions closer than 40 studs (both mouths of one side road)
cl=[]
for p in pieces:
    near=p.intersection(PL.buffer(32))
    if near.is_empty or near.area<40: continue
    cp=np.array(near.centroid.coords[0])
    k=int(np.argmin(np.hypot(*(PT-cp).T)))
    t=PT[min(k+3,len(PT)-1)]-PT[max(k-3,0)]; t/=np.linalg.norm(t)+1e-9
    sdir=cp-PT[k]; sdir/=np.linalg.norm(sdir)+1e-9
    if abs(np.dot(sdir,t))>0.85: continue
    if any(np.hypot(*(q[0]-PT[k]))<40 for q in cl): continue
    cl.append((PT[k],sdir,t))
names=["Kolmikoura","Autori","Ruuhimäki","Mökkiperä","Päijälä","Kakaristo","Halli","Länkipohja","Eräjärvi","Ouninpohja","Kuorevesi","Jämsänkoski","Koskenpää","Kangashäkki"]
RC=shapely.get_coordinates(shapely.segmentize(RU.boundary,2.0))
lines=[]; nj=0; rng=np.random.default_rng(7)
PLACED=[]
def free(q,r=1.8): return (not shapely.dwithin(shapely.Point(q),ALL,r)) and all(np.hypot(*(q-p))>5 for p in PLACED)
def yaw_front(n): return math.atan2(-n[0],-n[1])   # local -Z (front face) points along n
for (c,s,t) in cl:
    # mouth of the side road: first point along s that is off the main road
    m=c.copy()
    for k in range(60):
        if not shapely.contains_xy(PL.buffer(1).union(RU),*m) and np.hypot(*(m-c))>8: break
        m=m+s*1.0
    nj+=1
    nm=names[(nj-1)%len(names)]; km=str(int(rng.integers(1,9)))
    left=np.array([t[1],-t[0]]); pl='L' if np.dot(s,left)>0 else 'R'
    def place(base,dirs):
        # walk outward (away from both roads) until clear: try the given nudges, then a spiral
        for dd in dirs:
            q=base+dd
            if free(q): PLACED.append(q); return q
        for r_ in range(3,30,2):
            for a in np.linspace(0,2*np.pi,12,endpoint=False):
                q=base+r_*np.array([np.cos(a),np.sin(a)])
                if free(q) and np.hypot(*(q-m))>6: PLACED.append(q); return q
        print('  no spot near',base.round(0)); return None
    # direction sign: beside the side-road mouth, on the approach side, board facing main-road traffic along t
    q=place(m-t*9+s*2,[np.zeros(2),-t*3,-t*6,s*3,-t*3+s*3])
    if q is not None: lines.append(f"dir|{q[0]:.1f}|{q[1]:.1f}|{math.atan2(t[0],t[1]):.3f}|{nm}|{km}|{pl}")
    # mailbox stand on the other corner, opening to the main road
    q=place(m+t*9+s*4,[np.zeros(2),t*3,t*6,s*3,t*3+s*4])
    if q is not None: lines.append(f"mail|{q[0]:.1f}|{q[1]:.1f}|{yaw_front(-s):.3f}|{int(rng.integers(2,6))}")
    # give way sign on the side road, right of a driver leaving it, facing that driver
    rx=np.array([s[1],-s[0]])
    q=place(m+s*10+rx*7,[np.zeros(2),rx*3,rx*6,s*4+rx*4])
    if q is not None: lines.append(f"giveway|{q[0]:.1f}|{q[1]:.1f}|{yaw_front(s):.3f}")
extra=os.environ.get('EXTRA','')
if extra: lines+= [l for l in extra.split(';') if l]
open(f'{stage}/props_plan.txt','w').write('\n'.join(lines)+'\n')
print(stage,'contact clusters',len(cl),'junctions',nj,'props',len(lines))
