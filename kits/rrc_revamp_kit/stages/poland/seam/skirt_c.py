import sys, glob, os, numpy as np, trimesh
exec(open('scan.py').read().split("stage=sys.argv[1]")[0])   # load_tris + Grid
stage,road,gl,out=sys.argv[1:5]
R=load_tris([road]); G=load_tris(sorted(glob.glob(gl))); gr=Grid(R); gg=Grid(G)
E=np.concatenate([R[:,[0,1]],R[:,[1,2]],R[:,[2,0]]]); k=np.round(E[:,:,[0,2]]*20).astype(np.int64)
sw=(k[:,0,0]>k[:,1,0])|((k[:,0,0]==k[:,1,0])&(k[:,0,1]>k[:,1,1]))
ck=np.where(sw[:,None],np.concatenate([k[:,1],k[:,0]],1),np.concatenate([k[:,0],k[:,1]],1))
_,inv,cnt=np.unique(ck,axis=0,return_inverse=True,return_counts=True); bnd=E[cnt[inv.ravel()]==1]
# keep real outline edges: midpoint 1.6 out on one side only is off the road
a,b=bnd[:,0],bnd[:,1]; d=(b-a)[:,[0,2]]; L=np.linalg.norm(d,axis=1); ok=L>0.05; a,b,d,L=a[ok],b[ok],d[ok],L[ok]
t=d/L[:,None]; N=np.stack([-t[:,1],t[:,0]],1); m=((a+b)/2)[:,[0,2]]
ra=np.isnan(gr.query(m+N*1.6)); rb=np.isnan(gr.query(m-N*1.6)); real=ra^rb
N=np.where(ra[:,None],N,-N)[real]; a,b,L,t=a[real],b[real],L[real],t[real]
print(stage,'outline edges',len(a),'length',int(L.sum()))
# subdivide each edge into pieces of <= 4 studs; build 3 rows of vertices per station
n=np.maximum(1,np.ceil(L/4.0).astype(int)); ns=n+1
ei=np.repeat(np.arange(len(a)),ns); f=(np.arange(ns.sum())-np.repeat(np.cumsum(ns)-ns,ns))/np.repeat(n,ns)
P=a[ei]+(b[ei]-a[ei])*f[:,None]; Nn=N[ei]; xz=P[:,[0,2]]
h_in=gr.query(xz-Nn*0.35); h_in=np.where(np.isnan(h_in),P[:,1],h_in)-0.03
h_out=np.full(len(P),np.nan); d_out=np.full(len(P),2.0)
for dd in (2.0,1.0,0.5,0.25):          # nearest offset with ground wins (loop from far to near)
    g=gg.query(xz+Nn*dd); okk=~np.isnan(g); h_out[okk]=g[okk]-0.05; d_out[okk]=dd
nog=np.isnan(h_out); h_out[nog]=P[nog,1]-0.5
# concave corners (junction islands, hairpin tips): if the outer point lies over road again, collapse the outer row onto
# the edge so the skirt never paints ground texture over the road surface
onroad=~np.isnan(gr.query(xz+Nn*d_out[:,None])) | ~np.isnan(gr.query(xz+Nn*(d_out[:,None]*0.5)))
d_out[onroad]=0.0; h_out[onroad]=P[onroad,1]-0.02
print('collapsed at concave corners',int(onroad.sum()))
V0=np.c_[xz[:,0]-Nn[:,0]*0.35,h_in,xz[:,1]-Nn[:,1]*0.35]
V1=np.c_[xz[:,0],P[:,1]-0.02,xz[:,1]]
V2=np.c_[xz[:,0]+Nn[:,0]*d_out,h_out,xz[:,1]+Nn[:,1]*d_out]
print('stations',len(P),'no ground within 2 studs',int(nog.sum()),'out offset mix',{dd:int((d_out==dd).sum()) for dd in (0.25,0.5,1.0,2.0)})
# faces: for each edge, consecutive stations j,j+1
st0=np.repeat(np.cumsum(ns)-ns,n)+ (np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n))
F=[]
for (A,B) in ((0,1),(1,2)):
    F.append(np.stack([st0*3+A,(st0+1)*3+A,(st0+1)*3+B],1)); F.append(np.stack([st0*3+A,(st0+1)*3+B,st0*3+B],1))
F=np.concatenate(F); V=np.stack([V0,V1,V2],1).reshape(-1,3)
# orient: face normal should point up and towards the road (viewer side)
c=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fN=np.repeat(Nn,0) if False else None
tri_st=np.concatenate([st0,st0,st0,st0]); want=np.c_[-Nn[tri_st][:,0]*0.6,np.ones(len(F)),-Nn[tri_st][:,1]*0.6]
flip=(c*want).sum(1)<0; F[flip]=F[flip][:,[0,2,1]]
area=np.linalg.norm(c,axis=1)/2; F=F[area>1e-4]
# never paint over the road: drop faces that sit above the road surface (sampled at centroid + 3 edge midpoints)
bad=np.zeros(len(F),bool)
for w in ([1/3,1/3,1/3],[0.5,0.5,0],[0,0.5,0.5],[0.5,0,0.5]):
    q=(V[F]*np.array(w)[None,:,None]).sum(1); hr=gr.query(q[:,[0,2]]); bad|=(~np.isnan(hr))&(q[:,1]>hr+0.005)
F=F[~bad]; print('faces above road dropped',int(bad.sum()))
# UV: world-ish (ground scan tile 40 studs), mixing y so walls don't smear
UV=np.c_[(V[:,0]+0.5*V[:,1])/90.0,(V[:,2]+0.5*V[:,1])/90.0]   # ground scan tiles every 90 studs (export.py TG)
# chunk by 1200-stud cells, export GLB with markers
cen=V[F].mean(1); key=np.floor(cen[:,[0,2]]/1200).astype(int); uk,ki=np.unique(key,axis=0,return_inverse=True)
sc=trimesh.Scene()
for i in range(len(uk)):
    ff=F[ki.ravel()==i]; vi,newf=np.unique(ff,return_inverse=True)
    m=trimesh.Trimesh(V[vi],newf.reshape(-1,3),process=False); m.visual=trimesh.visual.TextureVisuals(uv=UV[vi])
    nm=f'Seam_{i}'; sc.add_geometry(m,node_name=nm,geom_name=nm)
for nm,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=nm,geom_name=nm)
sc.export(out); print('tris',len(F),'meshes',len(uk),'MB',round(os.path.getsize(out)/1e6,2))
# keep skirt triangles for the re-scan
np.save(out.replace('.glb','_tris.npy'),V[F])
