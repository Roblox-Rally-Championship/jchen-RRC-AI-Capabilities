import numpy as np, shapely, sys, collections
from roadh import RoadH
st=sys.argv[1]; D=st+'/'
L=lambda f: np.loadtxt(D+f,delimiter=',').reshape(-1,3,3)
T=np.concatenate([L('road_tris.txt'),L('ext_tris.txt')])
P=shapely.polygons(T[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]
RD=shapely.union_all(shapely.buffer(P,0.03)).buffer(0)
rh=RoadH(T)
meshes={}; cur=None
for line in open(D+'roaddump.txt'):
    line=line.strip()
    if not line: continue
    if line[0]=='#': cur=line[1:]; meshes[cur]=[]; continue
    meshes[cur].append([float(x) for x in line.split(',')])
allF=[]; tag=[]
for k,r in meshes.items():
    A=np.array(r).reshape(-1,3,5); allF.append(A); tag+= [k]*len(A)
A=np.concatenate(allF); tag=np.array(tag)
print(st,'visual road faces',len(A))
FP=shapely.polygons(A[:,:,[0,2]]); ok=shapely.area(FP)>1e-5
VR=shapely.union_all(shapely.buffer(FP[ok],0.02)).buffer(0)
holes=RD.difference(VR.buffer(0.1))
hp=[g for g in (holes.geoms if hasattr(holes,'geoms') else [holes]) if g.area>2]
print('road hitbox area',round(RD.area),'not covered by visual',round(sum(g.area for g in hp)),'pieces',len(hp))
for g in sorted(hp,key=lambda g:-g.area)[:25]:
    c=g.centroid; print('  hole',round(c.x),round(c.y),'area',round(g.area))
# heights: sample face centroids inside RD
cen=A[:,:,:3].mean(1)
inside=shapely.contains_xy(RD,cen[:,0],cen[:,2])
yr=rh(cen[inside][:,[0,2]])
dy=cen[inside,1]-yr
print('visual-hitbox dy: p1 %.2f p5 %.2f med %.2f p95 %.2f'%tuple(np.percentile(dy,[1,5,50,95])))
low=np.where(dy<-0.15)[0]
print('faces sunk >0.15 below hitbox',len(low))
# cluster sunk spots
from scipy.cluster.vq import kmeans2
pts=cen[inside][low][:,[0,2]]
if len(pts):
    g=np.round(pts/80).astype(int); cnt=collections.Counter(map(tuple,g))
    for (gx,gz),c in cnt.most_common(15): print('  sunk cell',gx*80,gz*80,c,'faces')
# UV density
a3=np.linalg.norm(np.cross(A[:,1,:3]-A[:,0,:3],A[:,2,:3]-A[:,0,:3]),axis=1)/2
uv=A[:,:,3:]; e1=uv[:,1]-uv[:,0]; e2=uv[:,2]-uv[:,0]; auv=np.abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0])/2
dens=np.sqrt(auv/np.maximum(a3,1e-6))
for f in sorted(set(t.split('/')[0] for t in tag)):
    m=np.array([t.startswith(f+'/') for t in tag])&(a3>0.5)
    d=dens[m]; med=np.median(d)
    bad=m.copy(); bad[m]=(d>med*2.5)|(d<med/2.5)
    print(f,'faces',m.sum(),'uv/stud median %.4f'%med,'stretched faces',bad.sum(),'area',round(a3[bad].sum()))
    c=cen[bad][:,[0,2]]
    if len(c):
        g=np.round(c/100).astype(int); cnt=collections.Counter(map(tuple,g))
        print('   ',[(gx*100,gz*100,n) for (gx,gz),n in cnt.most_common(10)])
