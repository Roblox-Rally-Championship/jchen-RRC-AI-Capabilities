import numpy as np, json, math, pickle, hashlib
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt, binary_closing, gaussian_filter
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, LineString, Point, MultiPolygon, box
from shapely.ops import unary_union
from shapely import contains_xy
import triangle as TR
from geo import *
from center import T, road
from gen_road import natural, sm
import sys; sys.path.insert(0,'/home/claude/kit')
from rrk.common import fbm
R=pickle.load(open('roads.pkl','rb'))
MARGIN=3000.0
def q(p): return (round(float(p[0]),3),round(float(p[1]),3))
# ---------------- road union boundary (main + stubs) ----------------
KX=pickle.load(open('kitext.pkl','rb'))
meshes=R['main']+R['stubs']+KX
edgecount={}; vy={}
for m in meshes:
    V=m['V']
    for f in m['F']:
        for a,b in ((f[0],f[1]),(f[1],f[2]),(f[2],f[0])):
            ka,kb=q(V[a][[0,2]]),q(V[b][[0,2]]); vy[ka]=V[a][1]; vy[kb]=V[b][1]
            k=(ka,kb) if ka<kb else (kb,ka); edgecount[k]=edgecount.get(k,0)+1
bnd=[k for k,n in edgecount.items() if n==1]
print('road boundary edges',len(bnd))
roadpolys=[Polygon(m['V'][f][:,[0,2]]) for m in meshes for f in m['F']]
ROADU=unary_union([p.buffer(0.05) for p in roadpolys if p.area>1e-3])
# dense centre samples with y and half width (for blending ground to the road)
cs=[];cy=[];ch=[]
for m in R['main']:
    S=m['S']; cs.append(S['C']); cy.append(S['y']); ch.append(S['hw'])
for sb in R['stubs']:
    cs.append(sb['C']); cy.append(sb['y']); ch.append(sb['hw'])
for kx in KX: cs.append(kx['C']); cy.append(kx['y']); ch.append(np.zeros(len(kx['C'])))
CS=np.vstack(cs); CY=np.concatenate(cy); CH=np.concatenate(ch); ctree=cKDTree(CS)
# ---------------- old map occupancy ----------------
CELL=4.0
T3=T; ox0,oz0=T3[:,:,0].min()-200,T3[:,:,2].min()-200; ox1,oz1=T3[:,:,0].max()+200,T3[:,:,2].max()+200
onx,onz=int((ox1-ox0)/CELL)+1,int((oz1-oz0)/CELL)+1
img=Image.new('L',(onx,onz),0); dr=ImageDraw.Draw(img)
for t in T3: dr.polygon([((p[0]-ox0)/CELL,(p[2]-oz0)/CELL) for p in t],fill=255)
occ=binary_closing(np.asarray(img)>0,iterations=1)
def occ_at(Q):
    a=((Q[:,1]-oz0)/CELL).astype(int); b=((Q[:,0]-ox0)/CELL).astype(int)
    ok=(a>=0)&(a<onz)&(b>=0)&(b<onx); out=np.zeros(len(Q),bool); out[ok]=occ[a[ok],b[ok]]; return out
din=distance_transform_edt(occ)*CELL
def din_at(Q):
    a=np.clip(((Q[:,1]-oz0)/CELL).astype(int),0,onz-1); b=np.clip(((Q[:,0]-ox0)/CELL).astype(int),0,onx-1); return din[a,b]
