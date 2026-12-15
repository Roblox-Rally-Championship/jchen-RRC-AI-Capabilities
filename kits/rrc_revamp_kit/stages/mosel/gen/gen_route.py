from center import *
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
def tomap(P): x,z=en2map(P[:,0],P[:,1]); return np.stack([x,z],1)
def hermite(p0,t0,p1,t1,n=60):
    s=np.linspace(0,1,n)[:,None]; L=np.linalg.norm(p1-p0)
    h00=2*s**3-3*s**2+1; h10=s**3-2*s**2+s; h01=-2*s**3+3*s**2; h11=s**3-s**2
    return h00*p0+h10*t0*L+h01*p1+h11*t1*L
ends={}
for nm,tgt in (('N',(2990,-9375)),('S',(800,2272))):
    d,a,b=end_edge(tgt); m=(a+b)/2; e=(b-a)[[0,2]]; nrm=np.array([-e[1],e[0]]); nrm/=np.linalg.norm(nrm)
    # outward = away from the road interior: test which side has road tris
    cen=T[road][:,:,[0,2]].mean(1); near=cen[np.linalg.norm(cen-m[[0,2]],axis=1)<60].mean(0)
    if np.dot(near-m[[0,2]],nrm)>0: nrm=-nrm
    ends[nm]=dict(p=m[[0,2]],y=m[1],out=nrm,w=float(np.linalg.norm(e)),a=a,b=b)
def cutloops(P, near=75, maxgap=3000):
    from scipy.spatial import cKDTree
    while True:
        tr=cKDTree(P); best=None
        for i,j in tr.query_pairs(near):
            if 120<(j-i)*4<maxgap and (best is None or j-i>best[1]-best[0]): best=(i,j)
        if not best: return P
        i,j=best; P=np.vstack([P[:i+1],P[j:]]); P=resample(P,4.0)
        P=np.stack([gaussian_filter1d(P[:,c],6,mode='nearest') for c in (0,1)],1)
CUTN=700
def build(k=1.5):
    pre=tomap(np.array(R['pre'])); post=tomap(np.array(R['post']))
    pre=cutloops(exaggerate(pre,k=k)); post=cutloops(exaggerate(post,k=k))
    # pre: drop the part within 260 studs of the north end, then join with a Hermite curve entering against 'out'
    N=ends['N']; S=ends['S']
    i=np.where(np.linalg.norm(pre-N['p'],axis=1)>300)[0]; i=i[i<len(pre)-5].max() if True else 0
    # keep from start to the last point farther than 300 from the join
    cut=np.max(np.where(np.linalg.norm(pre-N['p'],axis=1)>300)[0][: ]); cut=min(cut,len(pre)-1)
    far=np.linalg.norm(pre-N['p'],axis=1)
    j=len(pre)-1
    while j>0 and far[j]<CUTN: j-=1
    t0=pre[j]-pre[j-3]; t0/=np.linalg.norm(t0)
    pre=np.vstack([pre[:j+1],hermite(pre[j],t0,N['p'],-N['out'],80)[1:]])
    far=np.linalg.norm(post-S['p'],axis=1); j=0
    while j<len(post)-1 and far[j]<300: j+=1
    t1=post[j+3]-post[j]; t1/=np.linalg.norm(t1)
    post=np.vstack([hermite(S['p'],S['out'],post[j],t1,80),post[j+1:]])
    pre=min_radius_fix(resample(pre,4.0)); post=min_radius_fix(resample(post,4.0))
    return pre,post
if __name__=='__main__':
    pre,post=build()
    L=lambda P: np.linalg.norm(np.diff(P,axis=0),axis=1).sum()
    print('pre',L(pre),'post',L(post),'total new',L(pre)+L(post),'with old',L(pre)+L(post)+25704, 'shown km',(L(pre)+L(post)+25704)*0.14/1000)
    # clearance checks
    oldroad=unary_union([Polygon(t[:,[0,2]]).buffer(0.5) for t in T[road]])
    for nm,P in (('pre',pre),('post',post)):
        ls=LineString(P[40:-40] if nm=='post' else P[:-40]); print(nm,'to old road',round(ls.distance(oldroad),1))
        # self clearance: points far along the route but close in space
        from scipy.spatial import cKDTree
        tr=cKDTree(P); pairs=tr.query_pairs(110); bad=[(i,j) for i,j in pairs if abs(i-j)*4>400]
        print(nm,'self-close pairs',len(bad), (P[bad[0][0]].round(), P[bad[0][1]].round()) if bad else '')
    print('pre-post dist',LineString(pre).distance(LineString(post)))
    np.save('pre.npy',pre); np.save('post.npy',post)
    import json; json.dump({k:{kk:(vv.tolist() if hasattr(vv,'tolist') else vv) for kk,vv in v.items()} for k,v in ends.items()},open('ends.json','w'))
