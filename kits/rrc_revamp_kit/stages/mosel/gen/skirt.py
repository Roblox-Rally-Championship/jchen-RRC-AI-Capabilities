"""Skirt along the old map's outer edge: a grass bank from 4 studs inside (0.35 under the old ground) to 8 studs
outside (just under the generated ground), so a height step between the two never shows the sky (owner: grey gaps)."""
import numpy as np, pickle, sys
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
from shapely import contains_xy
sys.path.insert(0,'/home/claude/kit')
from rrk.common import tri_height
from center import T, road
g=np.load('ground.npz',allow_pickle=True); V=g['V']; F=g['F']; lab=g['lab']
R=pickle.load(open('roads.pkl','rb')); KX=pickle.load(open('kitext.pkl','rb'))
OLD=unary_union([Polygon(t[:,[0,2]]).buffer(0.25) for t in T]).buffer(-0.2)
ROADS=unary_union([Polygon(t[:,[0,2]]).buffer(0.1) for t in T[road]]+[Polygon(m['V'][f][:,[0,2]]).buffer(0.1) for m in R['main']+R['stubs']+KX for f in m['F']]).buffer(4)
oV=T.reshape(-1,3); oF=np.arange(len(oV)).reshape(-1,3); otree=cKDTree(oV[oF].mean(1)[:,[0,2]]); ovt=cKDTree(oV[:,[0,2]])
gtree=cKDTree(V[F].mean(1)[:,[0,2]])
rings=[]
for gm in (OLD.geoms if hasattr(OLD,'geoms') else [OLD]):
    if gm.area<200: continue
    rings.append((np.array(gm.exterior.coords),1))
    for r in gm.interiors:
        if Polygon(r).area>60: rings.append((np.array(r.coords),-1))
SV=[];SF=[];SK=[]
for Rg,sgn in rings:
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(Rg,axis=0),axis=1))]
    if d[-1]<10: continue
    s=np.linspace(0,d[-1],max(4,int(d[-1]/3.0))+1)
    P=np.stack([np.interp(s,d,Rg[:,0]),np.interp(s,d,Rg[:,1])],1)
    t=np.gradient(P,axis=0); t/=np.maximum(np.linalg.norm(t,axis=1),1e-9)[:,None]
    n=np.stack([t[:,1],-t[:,0]],1)
    # outward = the side that is not inside the old map
    probe=P+n*2.0; outside=~contains_xy(OLD,probe[:,0],probe[:,1]); n[~outside]*=-1
    inner=P-n*4.0; outer=P+n*8.0
    yi=tri_height(oV,oF,otree,inner,k=16); yi=np.where(np.isnan(yi),oV[ovt.query(inner)[1],1],yi)-0.35
    yo=tri_height(V,F,gtree,outer,k=16)-0.15
    ye=tri_height(oV,oF,otree,P-n*0.3,k=16)
    ok=~np.isnan(yo)&~contains_xy(ROADS,P[:,0],P[:,1])&~contains_xy(ROADS,outer[:,0],outer[:,1])
    # the skirt top must stay under the old ground at its edge
    yi=np.minimum(yi,np.where(np.isnan(ye),yi,ye-0.35))
    b=len(SV)
    lv=[]; 
    for i in range(len(P)):
        SV.append([inner[i,0],yi[i],inner[i,1]]); SV.append([outer[i,0],yo[i] if ok[i] else yi[i]-3,outer[i,1]])
    for i in range(len(P)-1):
        if not (ok[i] and ok[i+1]): continue
        a=b+2*i; c=a+1; a2=a+2; c2=a+3
        SF+= [[a,c,c2],[a,c2,a2]]
        SK.append(lab[gtree.query(outer[i])[1]]); SK.append(SK[-1])
SV=np.array(SV); SF=np.array(SF); SK=np.array(SK)
nn=np.cross(SV[SF[:,1]]-SV[SF[:,0]],SV[SF[:,2]]-SV[SF[:,0]]); fl=nn[:,1]<0; SF[fl]=SF[fl][:,[0,2,1]]
np.savez('skirt.npz',V=SV,F=SF,K=SK); print('skirt tris',len(SF),'rings',len(rings))
