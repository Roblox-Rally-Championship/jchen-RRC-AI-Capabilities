"""Rebuild the old map's cut-short road extensions so they start exactly on the old road: the first cross-section is the
old road's own width at its open end (cut 1.5 studs inside), at the old road's height, then the width tapers to the side
road over 70 studs and the height blends into the kit's profile."""
import numpy as np, pickle, sys, math
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import connected_components
from scipy.sparse import coo_matrix
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union
sys.path.insert(0,'/home/claude/kit')
from rrk.common import tri_height
from center import T, road, resample
from gen_mesh import ladder, sm
OLDR=unary_union([Polygon(t[:,[0,2]]).buffer(0.08) for t in T[road]])
oV=T[road].reshape(-1,3); oF=np.arange(len(oV)).reshape(-1,3); otree=cKDTree(oV[oF].mean(1)[:,[0,2]])
OLDALL=unary_union([Polygon(t[:,[0,2]]).buffer(0.1) for t in T]).buffer(0)
R_=pickle.load(open('roads.pkl','rb')); NEWR=unary_union([Polygon(m['V'][f][:,[0,2]]).buffer(0) for m in R_['main']+R_['stubs'] for f in m['F']])
old=pickle.load(open('kitext_orig.pkl','rb')) if __import__('os').path.exists('kitext_orig.pkl') else pickle.load(open('kitext.pkl','rb'))
pickle.dump(old,open('kitext_orig.pkl','wb'))
out=[]
for kx in old:
    V=kx['V']
    # the kit strip has 5 columns; centre line = mean of the columns per station: recover by sorting along the strip
    C=V[:,[0,2]]; 
    # stations: vertices grouped by projection on the main axis
    ax=C[-1]-C[0]
    # use PCA axis
    c0=C.mean(0); u,s,vt=np.linalg.svd(C-c0); ax=vt[0]
    t=(C-c0)@ax; order=np.argsort(t)
    # start = the end nearest the old road
    endA=C[order[:5]].mean(0); endB=C[order[-5:]].mean(0)
    if OLDR.distance(Point(endB))<OLDR.distance(Point(endA)): ax=-ax; t=-t; order=order[::-1]; endA,endB=endB,endA
    # centreline every 8 studs along t
    bins=np.round((t-t.min())/8.0).astype(int)
    cl=np.array([C[bins==b].mean(0) for b in np.unique(bins)]); cy=np.array([V[bins==b,1].mean() for b in np.unique(bins)])
    hw_end=np.array([np.linalg.norm(C[bins==b]-C[bins==b].mean(0),axis=1).max() for b in np.unique(bins)])
    # the old road's own direction at its open end (PCA of its triangles just behind the end)
    tc=T[road][:,:,[0,2]].mean(1); near=np.linalg.norm(tc-cl[0],axis=1)<45
    kh=cl[min(3,len(cl)-1)]-cl[0]; kh/=np.linalg.norm(kh)
    if near.sum()>=2:
        pts=T[road][near][:,:,[0,2]].reshape(-1,2); _,_,vt2=np.linalg.svd(pts-pts.mean(0)); hd=vt2[0]
        if np.dot(hd,kh)<0: hd=-hd
        if abs(np.dot(hd,kh))<0.5: hd=kh          # end of a wide apron: keep the kit heading
    else: hd=kh
    nrm=np.array([-hd[1],hd[0]])
    # walk back into the old road until the cross-section has the road's full width
    best=None
    for back in np.arange(1.5,20.0,0.5):
        q=cl[0]-hd*back
        cross=LineString([q-nrm*45,q+nrm*45]).intersection(OLDR)
        if cross.is_empty: continue
        segs=[g for g in (cross.geoms if hasattr(cross,'geoms') else [cross]) if g.geom_type=='LineString']
        seg_=min(segs,key=lambda g:g.distance(Point(q)))
        if best is not None and seg_.length<best[1].length+0.3 and best[1].length>10: break
        best=(q,seg_)
    if best is None: print('skip ext (no old road found)'); continue
    p0,seg=best
    a=np.array(seg.coords[0]); b=np.array(seg.coords[-1]); w0=np.linalg.norm(a-b)/2; mid=(a+b)/2
    hwk0=float(np.median(hw_end))
    if w0>1.5*hwk0:
        # a wide junction blob: start inside it with the side road's own width, on the kit heading
        bc=T[road][near][:,:,[0,2]].reshape(-1,2).mean(0) if near.sum() else cl[0]-kh; hd=cl[0]-bc; hd/=np.linalg.norm(hd)
        nrm=np.array([-hd[1],hd[0]]); mid=cl[0]-hd*4.0; w0=hwk0; a=mid+nrm*w0; b=mid-nrm*w0
    ovt=cKDTree(oV[:,[0,2]])
    def hgt(p):
        for f in (0.03,0.08,0.2):
            h=tri_height(oV,oF,otree,(p+(mid-p)*f)[None],k=24)[0]
            if not np.isnan(h): return h
        return oV[ovt.query(p)[1],1]
    ya=hgt(a); yb=hgt(b)
    if np.isnan(ya) or np.isnan(yb): print('skip ext (no height)'); continue
    # new centreline: straight on along the old road, then a gentle drift; stops before other roads / the old map
    rr=np.random.default_rng(int(abs(mid[0]*7+mid[1]*13))%99991); curv=rr.uniform(-1,1)*0.0018
    pts=[mid.copy()]; h=math.atan2(hd[1],hd[0]); Ltot=float(rr.uniform(300,420))
    for st in np.arange(6.0,Ltot,6.0):
        if st>50: h+=curv*6.0+0.0008*math.sin(st/60.0)
        q=pts[-1]+6.0*np.array([math.cos(h),math.sin(h)])
        if st>40 and (OLDALL.contains(Point(q)) or NEWR.distance(Point(q))<34): break
        pts.append(q)
    P=np.array(pts); n=len(P)
    if n<12: print('short ext dropped'); continue
    tt=np.gradient(P,axis=0); tt/=np.linalg.norm(tt,axis=1)[:,None]; tt[0]=hd; nn=np.stack([-tt[:,1],tt[:,0]],1)
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
    hwk=float(np.median(hw_end)); hw=hwk+(w0-hwk)*(1-sm(s/70.0))
    from gen_road import natural
    yk=natural(P[:,0],P[:,1])
    y=((ya+yb)/2-0.03)*(1-sm(s/120.0))+yk*sm(s/120.0)
    for i in range(1,n): y[i]=np.clip(y[i],y[i-1]-0.10*(s[i]-s[i-1]),y[i-1]+0.10*(s[i]-s[i-1]))
    Lp=P+nn*hw[:,None]; Rp=P-nn*hw[:,None]
    if np.dot(a-mid,nn[0])>0: Lp[0],Rp[0]=a,b; yl0,yr0=ya,yb
    else: Lp[0],Rp[0]=b,a; yl0,yr0=yb,ya
    yL=y.copy(); yR=y.copy(); yL[0]=yl0-0.03; yR[0]=yr0-0.03
    Vx,Fx,UV=ladder(Lp,Rp,yL,yR)
    out.append(dict(V=Vx,F=Fx,tar=kx['tar'],C=P,y=y))
pickle.dump(out,open('kitext.pkl','wb')); print('extensions rebuilt',len(out),'of',len(old))
