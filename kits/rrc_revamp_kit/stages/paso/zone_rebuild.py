"""Paso zone rebuild (2026-12-06 pm, owner: 'this part needs to be cleaned up', tent opening, holes at the hairpin
(1540,-2140)). Inside a window every non-road triangle of terrain / skirt / shell / gap fill / blend that lies fully in the
window is dropped and replaced by ONE smooth height-field mesh: road edges pinned flush to the road, the window rim pinned
to the ground outside, the rest smoothed. Writes zone_<tag>.glb with the edited chunks (name suffix __t/__s/__h/__g/__b
= source) and the new mesh (FillNear<key>_Z<tag>_n), plus zone_<tag>.json (window, chunk list)."""
import sys, os, json, numpy as np, trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
from scipy import ndimage
from scipy.spatial import cKDTree
HERE=os.path.dirname(os.path.abspath(__file__)); KIT=os.path.abspath(os.path.join(HERE,'..','..')); sys.path.insert(0,KIT)
from rrk.common import write_glb, markers, normals
tag=sys.argv[1]
WINS=[[float(v) for v in w.split(',')] for w in sys.argv[2].split(';')]
SRC=[('paso_t7.glb','t'),('skirt_s7.glb','s'),('shell_h3.glb','h'),('gapfill_g4.glb','g'),('blend/paso_blend_b5.glb','b')]
ROADL=('Road','RoadPlain','ExtRoad')
def inside(P):
    r=np.zeros(P.shape[:-1],bool)
    for X0,X1,Z0,Z1 in WINS: r|=(P[...,0]>X0)&(P[...,0]<X1)&(P[...,2]>Z0)&(P[...,2]<Z1)
    return r
def inwin(P,w): X0,X1,Z0,Z1=w; return (P[...,0]>X0)&(P[...,0]<X1)&(P[...,2]>Z0)&(P[...,2]<Z1)
chunks=[]; ground=[]; road=[]
for f,sx in SRC:
    s=trimesh.load(os.path.join(HERE,f),process=False)
    for node in s.graph.nodes_geometry:
        T,gn=s.graph[node]
        if gn.startswith('Marker'): continue
        g=s.geometry[gn]; P=trimesh.transform_points(g.vertices,T); F=np.asarray(g.faces)
        t=P[F]
        if sx!='b' and not gn.startswith('Boulder') and '_b_' not in gn:
            (road if gn.startswith(ROADL) else ground).append(t)
        if gn.startswith(ROADL) or gn.startswith('Boulder'): continue
        full=np.zeros(len(t),bool)
        for w_ in WINS: full|=inwin(t,w_).all(1)|(inwin(t.mean(1),w_)&(t[:,:,1].max(1)-t[:,:,1].min(1)>3.0))
        if not full.any(): continue
        UV=np.asarray(g.visual.uv).copy() if hasattr(g.visual,'uv') and g.visual.uv is not None else np.zeros((len(P),2)); UV[:,1]=1-UV[:,1]
        Nn=np.asarray(g.vertex_normals).copy()
        keep=~full
        chunks.append(dict(name=gn,src=sx,P=P,N=Nn,UV=UV,F=F[keep],dropped=int(full.sum()),kept=int(keep.sum())))
