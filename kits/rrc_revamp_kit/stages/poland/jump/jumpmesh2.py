# Jump area remesh v2: one ground mesh + one road mesh over the jump parts, which stay as invisible hitboxes.
# Patch covers the jump blocks + 12 studs. Road surface outside the jump plates is left to the existing road mesh:
# patch vertices there sink 0.06 under the road, so the rutted road shows up to the plates and the patch never ends across the road.
import sys, glob, json, numpy as np, trimesh, triangle
from skimage import measure, morphology
from scipy import ndimage as nd
from shapely.geometry import LineString
exec(open('/home/claude/gapscan/scan.py').read().split("stage=sys.argv[1]")[0])
stage, dump, gl, boxes_json, out = sys.argv[1:6]; MARGIN=12.0; LINE=f'/home/claude/rk/stages/{stage}/line.json'
boxes=json.load(open(boxes_json))
def box_tris(b):
    p=np.array(b['pos']); R=np.array(b['rot']).reshape(3,3); s=np.array(b['size'])/2
    C=np.array([[x,y,z] for x in (-1,1) for y in (-1,1) for z in (-1,1)])*s@R.T+p
    f=[(0,1,3),(0,3,2),(4,6,7),(4,7,5),(0,4,5),(0,5,1),(2,3,7),(2,7,6),(0,2,6),(0,6,4),(1,5,7),(1,7,3)]
    return C[np.array(f)],C
BT=[box_tris(b) for b in boxes]; corners=np.concatenate([c for _,c in BT])
lo=corners[:,[0,2]].min(0)-MARGIN-2; hi=corners[:,[0,2]].max(0)+MARGIN+2
L=[l.split() for l in open(dump) if l.strip()]
RT=np.array([[float(v) for v in l[1:]] for l in L if not l[0].startswith('Grass')]).reshape(-1,3,3)
G=load_tris(sorted(glob.glob(gl)))
def inarea(T,pad=40):
    c=T[:,:,[0,2]]; return (c.max(1)>=lo-pad).all(1)&(c.min(1)<=hi+pad).all(1)
RT=RT[inarea(RT)]; G=G[inarea(G)]
plates=np.concatenate([t for (t,_),b in zip(BT,boxes) if b['mat']=='Pebble'])
gboxes=np.concatenate([t for (t,_),b in zip(BT,boxes) if b['mat']!='Pebble'])
def top(T,P):
    g=Grid(T,4.0); return g.query(P)
srcs={'road':RT,'ground':G,'plate':plates,'gbox':gboxes}
grids={k:Grid(v,4.0) for k,v in srcs.items()}
def heights(P):
    return {k:g.query(P) for k,g in grids.items()}
def envelope(h):
    A=np.vstack([h[k] for k in ('road','ground','plate','gbox')]); return np.nanmax(np.where(np.isnan(A),-np.inf,A),0)
RES=0.25; xs=np.arange(lo[0],hi[0],RES); zs=np.arange(lo[1],hi[1],RES); X,Z=np.meshgrid(xs,zs); P=np.c_[X.ravel(),Z.ravel()]
h=heights(P); E=envelope(h); E[~np.isfinite(E)]=np.nan
def m(a): return np.nan_to_num(a,nan=-1e9)
plate_top=(m(h['plate'])>=E-1e-4)&~np.isnan(h['plate'])
gbox_top=(m(h['gbox'])>=E-1e-4)&~np.isnan(h['gbox'])
roadc=~np.isnan(h['road'])
poke=roadc&gbox_top&((m(h['gbox'])-m(h['road']))>0.05)&((m(h['gbox'])-m(h['road']))<3.0)
shp=X.shape
region=nd.binary_dilation((plate_top|gbox_top).reshape(shp),iterations=int(MARGIN/RES))&~np.isnan(E).reshape(shp)
region=morphology.opening(region,morphology.disk(3)); lab,nl=nd.label(region)
if nl>1: sz=nd.sum(region,lab,range(1,nl+1)); region=lab==(1+int(np.argmax(sz)))
roadcls=(plate_top|poke).reshape(shp)&region                # drawn as road surface by the patch
sunk=roadc.reshape(shp)&~roadcls&region                     # existing road mesh shows here
# vertices: region outline (constraint), dense band (0.35) along every class boundary, 1.5-stud grid elsewhere, source vertices
pts=[];segs=[]
def addline(Pl,step):
    ls=LineString(Pl).simplify(0.08); n=max(2,int(np.ceil(ls.length/step))+1)
    Q=np.array([ls.interpolate(t,normalized=True).coords[0] for t in np.linspace(0,1,n)]); i0=len(pts); pts.extend(Q.tolist()); segs.extend([(i0+k,i0+k+1) for k in range(len(Q)-1)])
