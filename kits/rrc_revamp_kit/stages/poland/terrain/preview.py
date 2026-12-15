import numpy as np, pickle, sys
from PIL import Image
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.tri import Triangulation
M=pickle.load(open('tin.pkl','rb')); Hh=pickle.load(open('heights.pkl','rb'))
tv,tt=M['tv'],M['tt']; y=Hh['y']; W=Hh['Wv']
cx,cz,h=float(sys.argv[1]),float(sys.argv[2]),float(sys.argv[3])
m=(np.abs(tv[tt].mean(1)[:,0]-cx)<h)&(np.abs(tv[tt].mean(1)[:,1]-cz)<h)
T=tt[m]
tri=Triangulation(tv[:,0],tv[:,1],T)
# hillshade via face normals
p=np.stack([tv[:,0],y,tv[:,1]],1)
a,b,c=p[T[:,0]],p[T[:,1]],p[T[:,2]]
n=np.cross(b-a,c-a); n/=np.linalg.norm(n,axis=1,keepdims=True); n*=np.sign(n[:,1:2])
L=np.array([-0.5,0.75,-0.4]); L/=np.linalg.norm(L)
shade=np.clip(n@L,0,1)
col=W[T].mean(1)  # rgb = bank,ditch,flat
rgb=0.35+0.65*col
fc=rgb*shade[:,None]
fig,ax=plt.subplots(1,2,figsize=(16,8))
ax[0].tripcolor(tri,facecolors=shade,cmap='gray',edgecolors='none'); ax[0].set_aspect('equal'); ax[0].set_title('hillshade')
ax[1].tripcolor(tri,facecolors=np.arange(len(T)),edgecolors='none',alpha=0)
from matplotlib.collections import PolyCollection
ax[1].add_collection(PolyCollection(tv[T],facecolors=fc,edgecolors='none')); ax[1].set_aspect('equal'); ax[1].set_title('R=bank G=ditch B=flat')
for a_ in ax: a_.set_xlim(cx-h,cx+h); a_.set_ylim(cz-h,cz+h)
plt.tight_layout(); plt.savefig(sys.argv[4],dpi=70)
