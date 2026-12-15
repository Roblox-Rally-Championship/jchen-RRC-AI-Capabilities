import numpy as np, pickle, shapely, time, os
from scipy.spatial import cKDTree
from load import tris
t0=time.time()
M=pickle.load(open('tin.pkl','rb')); tv,tt,RU,GU,DOM=M['tv'],M['tt'],M['RU'],M['GU'],M['DOM']
G=tris('ground'); R=tris('road')
def tri_height(T,pts):
    polys=shapely.polygons(T[:,:,[0,2]])
    tree=shapely.STRtree(polys)
    pi,ti=tree.query(shapely.points(pts),predicate='intersects')
    y=np.full(len(pts),np.nan)
    a=T[ti,0];b=T[ti,1];c=T[ti,2];p=pts[pi]
    v0=c[:,[0,2]]-a[:,[0,2]];v1=b[:,[0,2]]-a[:,[0,2]];v2=p-a[:,[0,2]]
    d00=(v0*v0).sum(1);d01=(v0*v1).sum(1);d11=(v1*v1).sum(1);d20=(v2*v0).sum(1);d21=(v2*v1).sum(1)
    den=d00*d11-d01*d01; den[den==0]=1e-9
    u=(d11*d20-d01*d21)/den; v=(d00*d21-d01*d20)/den
    yy=a[:,1]+u*(c[:,1]-a[:,1])+v*(b[:,1]-a[:,1])
    y[pi]=yy
    return y
base=tri_height(G,tv)
yr=tri_height(R,tv)
# boundary samples of road
rb=shapely.segmentize(RU.boundary,0.75)
bp=np.vstack([np.asarray(g.coords) for g in (rb.geoms if hasattr(rb,'geoms') else [rb])])
# tangents/normals
tang=np.zeros_like(bp)
idx=0
for g in (rb.geoms if hasattr(rb,'geoms') else [rb]):
    c=np.asarray(g.coords); n=len(c)
    tg=np.gradient(c,axis=0); tg/=np.linalg.norm(tg,axis=1,keepdims=True)+1e-9
    tang[idx:idx+n]=tg; idx+=n
nrm=np.stack([-tang[:,1],tang[:,0]],1)
probe=bp+nrm*1.0
out=~shapely.contains_xy(RU,probe[:,0],probe[:,1])
nrm[~out]*=-1
kd=cKDTree(bp)
d,ii=kd.query(tv,k=1)
road_edge=d<0.05
miss=np.isnan(base)
fe0=os.environ.get('POLAND_DATA','./')+'fill_tris.txt'
import os
if os.path.exists(fe0) and os.environ.get('EXT','0')!='0':
    F0=np.loadtxt(fe0,delimiter=',').reshape(-1,3,3)
    yf0=tri_height(F0,tv[miss])-0.2
    mi=np.where(miss)[0]; ok0=~np.isnan(yf0) & np.isnan(yr[mi])
    base[mi[ok0]]=yf0[ok0]; print('extension verts from fill',ok0.sum(),'of missing',len(mi))
    miss=np.isnan(base)
base[miss]=yr[miss]
base[road_edge & ~np.isnan(yr)]=yr[road_edge & ~np.isnan(yr)]
still=np.isnan(base)
if still.any():
    # nearest valid
    kv=cKDTree(tv[~still]); _,j=kv.query(tv[still]); base[still]=base[~still][j]