for c in measure.find_contours(np.pad(region,1).astype(float),0.5):
    if len(c)>=10: addline(np.c_[lo[0]+(c[:,1]-1)*RES,lo[1]+(c[:,0]-1)*RES],1.5)
inner=nd.binary_erosion(region,iterations=3)
edge=np.zeros(shp,bool)
for mk in (roadcls,sunk,gbox_top.reshape(shp)):
    edge|=nd.binary_dilation(mk,iterations=4)&nd.binary_dilation(~mk,iterations=4)
def grid(step,mask):
    gx,gz=np.meshgrid(np.arange(lo[0]+step/2,hi[0],step),np.arange(lo[1]+step/2,hi[1],step)); Q=np.c_[gx.ravel(),gz.ravel()]
    ii=np.clip(((Q-lo)/RES).astype(int),0,[shp[1]-1,shp[0]-1]); return Q[mask[ii[:,1],ii[:,0]]]
GP=np.vstack([grid(0.35,edge&inner),grid(1.5,inner)])
SV=np.concatenate([RT.reshape(-1,3),G.reshape(-1,3),corners])[:,[0,2]]; ii=np.clip(((SV-lo)/RES).astype(int),0,[shp[1]-1,shp[0]-1])
SV=SV[(SV>lo).all(1)&(SV<hi).all(1)]; ii=np.clip(((SV-lo)/RES).astype(int),0,[shp[1]-1,shp[0]-1]); SV=SV[inner[ii[:,1],ii[:,0]]]
allp=np.vstack([np.array(pts),GP,SV]); key=np.round(allp*1000).astype(np.int64)
_,first,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); inv=inv.ravel()
S=np.array([(inv[a],inv[b]) for a,b in segs if inv[a]!=inv[b]])
tri=triangle.triangulate({'vertices':allp[first],'segments':S},'p'); V=tri['vertices']; F=tri['triangles']
cen=V[F].mean(1); ci=np.clip(((cen-lo)/RES).astype(int),0,[shp[1]-1,shp[0]-1]); F=F[region[ci[:,1],ci[:,0]]]
hv=heights(V); Ev=envelope(hv); vi=np.clip(((V-lo)/RES).astype(int),0,[shp[1]-1,shp[0]-1])
vroad=roadcls[vi[:,1],vi[:,0]]; vsunk=sunk[vi[:,1],vi[:,0]]
Y=Ev+0.05
Y=np.where(vsunk&~vroad,np.nan_to_num(hv['road'],nan=Ev)-0.06,Y)
bad=~np.isfinite(Y); F=F[~bad[F].any(1)]
cen=V[F].mean(1); ci=np.clip(((cen-lo)/RES).astype(int),0,[shp[1]-1,shp[0]-1])
cc=roadcls[ci[:,1],ci[:,0]]; hid=sunk[ci[:,1],ci[:,0]]
V3=np.c_[V[:,0],Y,V[:,1]]
# error check on visible ground/road triangles
hc=V3[F][:,:,1].mean(1)-0.05; ht=envelope(heights(cen)); dev=np.abs(ht-hc)[~hid]; dev=dev[np.isfinite(dev)]
print(stage,'tris',len(F),'road',int(cc.sum()),'hidden-under-road',int(hid.sum()),'| visible interp error mean %.3f p95 %.3f p99 %.3f'%(dev.mean(),np.percentile(dev,95),np.percentile(dev,99)))
def mesh_for(mask,kind):
    f=F[mask].copy(); T=V3[f]; n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); fl=n[:,1]<0; f[fl]=f[fl][:,[0,2,1]]
    T=V3[f]; n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12
    Vs=T.reshape(-1,3); ff=np.arange(len(Vs)).reshape(-1,3)
    if kind=='road': UV=Vs[:,[0,2]]/34.0
    else:
        st=np.repeat(np.abs(n[:,1])<0.55,3); xa=np.repeat(np.abs(n[:,0])>np.abs(n[:,2]),3)
        UV=np.where(st[:,None],np.where(xa[:,None],np.c_[Vs[:,2],Vs[:,1]],np.c_[Vs[:,0],Vs[:,1]]),Vs[:,[0,2]])/90.0
    mm=trimesh.Trimesh(Vs,ff,process=False); mm.visual=trimesh.visual.TextureVisuals(uv=UV); return mm
