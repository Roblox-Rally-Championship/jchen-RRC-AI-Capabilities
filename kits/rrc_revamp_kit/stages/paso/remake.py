"""Paso FULL TERRAIN REMAKE (2026-12-06 pm, owner: 'replace the old terrain with an idea of what it was trying to go for,
then remake it with new mesh and hitboxes'). One continuous ground mesh replaces old ground, steep faces, near/mid fill,
skirt, patches, shell, gap fill and blend strips. Roads (Road, RoadPlain, ExtRoad) and far hills are kept.
 1. intent height on a 3-stud grid: top of the ORIGINAL ground triangles (all of tris.txt, roads excluded), else the near
    fill; median filtered (kills slabs, spikes, holes, lids)
 2. roads pinned: ground meets every road edge flush (0.2 under), never stands over a road
 3. relaxed: smoothing + slope limit (K) with a pull back to the intent, rim pinned to the far fill
 4. decimated (quadric, border kept) -> visible mesh; decimated harder -> collision mesh (ColMesh, invisible)
 5. textured by the nearest original ground key (grass / slate variants), grass in the fillAt zone
usage: python remake.py <tag> <terrain glb>"""
import sys, os, json, numpy as np, trimesh, pyfqmr
from trimesh.ray.ray_pyembree import RayMeshIntersector
from scipy import ndimage
from scipy.spatial import cKDTree
HERE=os.path.dirname(os.path.abspath(__file__)); KIT=os.path.abspath(os.path.join(HERE,'..','..')); sys.path.insert(0,KIT)
from rrk.load import read_dump
from rrk.common import write_glb, markers, normals
tag=sys.argv[1]; TERR=sys.argv[2]
S=3.0; K=1.2; VIS_T=int(sys.argv[3]) if len(sys.argv)>3 else 130000; COL_T=int(sys.argv[4]) if len(sys.argv)>4 else 45000
def mk(A): return RayMeshIntersector(trimesh.Trimesh(A.reshape(-1,3),np.arange(len(A)*3).reshape(-1,3),process=False))
def top(I,P,chunk=1500000):
    h=np.full(len(P),np.nan); t=np.full(len(P),-1)
    for i in range(0,len(P),chunk):
        p=P[i:i+chunk]; o=np.stack([p[:,0],np.full(len(p),3000.),p[:,1]],1)
        loc,ri,ti=I.intersects_location(o,np.tile([0,-1.,0],(len(p),1)),multiple_hits=False); h[i+ri]=loc[:,1]; t[i+ri]=ti
    return h,t
# --- sources
Kk,Tt=read_dump(os.path.join(HERE,'tris.txt')); Kk=np.array(Kk)
groundO=~np.char.startswith(Kk.astype(str),'R_') & ~np.array(['Pebble' in k for k in Kk])
TO=Tt[groundO]; KO=Kk[groundO]
s=trimesh.load(os.path.join(HERE,TERR),process=False)
lay={}
for node in s.graph.nodes_geometry:
    T,gn=s.graph[node]
    if gn.startswith(('Marker','Boulder')): continue
    L=''.join(ch for ch in gn.split('_')[0] if ch.isalpha())
    if '_b_' in gn: continue
    g=s.geometry[gn]; lay.setdefault(L,[]).append(trimesh.transform_points(g.vertices,T)[g.faces])