dout,idx=distance_transform_edt(~occ,return_indices=True)
Vt=T3.reshape(-1,3); vtree=cKDTree(Vt[:,[0,2]])
edge=occ&~(np.roll(occ,1,0)&np.roll(occ,-1,0)&np.roll(occ,1,1)&np.roll(occ,-1,1))
ez,ex=np.nonzero(edge); k_=(ez+ex)%3==0; ez,ex=ez[k_],ex[k_]
EP=np.stack([ox0+ex*CELL+CELL/2,oz0+ez*CELL+CELL/2],1)
EPy=Vt[vtree.query(EP)[1],1]-0.4
EP_ok=~contains_xy(ROADU,EP[:,0],EP[:,1])
EP,EPy=EP[EP_ok],EPy[EP_ok]
def d_old(Q):
    a=((Q[:,1]-oz0)/CELL).astype(int); b=((Q[:,0]-ox0)/CELL).astype(int)
    ok=(a>=0)&(a<onz)&(b>=0)&(b<onx); out=np.full(len(Q),1e9)
    # outside the raster: distance to bbox (lower bound) is fine for blending purposes
    out[ok]=dout[a[ok],b[ok]]*CELL
    far=~ok; 
    if far.any(): out[far]=vtree.query(Q[far])[0]
    return out
etree=cKDTree(EP)
# ---------------- domain ----------------
allP=np.vstack([CS,EP]); x0,z0=allP.min(0)-MARGIN; x1,z1=allP.max(0)+MARGIN
print('domain',x0,z0,x1,z1)
# ---------------- land cover (OSM) in map coordinates ----------------
lc=json.load(open('/home/claude/kit/stages/mosel/geo/osm_lc.json'))['elements']
def mpoly(geom):
    E_,N_=zip(*[en(p['lat'],p['lon']) for p in geom]); x,z=en2map(np.array(E_),np.array(N_)); return Polygon(list(zip(x,z)))
cls={'forest':[],'meadow':[],'farm':[],'village':[]}
for e in lc:
    t=e.get('tags',{}); lu=t.get('landuse'); nt=t.get('natural')
    c='forest' if lu=='forest' or nt=='wood' else 'meadow' if lu in ('meadow','grass','orchard') or nt=='scrub' else 'farm' if lu=='farmland' else 'village' if lu in ('residential','farmyard') else None
    if not c: continue
    rings=[('outer',e['geometry'])] if e['type']=='way' else [(m.get('role'),m['geometry']) for m in e.get('members',[]) if m.get('geometry')]
    for role,g in rings:
        if len(g)<4 or role=='inner': continue
        try:
            p=mpoly(g).buffer(0)
            if p.area>100: cls[c].append(p)
        except Exception: pass