sc=trimesh.Scene()
# grooves: same mapping as the kit's ruts_on_line (constant 16-stud rut half width around the smoothed racing line)
from scipy.spatial import cKDTree
_lj=json.load(open(LINE)); CL=np.array(_lj['centre'])[:,[0,2]]; LLx=np.array(_lj['line'])[:,[0,2]]
CS=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(CL,axis=0),axis=1))]); CT=np.gradient(CL,axis=0); CT/=np.maximum(np.linalg.norm(CT,axis=1),1e-9)[:,None]; CN=np.stack([-CT[:,1],CT[:,0]],1)
chw=float(_lj['hw'])
off=((LLx-CL)*CN).sum(1); ker=np.ones(61)/61
off=np.convolve(np.pad(off,30,mode='edge'),ker,mode='valid'); off=np.convolve(np.pad(off,30,mode='edge'),ker,mode='valid'); off=np.clip(off,-0.4*chw,0.4*chw)
def rut_mesh(mask):
    f=F[mask].copy(); T=V3[f]; n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); fl=n[:,1]<0; f[fl]=f[fl][:,[0,2,1]]
    T=V3[f]; Vs=T.reshape(-1,3); _,iC=cKDTree(CL).query(Vs[:,[0,2]]); dp=Vs[:,[0,2]]-CL[iC]
    lat=(dp*CN[iC]).sum(1); along=CS[iC]+(dp*CT[iC]).sum(1); uu=(lat-off[iC])/16.0
    UV=np.stack([0.5+0.5*np.clip(uu,-1,1),along/34.0],1)
    far=(np.abs(uu)>1.0).reshape(-1,3).any(1)
    # a triangle must not straddle a big jump in 'along' (nearest-centre switch) -> plain
    av=along.reshape(-1,3); far|=(av.max(1)-av.min(1))>20
    ff=np.arange(len(Vs)).reshape(-1,3)
    mr=trimesh.Trimesh(Vs,ff[~far],process=False); mr.visual=trimesh.visual.TextureVisuals(uv=UV)
    mp=trimesh.Trimesh(Vs,ff[far],process=False); mp.visual=trimesh.visual.TextureVisuals(uv=Vs[:,[0,2]]/34.0)
    print('jump road: rutted',int((~far).sum()),'plain',int(far.sum())); return mr,mp
mr,mp=rut_mesh(cc)
sc.add_geometry(mr,node_name='JumpRoad',geom_name='JumpRoad')
if len(mp.faces): sc.add_geometry(mp,node_name='JumpRoadPlain',geom_name='JumpRoadPlain')
sc.add_geometry(mesh_for(~cc,'ground'),node_name='JumpGround',geom_name='JumpGround')
for nm,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=nm,geom_name=nm)
sc.export(out); json.dump({'lo':lo.tolist(),'hi':hi.tolist()},open(out.replace('.glb','_area.json'),'w'))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
fig,ax=plt.subplots(1,2,figsize=(16,8))
ax[0].imshow(E.reshape(shp),origin='lower',extent=[lo[0],hi[0],lo[1],hi[1]],cmap='terrain')
for mk,c in ((region,'b'),(roadc.reshape(shp),'k'),(plate_top.reshape(shp),'r')): ax[0].contour(X,Z,mk,[0.5],colors=c,linewidths=0.6)
col=np.where(cc[:,None],[[0.8,0.7,0.5,1]],np.where(hid[:,None],[[0.85,0.85,0.85,1]],[[0.45,0.6,0.3,1]]))
ax[1].add_collection(PolyCollection(V[F],facecolors=col,edgecolors='k',linewidths=0.05)); ax[1].set_xlim(lo[0],hi[0]);ax[1].set_ylim(lo[1],hi[1]);ax[1].set_aspect('equal')
ax[1].set_title('tan = jump road, green = ground, grey = under existing road'); plt.savefig(out.replace('.glb','_preview.png'),dpi=70)