lay={k:np.concatenate(v) for k,v in lay.items()}
ROAD=np.concatenate([lay[k] for k in ('Road','RoadPlain','ExtRoad') if k in lay])
NEAR=np.concatenate([lay[k] for k in ('FillNear','FillMid') if k in lay])
IO=mk(TO); IR=mk(ROAD); IN=mk(NEAR); IF=mk(lay['FillFar'])
# --- grid over the near-fill footprint
fp=NEAR.reshape(-1,3); mn=fp[:,[0,2]].min(0)-6; mx=fp[:,[0,2]].max(0)+6
xs=np.arange(mn[0],mx[0],S); zs=np.arange(mn[1],mx[1],S); X,Z=np.meshgrid(xs,zs,indexing='ij'); P=np.stack([X.ravel(),Z.ravel()],1)
print('grid',X.shape,len(P))
ho,to=top(IO,P); hn,_=top(IN,P); hr,_=top(IR,P); hf,_=top(IF,P)
sh=X.shape; Ho,Hn,Hr,Hf=[a.reshape(sh) for a in (ho,hn,hr,hf)]
dom=~np.isnan(Ho)|~np.isnan(Hn)|~np.isnan(Hr)
from skimage.morphology import remove_small_holes
dom=ndimage.binary_closing(dom,iterations=2,border_value=0)|dom
dom=remove_small_holes(dom,area_threshold=400)   # rays that slip between source triangles leave single empty cells
print('domain cells',int(dom.sum()))
raw=np.where(~np.isnan(Ho),Ho,Hn)
# where neither old ground nor near fill (cracks), take far fill / road
raw=np.where(np.isnan(raw),np.where(~np.isnan(Hr),Hr,Hf),raw)
miss=np.isnan(raw)
if miss.any(): raw=raw[tuple(ndimage.distance_transform_edt(miss,return_distances=False,return_indices=True))]
med=ndimage.median_filter(raw,size=5)
onroad=~np.isnan(Hr)
dist,idx=ndimage.distance_transform_edt(~onroad,return_indices=True); dist*=S; Hrn=Hr[tuple(idx)]
pin_road=dist<=3.0
rim=dom&~ndimage.binary_erosion(dom,iterations=2)
rimv=np.where(~np.isnan(Hf),Hf,med)
Y=np.where(pin_road,np.where(onroad,Hrn-0.35,Hrn-0.2),med); Y=np.where(rim&~pin_road,rimv,Y)
fixed=pin_road|(rim&~pin_road)|~dom
w=np.clip((dist-3.0)/40.0,0,1)*0.12
for it in range(260):
    sm=ndimage.uniform_filter(Y,3,mode='nearest')
    Y=np.where(fixed,Y,sm*(1-w)+med*w)
    if it%4==0:
        mxv=ndimage.maximum_filter(Y,3,mode='nearest'); mnv=ndimage.minimum_filter(Y,3,mode='nearest')
        Y=np.where(fixed,Y,np.clip(Y,mxv-K*S*1.42,mnv+K*S*1.42))
    # no lip over a road edge, no cliff straight off it
    nr=(dist>3.0)&(dist<14.0)
    Y=np.where(nr,np.clip(Y,Hrn-1.0*(dist-3.0)-0.2,Hrn+0.6*(dist-3.0)-0.2),Y)
dist_in=ndimage.distance_transform_edt(dom)*S
print('relaxed; max |Y-med| far from road',float(np.nanpercentile(np.abs(Y-med)[dist>20],99)))
# --- mesh cells: domain minus the inside of roads (keep a 2-cell overlap under the road edge)
# 2026-12-06: ground is kept under every road (0.2 under it), so a crack between two road pieces never shows sky
ext_=ndimage.binary_dilation(dom,iterations=5)&~dom&~np.isnan(Hf)
Y=np.where(ext_,Hf-0.15,Y)
keep=dom|ext_
vid=-np.ones(sh,int); vid[keep]=np.arange(int(keep.sum())); V=np.stack([X[keep],Y[keep],Z[keep]],1)
a=vid[:-1,:-1]; b=vid[1:,:-1]; c=vid[:-1,1:]; d=vid[1:,1:]; ok=(a>=0)&(b>=0)&(c>=0)&(d>=0)
y00,y10,y01,y11=Y[:-1,:-1],Y[1:,:-1],Y[:-1,1:],Y[1:,1:]
diag=np.abs(y00-y11)<=np.abs(y10-y01)
A_,B_,C_,D_=a[ok],b[ok],c[ok],d[ok]; dg=diag[ok]
F=np.concatenate([np.stack([A_[dg],C_[dg],D_[dg]],1),np.stack([A_[dg],D_[dg],B_[dg]],1),np.stack([A_[~dg],C_[~dg],B_[~dg]],1),np.stack([B_[~dg],C_[~dg],D_[~dg]],1)])
print('dense mesh',len(V),'verts',len(F),'tris'); np.savez(f'/tmp/dense_{tag}.npz',V=V,F=F)
def decimate(V,F,target,border=True):
    m=pyfqmr.Simplify(); m.setMesh(V,F); m.simplify_mesh(target_count=target,aggressiveness=7,max_iterations=1500,preserve_border=border,verbose=0)
    v,f,_=m.getMesh(); return v,f
