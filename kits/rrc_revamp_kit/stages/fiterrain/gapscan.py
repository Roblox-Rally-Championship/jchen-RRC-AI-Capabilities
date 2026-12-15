# visual gap scan: every surface layer that draws the ground near the stage (new ground, FillNear, eased far meshes,
# untouched far meshes, road visuals). Reports (1) plan-view holes within RADIUS of the path and (2) open edges that
# hang above the next surface (a see-through slit) within RADIUS.
import numpy as np, shapely, trimesh, sys, glob, collections, os, pickle
st=sys.argv[1]; D=st+'/'; RADIUS=float(os.environ.get('RADIUS','220'))
def glbtris(f,skip=('Mark',),only=None):
    sc=trimesh.load(f,force='scene'); out=[]
    for name,g in sc.geometry.items():
        if name.startswith(skip): continue
        if only and not name.startswith(only): continue
        M=sc.graph.get(sc.graph.geometry_nodes.get(name,[name])[0])[0]
        out.append(trimesh.transform_points(g.vertices,M)[g.faces])
    return np.concatenate(out) if out else np.zeros((0,3,3))
def dumptris(f,skipkeys=()):
    out=[];keys=[];cur=None
    if not os.path.exists(f): return np.zeros((0,3,3)),[]
    for line in open(f):
        line=line.strip()
        if not line: continue
        if line[0]=='#': cur=line[1:]; continue
        if cur.split('/')[0]+'/'+cur.split('/',2)[-1] in skipkeys: continue
        v=np.array([float(x) for x in line.split(',')]).reshape(3,5)[:,:3]; out.append(v); keys.append(cur)
    return (np.array(out) if out else np.zeros((0,3,3))),keys
layers={}
layers['ground']=np.concatenate([glbtris(f) for f in sorted(glob.glob(D+'ground_*.glb'))])
layers['fillnear']=glbtris(D+'fillnear_0.glb')
mc=sorted(glob.glob(D+'meshclip_*.glb'))
layers['eased']=np.concatenate([glbtris(f) for f in mc]) if mc else np.zeros((0,3,3))
eased_names=set()
for f in mc:
    sc=trimesh.load(f,force='scene')
    for n in sc.geometry: 
        if not n.startswith('Mark'): p=n.split('__'); eased_names.add(p[0]+'/'+p[-1])
far,_=dumptris(D+'fardump.txt',eased_names); layers['far']=far
road,_=dumptris(D+'roaddump.txt'); layers['road']=road
for k,v in layers.items(): print(st,k,len(v))
PT=np.loadtxt(D+'path.txt',delimiter=',')[:,[0,2]]; PL=shapely.LineString(PT)
ZONE=PL.buffer(RADIUS)
def height_at(T,pts):
    P=shapely.polygons(T[:,:,[0,2]]); ok=shapely.area(P)>1e-6; idx=np.where(ok)[0]
    tree=shapely.STRtree(P[idx]); pi,ti=tree.query(shapely.points(pts),predicate='intersects'); ti=idx[ti]
    a=T[ti,0];b=T[ti,1];c=T[ti,2];p=pts[pi]
    v0=c[:,[0,2]]-a[:,[0,2]];v1=b[:,[0,2]]-a[:,[0,2]];v2=p-a[:,[0,2]]
    d00=(v0*v0).sum(1);d01=(v0*v1).sum(1);d11=(v1*v1).sum(1);d20=(v2*v0).sum(1);d21=(v2*v1).sum(1)
    den=d00*d11-d01*d01; den[den==0]=1e-9
    u=(d11*d20-d01*d21)/den; v=(d00*d21-d01*d20)/den
    y=a[:,1]+u*(c[:,1]-a[:,1])+v*(b[:,1]-a[:,1])
    hi=np.full(len(pts),-np.inf); lo=np.full(len(pts),np.inf)
    np.maximum.at(hi,pi,y); np.minimum.at(lo,pi,y)
    return hi,lo
def open_edges(T):
    if not len(T): return np.zeros((0,2,3))
    V=T.reshape(-1,3); key=np.round(V[:,[0,2]],2)
    _,vid=np.unique(key,axis=0,return_inverse=True); F=vid.reshape(-1,3)
    E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); Es=np.sort(E,1)
    u,inv,cnt=np.unique(Es,axis=0,return_inverse=True,return_counts=True)
    once=cnt[inv]==1
    pos=np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]])
    return pos[once]
# (1) plan holes
mn=np.array(ZONE.bounds[:2]); mx=np.array(ZONE.bounds[2:]); S=2.0
cols=[]
for x in np.arange(mn[0],mx[0],S):
    z=np.arange(mn[1],mx[1],S); c=np.stack([np.full(len(z),x),z],1)
    cols.append(c[shapely.contains_xy(ZONE,c[:,0],c[:,1])])
G=np.concatenate(cols); print('samples',len(G))
cov=np.zeros(len(G),bool); H={}
for k,T in layers.items():
    if not len(T): continue
    hi,lo=height_at(T,G); H[k]=(hi,lo); cov|=np.isfinite(hi)
hole=G[~cov]
print('HOLE samples',len(hole),'area ~',len(hole)*S*S)
cl=collections.Counter(map(tuple,np.round(hole/20).astype(int)))
holes=[(x*20,z*20,n) for (x,z),n in cl.most_common(60)]
print(' holes',holes[:40])
# (2) open edges hanging above the surface beside them
slits=[]
for k in ['ground','fillnear','eased','far']:
    E=open_edges(layers[k])
    if not len(E): continue
    m=(E[:,:,[0,2]].mean(1)); inz=shapely.contains_xy(ZONE,m[:,0],m[:,1]); E=E[inz]
    # sample 3 points per edge
    pts=[];ys=[];nrm=[]
    for t in (0.25,0.5,0.75):
        p=E[:,0]+(E[:,1]-E[:,0])*t; pts.append(p)
        d=(E[:,1]-E[:,0])[:,[0,2]]; n=np.stack([-d[:,1],d[:,0]],1); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-9; nrm.append(n)
    pts=np.concatenate(pts); nrm=np.concatenate(nrm)
    y=pts[:,1]; xz=pts[:,[0,2]]
    others=[T for kk,T in layers.items() if kk!=k and len(T)]
    best=np.full(len(xz),-np.inf); anyc=np.zeros(len(xz),bool)
    for s_ in (1,-1):
        q=xz+nrm*0.4*s_
        mine,_=height_at(layers[k],q)
        outside=~np.isfinite(mine)   # this side is off the layer
        for T in others:
            hi,lo=height_at(T,q)
            # surface under the edge: the highest other surface not above the edge
            hh=np.where(hi<=y[:]+0.05,hi,np.where(lo<=y+0.05,lo,-np.inf))
            best=np.where(outside,np.maximum(best,hh),best)
            anyc|=outside&np.isfinite(hi)
    gap=y-best
    flag=np.isfinite(best)&(gap>0.6)
    slits.append((k,xz[flag],gap[flag]))
    print(k,'open-edge samples',len(xz),'hanging >0.6 above next surface',flag.sum())
allsl=np.concatenate([s[1] for s in slits]) if slits else np.zeros((0,2))
cl2=collections.Counter(map(tuple,np.round(allsl/20).astype(int)))
print(' slits',[(x*20,z*20,n) for (x,z),n in cl2.most_common(40)])
pickle.dump(dict(holes=hole,slits=slits),open(D+'gapscan.pkl','wb'))