# ---- despike (owner 2026-12-10: the old map's thin Slate rock blades "don't look like a natural land formation").
# Blur the old ground over ~8 studs; anything standing more than 3 studs above the blur is rounded down to a low
# glacial-rock hump (max ~4.5 studs above the blur). Wide hills and road cuttings are untouched (small excess).
if os.environ.get('DESPIKE','1')=='1':
    from scipy.ndimage import gaussian_filter
    from scipy.interpolate import RegularGridInterpolator
    CS=4.0; x0,z0=tv.min(0)-8; nx_,nz_=((tv.max(0)-tv.min(0)+16)/CS).astype(int)+2
    ix=((tv[:,0]-x0)/CS).astype(int); iz=((tv[:,1]-z0)/CS).astype(int)
    ok_=~np.isnan(base)
    S=np.zeros((nx_,nz_)); W=np.zeros((nx_,nz_))
    np.add.at(S,(ix[ok_],iz[ok_]),base[ok_]); np.add.at(W,(ix[ok_],iz[ok_]),1)
    Sg=gaussian_filter(S,2.0); Wg=gaussian_filter(W,2.0)
    blur=np.where(Wg>1e-3,Sg/np.maximum(Wg,1e-3),np.nan)
    gi=RegularGridInterpolator((x0+CS*(np.arange(nx_)+0.5),z0+CS*(np.arange(nz_)+0.5)),blur,bounds_error=False,fill_value=np.nan)
    ys=gi(tv)
    ex=base-ys
    dr,_=kd.query(tv)
    m=(ex>3.0)&~np.isnan(ys)&(dr>3.0)
    nb_=ys[m]+3.0+1.5*np.tanh((ex[m]-3.0)/1.5)
    w_=np.clip((dr[m]-3.0)/6.0,0,1); w_=w_*w_*(3-2*w_)
    base[m]=base[m]*(1-w_)+nb_*w_
    print('despike: verts lowered',m.sum(),'max excess',np.nanmax(ex).round(1))
    # cliffs / terraces (owner: rock walls "not a natural land formation"): pull anything more than 3 studs off a
    # 16-stud blur back toward it, so steps become rounded slopes; roadside banks (within 12 studs) are untouched
    Sg2=gaussian_filter(np.where(W>0,S/np.maximum(W,1),0)*(W>0),float(os.environ.get("DESTEEP_SIG","8"))); Wg2=gaussian_filter((W>0).astype(float),float(os.environ.get("DESTEEP_SIG","8")))
    blur2=np.where(Wg2>1e-3,Sg2/np.maximum(Wg2,1e-3),np.nan)
    ys2=RegularGridInterpolator((x0+CS*(np.arange(nx_)+0.5),z0+CS*(np.arange(nz_)+0.5)),blur2,bounds_error=False,fill_value=np.nan)(tv)
    dv=base-ys2
    m2=(np.abs(dv)>3.0)&~np.isnan(ys2)&(dr>12.0)
    w2=np.clip((dr[m2]-12.0)/12.0,0,1); w2=w2*w2*(3-2*w2)
    base[m2]=base[m2]*(1-w2)+(ys2[m2]+3.0*np.tanh(dv[m2]/3.0))*w2
    print('desteep: verts moved',m2.sum(),'max |dev|',np.nanmax(np.abs(dv)).round(1))
print('base nan fixed',miss.sum(),'still',still.sum(),'t',round(time.time()-t0,1))
# --- noise
def vnoise(P,scale,seed):
    rng=np.random.default_rng(seed); Hh=rng.random((512,512))
    x=P[:,0]/scale; y=P[:,1]/scale
    x0=np.floor(x).astype(int); y0=np.floor(y).astype(int); fx=x-x0; fy=y-y0
    fx=fx*fx*fx*(fx*(fx*6-15)+10); fy=fy*fy*fy*(fy*(fy*6-15)+10)
    g=lambda i,j: Hh[i%512,j%512]
    a=g(x0,y0)*(1-fx)+g(x0+1,y0)*fx; b=g(x0,y0+1)*(1-fx)+g(x0+1,y0+1)*fx
    return a*(1-fy)+b*fy
def fbm(P,scale,seed): return (vnoise(P,scale,seed)*0.65+vnoise(P,scale/2.3,seed+1)*0.35)
Q=bp+nrm*40.0
# Finland (Street View Ouninpohjantie / Kaskisentie): shallow ditch most of the way, grass verge, a low bank only where the road cuts a slope
nb=fbm(Q,280,11)-0.06; nd=fbm(Q,280,23)+0.10; nf=fbm(Q,280,37)
k=11.0
E=np.exp(k*np.stack([nb,nd,nf],1)); W=E/E.sum(1,keepdims=True)
import os
kf=os.environ.get('POLAND_DATA','')+'keepflat_boxes.txt'
if os.path.exists(kf) and os.path.getsize(kf)>0:
    B=np.loadtxt(kf,delimiter=',',ndmin=2)   # x0,z0,x1,z1 (already padded)
    fz=np.zeros(len(bp),bool)
    for x0,z0,x1,z1 in B:
        fz|=(bp[:,0]>=x0)&(bp[:,0]<=x1)&(bp[:,1]>=z0)&(bp[:,1]<=z1)
    # soften: flat weight ramps over 30 samples (~22 studs) around zones
    from scipy.ndimage import uniform_filter1d
    f=uniform_filter1d(fz.astype(float),31)
    f=np.clip(f*2,0,1)
    W=W*(1-f[:,None]); W[:,2]+=f
    print('keep-flat samples',fz.sum(),'of',len(bp))
