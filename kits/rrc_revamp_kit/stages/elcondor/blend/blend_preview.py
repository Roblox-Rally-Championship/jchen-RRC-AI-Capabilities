import numpy as np, pickle, sys
from PIL import Image
D='/mnt/user-data/uploads/rrc_revamp_kit/stages/elcondor/blend/'
def prev(R,cx,cz,half,out,S=6,names=('BlendGR','Verge'),cls=None):
    texs={'BlendGR':np.asarray(Image.open(D+'blend_grass_rock_c.png').convert('RGBA'),float)/255}
    try: texs['Verge']=np.asarray(Image.open(D+'verge2_c.png').convert('RGBA'),float)/255
    except Exception: texs['Verge']=np.asarray(Image.open(D+'feather_rock_c.png').convert('RGBA'),float)/255
    n=int(2*half*S); img=np.zeros((n,n,3)); img[:]=(0.45,0.45,0.45)
    if cls is not None:
        cr,bx0,bz0=cls
        xs=(cx-half+(np.arange(n)+.5)/S-bx0).astype(int); zs=(cz-half+(np.arange(n)+.5)/S-bz0).astype(int)
        c=cr[np.clip(zs,0,cr.shape[0]-1)][:,np.clip(xs,0,cr.shape[1]-1)]
        pal=np.array([[.3,.3,.3],[.62,.6,.42],[.6,.45,.33],[.75,.66,.5]]); img=pal[c+1]
    for nm in names:
        d=R[nm]; P=d['P']; UV=d['UV']; tex=texs[nm]; th,tw=tex.shape[:2]
        c=P.mean(1); s=np.where((abs(c[:,0]-cx)<half+20)&(abs(c[:,2]-cz)<half+20))[0]
        for i in s:
            t=(P[i][:,[0,2]]-[cx-half,cz-half])*S; uv=UV[i]
            mn=np.maximum(np.floor(t.min(0)).astype(int),0); mx=np.minimum(np.ceil(t.max(0)).astype(int)+1,n)
            if (mx<=mn).any(): continue
            X,Z=np.meshgrid(np.arange(mn[0],mx[0])+.5,np.arange(mn[1],mx[1])+.5)
            dd=(t[1,1]-t[2,1])*(t[0,0]-t[2,0])+(t[2,0]-t[1,0])*(t[0,1]-t[2,1])
            if abs(dd)<1e-9: continue
            l1=((t[1,1]-t[2,1])*(X-t[2,0])+(t[2,0]-t[1,0])*(Z-t[2,1]))/dd; l2=((t[2,1]-t[0,1])*(X-t[2,0])+(t[0,0]-t[2,0])*(Z-t[2,1]))/dd; l3=1-l1-l2
            ins=(l1>=0)&(l2>=0)&(l3>=0)
            u=l1*uv[0,0]+l2*uv[1,0]+l3*uv[2,0]; v=l1*uv[0,1]+l2*uv[1,1]+l3*uv[2,1]
            px=tex[np.clip((v*th).astype(int),0,th-1),(u*tw).astype(int)%tw]
            sub=img[mn[1]:mx[1],mn[0]:mx[0]]
            a=px[...,3:4]*ins[...,None]
            sub[:]=sub*(1-a)+px[...,:3]*a
    Image.fromarray((img*255).astype(np.uint8)).save(out)
if __name__=='__main__':
    R=pickle.load(open('ribbons.pkl','rb'))
    try: cls=pickle.load(open('cls.pkl','rb'))
    except Exception: cls=None
    prev(R,float(sys.argv[1]),float(sys.argv[2]),float(sys.argv[3]),sys.argv[4],cls=cls)
