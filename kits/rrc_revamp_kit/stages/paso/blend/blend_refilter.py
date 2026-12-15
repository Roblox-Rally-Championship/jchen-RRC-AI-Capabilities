"""Re-filter existing blend strips against a new ground build (2026-12-06): drop strip triangles that float more than 0.8
over the new top surface (or have none under them) and anything within 45 studs of a bridge. Keeps names, UVs, normals."""
import sys, os, numpy as np, trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
HERE=os.path.dirname(os.path.abspath(__file__)); KIT=os.path.abspath(os.path.join(HERE,'..','..','..')); sys.path.insert(0,KIT)
from rrk.common import write_glb, markers
from rrk.maps import MAPS
src,dst,ground=sys.argv[1],sys.argv[2],sys.argv[3].split(',')
A=[]
for f in ground:
    s=trimesh.load(os.path.join(HERE,'..',f))
    for node in s.graph.nodes_geometry:
        T,gn=s.graph[node]
        if gn.startswith(('Boulder','Marker')) or '_b_' in gn: continue
        g=s.geometry[gn]; A.append(trimesh.transform_points(g.vertices,T)[g.faces])
A=np.concatenate(A); M=trimesh.Trimesh(A.reshape(-1,3),np.arange(len(A)*3).reshape(-1,3),process=False); I=RayMeshIntersector(M)
br=np.array(MAPS['paso']['bridges'])
s=trimesh.load(os.path.join(HERE,src),process=False); meshes=[]; kept=dropped=0
for node in s.graph.nodes_geometry:
    T,gn=s.graph[node]
    if gn.startswith('Marker'): continue
    g=s.geometry[gn]; P=trimesh.transform_points(g.vertices,T); Nn=g.vertex_normals.copy(); UV=np.asarray(g.visual.uv).copy(); UV[:,1]=1.0-UV[:,1]; F=np.asarray(g.faces)
    o=P.copy(); o[:,1]=3000
    loc,ri,ti=I.intersects_location(o,np.tile([0,-1.,0],(len(P),1)),multiple_hits=False)
    top=np.full(len(P),np.nan); top[ri]=loc[:,1]
    bad_v=np.isnan(top)|(P[:,1]>top+0.8)
    c=P[F].mean(1)[:,[0,2]]; nearb=(np.linalg.norm(c[:,None]-br[None],axis=2)<45).any(1)
    keep=~bad_v[F].any(1)&~nearb
    kept+=int(keep.sum()); dropped+=int((~keep).sum())
    if keep.any():
        Fk=F[keep]; u=np.unique(Fk); rm=-np.ones(len(P),int); rm[u]=np.arange(len(u))
        meshes.append((gn,P[u],Nn[u],UV[u],np.ones((len(u),3)),rm[Fk]))
markers(meshes)
write_glb(os.path.join(HERE,dst),meshes,'rrc-blend')
print('kept',kept,'dropped',dropped,'meshes',len(meshes)-3)