Hb=0.6+1.6*np.clip((fbm(Q,130,51)-0.25)/0.5,0,1)
Dd=0.6+0.8*np.clip((fbm(Q,110,61)-0.25)/0.5,0,1)
print('type share bank/ditch/flat',W.mean(0).round(2),'dominant',np.bincount(W.argmax(1),minlength=3)/len(W))
pickle.dump(dict(bp=bp,nrm=nrm,W=W,Hb=Hb,Dd=Dd),open('params.pkl','wb'))
# --- profiles
def sstep(e0,e1,x):
    t=np.clip((x-e0)/(e1-e0),0,1); return t*t*(3-2*t)
def s5(t):
    t=np.clip(t,0,1); return t*t*t*(t*(t*6-15)+10)
def bank(d,H):
    y=np.where(d<0.6,-0.12*sstep(0,0.6,d),-0.12)
    face=-0.12+(H+0.12)*s5((d-1.6)/3.0)
    y=np.where(d>=1.6,face,y)
    taper=H*(1-sstep(8.0,22.0,d))
    y=np.where(d>=4.6,np.maximum(taper,0),y)
    return y
def ditch(d,D):
    t=np.clip((d-1.6)/4.4,0,1)
    y=np.where((d>1.6)&(d<6.0),-D*(0.5-0.5*np.cos(2*np.pi*t)),0.0)
    y=np.where(d<=1.6,0.04*sstep(0,1.6,d),y)
    sp=np.where((d>=6)&(d<10),0.12*np.sin(np.pi*(d-6)/4),0)
    return y+sp
def flat(d): return 0.18*sstep(1.6,8,d)*(1-sstep(12,22,d))
# per-vertex params blended over nearby boundary samples
K=12
dk,ik=kd.query(tv,k=K)
dmin=dk[:,:1]
wt=np.exp(-(dk-dmin)/1.5)*(dk<dmin+5)
wt/=wt.sum(1,keepdims=True)
Wv=(W[ik]*wt[...,None]).sum(1); Hv=(Hb[ik]*wt).sum(1); Dv=(Dd[ik]*wt).sum(1)
dd=dmin[:,0]
off=Wv[:,0]*bank(dd,Hv)+Wv[:,1]*ditch(dd,Dv)+Wv[:,2]*flat(dd)
# outer taper near non-road domain boundary
ob=DOM.boundary.difference(RU.buffer(0.3))
obs=shapely.segmentize(ob,2.0)
op=np.vstack([np.asarray(g.coords) for g in (obs.geoms if hasattr(obs,'geoms') else [obs])])
do,io=cKDTree(op).query(tv)
off*=sstep(0,12,do)
off[road_edge]=0
y=base+off
# ---- stitch the outer edge to the fill / side-road collision (RRC_Polish.Hitboxes) so there is no crack or step
fe=os.environ.get('POLAND_DATA','./')+'fill_tris.txt'
if os.path.exists(fe):
    F=np.loadtxt(fe,delimiter=',').reshape(-1,3,3)
    yb=tri_height(G,op)
    yf=tri_height(F,op)
    for dx,dz in [(0.6,0),(-0.6,0),(0,0.6),(0,-0.6),(0.6,0.6),(-0.6,-0.6),(0.6,-0.6),(-0.6,0.6),(1.5,0),(-1.5,0),(0,1.5),(0,-1.5)]:
        m=np.isnan(yf)
        if not m.any(): break
        yf[m]=tri_height(F,op[m]+np.array([dx,dz]))[...]
    yb2=yb.copy(); m=np.isnan(yb2); yb2[m]=tri_height(R,op[m])
    dl=yf-yb2; dl[np.isnan(dl)]=0; dl=np.clip(dl,-12,12)
    kd2=cKDTree(op); _,nb=kd2.query(op,k=7); dl=dl[nb].mean(1)
    print('edge step before stitch: |d|>0.5',(np.abs(dl)>0.5).sum(),'>2',(np.abs(dl)>2).sum(),'of',len(dl),'max',np.abs(dl).max().round(2))
    RS=float(os.environ.get('STITCH_R','30'))
    corr=dl[io]*(1-sstep(0,RS,do))*sstep(2,10,dd)
    corr[road_edge]=0
    y=y+corr; off=off+corr
pickle.dump(dict(y=y,base=base,off=off,d=dd,Wv=Wv,Hv=Hv,Dv=Dv,road_edge=road_edge,do=do),open('heights.pkl','wb'))
print('off range',off.min().round(2),off.max().round(2),'road edge verts',road_edge.sum(),'t',round(time.time()-t0,1))
