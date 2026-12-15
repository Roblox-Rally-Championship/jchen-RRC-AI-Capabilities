# Old kit fill meshes near the roads (owner 2026-12-11: side roads broken / ending in holes): instead of cutting the fill
# at the road, the fill is re-triangulated near the road (6-stud grid within BAND studs) and its height is eased onto
# the road: under the road it sits ROAD_DROP below the surface, at the road edge EDGE_DROP below it, and it blends back
# to its own height over BAND studs. Shared face edges get identical points, so no cracks between faces.
import numpy as np, shapely, triangle
from scipy.spatial import cKDTree
BAND=30.0; STEP=6.0; ROAD_DROP=0.35; EDGE_DROP=0.12
class Blender:
    def __init__(s,RD,rh):
        s.RD=RD; s.rh=rh; shapely.prepare(RD)
        s.B=RD.buffer(BAND); shapely.prepare(s.B)
        s.Bx=RD.buffer(BAND+12); shapely.prepare(s.Bx)
        bd=shapely.segmentize(RD.boundary,1.0); bp=shapely.get_coordinates(bd)
        s.bp=bp; s.by=rh(bp); s.kd=cKDTree(bp)
    def target(s,xz,yplane):
        d,i=s.kd.query(xz); yr_edge=s.by[i]
        inside=shapely.contains_xy(s.RD,xz[:,0],xz[:,1])
        y=yplane.copy()
        # inside the road: under the surface
        yin=s.rh(xz[inside])-ROAD_DROP if inside.any() else np.zeros(0)
        y[inside]=yin
        o=~inside
        t=np.clip(d[o]/BAND,0,1); w=t*t*(3-2*t)
        y[o]=(yr_edge[o]-EDGE_DROP)*(1-w)+yplane[o]*w
        return y
    def needs(s,tri):
        return shapely.intersects(shapely.Polygon(tri[:,[0,2]]),s.B)
    def face(s,t,uv=None):
        """t: (3,3) xyz; uv: (3,2) or None. returns (V xyz, UV, F)"""
        P=t[:,[0,2]]
        M=np.array([[P[1,0]-P[0,0],P[2,0]-P[0,0]],[P[1,1]-P[0,1],P[2,1]-P[0,1]]])
        if abs(np.linalg.det(M))<1e-6: return None
        Mi=np.linalg.inv(M)
        pts=[]; segs=[]
        for k in range(3):
            a,b=P[k],P[(k+1)%3]; L=np.hypot(*(b-a)); n=max(1,int(np.ceil(L/STEP)))
            ts=np.arange(n)/n
            e=a+ts[:,None]*(b-a)
            # keep endpoints + points near the band (identical rule for both faces sharing the edge: symmetric in a,b)
            keep=shapely.contains_xy(s.Bx,e[:,0],e[:,1]); keep[0]=True
            e=e[keep]
            pts.append(e)
        loop=np.vstack(pts)
        # make the edge sampling symmetric: points sampled from a and from b coincide only if n same; ts uniform -> ok
        nL=len(loop); segs=np.stack([np.arange(nL),(np.arange(nL)+1)%nL],1)
        # interior grid (global, deterministic)
        mn=np.floor(P.min(0)/STEP)*STEP; mx=P.max(0)
        gx,gz=np.meshgrid(np.arange(mn[0],mx[0]+STEP,STEP),np.arange(mn[1],mx[1]+STEP,STEP)); g=np.stack([gx.ravel(),gz.ravel()],1)
        poly=shapely.Polygon(P)
        if len(g):
            ins=shapely.contains_xy(poly.buffer(-0.8),g[:,0],g[:,1]) & shapely.contains_xy(s.Bx,g[:,0],g[:,1])
            g=g[ins]
        V2=np.vstack([loop,g]) if len(g) else loop
        try:
            T=triangle.triangulate(dict(vertices=V2,segments=segs),'p')
        except Exception:
            return None
        V2=T['vertices']; F=T['triangles']
        bc=(V2-P[0])@Mi.T; w=np.stack([1-bc.sum(1),bc[:,0],bc[:,1]],1)
        yplane=w@t[:,1]
        y=s.target(V2,yplane)
        V=np.stack([V2[:,0],y,V2[:,1]],1)
        UV=(w@uv) if uv is not None else None
        return V,UV,F
