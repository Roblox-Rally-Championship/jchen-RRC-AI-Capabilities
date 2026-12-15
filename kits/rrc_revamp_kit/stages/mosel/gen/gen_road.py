"""Mosel Mütze: new road sections (pre: new start -> old start stub, post: old finish stub -> new finish).
Profile from the real DEM (k studs per metre + a smooth offset field fitted to the old map), grade cap, joins exact."""
import numpy as np, json, math
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from geo import *
from dem import demm
from center import T, road, resample
K_V=2.0
E=json.load(open('ends.json'))
# ---------- offset field O(x,z) = y - K_V*dem, fitted on the old map ----------
V=T.reshape(-1,3); Em,Nm=map2en(V[:,0],V[:,2]); o=V[:,1]-K_V*demm(Em,Nm)
A=np.c_[np.ones(len(V)),V[:,0],V[:,2]]; coef=np.linalg.lstsq(A,o,rcond=None)[0]; res=o-A@coef
otree=cKDTree(V[:,[0,2]])
def Ofield(x,z):
    x=np.asarray(x,float); z=np.asarray(z,float)
    tr=np.clip(coef[0]+coef[1]*x+coef[2]*z,-1060,-720)
    d,i=otree.query(np.stack([x,z],-1),k=64); w=np.exp(-(d/1500)**2); r=(res[i]*w).sum(-1)/(w.sum(-1)+1e-6)
    fade=np.exp(-(d[...,0]/3000)**2)
    return tr+r*fade
def natural(x,z):
    e,n=map2en(x,z); return K_V*demm(e,n)+Ofield(x,z)
def profile(P, y0=None, y1=None, blend=1500.0, cap=0.10):
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
    y=natural(P[:,0],P[:,1]); y=gaussian_filter1d(y,90/4,mode='nearest')
    if y0 is not None: y=y+(y0-y[0])*np.clip(1-s/blend,0,1)**2*(3-2*np.clip(1-s/blend,0,1)) if False else y+(y0-y[0])*sm(1-s/blend)
    if y1 is not None: y=y+(y1-y[-1])*sm(1-(s[-1]-s)/blend)
    for _ in range(80):
        if y0 is not None: y[:2]=y0
        if y1 is not None: y[-2:]=y1
        ds=np.diff(s)
        for i in range(len(y)-1):                      # forward
            lim=cap*ds[i]; y[i+1]=np.clip(y[i+1],y[i]-lim,y[i]+lim)
        if y1 is not None: y[-2:]=y1
        for i in range(len(y)-2,-1,-1):                # backward
            lim=cap*ds[i]; y[i]=np.clip(y[i],y[i+1]-lim,y[i+1]+lim)
        if y0 is not None: y[:2]=y0
        g=np.abs(np.diff(y)/ds)
        if g.max()<=cap+1e-3: break
        y=gaussian_filter1d(y,2,mode='nearest')
    return s,y
def sm(t): t=np.clip(t,0,1); return t*t*(3-2*t)
if __name__=='__main__':
    pre=np.load('pre.npy'); post=np.load('post.npy')
    s1,y1=profile(pre,None,E['N']['y']); s2,y2=profile(post,E['S']['y'],None)
    for nm,s,y in (('pre',s1,y1),('post',s2,y2)):
        g=np.diff(y)/np.diff(s); print(nm,'len',int(s[-1]),'y',y.min().round(1),y.max().round(1),'max grade',np.abs(g).max().round(3),'mean |g|',np.abs(g).mean().round(3))
    np.save('pre_y.npy',y1); np.save('post_y.npy',y2)
