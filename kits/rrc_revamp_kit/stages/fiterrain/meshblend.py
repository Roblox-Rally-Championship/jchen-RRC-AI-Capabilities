# FillMid / FillFar / FarHills meshes near the roads: eased onto the road (blendfill.py) instead of cut.
import numpy as np, shapely, trimesh, sys, os
from roadh import RoadH
from blendfill import Blender
st=sys.argv[1]; D=st+'/'
L=lambda f: np.loadtxt(D+f,delimiter=',').reshape(-1,3,3)
E=L('ext_tris.txt'); R=L('road_tris.txt'); T=np.concatenate([E,R])
P=shapely.polygons(T[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]
RD=shapely.union_all(shapely.buffer(P,0.03)).buffer(0)
rh=RoadH(T); B=Blender(RD,rh)
meshes={}
for fn in ['meshdump.txt','meshdump2.txt']:
    if not os.path.exists(D+fn): continue
    cur=None
    for line in open(D+fn):
        line=line.strip()
        if not line: continue
        if line[0]=='#': cur=line[1:]; meshes[cur]=[]; continue
        meshes[cur].append([float(x) for x in line.split(',')])
out=[]; changed=0; nf=0
for k,rows in meshes.items():
    A=np.array(rows).reshape(-1,3,5)
    if not len(A): continue
    FP=shapely.polygons(A[:,:,[0,2]])
    hit=shapely.intersects(FP,B.B)&(shapely.area(FP)>1e-6)
    if not hit.any(): continue
    changed+=1; nf+=hit.sum()
    Vs=[];UVs=[]
    for t in A[~hit]:
        Vs.append(t[:,:3]); UVs.append(t[:,3:])
    for t in A[hit]:
        r=B.face(t[:,:3],t[:,3:])
        if r is None: continue
        V,UV,F=r
        for f in F: Vs.append(V[f]); UVs.append(UV[f])
    out.append((k,np.array(Vs),np.array(UVs)))
print(st,'meshes eased',changed,'faces',nf,'of',len(meshes))
sc=trimesh.Scene(); size=0; fi=0; files=[]
def flush():
    global sc,size,fi
    for mn,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
        bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=mn,geom_name=mn)
    fn=D+f'meshclip_{fi}.glb'; sc.export(fn); files.append(fn); fi+=1; sc=trimesh.Scene(); size=0
for k,Vt,UVt in out:
    V=Vt.reshape(-1,3); UV=UVt.reshape(-1,2); F=np.arange(len(V)).reshape(-1,3)
    n=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fl=n[:,1]<0; F[fl]=F[fl][:,[0,2,1]]
    m=trimesh.Trimesh(vertices=V,faces=F,process=False)
    m.visual=trimesh.visual.TextureVisuals(uv=np.stack([UV[:,0],1-UV[:,1]],1))
    m.merge_vertices(merge_tex=False)
    nm=k.replace('/','__'); sc.add_geometry(m,node_name=nm,geom_name=nm); size+=len(V)*32
    if size>6e6: flush()
if size>0: flush()
print('files',files)
