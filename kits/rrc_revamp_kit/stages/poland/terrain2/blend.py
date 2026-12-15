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
fn=np.cross(P3[tt[:,1]]-P3[tt[:,0]],P3[tt[:,2]]-P3[tt[:,0]])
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
import os
OUT=os.environ.get('POLAND_OUT','.')
GEO={'G':[],'O':[]}
meta={'ground':0,'soil':0,'verge':0}
def add(name,V,F,UV):
    m=trimesh.Trimesh(vertices=V,faces=F,process=False)
    m.visual=trimesh.visual.TextureVisuals(uv=UV)
    GEO['G' if name.startswith('Ground') else 'O'].append((name,m))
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
rb=shapely.segmentize(RU.boundary,5.0)
rings=list(rb.geoms) if hasattr(rb,'geoms') else [rb]
OFF=[-2.6,-0.3,1.2,2.8,5.0]
TV=36.0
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
        if o<0: h=tri_h(R,q)+0.08
        else: h=tri_h(GT,q)+0.11
        rows.append(np.stack([q[:,0],h,q[:,1]],1))
    Vr=np.stack(rows,1)  # n x 5 x 3
    ok=~np.isnan(Vr[:,:,1]).any(1)
    # split into runs of ok
    idx=np.where(ok)[0]
    if len(idx)<2: continue
    runs=np.split(idx,np.where(np.diff(idx)>1)[0]+1)
    for rn,run in enumerate(runs):
        for st in range(0,len(run)-1,80):
            sub=run[st:st+81]
            if len(sub)<2: continue
            m=len(sub); k=len(OFF)
            V=Vr[sub].reshape(-1,3)
            U=np.repeat(sl[sub][:,None]/TV,k,1); U-=math.floor(U.min())
            Vv=np.tile(np.interp(OFF,[OFF[0],OFF[-1]],[1.0,0.0])[None,:],(m,1))
            F=[]
            for i in range(m-1):
                for j in range(k-1):
                    a_=i*k+j;b_=(i+1)*k+j;c_=(i+1)*k+j+1;d_=i*k+j+1
                    F+=[(a_,b_,c_),(a_,c_,d_)]
            F=np.array(F)
            fnv=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])[:,1]
            F[fnv<0]=F[fnv<0][:,[0,2,1]]
            add(f'Blend_{ri}_{rn}_{st}',V,F,np.stack([U.reshape(-1),Vv.reshape(-1)],1)); meta['verge']+=1; nverge+=len(F)
print('blend strips',meta['verge'],'tris',nverge,'t',round(time.time()-t0,1))
items=GEO['O']
sc=trimesh.Scene()
for nm,m in items: sc.add_geometry(m,node_name=nm,geom_name=nm)
for nm,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=nm,geom_name=nm)
fn_=os.path.join(OUT,'blend_0.glb'); sc.export(fn_); print('blend glb',round(os.path.getsize(fn_)/1e6,2),'MB',len(items),'meshes')