G=np.concatenate(ground); R=np.concatenate(road)
IG=RayMeshIntersector(trimesh.Trimesh(G.reshape(-1,3),np.arange(len(G)*3).reshape(-1,3),process=False))
IR=RayMeshIntersector(trimesh.Trimesh(R.reshape(-1,3),np.arange(len(R)*3).reshape(-1,3),process=False))
def field(X0,X1,Z0,Z1):
    S=2.0; xs=np.arange(X0,X1+S/2,S); zs=np.arange(Z0,Z1+S/2,S); X,Z=np.meshgrid(xs,zs,indexing='ij'); P=np.stack([X.ravel(),Z.ravel()],1)
    def top(I,P):
        o=np.stack([P[:,0],np.full(len(P),3000.),P[:,1]],1); loc,ri,ti=I.intersects_location(o,np.tile([0,-1.,0],(len(P),1)),multiple_hits=False)
        h=np.full(len(P),np.nan); h[ri]=loc[:,1]; return h
    Hg=top(IG,P).reshape(X.shape); Hr=top(IR,P).reshape(X.shape)
    onroad=~np.isnan(Hr)
    # road distance and road height carried outwards
    dist,idx=ndimage.distance_transform_edt(~onroad,return_indices=True); dist*=S
    Hroad_near=Hr[tuple(idx)]
    # raw ground, holes filled from nearest, spikes/walls removed with a median, then smoothed
    H=Hg.copy(); miss=np.isnan(H)
    if miss.any(): H=H[tuple(ndimage.distance_transform_edt(miss,return_distances=False,return_indices=True))]
    H=ndimage.median_filter(H,size=7)
    rim=np.zeros(X.shape,bool); rim[:3,:]=rim[-3:,:]=rim[:,:3]=rim[:,-3:]=True
    pin_road=(dist<=2.5)                                 # under the road and a 2.5-stud lip: flush with the road edge
    Y=np.where(pin_road,Hroad_near-0.2,H)
    rimv=Hg.copy(); rimv=np.where(np.isnan(rimv),H,rimv)-0.12
    Y=np.where(rim,rimv,Y)
    fixed=pin_road|rim
    for it in range(400):
        sm=ndimage.uniform_filter(Y,3,mode='nearest')
        # keep the general shape: free cells relax towards the smoothed raw ground, more strongly far from the road
        w=np.clip((dist-2.5)/30.0,0,1)*0.15
        Y=np.where(fixed,Y,sm*(1-w)+H*w)
    # slope limit (no walls, no pits): free cells may not rise or fall faster than K per stud from a neighbour
    K=1.2
    for it in range(60):
        mx=ndimage.maximum_filter(Y,3,mode='nearest'); mn=ndimage.minimum_filter(Y,3,mode='nearest')
        Yn=np.clip(Y,mx-K*S*1.42,mn+K*S*1.42); Y=np.where(fixed,Y,Yn)
        Y=np.where(fixed,Y,ndimage.uniform_filter(Y,3,mode='nearest')*0.5+Y*0.5)
    # never stand above the road surface right beside it (no lips), and keep below the outside ground at the rim
    near=(dist>2.5)&(dist<10)
    Y=np.where(near,np.minimum(Y,Hroad_near+0.6*(dist-2.5)),Y)
    # mesh: drop cells wholly under the road (road mesh covers them), keep a 1-cell overlap
    cellroad=ndimage.binary_erosion(onroad,iterations=2)
    keepv=~cellroad
    vid=-np.ones(X.shape,int); vid[keepv]=np.arange(int(keepv.sum())); V=np.stack([X[keepv],Y[keepv],Z[keepv]],1)
    F=[]
    for i in range(X.shape[0]-1):
        for j in range(X.shape[1]-1):
            a,b,c,d=vid[i,j],vid[i+1,j],vid[i,j+1],vid[i+1,j+1]
            if min(a,b,c,d)<0: continue
            if abs(Y[i,j]-Y[i+1,j+1])<=abs(Y[i+1,j]-Y[i,j+1]): F+=[[a,c,d],[a,d,b]]
            else: F+=[[a,c,b],[b,c,d]]
    F=np.array(F); n=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fl=n[:,1]<0; F[fl]=F[fl][:,[0,2,1]]
    return V,F
VS=[];FS=[];off=0
for w_ in WINS:
    V_,F_=field(*w_); VS.append(V_); FS.append(F_+off); off+=len(V_)
V=np.concatenate(VS); F=np.concatenate(FS)
meta=json.load(open(os.path.join(HERE,'meta_t7.json'))); keys=meta['keys']
rock=[k for k,v in keys.items() if 'Slate' in v or 'Grass' not in v]; kidx=rock[0] if rock else list(keys)[0]
meshes=[]
for c in chunks:
    if len(c['F'])==0: continue
    u=np.unique(c['F']); rm=-np.ones(len(c['P']),int); rm[u]=np.arange(len(u))
    meshes.append((c['name']+'__'+c['src'],c['P'][u],c['N'][u],c['UV'][u],np.ones((len(u),3)),rm[c['F']]))
NV=normals(V,F)
# split the new mesh in 2 parts so no single mesh is too big
cen=V[F].mean(1); key=np.floor(cen[:,[0,2]]/1000).astype(int); ks=[tuple(k) for k in np.unique(key,axis=0)]
for k,kk in enumerate(ks):
    sel=(key[:,0]==kk[0])&(key[:,1]==kk[1])
    f=F[sel]; u=np.unique(f); rm=-np.ones(len(V),int); rm[u]=np.arange(len(u))
    meshes.append((f'FillNear{kidx}_Z{tag}_{k}__z',V[u],NV[u],V[u][:,[0,2]]/90.0,np.ones((len(u),3)),rm[f]))
markers(meshes)
write_glb(os.path.join(HERE,f'zone_{tag}.glb'),meshes,'rrc paso zone')
info=dict(windows=WINS,key_index=kidx,key=keys[kidx],chunks=[dict(name=c['name'],src=c['src'],dropped=c['dropped'],kept=c['kept']) for c in chunks],new_tris=int(len(F)))
json.dump(info,open(os.path.join(HERE,f'zone_{tag}.json'),'w'),indent=1)
print('chunks edited',len(chunks),'dropped',sum(c['dropped'] for c in chunks),'emptied',sum(1 for c in chunks if c['kept']==0),'new tris',len(F),'key',kidx,keys[kidx])

