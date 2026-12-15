import numpy as np, pickle, shapely, trimesh, time, math, json
from scipy.spatial import cKDTree
from load import tris
t0=time.time()
M=pickle.load(open('tin.pkl','rb')); Hh=pickle.load(open('heights.pkl','rb')); Pp=pickle.load(open('params.pkl','rb'))
tv,tt,RU=M['tv'],M['tt'],M['RU']; y=Hh['y']; d=Hh['d']; Wv=Hh['Wv']; Hv=Hh['Hv']
P3=np.stack([tv[:,0],y,tv[:,1]],1)
# orient faces up
a,b,c=P3[tt[:,0]],P3[tt[:,1]],P3[tt[:,2]]
ny=np.cross(b-a,c-a)[:,1]
tt[ny<0]=tt[ny<0][:,[0,2,1]]
fn=np.cross(P3[tt[:,1]]-P3[tt[:,0]],P3[tt[:,2]]-P3[tt[:,0]])
print('faces down after orient',(fn[:,1]<=0).sum())
vn=np.zeros_like(P3)
for k in range(3): np.add.at(vn,tt[:,k],fn)
vn/=np.linalg.norm(vn,axis=1,keepdims=True)+1e-9
def sstep(e0,e1,x):
    t=np.clip((x-e0)/(e1-e0),0,1); return t*t*(3-2*t)
# ---------- chunk ground
ar=np.linalg.norm(np.cross(P3[tt[:,1]]-P3[tt[:,0]],P3[tt[:,2]]-P3[tt[:,0]]),axis=1)/2
print('drop degenerate',(ar<1e-3).sum()); tt=tt[ar>=1e-3]
cen=tv[tt].mean(1); dc=d[tt].mean(1)
near=dc<30
# fold tiny near chunks into 256 cells
k64=np.floor(cen/64).astype(int); kk=k64[:,0]*100000+k64[:,1]
u_,inv_,cnt_=np.unique(kk,return_inverse=True,return_counts=True)
near=near&(cnt_[inv_]>=40)
cs=np.where(near,64.0,256.0)
cx=np.floor(cen[:,0]/cs).astype(int); cz=np.floor(cen[:,1]/cs).astype(int)
key=np.char.add(np.char.add(np.where(near,'N','F'),cx.astype(str)),np.char.add('_',cz.astype(str)))
TG=90.0
scene=trimesh.Scene(); scene2=trimesh.Scene(); sceneO=trimesh.Scene()
meta={'ground':0,'soil':0,'verge':0}
def add(name,V,F,UV):
    m=trimesh.Trimesh(vertices=V,faces=F,process=False)
    m.visual=trimesh.visual.TextureVisuals(uv=UV)
    (((scene if hash(name)%2==0 else scene2) if name.startswith('Ground') else sceneO)).add_geometry(m,node_name=name,geom_name=name)
for kname in np.unique(key):
    sel=np.where(key==kname)[0]; F=tt[sel]
    vids,inv=np.unique(F,return_inverse=True)
    V=P3[vids]; UV=np.stack([V[:,0]/TG,V[:,2]/TG],1); UV-=np.floor(UV.min(0))
    add('Ground_'+kname,V,inv.reshape(-1,3),UV); meta['ground']+=1
print('ground chunks',meta['ground'],'t',round(time.time()-t0,1))
# ---------- soil overlay on bank faces
bp,nrm=Pp['bp'],Pp['nrm']
kd=cKDTree(bp)
# arc length per boundary sample (cumulative, reset where gap>2)
gap=np.r_[0,np.linalg.norm(np.diff(bp,axis=0),axis=1)]
seg=np.where(gap>2,0,gap); s=np.cumsum(seg)
_,ib=kd.query(tv)
TS=16.0
kb=Wv[:,0]*np.clip(Hv/3.0,0,1)
kk=sstep(0.12,0.55,kb)
v=np.clip(0.5+(d-2.9)/(2*2.6*kk+1e-3),0,1)
u=s[ib]/TS
band=(dc>0.25)&(dc<5.6)
ktri=kk[tt].mean(1)
selS=np.where(band&(ktri>0.12))[0]
lift=P3+vn*0.06
sx=np.floor(cen[selS,0]/128).astype(int); sz=np.floor(cen[selS,1]/128).astype(int)
skey=sx*100000+sz
for kname in np.unique(skey):
    sel=selS[skey==kname]; F=tt[sel]
    vids,inv=np.unique(F,return_inverse=True); inv=inv.reshape(-1,3)
    # duplicate verts per triangle to allow per-triangle u fix
    FV=F.reshape(-1); V=lift[FV]; UU=u[FV].reshape(-1,3).copy(); VV=v[FV].reshape(-1,3)
    span=UU.max(1)-UU.min(1); bad=span>1.5
    if bad.any():
        tg=np.c_[-nrm[ib[F[bad,0]],1],nrm[ib[F[bad,0]],0]]
        p0=tv[F[bad,0]]
        for k in range(3): UU[bad,k]=UU[bad,0]+((tv[F[bad,k]]-p0)*tg).sum(1)/TS
    UU-=np.floor(UU.min())
    UV=np.stack([UU.reshape(-1),VV.reshape(-1)],1)
    add(f'Soil_{kname}',V,np.arange(len(FV)).reshape(-1,3),UV); meta['soil']+=1
