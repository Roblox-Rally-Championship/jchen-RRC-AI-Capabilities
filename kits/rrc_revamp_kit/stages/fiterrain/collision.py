import os
import numpy as np, pickle, shapely, trimesh, math, time, os
from scipy.spatial import cKDTree
t0=time.time()
M=pickle.load(open('tin.pkl','rb')); H=pickle.load(open('heights.pkl','rb'))
tv,tt,RU=M['tv'],M['tt'],M['RU']; import os
LIFT=float(os.environ.get('LIFT','0'))  # 0.25 only for data dumped from wedge centre planes (pre-2026-12-09 dump)
y=H['y']+LIFT; d=H['d']
P3=np.stack([tv[:,0],y,tv[:,1]],1)
ar=np.linalg.norm(np.cross(P3[tt[:,1]]-P3[tt[:,0]],P3[tt[:,2]]-P3[tt[:,0]]),axis=1)/2
tt=tt[ar>=1e-3]
# visual surface interpolator
polys=shapely.polygons(tv[tt]); tree=shapely.STRtree(polys)
def surf(pts):
    pi,ti=tree.query(shapely.points(pts),predicate='intersects')
    out=np.full(len(pts),np.nan)
    A=P3[tt[ti,0]];B=P3[tt[ti,1]];C=P3[tt[ti,2]];p=pts[pi]
    v0=C[:,[0,2]]-A[:,[0,2]];v1=B[:,[0,2]]-A[:,[0,2]];v2=p-A[:,[0,2]]
    d00=(v0*v0).sum(1);d01=(v0*v1).sum(1);d11=(v1*v1).sum(1);d20=(v2*v0).sum(1);d21=(v2*v1).sum(1)
    den=d00*d11-d01*d01; den[den==0]=1e-9
    u=(d11*d20-d01*d21)/den; v=(d00*d21-d01*d20)/den
    out[pi]=A[:,1]+u*(C[:,1]-A[:,1])+v*(B[:,1]-A[:,1]); return out
BANDS=[float(x) for x in os.environ.get('COLBANDS','0,1.6,2.6,3.6,4.6,6.0,8.0,10.5,14.0').split(',')]
STEP=float(os.environ.get('COLSTEP','8'))
RUs=RU.buffer(-0.05)
from shapely.geometry import LineString
rb0=RU.boundary
rings=[]
for g in (rb0.geoms if hasattr(rb0,'geoms') else [rb0]):
    L=g.length; n=max(4,int(round(L/STEP)))
    pts=[g.interpolate(t*L/n).coords[0] for t in range(n+1)]
    rings.append(LineString(pts))
rows=[]; skipped=0; tot=0; why={'invalid':0,'road':0,'nan':0}
skip_poly=[]
for ri,g in enumerate(rings):
    c=np.asarray(g.coords)
    if len(c)<3: continue
    tg=np.gradient(c,axis=0); tg/=np.linalg.norm(tg,axis=1,keepdims=True)+1e-9
    nr=np.stack([-tg[:,1],tg[:,0]],1); pr=c+nr*1.0
    flip=shapely.contains_xy(RU,pr[:,0],pr[:,1]); nr[flip]*=-1
    for i in range(len(c)-1):
        a,b=c[i],c[i+1]; na,nb=nr[i],nr[i+1]
        for j in range(len(BANDS)-1):
            d0,d1=BANDS[j],BANDS[j+1]
            q=np.array([a+na*d0,b+nb*d0,b+nb*d1,a+na*d1])
            tot+=1
            qp=shapely.Polygon(q)
            if (not qp.is_valid) or qp.area<0.2:
                skipped+=1; why['invalid']+=1; skip_poly.append(qp.buffer(0.5)); continue
            if qp.intersects(RUs) and qp.intersection(RU).area>0.5:
                skipped+=1; why['road']+=1; skip_poly.append(qp.buffer(0.5)); continue
            qs=q.copy()
            if d0==0.0: qs[0]+=na*0.12; qs[1]+=nb*0.12
            h=surf(qs)
            if np.isnan(h).any(): skipped+=1; why['nan']+=1; skip_poly.append(qp.buffer(0.5)); continue
            Q=np.c_[q[:,0],h,q[:,1]]
            cen=Q.mean(0)
            # plane fit
            u,s_,vt=np.linalg.svd(Q-cen); n=vt[2]; n=n if n[1]>0 else -n
            ax=(Q[1]-Q[0]+Q[2]-Q[3])/2; ax-=n*ax.dot(n); L=np.linalg.norm(ax); ax/=L
            az=np.cross(ax,n)  # across
            # extents in plane
            loc=np.stack([(Q-cen)@ax,(Q-cen)@az],1)
            lo=loc.min(0); hi=loc.max(0)
            mid=cen+ax*(lo[0]+hi[0])/2+az*(lo[1]+hi[1])/2
            sx=(hi[0]-lo[0])+0.4; sz=(hi[1]-lo[1])+0.15
            # max deviation of corners from plane (for report)
            dev=np.abs((Q-cen)@n).max()
            T_=1.0
            ctr=mid-n*(T_/2)
            rows.append((*ctr,*ax,*n,sx,T_,sz,dev))
