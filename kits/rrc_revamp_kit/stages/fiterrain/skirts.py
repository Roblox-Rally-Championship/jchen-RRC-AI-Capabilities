# see-through slits: (1) along every road edge a two-sided strip from the road surface 1.2 studs down, so the hairline
# between the road mesh and the ground can't show the sky; (2) every open ground/fill edge that hangs more than HANG above
# the surface next to it gets a two-sided wall down to that surface.
import numpy as np, shapely, trimesh, sys, os
st=sys.argv[1]; sys.argv=['x',st]
exec(open('gapscan.py').read().split('# (1) plan holes')[0])
from roadh import RoadH
HANG=float(os.environ.get('HANG','0.3'))
Tr=np.concatenate([np.loadtxt(D+f,delimiter=',').reshape(-1,3,3) for f in ['road_tris.txt','ext_tris.txt']])
P=shapely.polygons(Tr[:,:,[0,2]]); P=P[shapely.area(P)>1e-4]
RD=shapely.union_all(shapely.buffer(P,0.03)).buffer(0)
rh=RoadH(Tr)
quads=[]   # (a_top, b_top, b_bot, a_bot)
rings=[]
for g in (RD.geoms if hasattr(RD,'geoms') else [RD]):
    rings.append(np.asarray(g.exterior.coords)); rings+= [np.asarray(r.coords) for r in g.interiors]
nroad=0
for c in rings:
    c=shapely.get_coordinates(shapely.segmentize(shapely.LineString(c),6.0))
    # height of the road just inside each edge point
    cen=c.mean(0)
    y=rh(c)
    for i in range(len(c)-1):
        a=np.array([c[i,0],y[i]-0.02,c[i,1]]); b=np.array([c[i+1,0],y[i+1]-0.02,c[i+1,1]])
        quads.append((a,b,b-[0,1.2,0],a-[0,1.2,0])); nroad+=1
print(st,'road edge skirt quads',nroad)
# hanging open edges
nh=0
for k in ['ground','fillnear','eased']:
    E=open_edges(layers[k])
    if not len(E): continue
    m=E[:,:,[0,2]].mean(1); inz=shapely.contains_xy(ZONE,m[:,0],m[:,1])
    # skip edges on the road outline (handled above)
    onroad=shapely.distance(shapely.points(m),RD.boundary)<0.3
    E=E[inz&~onroad]
    mid=E.mean(1); xz=mid[:,[0,2]]; y=mid[:,1]
    d=(E[:,1]-E[:,0])[:,[0,2]]; n=np.stack([-d[:,1],d[:,0]],1); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-9
    best=np.full(len(xz),-np.inf)
    others=[T for kk,T in layers.items() if kk!=k and len(T)]
    for s_ in (1,-1):
        q=xz+n*0.4*s_
        mine,_=height_at(layers[k],q); outside=~np.isfinite(mine)
        for T in others:
            hi,lo=height_at(T,q)
            hh=np.where(hi<=y+0.05,hi,np.where(lo<=y+0.05,lo,-np.inf))
            best=np.where(outside,np.maximum(best,hh),best)
    gap=y-best
    sel=np.isfinite(best)&(gap>HANG)
    for e,gp in zip(E[sel],gap[sel]):
        a,b=e[0],e[1]; dn=min(gp+0.3,8.0)
        quads.append((a,b,b-[0,dn,0],a-[0,dn,0])); nh+=1
    print(k,'hanging edges skirted',sel.sum())
Q=np.array(quads)  # n,4,3
V=Q.reshape(-1,3)
base=np.arange(len(Q))*4
F=np.concatenate([np.stack([base,base+1,base+2],1),np.stack([base,base+2,base+3],1),
                  np.stack([base,base+2,base+1],1),np.stack([base,base+3,base+2],1)])
# uv: along edge / down, 8 studs per tile
L=np.linalg.norm(Q[:,1]-Q[:,0],axis=1)
u=np.stack([np.zeros(len(Q)),L,L,np.zeros(len(Q))],1)/8.0
v=np.stack([np.zeros(len(Q)),np.zeros(len(Q)),Q[:,1,1]-Q[:,2,1],Q[:,0,1]-Q[:,3,1]],1)/8.0
UV=np.stack([u.reshape(-1),v.reshape(-1)],1)
cen=Q.mean(1)[:,[0,2]]; key=(np.floor(cen[:,0]/256)*10000+np.floor(cen[:,1]/256)).astype(int)
sc=trimesh.Scene()
fq=np.concatenate([np.arange(len(Q))]*4)
for kk in np.unique(key):
    qi=np.where(key==kk)[0]; sel=np.isin(fq,qi)
    f=F[sel]; vid,inv=np.unique(f,return_inverse=True)
    m=trimesh.Trimesh(vertices=V[vid],faces=inv.reshape(-1,3),process=False)
    m.visual=trimesh.visual.TextureVisuals(uv=UV[vid])
    nm=f'Skirt_{kk}'; sc.add_geometry(m,node_name=nm,geom_name=nm)
for mn_,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=mn_,geom_name=mn_)
sc.export(D+'skirts_0.glb')
print('skirt quads',len(Q),'tris',len(F),'MB',round(os.path.getsize(D+'skirts_0.glb')/1e6,2))