print('soil chunks',meta['soil'],'tris',len(selS),'t',round(time.time()-t0,1))
# ---------- verge strip along road edge (everywhere)
R=tris('road')
def tri_h(T,pts):
    polys=shapely.polygons(T[:,:,[0,2]]); tree=shapely.STRtree(polys)
    pi,ti=tree.query(shapely.points(pts),predicate='intersects')
    out=np.full(len(pts),np.nan)
    A=T[ti,0];B=T[ti,1];C=T[ti,2];p=pts[pi]
    v0=C[:,[0,2]]-A[:,[0,2]];v1=B[:,[0,2]]-A[:,[0,2]];v2=p-A[:,[0,2]]
    d00=(v0*v0).sum(1);d01=(v0*v1).sum(1);d11=(v1*v1).sum(1);d20=(v2*v0).sum(1);d21=(v2*v1).sum(1)
    den=d00*d11-d01*d01; den[den==0]=1e-9
    uu=(d11*d20-d01*d21)/den; vv=(d00*d21-d01*d20)/den
    out[pi]=A[:,1]+uu*(C[:,1]-A[:,1])+vv*(B[:,1]-A[:,1]); return out
GT=P3[tt]  # new ground tris
rb=shapely.segmentize(RU.boundary,2.0)
rings=list(rb.geoms) if hasattr(rb,'geoms') else [rb]
OFF=[-0.7,0.25,1.3]
TV=24.0
nverge=0
allV=[];allF=[];allUV=[];vk=[]
for ri,g in enumerate(rings):
    c=np.asarray(g.coords)
    if len(c)<3: continue
    tg=np.gradient(c,axis=0); tg/=np.linalg.norm(tg,axis=1,keepdims=True)+1e-9
    nr=np.stack([-tg[:,1],tg[:,0]],1)
    pr=c+nr*1.0
    flip=shapely.contains_xy(RU,pr[:,0],pr[:,1]); nr[flip]*=-1
    sl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))]
    rows=[]
    for o in OFF:
        q=c+nr*o
        if o<0: h=tri_h(R,q)+0.07
        else: h=tri_h(GT,q)+0.06
        rows.append(np.stack([q[:,0],h,q[:,1]],1))
    Vr=np.stack(rows,1)  # n x 5 x 3
    ok=~np.isnan(Vr[:,:,1]).any(1)
    # split into runs of ok
    idx=np.where(ok)[0]
    if len(idx)<2: continue
    runs=np.split(idx,np.where(np.diff(idx)>1)[0]+1)
    for rn,run in enumerate(runs):
        for st in range(0,len(run)-1,40):
            sub=run[st:st+41]
            if len(sub)<2: continue
            m=len(sub); k=len(OFF)
            V=Vr[sub].reshape(-1,3)
            U=np.repeat(sl[sub][:,None]/TV,k,1); U-=math.floor(U.min())
            Vv=np.tile(np.linspace(1,0,k)[None,:],(m,1))
            F=[]
            for i in range(m-1):
                for j in range(k-1):
                    a_=i*k+j;b_=(i+1)*k+j;c_=(i+1)*k+j+1;d_=i*k+j+1
                    F+=[(a_,b_,c_),(a_,c_,d_)]
            F=np.array(F)
            fnv=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])[:,1]
            F[fnv<0]=F[fnv<0][:,[0,2,1]]
            add(f'Verge_{ri}_{rn}_{st}',V,F,np.stack([U.reshape(-1),Vv.reshape(-1)],1)); meta['verge']+=1; nverge+=len(F)
print('verge strips',meta['verge'],'tris',nverge,'t',round(time.time()-t0,1))
# markers
for nm,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos)
    scene.add_geometry(bx.copy(),node_name=nm,geom_name=nm); scene2.add_geometry(bx.copy(),node_name=nm,geom_name=nm); sceneO.add_geometry(bx.copy(),node_name=nm,geom_name=nm)
scene.export('poland_ground_g2a.glb'); scene2.export('poland_ground_g2b.glb'); sceneO.export('poland_overlay_g2.glb')
import os
print('overlay MB',round(os.path.getsize('poland_overlay_g2.glb')/1e6,2),meta,'t',round(time.time()-t0,1))
