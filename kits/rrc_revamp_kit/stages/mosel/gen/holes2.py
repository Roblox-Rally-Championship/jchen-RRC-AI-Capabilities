# hole scan along the new road corridors (1-stud raster in 2,000-stud tiles, only near roads)
import numpy as np, pickle
from PIL import Image, ImageDraw
from scipy.ndimage import label, binary_dilation
from scipy.spatial import cKDTree
g=np.load('ground.npz',allow_pickle=True); V=g['V']; F=g['F']
R=pickle.load(open('roads.pkl','rb')); KX=pickle.load(open('kitext.pkl','rb'))
from center import T
tris=[V[F]]+[m['V'][m['F']] for m in R['main']+R['stubs']+KX]+[T]
TT=np.concatenate(tris); cen=TT[:,:,[0,2]].mean(1)
C=np.vstack([m['S']['C'] for m in R['main']]); ct=cKDTree(C)
found=[]
TS=2000
xs=np.arange(C[:,0].min()-200,C[:,0].max()+200,TS); zs=np.arange(C[:,1].min()-200,C[:,1].max()+200,TS)
for x0 in xs:
    for z0 in zs:
        if ct.query([x0+TS/2,z0+TS/2])[0]>TS: continue
        sel=(cen[:,0]>x0-100)&(cen[:,0]<x0+TS+100)&(cen[:,1]>z0-100)&(cen[:,1]<z0+TS+100)
        if not sel.any(): continue
        img=Image.new('L',(TS,TS),0); d=ImageDraw.Draw(img)
        for t in TT[sel]: d.polygon([(p[0]-x0,p[2]-z0) for p in t],fill=255)
        A=np.asarray(img)>0
        gz,gx=np.mgrid[0:TS:8,0:TS:8]; near=ct.query(np.c_[gx.ravel()+x0,gz.ravel()+z0])[0].reshape(gx.shape)<200
        nearm=np.kron(near,np.ones((8,8),bool))[:TS,:TS]
        lab,n=label(~A)
        if n==0: continue
        sizes=np.bincount(lab.ravel()); edge=set(np.unique(np.r_[lab[0],lab[-1],lab[:,0],lab[:,-1]]))
        for i in range(1,n+1):
            if i in edge or sizes[i]>20000: continue
            zz,xx=np.nonzero(lab==i)
            if nearm[zz,xx].any(): found.append((x0+xx.mean(),z0+zz.mean(),sizes[i]))
print('holes near new roads',len(found),'cells',sum(f[2] for f in found)); print([tuple(int(v) for v in f) for f in sorted(found,key=lambda f:-f[2])[:12]])
