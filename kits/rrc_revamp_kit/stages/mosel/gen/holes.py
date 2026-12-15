import numpy as np, pickle
from PIL import Image, ImageDraw
from center import T
g=np.load('ground.npz',allow_pickle=True); V=g['V']; F=g['F']
R=pickle.load(open('roads.pkl','rb')); KX=pickle.load(open('kitext.pkl','rb'))
CELL=1.0
x0,z0=T[:,:,0].min()-400,T[:,:,2].min()-400; x1,z1=T[:,:,0].max()+400,T[:,:,2].max()+400
nx,nz=int((x1-x0)/CELL)+1,int((z1-z0)/CELL)+1
img=Image.new('L',(nx,nz),0); d=ImageDraw.Draw(img)
def draw(tris):
    for t in tris: d.polygon([((p[0]-x0)/CELL,(p[2]-z0)/CELL) for p in t],fill=255)
draw(T)
cen=V[F].mean(1); sel=(cen[:,0]>x0)&(cen[:,0]<x1)&(cen[:,2]>z0)&(cen[:,2]<z1); draw(V[F[sel]])
for m in R['main']+R['stubs']+KX: draw(m['V'][m['F']])
for fn in ('underlay.npz','skirt.npz'):
    z=np.load(fn,allow_pickle=True); draw(z['V'][z['F']])
# the kit overlay ground also covers old map: same as T
A=np.asarray(img)>0
from scipy.ndimage import label, binary_erosion
# holes = empty cells surrounded (not touching the border region)
lab,n=label(~A)
sizes=np.bincount(lab.ravel()); border=set(np.unique(np.r_[lab[0],lab[-1],lab[:,0],lab[:,-1]]))
holes=[(i,sizes[i]) for i in range(1,n+1) if i not in border]
print('holes',len(holes),'cells',sum(s for _,s in holes))
cs=[]
for i,s in sorted(holes,key=lambda x:-x[1])[:15]:
    zz,xx=np.nonzero(lab==i); cs.append((int(x0+xx.mean()),int(z0+zz.mean()),int(s)))
print(cs)
np.save('holes_lab.npy',np.array(cs))