DOM=box(x0,z0,x1,z1)
LC={k:unary_union(v).intersection(DOM).buffer(0) for k,v in cls.items()}
# priority: forest > village > meadow > farm; untagged = farm
LC['village']=LC['village'].difference(LC['forest'])
LC['meadow']=LC['meadow'].difference(LC['forest']).difference(LC['village'])
print({k:round(v.area/1e6,1) for k,v in LC.items()},'Mstud2')
# ---------------- field parcels (strips, the way the fields around Baumholder lie) ----------------
def h01(*a): return int(hashlib.md5(('_'.join(map(str,a))).encode()).hexdigest()[:8],16)/0xffffffff
NEAR=1600.0
CORR=unary_union([LineString(c).buffer(NEAR) for c in [m['S']['C'] for m in R['main']]]+[Polygon(EP[np.argsort(np.arctan2(EP[:,1]-EP[:,1].mean(),EP[:,0]-EP[:,0].mean()))]).convex_hull.buffer(NEAR)])
OPEN=CORR.intersection(DOM).difference(LC['forest']).difference(LC['village']).difference(LC['meadow'])
BLK=2200.0; parcels=[]
bx0,bz0=math.floor(x0/BLK),math.floor(z0/BLK)
for bi in range(bx0,int(x1//BLK)+1):
    for bj in range(bz0,int(z1//BLK)+1):
        B=box(bi*BLK,bj*BLK,(bi+1)*BLK,(bj+1)*BLK)
        A=OPEN.intersection(B)
        if A.is_empty: continue
        th=h01('a',bi,bj)*math.pi; c,s_=math.cos(th),math.sin(th); cx,cz=(bi+0.5)*BLK,(bj+0.5)*BLK
        W_=200+120*h01('w',bi,bj); Lg=600+700*h01('l',bi,bj)
        for u in np.arange(-1700,1700,W_):
            off=h01('o',bi,bj,int(u))*Lg
            for v in np.arange(-1700-off,1700,Lg):
                corners=[(u,v),(u+W_,v),(u+W_,v+Lg),(u,v+Lg)]
                pg=Polygon([(cx+a*c-b*s_,cz+a*s_+b*c) for a,b in corners]).intersection(A)
                if pg.is_empty or pg.area<2000: continue
                r=h01('c',bi,bj,int(u),int(v))
                crop='wheat' if r<0.30 else 'stubble' if r<0.52 else 'plough' if r<0.64 else 'maize' if r<0.80 else 'meadow'
                for g in (pg.geoms if hasattr(pg,'geoms') else [pg]):
                    if g.geom_type=='Polygon' and g.area>2000: parcels.append((g,crop))
print('parcels',len(parcels))
# ---------------- CDT input ----------------
OLDF=unary_union([Polygon(t[:,[0,2]]).buffer(1.0) for t in T]).buffer(6)
NOGO=unary_union([ROADU.buffer(3.0),OLDF])
def lines_of(geom):
    out=[]
    gs=geom.geoms if hasattr(geom,'geoms') else [geom]
    for g in gs:
        if g.geom_type=='Polygon':
            out.append(LineString(g.exterior.coords)); out+= [LineString(r.coords) for r in g.interiors]
        elif g.geom_type in ('LineString',): out.append(g)
        elif g.geom_type=='MultiLineString': out+=list(g.geoms)
    return out
lcl=[]
for g,_ in parcels: lcl+=lines_of(g)
for k in ('forest','meadow','village'): lcl+=lines_of(LC[k])
LW=unary_union(lcl).simplify(2.0).difference(NOGO)
segpts=[]; segs=[]
def add_line(coords, step):
    P=np.array(coords)
    if len(P)<2: return
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
    if d[-1]<8: return
    n=max(1,int(round(d[-1]/step))); s=np.linspace(0,d[-1],n+1)
    Q=np.stack([np.interp(s,d,P[:,0]),np.interp(s,d,P[:,1])],1)
    b=len(segpts); segpts.extend(Q.tolist()); segs.extend([[b+i,b+i+1] for i in range(len(Q)-1)])
for g in (LW.geoms if hasattr(LW,'geoms') else [LW]):
    if g.geom_type=='LineString': add_line(g.coords,45.0)
print('landcover segment points',len(segpts))
# road boundary
rb_index={}
def rbi(k):
    if k not in rb_index: rb_index[k]=len(rbpts); rbpts.append(k)
    return rb_index[k]
rbpts=[]; rsegs=[]
for a,b in bnd: rsegs.append([rbi(a),rbi(b)])
RB=np.array(rbpts); RBy=np.array([vy[k] for k in rbpts])-0.05
# corridor rows
rows=[]
for m in R['main']:
    S=m['S']; C,s=S['C'],S['s']; n=S['n']; hw=S['hw']
    for off,step in ((5,18),(14,22),(28,30),(50,40),(80,52),(125,70),(180,90),(260,110)):
        sel=np.r_[0,np.nonzero(np.diff(np.floor(s/step)))[0]+1]
        for sg in (1,-1): rows.append(C[sel]+n[sel]*(hw[sel]+off)[:,None]*sg)
for sb in R['stubs']:
    C=sb['C']; t=np.gradient(C,axis=0); t/=np.linalg.norm(t,axis=1)[:,None]; n=np.stack([-t[:,1],t[:,0]],1)
    for off in (6,20,45):
        for sg in (1,-1): rows.append(C[2:]+n[2:]*(sb['hw'][2:]+off)[:,None]*sg)
ROWS=np.vstack(rows)
# fill grid by distance to anything built
def grid(step):
    xs=np.arange(x0,x1+step,step); zs=np.arange(z0,z1+step,step); X,Z=np.meshgrid(xs,zs); g=np.stack([X.ravel(),Z.ravel()],1)
    g+=np.random.default_rng(int(step)).uniform(-0.3*step,0.3*step,g.shape); return g
dist_any=lambda Q: np.minimum(ctree.query(Q)[0], etree.query(Q)[0])
G=[]
for step,dmin,dmax in ((60,150,400),(110,400,1000),(200,1000,2400),(360,2400,1e9)):
    g=grid(step); d=dist_any(g); G.append(g[(d>=dmin)&(d<dmax)])
G=np.vstack(G)
cand=np.vstack([ROWS,G])
cand=cand[(cand[:,0]>x0)&(cand[:,0]<x1)&(cand[:,1]>z0)&(cand[:,1]<z1)]
bad=contains_xy(NOGO.buffer(-1.5),cand[:,0],cand[:,1])|occ_at(cand)
cand=cand[~bad]
SP=np.array(segpts) if segpts else np.zeros((0,2))
# assemble, dedupe (road boundary and old edge points first: they must stay exact)
P=np.vstack([RB,EP,SP,cand]); kind=np.r_[np.full(len(RB),0),np.full(len(EP),1),np.full(len(SP),2),np.full(len(cand),3)]
key=np.round(P/1.5).astype(np.int64); _,first=np.unique(key[:,0]*10**7+key[:,1],return_index=True); keepm=np.zeros(len(P),bool); keepm[first]=True; keepm[:len(RB)]=True
remap=-np.ones(len(P),int); remap[keepm]=np.arange(keepm.sum())
# points dropped by dedupe map to the kept point with the same key
kk=key[:,0]*10**7+key[:,1]; firstof={k:i for i,k in zip(np.nonzero(keepm)[0],kk[keepm])}
for i in np.nonzero(~keepm)[0]: remap[i]=remap[firstof[kk[i]]]
PV=P[keepm]; KV=kind[keepm]
SEG=np.array(rsegs+[[s0+len(RB)+len(EP),s1+len(RB)+len(EP)] for s0,s1 in segs]); SEG=remap[SEG]; SEG=SEG[SEG[:,0]!=SEG[:,1]]
holes=np.vstack([m['V'][m['F'][::7]][:,:,[0,2]].mean(1) for m in meshes])
_inner=ROADU.buffer(-0.6); holes=holes[contains_xy(_inner,holes[:,0],holes[:,1])]
print('points',len(PV),'segments',len(SEG),'holes',len(holes))
# ---------------- triangulate ----------------
import time; t0=time.time()
A=dict(vertices=PV,segments=SEG)
try:
    TRI=TR.triangulate(A,'pcQ')
except Exception as ex:
    print('CDT with land cover failed:',ex); A['segments']=SEG[:len(rsegs)]; TRI=TR.triangulate(A,'pcQ')
V2=TRI['vertices']; F=TRI['triangles']; nnew=len(V2)-len(PV)
print('cdt',round(time.time()-t0,1),'s, verts',len(V2),'(+%d steiner)'%nnew,'tris',len(F))

cen=V2[F].mean(1)
inroad=contains_xy(ROADU.buffer(-0.02),cen[:,0],cen[:,1])
F=F[~inroad]
Lmax=np.max(np.linalg.norm(V2[F]-V2[np.roll(F,1,1)],axis=2),1); F=F[Lmax<700]
print('after dropping road interior',len(F))
# ---------------- heights ----------------
KV2=np.r_[KV,np.full(len(V2)-len(PV),3)]
X=V2[:,0]; Z=V2[:,1]
h=natural(X,Z)
dany=dist_any(V2)
h+=(fbm(V2,11,260,3)*6.0+fbm(V2,12,60,2)*1.2)*np.clip(dany/120,0,1)
dO=d_old(V2)
dd,ii=etree.query(V2,k=8); w_=1/(dd+1)**2; eh=((EPy[ii]+0.4)*w_).sum(1)/w_.sum(1)
wo=sm(dO/700.0); h=eh*(1-wo)+h*wo
d,i=ctree.query(V2); off=np.maximum(d-CH[i],0)
tgt=CY[i]-0.05-0.35*sm(off/8.0); wr=sm(off/80.0); h=tgt*(1-wr)+h*wr
h[KV2==1]=EPy[[0]*0] if False else h[KV2==1]
isEP=KV2==1; h[isEP]=EPy[etree.query(V2[isEP])[1]]
isRB=KV2==0; rbt=cKDTree(RB); h[isRB]=RBy[rbt.query(V2[isRB])[1]]
OFF=off
# ---------------- drop faces over the old map (seam kept, as fill_geo) ----------------
cen=V2[F].mean(1); bad=occ_at(cen)
for a,b in ((0,1),(1,2),(2,0)):
    mid=(V2[F[:,a]]+V2[F[:,b]])/2; bad|=occ_at(mid)&~((KV2[F[:,a]]==1)&(KV2[F[:,b]]==1))
L=np.max(np.linalg.norm(V2[F]-V2[np.roll(F,1,1)],axis=2),1)
seam=(KV2[F]==1).any(1)&(din_at(cen)<6)&(L<90)&~contains_xy(ROADU.buffer(0.5),cen[:,0],cen[:,1])
bad&=~seam
F=F[~bad]; print('ground tris',len(F))
# ---------------- labels ----------------
from shapely.strtree import STRtree
cen=V2[F].mean(1)
lab=np.full(len(F),'',dtype=object)
for k in ('forest','village','meadow'):
    m=contains_xy(LC[k],cen[:,0],cen[:,1]); lab[(lab=='')&m]=k
geoms=[g for g,_ in parcels]; crops=[c for _,c in parcels]; st=STRtree(geoms)
from shapely import points as _pts
idx_pt,idx_g=st.query(_pts(cen[lab=='']),predicate='within')
sel=np.nonzero(lab=='')[0]
for a,b in zip(idx_pt,idx_g): lab[sel[a]]=crops[b]
rest=np.nonzero(lab=='')[0]
lab[rest]='pasture'
from collections import Counter; print(Counter(lab))
# ---------------- canopy over real woods, away from the road ----------------
FC=8.0; fnx,fnz=int((x1-x0)/FC)+1,int((z1-z0)/FC)+1
fim=Image.new('L',(fnx,fnz),0); fd=ImageDraw.Draw(fim)
for g in (LC['forest'].geoms if hasattr(LC['forest'],'geoms') else [LC['forest']]):
    if g.geom_type=='Polygon':
        fd.polygon([((x-x0)/FC,(z-z0)/FC) for x,z in g.exterior.coords],fill=255)
        for r in g.interiors: fd.polygon([((x-x0)/FC,(z-z0)/FC) for x,z in r.coords],fill=0)
FOR=np.asarray(fim)>0; DIN=distance_transform_edt(FOR)*FC
def din_f(Q):
    a=np.clip(((Q[:,1]-z0)/FC).astype(int),0,fnz-1); b=np.clip(((Q[:,0]-x0)/FC).astype(int),0,fnx-1); return DIN[a,b]
lift=46.0*sm((din_f(V2)-20)/70.0)*sm((OFF-230)/140.0)*sm((dO-250)/150.0)
lift*=0.85+0.3*(fbm(V2,21,120,2)*0.5+0.5)
can=(lab=='forest')&(lift[F].min(1)>1.0)
used_can=np.unique(F[can])
H3=h+lift
Y=np.stack([X,H3,Z],1)
YC=Y.copy(); YC[:,1]+=lift
np.savez('ground.npz',V=Y,VC=YC,F=F,lab=lab.astype(str),can=can,OFF=OFF,dO=dO,KV=KV2)
print('canopy faces',can.sum())
