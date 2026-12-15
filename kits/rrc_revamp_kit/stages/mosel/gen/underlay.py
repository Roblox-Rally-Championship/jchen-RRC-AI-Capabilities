"""Underlay: a grass sheet 0.45 under the surface wherever the 1-stud raster finds a gap (old-map seams, wedge cracks)."""
import numpy as np, pickle, sys
from PIL import Image, ImageDraw
from scipy.ndimage import label, binary_dilation
from scipy.spatial import cKDTree
sys.path.insert(0,'/home/claude/kit')
from rrk.common import tri_height
from center import T
g=np.load('ground.npz',allow_pickle=True); V=g['V']; F=g['F']; lab=g['lab']
R=pickle.load(open('roads.pkl','rb')); KX=pickle.load(open('kitext.pkl','rb'))
TT=np.concatenate([V[F]]+[m['V'][m['F']] for m in R['main']+R['stubs']+KX]+[T])
cen=TT[:,:,[0,2]].mean(1)
def scan(x0,z0,W,H):
    sel=(cen[:,0]>x0-800)&(cen[:,0]<x0+W+800)&(cen[:,1]>z0-800)&(cen[:,1]<z0+H+800)
    img=Image.new('L',(W,H),0); d=ImageDraw.Draw(img)
    for t in TT[sel]: d.polygon([(p[0]-x0,p[2]-z0) for p in t],fill=255)
    A=np.asarray(img)>0; L,n=label(~A)
    if n==0: return []
    sizes=np.bincount(L.ravel()); edge=set(np.unique(np.r_[L[0],L[-1],L[:,0],L[:,-1]]))
    hole=np.isin(L,[i for i in range(1,n+1) if i not in edge and sizes[i]<20000])
    hole=binary_dilation(hole,iterations=6)
    zz,xx=np.nonzero(hole[::2,::2]); return list(zip(x0+xx*2.0,z0+zz*2.0))
pts=[]
bx0,bz0=T[:,:,0].min()-400,T[:,:,2].min()-400; bx1,bz1=T[:,:,0].max()+400,T[:,:,2].max()+400
TS=2000
for x0 in np.arange(bx0,bx1,TS-300):
    for z0 in np.arange(bz0,bz1,TS-300): pts+=scan(int(x0),int(z0),TS,TS)
for (cx,cz) in ((3103,-9196),(653,2259),(1760,12048)):
    pts+=scan(cx-150,cz-150,300,300)
P=np.unique(np.floor(np.array(pts)/2)*2,axis=0); print('underlay grid points',len(P))
# heights: lowest surface around (old triangles and generated ground and roads), minus 0.45
oldV=T.reshape(-1,3); oldF=np.arange(len(oldV)).reshape(-1,3)
SV=np.vstack([V,oldV]+[m['V'] for m in R['main']+R['stubs']+KX]); SF=[F,oldF+len(V)]; b=len(V)+len(oldV)
for m in R['main']+R['stubs']+KX: SF.append(m['F']+b); b+=len(m['V'])
SF=np.vstack(SF); tree=cKDTree(SV[SF].mean(1)[:,[0,2]])
hs=[]
for o in ((0,0),(3,0),(-3,0),(0,3),(0,-3),(5,5),(-5,-5),(5,-5),(-5,5)):
    hs.append(tri_height(SV,SF,tree,P+o,k=24))
H=np.nanmin(np.array(hs),0)
ok=~np.isnan(H); H[~ok]=H[ok][cKDTree(P[ok]).query(P[~ok])[1]]
H-=0.45
# quads on the 2-stud grid where all four corners exist
idx={tuple(p):i for i,p in enumerate(P.astype(int))}
Fq=[]
for i,(x,z) in enumerate(P.astype(int)):
    a=i; b_=idx.get((x+2,z)); c=idx.get((x+2,z+2)); d=idx.get((x,z+2))
    if None not in (b_,c,d): Fq+= [[a,c,b_],[a,d,c]]
Fq=np.array(Fq); UV=np.stack([P[:,0],H,P[:,1]],1)
n=np.cross(UV[Fq[:,1]]-UV[Fq[:,0]],UV[Fq[:,2]]-UV[Fq[:,0]]); fl=n[:,1]<0; Fq[fl]=Fq[fl][:,[0,2,1]]
np.savez('underlay.npz',V=UV,F=Fq); print('underlay tris',len(Fq))
