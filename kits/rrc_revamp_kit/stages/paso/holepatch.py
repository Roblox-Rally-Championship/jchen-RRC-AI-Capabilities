import numpy as np, trimesh, sys, os, json
from trimesh.ray.ray_pyembree import RayMeshIntersector
from scipy import ndimage
sys.path.insert(0,'/root/kit'); from rrk.common import write_glb, markers, normals
P='/root/kit/stages/paso/'
A=[]
for f in [P+'remake_r12_ground.glb',P+'remake_r12_kept.glb']:
    s=trimesh.load(f,process=False)
    for node in s.graph.nodes_geometry:
        T,gn=s.graph[node]
        if gn.startswith(('Boulder','Marker','ColMesh')) or '_b_' in gn: continue
        g=s.geometry[gn]; A.append(trimesh.transform_points(g.vertices,T)[g.faces])
A=np.concatenate(A); I=RayMeshIntersector(trimesh.Trimesh(A.reshape(-1,3),np.arange(len(A)*3).reshape(-1,3),process=False))
lo=A.reshape(-1,3)[:,[0,2]].min(0); hi=A.reshape(-1,3)[:,[0,2]].max(0); st=1.5
xs=np.arange(lo[0],hi[0],st); zs=np.arange(lo[1],hi[1],st)
X,Z=np.meshgrid(xs,zs,indexing='ij'); Pp=np.stack([X.ravel(),Z.ravel()],1)
h=np.full(len(Pp),np.nan)
for i in range(0,len(Pp),2000000):
    p=Pp[i:i+2000000]; o=np.stack([p[:,0],np.full(len(p),5000.),p[:,1]],1)
    loc,ri,ti=I.intersects_location(o,np.tile([0,-1.,0],(len(p),1)),multiple_hits=False); h[i+ri]=loc[:,1]
H=h.reshape(X.shape); miss=np.isnan(H)
lab,n=ndimage.label(miss); border=np.unique(np.r_[lab[0],lab[-1],lab[:,0],lab[:,-1]])
hole=miss&~np.isin(lab,border)
# cliff gaps: a drop of more than 5 studs between neighbouring samples (open vertical step)
Hn=np.where(miss,-1e9,H)
d=np.zeros_like(H,bool)
for ax in (0,1):
    for sft in (1,-1):
        nb=np.roll(Hn,sft,ax); dd=(Hn-nb>5)&(nb>-1e8)&~miss
        d|=np.roll(dd,-sft,ax)&False|dd
print('hole cells',int(hole.sum()),'cliff-top cells',int(d.sum()))
np.save('/tmp/cliff.npy',np.argwhere(d)); 
del Hn,d
objs=ndimage.find_objects(ndimage.label(hole)[0])
Vs=[];Fs=[];off=0
for sl in objs:
    i0=max(sl[0].start-6,0); i1=min(sl[0].stop+6,H.shape[0]); j0=max(sl[1].start-6,0); j1=min(sl[1].stop+6,H.shape[1])
    hh=hole[i0:i1,j0:j1]; mm=miss[i0:i1,j0:j1]; HH=H[i0:i1,j0:j1]
    idx=ndimage.distance_transform_edt(mm,return_distances=False,return_indices=True); Hf=HH[tuple(idx)]; Hs=Hf.copy()
    for _ in range(40):
        sm=ndimage.uniform_filter(Hs,3,mode='nearest'); Hs=np.where(hh,sm,Hf)
    Hs=Hs-0.3
    area=ndimage.binary_dilation(hh,iterations=3); keep=ndimage.binary_dilation(area,iterations=1)
    vid=-np.ones(hh.shape,int); vid[keep]=np.arange(int(keep.sum()))+off
    Vs.append(np.stack([X[i0:i1,j0:j1][keep],Hs[keep],Z[i0:i1,j0:j1][keep]],1)); off+=int(keep.sum())
    a=vid[:-1,:-1]; b=vid[1:,:-1]; c=vid[:-1,1:]; e=vid[1:,1:]
    ok=(a>=0)&(b>=0)&(c>=0)&(e>=0)&area[:-1,:-1]
    Fs.append(np.concatenate([np.stack([a[ok],c[ok],e[ok]],1),np.stack([a[ok],e[ok],b[ok]],1)]))
V=np.concatenate(Vs); F=np.concatenate(Fs)
nrm=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fl=nrm[:,1]<0; F[fl]=F[fl][:,[0,2,1]]
u=np.unique(F); rm=-np.ones(len(V),int); rm[u]=np.arange(len(u)); V=V[u]; F=rm[F]
print('patch',len(V),'verts',len(F),'tris')
cen=V[F].mean(1); grass=(cen[:,0]<900)&(cen[:,2]<-5150)
meshes=[]
for name,sel in (('Ground9',~grass),('Ground7',grass)):
    f=F[sel]
    if not len(f): continue
    key=np.floor(V[f].mean(1)[:,[0,2]]/1000).astype(int)
    for kk in np.unique(key,axis=0):
        ff=f[(key[:,0]==kk[0])&(key[:,1]==kk[1])]; uu=np.unique(ff); r2=-np.ones(len(V),int); r2[uu]=np.arange(len(uu)); vv=V[uu]
        meshes.append((f"{name}_hole_{kk[0]}_{kk[1]}".replace('-','m'),vv,normals(vv,r2[ff]),vv[:,[0,2]]/100.0,np.ones((len(uu),3)),r2[ff]))
markers(meshes)
m,sz=write_glb(P+'holepatch_h1.glb',meshes,'rrc paso hole patch')
print('parts',len(meshes),'MB',sz/1e6)
json.dump(m if isinstance(m,dict) else {},open(P+'meta_holepatch_h1.json','w'),default=str)
