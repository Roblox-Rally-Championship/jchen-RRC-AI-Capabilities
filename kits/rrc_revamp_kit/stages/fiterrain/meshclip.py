# Clip old kit visual meshes (FillMid / FillFar / FarHills) at the road: faces on the road are cut away (the road mesh
# draws there), faces partly on it are re-triangulated off the road. UVs are interpolated from the original face.
import numpy as np, shapely, trimesh, sys, re
from roadh import RoadH, under_road
st=sys.argv[1]; D=st+'/'
L=lambda f: np.loadtxt(D+f,delimiter=',').reshape(-1,3,3)
E=L('ext_tris.txt'); R=L('road_tris.txt')
P=shapely.polygons(np.concatenate([E,R])[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]
RD=shapely.union_all(shapely.buffer(P,0.03)); shapely.prepare(RD)
rh=RoadH(np.concatenate([E,R]))
meshes={}; cur=None
for line in open(D+'meshdump.txt'):
    line=line.strip()
    if not line: continue
    if line[0]=='#': cur=line[1:]; meshes[cur]=[]; continue
    meshes[cur].append([float(x) for x in line.split(',')])
out=[]; changed=0; tot_cut=0
for k,rows in meshes.items():
    A=np.array(rows).reshape(-1,3,5)
    if len(A)==0: continue
    FP=shapely.polygons(A[:,:,[0,2]])
    good=shapely.area(FP)>1e-6
    inter=np.zeros(len(A),bool)
    tr=shapely.STRtree(FP); q=tr.query(RD,predicate='intersects'); q=np.unique(q[1] if q.ndim==2 else q)
    if len(q):
        ia=shapely.area(shapely.intersection(FP[q],RD)); inter[q[ia>0.05]]=True
    # only faces that are actually above or near the road surface matter, but cutting the footprint is safe:
    # the road mesh covers it
    if not inter.any(): continue
    changed+=1; tot_cut+=inter.sum()
    keep=A[~inter & good]; new=[]
    for t in A[inter & good]:
        g=FP[np.where((A==t).all((1,2)))[0][0]].difference(RD)
        if g.is_empty or g.area<0.05: continue
        p0,p1,p2=t[:,[0,2]]
        M=np.array([[p1[0]-p0[0],p2[0]-p0[0]],[p1[1]-p0[1],p2[1]-p0[1]]])
        if abs(np.linalg.det(M))<1e-9: continue
        Mi=np.linalg.inv(M)
        for p in shapely.constrained_delaunay_triangles(g).geoms:
            c=np.asarray(p.exterior.coords)[:3]
            if shapely.area(p)<0.02: continue
            bc=(c-p0)@Mi.T; w=np.stack([1-bc.sum(1),bc[:,0],bc[:,1]],1)
            v=w@t   # interpolates x,y,z,u,v
            v[:,0]=c[:,0]; v[:,2]=c[:,1]
            new.append(v)
        gi=FP[np.where((A==t).all((1,2)))[0][0]].intersection(RD)
        def py(c,t=t,Mi=Mi,p0=p0):
            bc=(c-p0)@Mi.T; w=np.stack([1-bc.sum(1),bc[:,0],bc[:,1]],1); return (w@t)[:,1]
        for c,y in under_road(gi,py,rh):
            bc=(c-p0)@Mi.T; w=np.stack([1-bc.sum(1),bc[:,0],bc[:,1]],1); v=w@t
            v[:,0]=c[:,0]; v[:,2]=c[:,1]; v[:,1]=y; new.append(v)
    A2=np.concatenate([keep,np.array(new).reshape(-1,3,5)]) if new else keep
    out.append((k,A2))
print(st,'meshes changed',changed,'faces cut',tot_cut)
sc=trimesh.Scene(); files=[]; size=0; fi=0
def flush():
    global sc,size,fi
    for mn,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
        bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=mn,geom_name=mn)
    fn=D+f'meshclip_{fi}.glb'; sc.export(fn); files.append(fn); fi+=1; sc=trimesh.Scene(); size=0
for k,A2 in out:
    V=A2[:,:,:3].reshape(-1,3); UV=A2[:,:,3:].reshape(-1,2); F=np.arange(len(V)).reshape(-1,3)
    n=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fl=n[:,1]<0; F[fl]=F[fl][:,[0,2,1]]
    m=trimesh.Trimesh(vertices=V,faces=F,process=False)
    m.visual=trimesh.visual.TextureVisuals(uv=np.stack([UV[:,0],1-UV[:,1]],1))
    m.merge_vertices(merge_tex=False)
    nm=k.replace('/','__'); sc.add_geometry(m,node_name=nm,geom_name=nm); size+=len(V)*32
    if size>6e6: flush()
if size>0: flush()
print('files',files)
