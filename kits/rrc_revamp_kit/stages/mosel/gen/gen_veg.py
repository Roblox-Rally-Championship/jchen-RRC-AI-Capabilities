import numpy as np, pickle, json, math, sys
from scipy.spatial import cKDTree
from shapely import contains_xy
from shapely.geometry import LineString
sys.path.insert(0,'/home/claude/kit')
from rrk.common import tri_height, fbm
import gen_ground as GG
g=np.load('ground.npz',allow_pickle=True); V=g['V']; F=g['F']; lab=g['lab']
from center import T, road
R=GG.R; KX=GG.KX
rng=np.random.default_rng(20261206)
# surfaces for heights: generated ground + old map triangles
oldV=T.reshape(-1,3); oldF=np.arange(len(oldV)).reshape(-1,3)
SV=np.vstack([V,oldV]); SF=np.vstack([F,oldF+len(V)])
stree=cKDTree(SV[SF].mean(1)[:,[0,2]])
def ground(P): return tri_height(SV,SF,stree,P,k=16)
# road edges (new main, stubs, kit extensions, old roads) sampled every 2 studs -> distance from any road surface
eps=[]
def sample_poly_edges(Vx,Fx):
    E={}
    for f in Fx:
        for a,b in ((f[0],f[1]),(f[1],f[2]),(f[2],f[0])):
            k=tuple(sorted((tuple(np.round(Vx[a][[0,2]],2)),tuple(np.round(Vx[b][[0,2]],2))))); E[k]=E.get(k,0)+1
    for (a,b),n in E.items():
        if n==1:
            a=np.array(a); b=np.array(b); L=np.linalg.norm(b-a); k=max(1,int(L/2))
            eps.append(a+(b-a)*np.linspace(0,1,k+1)[:,None])
for m in R['main']+R['stubs']+KX: sample_poly_edges(m['V'],m['F'])
oV=T[road].reshape(-1,3); oF=np.arange(len(oV)).reshape(-1,3); sample_poly_edges(oV,oF)
EP=np.vstack(eps); etree=cKDTree(EP)
RU=GG.ROADU
def road_clear(P, r):
    d=etree.query(P)[0]; inside=contains_xy(RU,P[:,0],P[:,1])
    # old road triangles
    return (d>r)&~inside
oldroad=None
from shapely.geometry import Polygon
from shapely.ops import unary_union
OLDR=unary_union([Polygon(t[:,[0,2]]).buffer(0.05) for t in T[road]])
def clear(P,r):
    ok=road_clear(P,r)
    ok&=~contains_xy(OLDR,P[:,0],P[:,1]); return ok
dist_road=lambda P: etree.query(P)[0]
plan=[]
def put(kind,P,hs=None,tint=None,shadow_r=220):
    if len(P)==0: return 0
    y=ground(P); ok=~np.isnan(y); P=P[ok]; y=y[ok]
    hs=rng.uniform(0,1,len(P)) if hs is None else hs[ok] if hasattr(hs,'__len__') else np.full(len(P),hs)
    yaw=rng.uniform(0,2*math.pi,len(P)); dr=dist_road(P)
    for i in range(len(P)):
        k=kind[i] if isinstance(kind,(list,np.ndarray)) else kind
        if isinstance(kind,np.ndarray): k=kind[ok][i]
        sh='s' if dr[i]<shadow_r else 'n'
        t=f" {tint[0]},{tint[1]},{tint[2]}" if tint else ""
        plan.append(f"{k} {P[i,0]:.1f} {y[i]:.2f} {P[i,1]:.1f} {hs[i]:.2f} {yaw[i]:.2f} {sh}{t}")
    return len(P)
def pick(n, kinds, w):
    w=np.array(w,float); return np.array(kinds)[rng.choice(len(kinds),n,p=w/w.sum())]
# ---- forest near the road (real woods from OSM)
FOR=GG.LC['forest']
def grid_in(poly_fn, step, dmax, dmin):
    xs=np.arange(GG.x0,GG.x1,step); zs=np.arange(GG.z0,GG.z1,step)
    out=[]
    for zc in range(0,len(zs),200):
        X,Z=np.meshgrid(xs,zs[zc:zc+200]); P=np.stack([X.ravel(),Z.ravel()],1)+rng.uniform(-0.45*step,0.45*step,(X.size,2))
        d=dist_road(P); P=P[(d<dmax)&(d>dmin)]
        if len(P): P=P[poly_fn(P)]
        out.append(P)
    return np.vstack(out)