rows=np.array(rows)
print('plates',len(rows),'of',tot,'skipped',skipped,why,'max plane dev',rows[:,-1].max().round(3),'p99',np.percentile(rows[:,-1],99).round(3),'t',round(time.time()-t0,1))
os.makedirs(os.environ.get('POLAND_OUT','.')+'/col',exist_ok=True)
for k,part in enumerate(np.array_split(rows,4)):
    np.savetxt(os.environ.get('POLAND_OUT','.')+f'/col/plates_{k}.txt',part[:,:12],fmt='%.3f',delimiter=',')
# far collision triangles: centroid d>=14 or inside skipped near quads
cen=tv[tt].mean(1); dc=d[tt].mean(1)
SK=shapely.union_all(skip_poly) if skip_poly else None
far=dc>=13.0
# FULL terrain: beyond the band the hidden old wedges stay as collision; new collision only inside the band footprint
BU=M.get('BANDU')
if BU is not None:
    inb=shapely.contains_xy(BU.buffer(0.05),cen[:,0],cen[:,1]); far&=inb; print('far tris inside band',far.sum())
if SK is not None:
    insk=shapely.contains_xy(SK,cen[:,0],cen[:,1]); far|=insk
    print('tris added for skipped plates',(insk&(dc<13)).sum())
_gp=os.environ.get('POLAND_OUT','.')+'/col/gap_idx.npy'
if os.path.exists(_gp): far[np.load(_gp)]=True; print('gap tris into mesh collision',len(np.load(_gp)))
sel=np.where(far)[0]
bp=np.vstack([np.asarray(g.coords) for g in rings]); 
ringid=np.concatenate([np.full(len(np.asarray(g.coords)),i) for i,g in enumerate(rings)])
sarc=np.concatenate([np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.asarray(g.coords),axis=0),axis=1))] for g in rings])
kd=cKDTree(bp); dd,ii=kd.query(cen[sel])
CS=float(os.environ.get('COLSTRETCH','32')); CC=float(os.environ.get('COLCELL','96'))
side_key=np.where(dc[sel]<60, (ringid[ii]*100000+np.floor(sarc[ii]/CS)).astype(np.int64), (10**9+np.floor(cen[sel,0]/CC)*1000+np.floor(cen[sel,1]/CC)).astype(np.int64))
sceneA=trimesh.Scene(); sceneB=trimesh.Scene(); nchunk=0
for kk in np.unique(side_key):
    F=tt[sel[side_key==kk]]
    _a=np.linalg.norm(np.cross(P3[F[:,1]]-P3[F[:,0]],P3[F[:,2]]-P3[F[:,0]]),axis=1)/2
    F=F[_a>=0.01]
    if len(F)==0: continue
    vids,inv=np.unique(F,return_inverse=True)
    m=trimesh.Trimesh(vertices=P3[vids],faces=inv.reshape(-1,3),process=False)
    nm=f'Col_{kk}'
    (sceneA if nchunk%2==0 else sceneB).add_geometry(m,node_name=nm,geom_name=nm); nchunk+=1
for sc in (sceneA,sceneB):
    for nm,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
        bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=nm,geom_name=nm)
sceneA.export(os.environ.get('POLAND_OUT','.')+'/col/poland_col_a.glb'); sceneB.export(os.environ.get('POLAND_OUT','.')+'/col/poland_col_b.glb')
print('far col chunks',nchunk,'tris',len(sel),'MB',round(os.path.getsize(os.environ.get('POLAND_OUT','.')+'/col/poland_col_a.glb')/1e6,2),round(os.path.getsize(os.environ.get('POLAND_OUT','.')+'/col/poland_col_b.glb')/1e6,2),'t',round(time.time()-t0,1))
