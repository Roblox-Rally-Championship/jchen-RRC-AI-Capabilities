# vegetation next to the eased fill: follow the ground change (dy = new - old surface under the plant), remove plants
# standing on a road. Writes veg_fix.txt "index,dy" or "index,x" (1-based, Vegetation BaseParts in GetDescendants order)
import numpy as np, shapely, sys, os
from roadh import RoadH
from blendfill import Blender, BAND
st=sys.argv[1]; D=st+'/'
L=lambda f: np.loadtxt(D+f,delimiter=',').reshape(-1,3,3)
FA=L('fill_tris.txt'); E=L('ext_tris.txt'); R=L('road_tris.txt'); F=FA[len(E):]
T=np.concatenate([E,R]); P=shapely.polygons(T[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]
RD=shapely.union_all(shapely.buffer(P,0.03)).buffer(0)
rh=RoadH(T); B=Blender(RD,rh)
VP=np.loadtxt(D+'veg_pos.txt',delimiter=',')
xz=VP[:,[0,2]]
near=shapely.dwithin(shapely.points(xz),B.B,0.5)
idx=np.where(near)[0]; print(st,'veg',len(VP),'in band',len(idx))
onroad=shapely.contains_xy(RD.buffer(1.5),xz[idx,0],xz[idx,1])
def height(tris,pts):
    polys=shapely.polygons(tris[:,:,[0,2]]); tree=shapely.STRtree(polys)
    pi,ti=tree.query(shapely.points(pts),predicate='intersects'); y=np.full(len(pts),np.nan)
    a=tris[ti,0];b=tris[ti,1];c=tris[ti,2];p=pts[pi]
    v0=c[:,[0,2]]-a[:,[0,2]];v1=b[:,[0,2]]-a[:,[0,2]];v2=p-a[:,[0,2]]
    d00=(v0*v0).sum(1);d01=(v0*v1).sum(1);d11=(v1*v1).sum(1);d20=(v2*v0).sum(1);d21=(v2*v1).sum(1)
    den=d00*d11-d01*d01; den[den==0]=1e-9
    u=(d11*d20-d01*d21)/den; v=(d00*d21-d01*d20)/den
    y[pi]=a[:,1]+u*(c[:,1]-a[:,1])+v*(b[:,1]-a[:,1]); return y
layers=[]
# FillNear
need=np.loadtxt(D+'fillfix_idx.txt',dtype=int)-len(E)-1
newF=np.loadtxt(D+'fillfix_tris.txt',delimiter=',').reshape(-1,3,3)
layers.append((F[need],newF))
# old meshes
for fn in ['meshdump.txt','meshdump2.txt']:
    if not os.path.exists(D+fn): continue
    cur=None; rows=[]
    for line in open(D+fn):
        line=line.strip()
        if not line or line[0]=='#': continue
        rows.append([float(x) for x in line.split(',')])
    A=np.array(rows).reshape(-1,3,5)[:,:,:3]
    FP=shapely.polygons(A[:,:,[0,2]]); hit=shapely.intersects(FP,B.B)&(shapely.area(FP)>1e-6)
    new=[]
    for t in A[hit]:
        r=B.face(t)
        if r is None: continue
        V,_,Fc=r; new.extend(V[Fc])
    if len(new): layers.append((A[hit],np.array(new).reshape(-1,3,3)))
pts=xz[idx]; base=VP[idx,1]
best=np.full(len(idx),np.inf); dy=np.zeros(len(idx))
for old,new in layers:
    yo=height(old,pts); yn=height(new,pts)
    d=np.abs(yo-base); ok=~np.isnan(yo)&~np.isnan(yn)&(d<1.5)&(d<best)
    best[ok]=d[ok]; dy[ok]=(yn-yo)[ok]
mv=(np.isfinite(best))&(np.abs(dy)>0.05)&~onroad
with open(D+'veg_fix.txt','w') as f:
    for i in idx[onroad]: f.write(f'{i+1},x\n')
    for i,d in zip(idx[mv],dy[mv]): f.write(f'{i+1},{d:.2f}\n')
print('remove',onroad.sum(),'move',mv.sum(),'max |dy|',np.abs(dy[mv]).max() if mv.any() else 0)