P=np.vstack([grid_in(lambda P: contains_xy(FOR,P[:,0],P[:,1]),16.0,140.0,12.0),grid_in(lambda P: contains_xy(FOR,P[:,0],P[:,1]),30.0,280.0,140.0)])
P=P[clear(P,12.0)]
kinds=pick(len(P),['beech','oak','hspruce','spruce','maple','birch','fir'],[5,3,3,2,1,1,1])
n1=put(kinds,P); print('forest trees',n1)
# undergrowth in the woods near the road
P=grid_in(lambda P: contains_xy(FOR,P[:,0],P[:,1]),26.0,120.0,6.0); P=P[clear(P,6.0)]
n2=put(pick(len(P),['fern','bush','hbush'],[5,3,1]) if False else pick(len(P),['fern','bush'],[5,3]),P); print('forest undergrowth',n2)
# ---- forest edges further out (hide the canopy ramp, as Panzerplatte)
lines=[]
for gg in (FOR.geoms if hasattr(FOR,'geoms') else [FOR]):
    if gg.geom_type=='Polygon': lines.append(np.array(gg.exterior.coords))
Pe=[]
for L in lines:
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(L,axis=0),axis=1))]
    if d[-1]<50: continue
    s=np.arange(0,d[-1],15.0); Q=np.stack([np.interp(s,d,L[:,0]),np.interp(s,d,L[:,1])],1); Pe.append(Q)
Pe=np.vstack(Pe); dd=dist_road(Pe); Pe=Pe[(dd>300)&(dd<1100)]
Pe=Pe[::2]+rng.normal(0,4,Pe[::2].shape)   # two staggered rows
Pe=Pe[clear(Pe,12)]
n3=put(pick(len(Pe),['beech','oak','hspruce','spruce'],[4,3,3,2]),Pe,hs=rng.uniform(0.4,1.0,len(Pe))); print('forest edge trees',n3)
# ---- hedges and tree rows on some field edges and along the side tracks (within 1,000 studs of the stage)
rows=[]
for gpol,crop in GG.parcels:
    if GG.h01('hedge',round(gpol.centroid.x),round(gpol.centroid.y))<0.22:
        L=np.array(gpol.exterior.coords); d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(L,axis=0),axis=1))]
        s=np.arange(0,d[-1],18.0); rows.append(np.stack([np.interp(s,d,L[:,0]),np.interp(s,d,L[:,1])],1))
for sb in R['stubs']:
    if GG.h01('stubrow',int(sb['s']))<0.5:
        C=sb['C']; t=np.gradient(C,axis=0); t/=np.linalg.norm(t,axis=1)[:,None]; n=np.stack([-t[:,1],t[:,0]],1)
        rows.append(C[3::2]+n[3::2]*(sb['hw'][3::2,None]+9)*(1 if GG.h01('sd',int(sb['s']))<0.5 else -1))
Pr=np.vstack(rows); Pr=Pr[dist_road(Pr)<1000]; Pr=Pr[clear(Pr,11)&~contains_xy(FOR,Pr[:,0],Pr[:,1])]
Pr+=rng.normal(0,1.5,Pr.shape)
kr=pick(len(Pr),['oak','maple','birch','beech','hbush','bush'],[3,2,2,1,2,2])
n4=put(kr,Pr); print('hedge rows',n4)
# ---- lone field trees
P=grid_in(lambda P: ~contains_xy(FOR,P[:,0],P[:,1]),160.0,900.0,30.0); P=P[clear(P,14)]
P=P[rng.uniform(0,1,len(P))<0.18]
n5=put(pick(len(P),['oak','maple','beech'],[3,2,1]),P); print('lone trees',n5)
# ---- verge grass along every road edge (drive-through), and crop cards in the fields next to the road
Pv=EP[::4]; nrm=None
Pv=Pv+rng.normal(0,2.5,Pv.shape)
Pv=Pv[clear(Pv,1.2)&(dist_road(Pv)<7)]
n6=put(pick(len(Pv),['grass_strip','grass_tall'],[5,2]),Pv); print('verge grass',n6)
labf=lab
cen=V[F].mean(1)[:,[0,2]]; ftree=cKDTree(cen)
def lab_at(P): return labf[ftree.query(P)[1]]
P=grid_in(lambda P: np.ones(len(P),bool),8.0,45.0,3.0); P=P[clear(P,3.0)]
L_=lab_at(P)
for crop,kind,tint,keep in (('wheat','straw_tuft',(255,226,140),0.45),('stubble','straw_strip',(240,226,180),0.25),('maize','grass_tall',(110,150,70),0.55),('meadow','grass_tall',None,0.12),('pasture','grass_tall',None,0.12)):
    Q=P[(L_==crop)&(rng.uniform(0,1,len(P))<keep)]
    nn=put(kind,Q,tint=tint); print(crop,'cards',nn)
open('out/veg_plan.txt','w').write("\n".join(plan)+"\n"); print('total',len(plan))