# 2026-12-06: under-road faces and off-road faces are simplified SEPARATELY, so the road edge is a kept border (no ground
# triangle can rise across a road edge), and the under-road part is painted as road (gaps in the road show road, not dirt)
vi0=np.clip(((V[:,0]-mn[0])/S).round().astype(int),0,sh[0]-1); vj0=np.clip(((V[:,2]-mn[1])/S).round().astype(int),0,sh[1]-1)
cF=V[F].mean(1); ci=np.clip(((cF[:,0]-mn[0])/S).astype(int),0,sh[0]-1); cj=np.clip(((cF[:,2]-mn[1])/S).astype(int),0,sh[1]-1)
fr=ndimage.binary_erosion(onroad,iterations=1)[ci,cj]   # strictly under the road: no road-textured teeth outside it
def sub(Fs):
    u=np.unique(Fs); rm=-np.ones(len(V),int); rm[u]=np.arange(len(u)); return V[u],rm[Fs]
Vr,Fr=sub(F[fr]); Vo,Fo=sub(F[~fr])
nr_t=max(2000,int(VIS_T*len(Fr)/len(F)))
Vr,Fr=decimate(Vr,Fr,nr_t); Vv,Fv=decimate(Vo,Fo,VIS_T-nr_t)
print('under-road faces',len(Fr),'off-road',len(Fv))
# collision: only within 180 studs of a road (the old ground never reached further), simplified harder
vi=np.clip(((V[:,0]-mn[0])/S).round().astype(int),0,sh[0]-1); vj=np.clip(((V[:,2]-mn[1])/S).round().astype(int),0,sh[1]-1)
nearv=dist[vi,vj]<180.0; Fn=F[nearv[F].all(1)]
u=np.unique(Fn); rm=-np.ones(len(V),int); rm[u]=np.arange(len(u))
Vc,Fc=decimate(V[u],rm[Fn],COL_T,border=False)
def up(V,F):
    n=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fl=n[:,1]<0; F=F.copy(); F[fl]=F[fl][:,[0,2,1]]; return F
Fv=up(Vv,Fv); Fc=up(Vc,Fc); Fr=up(Vr,Fr)
print('visible',len(Fv),'collision',len(Fc))
# --- texture key per visible face
meta=json.load(open(os.path.join(HERE,'meta_t11.json'))); keys=meta['keys']; kinv={v:k for k,v in keys.items()}
# texture variant per face = key of the ground that was visible there in the terrain build (keeps the #a-#d patch variety)
cen=Vv[Fv].mean(1)
KT=[];KI=[]
for node in s.graph.nodes_geometry:
    T,gn=s.graph[node]
    L=''.join(ch for ch in gn.split('_')[0] if ch.isalpha()); ix=gn.split('_')[0][len(L):]
    if L not in ('Ground','Steep','FillNear','FillMid','FillFar') or '_b_' in gn or ix=='': continue
    g=s.geometry[gn]; t=trimesh.transform_points(g.vertices,T)[g.faces]; KT.append(t); KI+= [ix]*len(t)
KT=np.concatenate(KT); KI=np.array(KI)
ht,ti=top(mk(KT),cen[:,[0,2]])
kidx=np.where(ti>=0,KI[np.maximum(ti,0)],'9')
grass=(cen[:,0]<900)&(cen[:,2]<-5150)
isg=np.char.startswith(np.array([keys[k] for k in kidx]),'G_Grass')
alt=np.where(np.arange(len(kidx))%2==0,'7','8')
kidx=np.where(grass&~isg,alt,kidx)
# base keys without a variant have no paint on this map: give them a variant
kidx=np.where(kidx=='0','7',np.where(kidx=='1','9',kidx))
meshes=[]
def add(name,V,F,uvscale):
    key=np.floor(V[F].mean(1)[:,[0,2]]/1000).astype(int)
    for kk in np.unique(key,axis=0):
        sel=(key[:,0]==kk[0])&(key[:,1]==kk[1]); f=F[sel]
        for pi,ff in enumerate(np.array_split(f,int(np.ceil(len(f)/18000)))):
            u=np.unique(ff); rm=-np.ones(len(V),int); rm[u]=np.arange(len(u)); vv=V[u]
            nm=f"{name}_{kk[0]}_{kk[1]}".replace('-','m')+(f"_p{pi}" if pi else "")
            meshes.append((nm,vv,normals(vv,rm[ff]),vv[:,[0,2]]/uvscale,np.ones((len(u),3)),rm[ff]))
