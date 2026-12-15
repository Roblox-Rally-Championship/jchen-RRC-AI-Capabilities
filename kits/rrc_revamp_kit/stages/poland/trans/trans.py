# gravel <-> paving transition strip: gravel spills over the paving edge with a ragged fade (same texture as the road-edge blend)
import sys, os, numpy as np, trimesh
exec(open('/home/claude/gapscan/scan.py').read().split("stage=sys.argv[1]")[0])
stage, road, out = sys.argv[1:4]
sc=trimesh.load(road,force='scene'); TT=[];RR=[]
for node in sc.graph.nodes_geometry:
    M,gn=sc.graph[node]; g=sc.geometry[gn]; T=trimesh.transform_points(g.vertices,M)[g.faces]
    if node.startswith('Tarmac'): TT.append(T)
    elif node.startswith('Road'): RR.append(T)
T=np.concatenate(TT); R=np.concatenate(RR); gt=Grid(T,4.0); grv=Grid(R,4.0)
E=np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]); k=np.round(E[:,:,[0,2]]*20).astype(np.int64)
sw=(k[:,0,0]>k[:,1,0])|((k[:,0,0]==k[:,1,0])&(k[:,0,1]>k[:,1,1]))
ck=np.where(sw[:,None],np.concatenate([k[:,1],k[:,0]],1),np.concatenate([k[:,0],k[:,1]],1))
_,inv,cnt=np.unique(ck,axis=0,return_inverse=True,return_counts=True); b=E[cnt[inv.ravel()]==1]
a0,a1=b[:,0],b[:,1]; d=(a1-a0)[:,[0,2]]; L=np.linalg.norm(d,axis=1); ok=L>0.05; a0,a1,d,L=a0[ok],a1[ok],d[ok],L[ok]
t=d/L[:,None]; N=np.stack([-t[:,1],t[:,0]],1); m=((a0+a1)/2)[:,[0,2]]
ta=~np.isnan(gt.query(m+N*0.8)); tb=~np.isnan(gt.query(m-N*0.8))
ga=~np.isnan(grv.query(m+N*0.8)); gb=~np.isnan(grv.query(m-N*0.8))
# real paving/gravel boundary: paving on one side, gravel on the other
keep=(ta&~tb&gb)|(tb&~ta&ga); N=np.where(ta[:,None],N,-N)   # N points into paving
a0,a1,L,N=a0[keep],a1[keep],L[keep],N[keep]
print(stage,'boundary edges',len(a0),'length',round(L.sum(),1))
D=np.array([-2.5,-1.0,0.0,1.2,2.5,4.0])
n=np.maximum(1,np.ceil(L/2.0).astype(int)); ns=n+1
ei=np.repeat(np.arange(len(a0)),ns); f=(np.arange(ns.sum())-np.repeat(np.cumsum(ns)-ns,ns))/np.repeat(n,ns)
P=a0[ei]+(a1[ei]-a0[ei])*f[:,None]; Nn=N[ei]; along=np.repeat(np.cumsum(L)-L,ns)+f*np.repeat(L,ns)
rows=[]
for dd in D:
    q=P[:,[0,2]]+Nn*dd; h1=gt.query(q); h2=grv.query(q); h=np.fmax(h1,h2); h=np.where(np.isnan(h),P[:,1],h)
    rows.append(np.c_[q[:,0],h+0.07,q[:,1]])
V=np.stack(rows,1).reshape(-1,3); K=len(D)
tt=0.40+D*0.073; UVr=np.stack([np.repeat(along[:,None]/36.0,K,1),np.repeat((1-tt)[None,:],len(P),0)],2).reshape(-1,2)
st0=np.repeat(np.cumsum(ns)-ns,n)+(np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n))
F=[]
for j in range(K-1):
    F.append(np.stack([st0*K+j,(st0+1)*K+j,(st0+1)*K+j+1],1)); F.append(np.stack([st0*K+j,(st0+1)*K+j+1,st0*K+j+1],1))
F=np.concatenate(F); c=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fl=c[:,1]<0; F[fl]=F[fl][:,[0,2,1]]
F=F[np.linalg.norm(c,axis=1)>1e-4]
cen=V[F].mean(1); key=np.floor(cen[:,[0,2]]/1200).astype(int); uk,ki=np.unique(key,axis=0,return_inverse=True)
s=trimesh.Scene()
for i in range(len(uk)):
    ff=F[ki.ravel()==i]; vi,nf=np.unique(ff,return_inverse=True); mm=trimesh.Trimesh(V[vi],nf.reshape(-1,3),process=False); mm.visual=trimesh.visual.TextureVisuals(uv=UVr[vi])
    s.add_geometry(mm,node_name=f'Trans_{i}',geom_name=f'Trans_{i}')
for nm,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); s.add_geometry(bx,node_name=nm,geom_name=nm)
s.export(out); print('tris',len(F),'meshes',len(uk))
