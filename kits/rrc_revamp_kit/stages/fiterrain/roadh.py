import numpy as np, shapely
class RoadH:
    """height of the road surface (main road + ExtRoad triangles) at xz points; nan off the road"""
    def __init__(s,T):
        s.T=T; P=shapely.polygons(T[:,:,[0,2]]); s.ok=shapely.area(P)>1e-4; s.T=T[s.ok]; s.P=P[s.ok]; s.tree=shapely.STRtree(s.P)
        from scipy.spatial import cKDTree
        s.V=s.T.reshape(-1,3); s.kd=cKDTree(s.V[:,[0,2]])
    def __call__(s,pts):
        pts=np.asarray(pts,float); y=np.full(len(pts),np.nan)
        pi,ti=s.tree.query(shapely.buffer(shapely.points(pts),0.05),predicate="intersects")
        T=s.T
        a=T[ti,0];b=T[ti,1];c=T[ti,2];p=pts[pi]
        v0=c[:,[0,2]]-a[:,[0,2]];v1=b[:,[0,2]]-a[:,[0,2]];v2=p-a[:,[0,2]]
        d00=(v0*v0).sum(1);d01=(v0*v1).sum(1);d11=(v1*v1).sum(1);d20=(v2*v0).sum(1);d21=(v2*v1).sum(1)
        den=d00*d11-d01*d01; den[den==0]=1e-9
        u=(d11*d20-d01*d21)/den; v=(d00*d21-d01*d20)/den
        yy=a[:,1]+u*(c[:,1]-a[:,1])+v*(b[:,1]-a[:,1])
        # several triangles may answer (edges): take the highest
        np.fmax.at(y,pi,yy)
        miss=np.isnan(y)
        if miss.any():
            k=s.kd.query(pts[miss],k=6)[1]; y[miss]=s.V[k][:,:,1].max(1)
        return y
def under_road(g,plane_y,rh,drop=0.35,seg=5.0):
    """triangles covering polygon g (the part of an old fill face that lies on the road), heights = min(face plane,
    road-drop) so the fill stays under the road everywhere but still closes the edges (no see-through slivers)"""
    out=[]
    if g.is_empty: return out
    g=shapely.segmentize(g,seg)
    for p in shapely.constrained_delaunay_triangles(g).geoms:
        c=np.asarray(p.exterior.coords)[:3]
        if shapely.area(p)<0.01: continue
        y=np.minimum(plane_y(c),rh(c)-drop)
        out.append((c,y))
    return out