for k in np.unique(kidx): add(f"Ground{k}",Vv,Fv[kidx==k],100.0)
add("ColMesh",Vc,Fc,100.0)
add("RoadUnder",Vr,Fr,60.0)
# kept layers from the terrain build: roads, far hills; far fill with everything under the new ground pushed down
def keepLayer(L,lower=False):
    for node in s.graph.nodes_geometry:
        T,gn=s.graph[node]
        if ''.join(ch for ch in gn.split('_')[0] if ch.isalpha())!=L or '_b_' in gn: continue
        g=s.geometry[gn]; v=trimesh.transform_points(g.vertices,T); f=np.asarray(g.faces)
        uv=np.asarray(g.visual.uv).copy(); uv[:,1]=1-uv[:,1]; nn=np.asarray(g.vertex_normals)
        if lower:
            i=np.clip(((v[:,0]-mn[0])/S).astype(int),0,sh[0]-1); j=np.clip(((v[:,2]-mn[1])/S).astype(int),0,sh[1]-1)
            din=dist_in[i,j]; ins=din>6.0; v=v.copy()
            lo=np.clip((din-6.0)/6.0,0,1)*3.0
            v[ins,1]=np.minimum(v[ins,1],Y[i[ins],j[ins]]-lo[ins])
            # drop a far-fill face only when its whole area lies inside the new ground (checked at 10 points), so a big face
            # spanning a notch of the new ground stays (no hole) and one lying over a valley inside it goes (no slab poking out)
            bw=np.array([[1/3,1/3,1/3],[.8,.1,.1],[.1,.8,.1],[.1,.1,.8],[.5,.5,0],[0,.5,.5],[.5,0,.5],[.6,.2,.2],[.2,.6,.2],[.2,.2,.6]])
            q=np.einsum('kj,fjd->fkd',bw,v[f]); qi=np.clip(((q[...,0]-mn[0])/S).astype(int),0,sh[0]-1); qj=np.clip(((q[...,2]-mn[1])/S).astype(int),0,sh[1]-1)
            full=(dist_in[qi,qj]>4.0).all(1); f=f[~full]
            if not len(f): continue
            u=np.unique(f); rm=-np.ones(len(v),int); rm[u]=np.arange(len(u)); v,nn,uv,f=v[u],nn[u],uv[u],rm[f]
        meshes.append((gn,v,nn,uv,np.ones((len(v),3)),f))
for L in ('Road','RoadPlain','ExtRoad','FarHills'): keepLayer(L)
keepLayer('FillFar',lower=True)
# split: ground+collision in one file, kept layers in another (upload limit 20 MB)
g1=[m for m in meshes if m[0].startswith(('Ground','ColMesh','RoadUnder'))]; g2=[m for m in meshes if not m[0].startswith(('Ground','ColMesh','RoadUnder'))]
markers(g1); markers(g2)
m1,s1=write_glb(os.path.join(HERE,f'remake_{tag}_ground.glb'),g1,'rrc paso remake ground')
m2,s2=write_glb(os.path.join(HERE,f'remake_{tag}_kept.glb'),g2,'rrc paso remake kept')
json.dump({'keys':keys},open(os.path.join(HERE,f'meta_remake_{tag}.json'),'w'))
np.savez(f'/tmp/remake_{tag}.npz',Y=Y,med=med,dom=dom,mn=mn,S=S)
print('ground file MB',round(s1/1e6,2),'kept file MB',round(s2/1e6,2),'parts',len(g1),len(g2))
