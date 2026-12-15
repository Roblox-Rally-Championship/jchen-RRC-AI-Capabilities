#!/usr/bin/env python3
"""SmoothRoad.py  (RRC stage kit, pass 6 of Rallye Sanremo SS4 Apricale, 2026-11-28)

One-generation smooth road collision from the FINAL visual road mesh (Road_* MapMeshes).
Pipeline (each step writes .npz files into the work dir):
  1 parse   roadmesh.txt (dump from SRA_Kit.SmoothRoad.dumpRoadMesh() in Studio)  -> rm.npz
  2 weld    weld cell borders (KD-tree, 0.03)                                   -> weld.npz
  3 edges   boundary loop, start/end caps (needs path.txt = PaceNote Path nodes) -> loop.npy
  4 sect    left/right edge polylines + flat rungs (visual cross-sections)       -> sides.npz
  5 dense   dense rungs (<=2 studs, <=DANG deg), smoothing spline profile h(s)   -> dense.npz
  6 build   greedy adaptive pieces: full-width rungs, flat (helicoid) heights, MLS heights
            only at junction mouths, apex fans at hairpin pivots, geometric lanes on graded
            tight curves, 0.6 margin, vertical tol 0.045, lateral 0.55, max 120 long   -> ctris.npy
  7 pack    zstd+base64 vertex/index payload for Studio                          -> tri.z64
Run:  python3 SmoothRoad.py WORKDIR            (needs numpy, scipy, zstandard; not Blender's python)
Env:  DANG=3 KAPG=0.02 SNAPG=0.02 TOLV=0.045 MARGIN=0.6 CREASE=1.0
Then in Studio: SmoothRoad.build(payloadBase64) -> folder; SmoothRoad.scan(...) for the gate.
Never os.walk OneDrive; work in a stage folder.
"""
import os, sys
WORK = sys.argv[1] if len(sys.argv) > 1 else "."
os.chdir(WORK)
for k, v in (("DANG","3"),("KAPG","0.02"),("SNAPG","0.02")): os.environ.setdefault(k, v)
import types
def _module(name, src):
    m = types.ModuleType(name); exec(compile(src, name + ".py", "exec"), m.__dict__); sys.modules[name] = m; return m
SURF_SRC = r'''
import numpy as np
from collections import defaultdict
class Surf:
    def __init__(s,V,T,cell=8.0):
        s.V=V;s.T=T;s.cell=cell
        a,b,c=V[T[:,0]],V[T[:,1]],V[T[:,2]]
        n=np.cross(b-a,c-a); s.n=n/np.linalg.norm(n,axis=1)[:,None]; s.n[s.n[:,1]<0]*=-1
        s.a2=a[:,[0,2]];s.b2=b[:,[0,2]];s.c2=c[:,[0,2]];s.ay=a[:,1];s.by=b[:,1];s.cy=c[:,1]
        mn=np.minimum(np.minimum(s.a2,s.b2),s.c2);mx=np.maximum(np.maximum(s.a2,s.b2),s.c2)
        s.g=defaultdict(list)
        i0=np.floor(mn/cell).astype(int);i1=np.floor(mx/cell).astype(int)
        for t in range(len(T)):
            for x in range(i0[t,0],i1[t,0]+1):
                for z in range(i0[t,1],i1[t,1]+1): s.g[(x,z)].append(t)
    def query(s,P):  # P: (n,2) plan -> heights (nan miss), tri index, normal
        P=np.asarray(P,float);H=np.full(len(P),np.nan);TI=np.full(len(P),-1)
        keys=np.floor(P/s.cell).astype(int)
        groups=defaultdict(list)
        for i,k in enumerate(map(tuple,keys)): groups[k].append(i)
        for k,idx in groups.items():
            ts=s.g.get(k)
            if not ts: continue
            ts=np.array(ts);idx=np.array(idx);p=P[idx]
            a=s.a2[ts];b=s.b2[ts];c=s.c2[ts]
            v0=b-a;v1=c-a;den=v0[:,0]*v1[:,1]-v0[:,1]*v1[:,0]
            d=p[:,None,:]-a[None]
            u=(d[...,0]*v1[None,:,1]-d[...,1]*v1[None,:,0])/den[None]
            v=(v0[None,:,0]*d[...,1]-v0[None,:,1]*d[...,0])/den[None]
            ins=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)
            hit=ins.any(1)
            j=np.argmax(ins,1)
            tt=ts[j];uu=u[np.arange(len(idx)),j];vv=v[np.arange(len(idx)),j]
            h=s.ay[tt]+uu*(s.by[tt]-s.ay[tt])+vv*(s.cy[tt]-s.ay[tt])
            H[idx[hit]]=h[hit];TI[idx[hit]]=tt[hit]
        return H,TI
def scanpts(path,off,step=0.5,maxlen=None):
    out=[];tot=0
    for k in range(1,len(path)):
        a,b=path[k-1],path[k];seg=b-a;L=np.hypot(seg[0],seg[2])
        if L<=0: continue
        d=np.array([seg[0],seg[2]])/L;side=np.array([-d[1],d[0]])
        n=int(L//step)
        for i in range(n):
            p=a+seg*(i/n);out.append([p[0]+side[0]*off,p[2]+side[1]*off]);tot+=L/n
        if maxlen and tot>maxlen: break
    return np.array(out)
def metrics(S,P):
    H,TI=S.query(P);miss=np.isnan(H).sum()
    ok=~np.isnan(H);H2=H.copy()
    # fill misses forward
    for i in range(len(H2)):
        if np.isnan(H2[i]): H2[i]=H2[i-1] if i else 0
    d2=np.abs(H2[2:]-2*H2[1:-1]+H2[:-2])
    N=S.n[np.maximum(TI,0)]
    dot=np.clip((N[1:]*N[:-1]).sum(1),-1,1);ang=np.degrees(np.arccos(dot));ang[(TI[1:]<0)|(TI[:-1]<0)]=0
    return dict(n=len(P),miss=int(miss),sp03=int((d2>0.03).sum()),sp05=int((d2>0.05).sum()),max2=float(d2.max()),k2=int((ang>2).sum()),k5=int((ang>5).sum()),maxk=float(ang.max()),side=int((N[:,1]<0.7).sum())),d2,ang
def scanpts_smooth(path,off,step=0.5,win=20):
    P=path[:,[0,2]];seg=np.linalg.norm(np.diff(P,axis=0),axis=1);s=np.r_[0,np.cumsum(seg)]
    x=np.arange(0,s[-1],step)
    X=np.interp(x,s,P[:,0]);Z=np.interp(x,s,P[:,1])
    i0=np.clip(np.arange(len(x))-win,0,len(x)-1);i1=np.clip(np.arange(len(x))+win,0,len(x)-1)
    t=np.c_[X[i1]-X[i0],Z[i1]-Z[i0]];t/=np.linalg.norm(t,axis=1)[:,None]
    side=np.c_[-t[:,1],t[:,0]]
    return np.c_[X,Z]+side*off
'''
MLS_SRC = r'''
import numpy as np,os
from scipy.spatial import cKDTree
d=np.load('weld.npz');V=d['V'];T=d['T']
if not os.path.exists('cloud.npy'):
    a,b,c=V[T[:,0]],V[T[:,1]],V[T[:,2]]
    pts=[]
    for i in range(len(T)):
        e=max(np.linalg.norm((b[i]-a[i])[[0,2]]),np.linalg.norm((c[i]-a[i])[[0,2]]),np.linalg.norm((c[i]-b[i])[[0,2]]))
        n=int(np.clip(np.ceil(e/0.9),1,200))
        u,v=np.meshgrid(np.arange(n+1),np.arange(n+1));m=u+v<=n;u=u[m]/n;v=v[m]/n
        pts.append(a[i]+(b[i]-a[i])*u[:,None]+(c[i]-a[i])*v[:,None])
    cl=np.concatenate(pts)
    # dedupe on 0.3 grid
    q=np.round(cl[:,[0,2]]/0.8).astype(np.int64);_,ix=np.unique(q,axis=0,return_index=True);cl=cl[ix]
    np.save('cloud.npy',cl)
CL=np.load('cloud.npy');TR=cKDTree(CL[:,[0,2]])
def F(P2,sig=1.5,k=48):
    sig=np.broadcast_to(np.asarray(sig,float),(len(P2),)).copy() if np.ndim(sig) else sig
    if np.ndim(sig):
        out=np.empty(len(P2));bins=np.round(sig*2)/2
        for b in np.unique(bins):
            m=bins==b;kk=int(np.clip(np.pi*(2.6*b)**2*1.56,48,1500));out[m]=F(P2[m],float(b),kk)
        return out
    return _F(P2,sig,k)
def _F(P2,sig,k):
    P2=np.asarray(P2,float);out=np.empty(len(P2))
    for s in range(0,len(P2),50000):
        p=P2[s:s+50000];dd,ii=TR.query(p,k=k)
        q=CL[ii];dx=q[...,0]-p[:,None,0];dz=q[...,2]-p[:,None,1];h=q[...,1]
        w=np.exp(-0.5*(dd/sig)**2)
        # weighted plane fit h = a + b dx + c dz
        S0=w.sum(1);Sx=(w*dx).sum(1);Sz=(w*dz).sum(1);Sxx=(w*dx*dx).sum(1);Szz=(w*dz*dz).sum(1);Sxz=(w*dx*dz).sum(1)
        Sh=(w*h).sum(1);Sxh=(w*dx*h).sum(1);Szh=(w*dz*h).sum(1)
        A=np.stack([np.stack([S0,Sx,Sz],-1),np.stack([Sx,Sxx,Sxz],-1),np.stack([Sz,Sxz,Szz],-1)],-2)
        A+=np.eye(3)[None]*1e-6*S0[:,None,None]
        bb=np.stack([Sh,Sxh,Szh],-1)
        out[s:s+50000]=np.linalg.solve(A,bb[...,None])[:,0,0]
    return out
'''
PARSE_SRC = r'''
import numpy as np
L=open('roadmesh.txt').read().split('\n')
i=0;V=[];F=[];names=[]
while i<len(L):
    h=L[i].split(); assert h[0]=='M',h
    nv,nf=int(h[2]),int(h[3]); base=len(V)
    for k in range(nv): V.append([float(x) for x in L[i+1+k].split()])
    for k in range(nf): F.append([int(x)+base for x in L[i+1+nv+k].split()]+[len(names)])
    names.append(h[1]); i+=1+nv+nf
V=np.array(V);F=np.array(F)
np.savez('rm.npz',V=V,F=F,names=np.array(names))
print(V.shape,F.shape)
'''
WELD2_SRC = r'''
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import connected_components
from scipy.sparse import coo_matrix
from collections import Counter,defaultdict
d=np.load('rm.npz');V0=d['V'];F0=d['F']
tr=cKDTree(V0); pr=np.array(list(tr.query_pairs(0.03)))
n=len(V0)
g=coo_matrix((np.ones(len(pr)),(pr[:,0],pr[:,1])),shape=(n,n))
nc,lab=connected_components(g,directed=False)
V=np.zeros((nc,3));np.add.at(V,lab,V0);V/=np.bincount(lab)[:,None]
T=lab[F0[:,:3]]
ok=(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])
print('dropped collapsed faces',(~ok).sum());T=T[ok]
E=Counter()
for t in T:
  for x,y in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])): E[(min(x,y),max(x,y))]+=1
bd=[e for e,v in E.items() if v==1]
adj=defaultdict(list)
for x,y in bd: adj[x].append(y);adj[y].append(x)
print('deg',Counter(len(v) for v in adj.values()),'nonmanifold',sum(v>2 for v in E.values()))
seen=set();loops=[]
for s in adj:
  if s in seen: continue
  loop=[s];seen.add(s);prev=None;cur=s
  while True:
    nx=[k for k in adj[cur] if k!=prev and k not in seen]
    if not nx: break
    prev,cur=cur,nx[0];loop.append(cur);seen.add(cur)
  loops.append(loop)
L=sorted(loops,key=len)
print('verts',nc,'loops',len(L),[len(l) for l in L][-6:],[len(l) for l in L][:20])
for l in L[:-1][:15]:
  P=V[l]; print(len(l), P.mean(0).round(1), 'span',np.ptp(P,0).round(2))
np.savez('weld.npz',V=V,T=T)
'''
EDGES_SRC = r'''
import numpy as np
from collections import Counter,defaultdict
d=np.load('weld.npz');V=d['V'];T=d['T']
P=np.loadtxt('path.txt')
E=Counter()
for t in T:
  for x,y in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])): E[(min(x,y),max(x,y))]+=1
bd=[e for e,v in E.items() if v==1]
adj=defaultdict(list)
for x,y in bd: adj[x].append(y);adj[y].append(x)
# main loop walk, handling degree 4 by choosing continuing direction
start=max(adj,key=lambda k:0)
# pick a degree-2 vertex
s=next(k for k in adj if len(adj[k])==2)
loop=[s];prev=None;cur=s;used=set()
while True:
  cand=[k for k in adj[cur] if k!=prev and (min(cur,k),max(cur,k)) not in used]
  if not cand: break
  if len(cand)>1 and prev is not None:
    # choose the one with smallest turn
    dprev=V[cur]-V[prev]
    cand.sort(key=lambda k: -np.dot((V[k]-V[cur])/np.linalg.norm(V[k]-V[cur]),dprev/np.linalg.norm(dprev)))
  nx=cand[0];used.add((min(cur,nx),max(cur,nx)));prev,cur=cur,nx
  if cur==s: break
  loop.append(cur)
print('loop len',len(loop))
loop=np.array(loop)
# caps: boundary edges near path ends
def nearest_edge(pt):
  m=(V[loop]+V[np.roll(loop,-1)])/2
  i=np.argmin(np.linalg.norm(m[:,[0,2]]-pt[[0,2]],axis=1));return i
for pt in (P[0],P[-1]):
  i=nearest_edge(pt);a,b=loop[i],loop[(i+1)%len(loop)]
  print('cap edge',i,V[a].round(2),V[b].round(2),'len',np.linalg.norm(V[a]-V[b]).round(2),'dist to path end',np.linalg.norm(((V[a]+V[b])/2-pt)[[0,2]]).round(1))
A=V[loop];B=V[np.roll(loop,-1)]
L=np.linalg.norm(A-B,axis=1);dy=np.abs(A[:,1]-B[:,1])
c=np.where((dy<0.003)&(L>12))[0]
print('candidate caps',len(c))
for i in c[:20]: print(i,A[i].round(1),L[i].round(2), 'prev len',L[i-1].round(1),'next',L[(i+1)%len(L)].round(1))
np.save('loop.npy',loop)
if len(c)!=2:
    # pick the cap candidates nearest the path start and end
    m=(A+B)/2
    c=np.array([c[np.argmin(np.linalg.norm((m[c]-P[0])[:,[0,2]],axis=1))],c[np.argmin(np.linalg.norm((m[c]-P[-1])[:,[0,2]],axis=1))]])
np.save('caps.npy',np.array(sorted(c)))
'''
SECT_SRC = r'''
import numpy as np
from collections import Counter
d=np.load('weld.npz');V=d['V'];T=d['T'];loop=np.load('loop.npy')
n=len(loop); _c=np.load('caps.npy'); c1,c0=int(_c[0]),int(_c[1])
sideA=np.concatenate([loop[c0+1:],loop[:c1+1]])   # from start cap to end cap
sideB=loop[c1+1:c0+1][::-1]
print(len(sideA),len(sideB),V[sideA[0]].round(1),V[sideB[0]].round(1),V[sideA[-1]].round(1),V[sideB[-1]].round(1))
posA={v:i for i,v in enumerate(sideA)};posB={v:i for i,v in enumerate(sideB)}
print('interior verts',len(V)-len(loop))
rungs=set();other=0
for t in T:
  for x,y in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])):
    if x in posA and y in posB: rungs.add((posA[x],posB[y]))
    elif y in posA and x in posB: rungs.add((posA[y],posB[x]))
R=sorted(rungs)
flat=[(a,b) for a,b in R if abs(V[sideA[a],1]-V[sideB[b],1])<0.003]
print('rungs',len(R),'flat',len(flat))
# monotone?
fa=np.array(flat)
print('B monotone violations',(np.diff(fa[:,1])<0).sum(), 'A dup',(np.diff(fa[:,0])==0).sum(),'B dup',(np.diff(fa[:,1])==0).sum())
np.savez('sides.npz',A=sideA,B=sideB,flat=fa)
'''
DENSE_SRC = r'''
import numpy as np
from scipy.interpolate import UnivariateSpline, CubicSpline
d=np.load('weld.npz');V=d['V'];T=d['T']
sd=np.load('sides.npz');A,B,fl=sd['A'],sd['B'],sd['flat']
PA=V[A];PB=V[B]
def arclen(P):
    return np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(P[:,[0,2]],axis=0),axis=1))])
sA=arclen(PA);sB=arclen(PB)
def at(P,s,x):  # point on polyline at arclength x
    i=np.clip(np.searchsorted(s,x)-1,0,len(s)-2);t=(x-s[i])/np.maximum(s[i+1]-s[i],1e-9);t=np.clip(t,0,1)
    return P[i]+(P[i+1]-P[i])*t[:,None]
# anchors
aA=sA[fl[:,0]];aB=sB[fl[:,1]]
LA=PA[fl[:,0]];RB=PB[fl[:,1]];C=(LA+RB)/2
sc=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(C[:,[0,2]],axis=0),axis=1))])
h=C[:,1]
# gap flags: anchor interval with extra side vertices or long
nA=np.diff(fl[:,0]);nB=np.diff(fl[:,1]);ds=np.diff(sc)
gapI=(nA>1)|(nB>1)|(ds>9.5)
print('anchors',len(C),'gap intervals',gapI.sum())
# smooth profile: smoothing spline on anchors (dedupe tiny ds)
keep=np.concatenate([[True],ds>0.3])
ss,hh=sc[keep],h[keep]
w=np.ones(len(ss))
sp=UnivariateSpline(ss,hh,w=w/0.01,s=len(ss)*0.1,k=3)
res=sp(ss)-hh
print('spline residual vs anchors: max',np.abs(res).max().round(4),'p99',np.percentile(np.abs(res),99).round(4))
g=sp.derivative()(ss);c2=sp.derivative(2)(ss)
print('grade max',np.abs(g).max().round(4),'Rv min',(1/np.abs(c2).max()).round(0))
# dense rungs
import os
DANG=float(os.environ.get("DANG","0.5"))
rows=[]  # sA,sB,s,gapflag
for k in range(len(C)-1):
    a0,a1,b0,b1=aA[k],aA[k+1],aB[k],aB[k+1]
    u0=(RB[k]-LA[k])[[0,2]];u1=(RB[k+1]-LA[k+1])[[0,2]]
    dth=abs(np.arctan2(u0[0]*u1[1]-u0[1]*u1[0],u0@u1))
    n=int(max(1,np.ceil(ds[k]/2.0),np.ceil(np.degrees(dth)/DANG)))
    for t in np.arange(n)/n:
        rows.append((a0+(a1-a0)*t,b0+(b1-b0)*t,sc[k]+ds[k]*t,gapI[k] and t>0, k))
rows.append((aA[-1],aB[-1],sc[-1],False,len(C)-1))
R=np.array(rows)
L=at(PA,sA,R[:,0]);Rr=at(PB,sB,R[:,1])
print('dense rungs',len(R))
np.savez('dense.npz',L=L,R=Rr,s=R[:,2],gap=R[:,3].astype(bool),anc=R[:,4].astype(int),hs=sp(R[:,2]),sc=sc,h=h)
'''
BUILD2_SRC = r'''
import numpy as np, os, sys, warnings
warnings.filterwarnings('ignore')
from surf import Surf
from mls import F as MLS
d=np.load('weld.npz');S=Surf(d['V'],d['T'])
D=np.load('dense.npz');L=D['L'].copy();R=D['R'].copy();hs=D['hs'];gap=D['gap'];anc=D['anc']
N=len(L)
# --- apex trimming: hairpin fans whose inner edge barely moves get a disc of radius rho cut out, filled later with a cone fan
APX=[]
_u=(R-L)[:,[0,2]];_u/=np.linalg.norm(_u,axis=1)[:,None]
for side in (0,1):
    E=(L if side==0 else R)[:,[0,2]];O=(R if side==0 else L)[:,[0,2]]
    stE=np.linalg.norm(np.diff(E,axis=0),axis=1);stO=np.linalg.norm(np.diff(O,axis=0),axis=1)
    slow=stE<0.3*np.maximum(stO,1e-6)
    idx=np.where(slow)[0]
    if not len(idx): continue
    runs=np.split(idx,np.where(np.diff(idx)>24)[0]+1)
    for r in runs:
        a,b=r[0],r[-1]+1
        d0=_u[a];d1=_u[b];rot=np.degrees(abs(np.arctan2(d0[0]*d1[1]-d0[1]*d1[0],d0@d1)))
        if rot<12 and (b-a)<20: continue
        P=E[a:b+1].mean(0);rho=max(1.5,0.5+np.linalg.norm(E[a:b+1]-P,axis=1).max())
        if rho>4.5: continue
        # rungs whose inner point lies within rho
        lo,hi=a,b
        while lo>0 and np.linalg.norm(E[lo-1]-P)<rho: lo-=1
        while hi<N-1 and np.linalg.norm(E[hi+1]-P)<rho: hi+=1
        sg=1 if side==0 else -1
        for k in range(lo,hi+1):
            e=E[k];dvec=_u[k]*sg  # inward direction along rung (towards other edge)
            w=e-P;bq=2*(w@dvec);cq=w@w-rho*rho
            t=(-bq+np.sqrt(max(bq*bq-4*cq,0)))/2
            ne=e+dvec*t
            if side==0: L[k,0],L[k,2]=ne
            else: R[k,0],R[k,2]=ne
        APX.append((side,P,lo,hi,rho))
# monotone edges: no backward steps along the centre direction
_cc=((L+R)/2)[:,[0,2]];_fw=np.gradient(_cc,axis=0);_fw/=np.maximum(np.linalg.norm(_fw,axis=1),1e-9)[:,None]
nback=0
for Ed in (L,R):
    for k in range(N-1):
        st=(Ed[k+1]-Ed[k])[[0,2]]
        if st@_fw[k]<0: Ed[k+1,[0,2]]=Ed[k,[0,2]];nback+=1
APXN=nback
print('apexes',[(s_,P_.round(1).tolist(),lo_,hi_,round(r_,2)) for s_,P_,lo_,hi_,r_ in APX])
E_=lambda k,dflt:float(os.environ.get(k,dflt))
RINF=E_("RINF",0.5);MARGIN=E_('MARGIN',0.6);TOLV=E_('TOLV',0.045);TOLLAT=0.55;MAXLEN=120;CREASE=E_('CREASE',1.0);MAXM=int(E_('MAXM',12));SNAP=0.02;SNAPG=E_('SNAPG',1.0)
# gap mask (dense rungs in junction intervals) grown by 3 rungs
G=gap.copy()
for s in range(1,4): G[:-s]|=gap[s:];G[s:]|=gap[:-s]
# curvature-based sigma
_c=((L+R)/2)[:,[0,2]];_t=np.gradient(_c,axis=0);_t/=np.maximum(np.linalg.norm(_t,axis=1),1e-9)[:,None]
TH_=np.unwrap(np.arctan2(_t[:,1],_t[:,0]));SC=np.r_[0,np.cumsum(np.linalg.norm(np.diff(_c,axis=0),axis=1))]
_lo=np.searchsorted(SC,SC-6);_hi=np.clip(np.searchsorted(SC,SC+6),0,N-1)
KAP=np.abs(TH_[_hi]-TH_[_lo])/np.maximum(SC[_hi]-SC[_lo],1)
SIG=np.clip(1.5+60*KAP,1.5,6.0)
hL=hs.copy();hR=hs.copy()
gi=np.where(G)[0]
# blend weight: 1 inside gap intervals, ramping to 0 over BL studs of centre arc outside
BL=12.0
KAPG=E_('KAPG',0.02)
gidx=np.where(gap&(KAP<KAPG))[0]
dist=np.full(N,1e9)
if len(gidx):
    # distance in arc to nearest gap rung
    gs=SC[gidx];pos=np.searchsorted(gs,SC)
    lo=gs[np.clip(pos-1,0,len(gs)-1)];hi=gs[np.clip(pos,0,len(gs)-1)]
    dist=np.minimum(np.abs(SC-lo),np.abs(SC-hi))
WB=np.clip(1-dist/BL,0,1)
G=WB>0
gi=np.where(G)[0]
hL[gi]=hs[gi]+WB[gi]*(MLS(L[gi][:,[0,2]],SIG[gi])-hs[gi]);hR[gi]=hs[gi]+WB[gi]*(MLS(R[gi][:,[0,2]],SIG[gi])-hs[gi])
GS=E_('GS',3.0)
for Ed,hE in ((L,hL),(R,hR)):
    arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(Ed[:,[0,2]],axis=0),axis=1))]+SC  # mix edge+centre arc so pivots still progress
    res=hE-hs
    runs=np.split(gi,np.where(np.diff(gi)>1)[0]+1) if len(gi) else []
    for r in runs:
        x=arc[r];y=res[r];o=y.copy()
        for q in range(len(r)):
            w=np.exp(-0.5*((x-x[q])/GS)**2);o[q]=(w*y).sum()/w.sum()
        hE[r]=hs[r]+o*WB[r]
# margins
u=(R-L)[:,[0,2]];W=np.linalg.norm(u,axis=1);u/=W[:,None]
mL=np.full(N,MARGIN);mR=np.full(N,MARGIN)
fw=np.gradient(_c,axis=0)
for side,P_,lo_,hi_,r_ in APX:
    (mL if side==0 else mR)[max(0,lo_-2):hi_+3]=0
for it in range(60):
    L2=L[:,[0,2]]-u*mL[:,None];R2=R[:,[0,2]]+u*mR[:,None]
    bl=np.where(((L2[1:]-L2[:-1])*fw[:-1]).sum(1)<=1e-6)[0];br=np.where(((R2[1:]-R2[:-1])*fw[:-1]).sum(1)<=1e-6)[0]
    if len(bl)==0 and len(br)==0: break
    for k in bl: mL[max(0,k-1):k+3]=0
    for k in br: mR[max(0,k-1):k+3]=0
L2=L[:,[0,2]]-u*mL[:,None];R2=R[:,[0,2]]+u*mR[:,None]
npiv=0;CONE_R=E_('CONE_R',3.0)
for E,hE,O in ((L2,hL,R2),(R2,hR,L2)):
    stE=np.linalg.norm(np.diff(E,axis=0),axis=1);stO=np.linalg.norm(np.diff(O,axis=0),axis=1)
    slow=np.r_[stE<0.3*np.maximum(stO,1e-6),False]
    k=0
    while k<N-1:
        j=k
        while j+1<N and np.linalg.norm(E[j+1]-E[k])<(SNAPG if G[k] else SNAP): j+=1
        if j>k: E[k:j+1]=E[k:j+1].mean(0); hE[k:j+1]=hE[k:j+1].mean(); npiv+=1
        k=j+1
Lp=np.c_[L2[:,0],hL,L2[:,1]];Rp=np.c_[R2[:,0],hR,R2[:,1]]
print('gap rungs',G.sum(),'margin0 L/R',(mL==0).sum(),(mR==0).sum(),'pivots',npiv)
# targets
FR=np.linspace(0,1,9)
TP=L[:,None,:]+(R-L)[:,None,:]*FR[None,:,None]
TH=np.repeat(hs[:,None],len(FR),1)
TH[gi]=hs[gi][:,None]+WB[gi][:,None]*(MLS(TP[gi][:,:,[0,2]].reshape(-1,2),np.repeat(SIG[gi],len(FR))).reshape(len(gi),len(FR))-hs[gi][:,None])
def fracs(i,j,M):
    if M==1: return np.array([0.,1.])
    a=(Rp[i]-Lp[i])[[0,2]];b=(Rp[j]-Lp[j])[[0,2]]
    dth=np.arctan2(a[0]*b[1]-a[1]*b[0],a@b)
    arc=max(SC[j]-SC[i],1e-3);w=(W[i]+W[j])/2
    if abs(dth)<1e-4: return np.linspace(0,1,M+1)
    r=arc/abs(dth)
    rin=max(r-w/2,RINF);rout=r+w/2
    k=np.arange(M+1)/M;rr=rin*(rout/rin)**k;f=(rr-rin)/(rout-rin)
    # which side is inner? rotation sign: rung direction L->R rotating; if dth>0 (ccw) ...
    # inner side = side whose edge moves less
    if np.linalg.norm(L2[j]-L2[i])<np.linalg.norm(R2[j]-R2[i]): return f      # L inner
    return 1-f[::-1]
def cell_tris(i,j,M):
    f=fracs(i,j,M)
    Pi=Lp[i]+(Rp[i]-Lp[i])*f[:,None];Pj=Lp[j]+(Rp[j]-Lp[j])*f[:,None]
    tris=[]
    for m in range(M):
        a,b,c,dd=Pi[m],Pi[m+1],Pj[m+1],Pj[m]
        if np.linalg.norm(a-c)<=np.linalg.norm(b-dd): tris+= [(a,b,c),(a,c,dd)]
        else: tris+= [(a,b,dd),(b,c,dd)]
    return np.array(tris)
def _sgn():
    t=cell_tris(0,5,1);return np.sign(plan_area(t)).mean()
def plan_area(t): return ((t[:,1,0]-t[:,0,0])*(t[:,2,2]-t[:,0,2])-(t[:,1,2]-t[:,0,2])*(t[:,2,0]-t[:,0,0]))/2
def normals(t):
    n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1),1e-12)[:,None];n[n[:,1]<0]*=-1;return n
def surf_h(tris,P):
    tris=tris[np.abs(plan_area(tris))>1e-5]
    a=tris[:,0][:,[0,2]];b=tris[:,1][:,[0,2]];c=tris[:,2][:,[0,2]]
    v0=b-a;v1=c-a;den=v0[:,0]*v1[:,1]-v0[:,1]*v1[:,0]
    dd=P[:,None,:]-a[None]
    uu=(dd[...,0]*v1[None,:,1]-dd[...,1]*v1[None,:,0])/den[None]
    vv=(v0[None,:,0]*dd[...,1]-v0[None,:,1]*dd[...,0])/den[None]
    out=np.minimum(np.minimum(uu,vv),1-uu-vv);j=np.argmax(out,1);r=np.arange(len(P))
    t=tris[j];return t[:,0,1]+uu[r,j]*(t[:,1,1]-t[:,0,1])+vv[r,j]*(t[:,2,1]-t[:,0,1])
def crease_ok(t):
    a=np.abs(plan_area(t))
    for m in range(0,len(t),2):
        if a[m]<0.02 or a[m+1]<0.02: continue
        n=normals(t[m:m+2]);ang=np.degrees(np.arccos(np.clip(n[0]@n[1],-1,1)))
        if ang<=CREASE: continue
        return False
    return True
def test(i,j):
    if SC[j]-SC[i]>MAXLEN: return None,'len'
    if any((i<b_<j) for b_ in BRK): return None,'brk'
    if j>i+1:
        for E,mm_ in ((L2,mL),(R2,mR)):
            a=E[i];b=E[j];ab=b-a;Lab=np.linalg.norm(ab)
            if Lab<1e-6: continue
            nrm=np.array([-ab[1],ab[0]])/Lab
            dist=(E[i+1:j]-a)@nrm
            cen=((L2[i+1:j]+R2[i+1:j])/2-a)@nrm
            out=dist*np.sign(-cen)
            mm=mm_[i+1:j];lim=np.where(mm>0.1,np.minimum(TOLLAT,mm-0.05),0.04)
            if (out-lim).max()>0: return None,'lat'
            if (-out).max()>1.5: return None,'lat_in'
    fwd=((L2[j]+R2[j])-(L2[i]+R2[i]))/2
    if (L2[j]-L2[i])@fwd<0 or (R2[j]-R2[i])@fwd<0: return None,'fold'
    P=TP[i+1:j].reshape(-1,3);Ht=TH[i+1:j].reshape(-1)
    # minimum lanes from helicoid geometry
    a_=(Rp[i]-Lp[i])[[0,2]];b_=(Rp[j]-Lp[j])[[0,2]]
    dth=abs(np.arctan2(a_[0]*b_[1]-a_[1]*b_[0],a_@b_));arc=max(SC[j]-SC[i],1e-3)
    gr=abs(hs[j]-hs[i])/arc
    M0=1
    if dth>1e-4 and gr>1e-4:
        r=arc/dth;w=(W[i]+W[j])/2;rin=max(r-w/2,RINF);rout=r+w/2
        M0=int(np.clip(np.ceil(np.log(rout/rin)/np.log(1+np.tan(np.radians(CREASE*0.8))/gr)),1,MAXM))
    for M in range(M0,MAXM+1):
        t=cell_tris(i,j,M);pa=plan_area(t)
        if np.abs(pa).max()<1e-5: return M,'ok'
        if (pa*SGN<-1e-6).any(): return None,'flip'
        if not crease_ok(t): continue
        if len(P):
            if np.abs(surf_h(t,P[:,[0,2]])-Ht).max()>TOLV: return None,'v'
        return M,'ok'
    return None,'crease'
SGN=np.sign(_sgn())
BRK=set()
for side_,P_,lo_,hi_,r_ in APX: BRK.update([lo_-1,hi_+1])
if __name__=='__main__':
    pieces=[];i=0;fails={}
    while i<N-1:
        best=None;j=i+1
        while j<N:
            M,why=test(i,j)
            if M is None: fails[why]=fails.get(why,0)+1;break
            best=(j,M);j+=1
        if best is None: best=(i+1,MAXM);fails['forced']=fails.get('forced',0)+1
        pieces.append((i,best[0],best[1]));i=best[0]
    Ms=np.array([p[2] for p in pieces])
    print('pieces',len(pieces),'fails',fails,'M hist',np.bincount(Ms))
    tris=[];tp=[]
    for pi,(i,j,M) in enumerate(pieces):
        for x in cell_tris(i,j,M):
            a,b,c=x;u_=(b-a)[[0,2]];v_=(c-a)[[0,2]]
            if abs(u_[0]*v_[1]-u_[1]*v_[0])/2<1e-4: continue
            tris.append(x);tp.append(pi)
    kept=np.array(sorted(set([p[0] for p in pieces]+[pieces[-1][1]])))
    for side,P_,lo_,hi_,r_ in APX:
        ks=kept[(kept>=max(lo_-1,0))&(kept<=min(hi_+1,N-1))]
        Ep=Lp if side==0 else Rp
        pts=[Ep[k] for k in ks]
        pp=np.array(pts);Am=np.c_[np.ones(len(pp)),pp[:,0]-P_[0],pp[:,2]-P_[1]]
        hA=np.linalg.lstsq(Am,pp[:,1],rcond=None)[0][0] if len(pp)>=3 else pp[:,1].mean()
        A3=np.array([P_[0],hA,P_[1]])
        for q in range(len(pts)-1):
            x=np.array([A3,pts[q],pts[q+1]]);u_=(x[1]-x[0])[[0,2]];v_=(x[2]-x[0])[[0,2]]
            if abs(u_[0]*v_[1]-u_[1]*v_[0])/2<1e-4: continue
            tris.append(x);tp.append(-1)
    tris=np.array(tris);np.save('tpiece.npy',np.array(tp))
    e=np.stack([np.linalg.norm(tris[:,1]-tris[:,0],axis=1),np.linalg.norm(tris[:,2]-tris[:,1],axis=1),np.linalg.norm(tris[:,0]-tris[:,2],axis=1)],1)
    alt=np.linalg.norm(np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]),axis=1)/e.max(1)
    print('tris',len(tris),'alt<0.2',(alt<0.2).sum())
    np.save('ctris.npy',tris);np.save('pieces2.npy',np.array(pieces))
'''

PACK_SRC = r'''
import numpy as np, base64, zstandard as zs
t=np.load('ctris.npy')
V=t.reshape(-1,3);q=np.round(V*1000).astype(np.int64)
u,inv=np.unique(q,axis=0,return_inverse=True)
order=[];seen={}
for k in inv.ravel():
    if k not in seen: seen[k]=len(order);order.append(k)
u2=u[order];idx=np.array([seen[k] for k in inv.ravel()],np.int64)
d=np.diff(np.vstack([[0,0,0],u2]),axis=0).astype(np.int32)
di=np.diff(np.r_[0,idx]).astype(np.int32)
def shuf(a): b=a.view(np.uint8).reshape(-1,4);return b.T.tobytes()
raw=np.array([len(u2),len(idx)],np.int32).tobytes()+shuf(d.ravel())+shuf(di)
open('tri.z64','wb').write(base64.b64encode(zs.ZstdCompressor(level=22).compress(raw)))
print('packed',len(u2),'verts',len(idx)//3,'tris')
'''
if __name__ == "__main__":
    _module("surf", SURF_SRC)
    for name, src in (("parse",PARSE_SRC),("weld",WELD2_SRC),("edges",EDGES_SRC),("sect",SECT_SRC),("dense",DENSE_SRC)):
        print("== step", name); exec(compile(src, name, "exec"), {"__name__": "__step__"})
    _module("mls", MLS_SRC)  # needs weld.npz (builds the visual point cloud)
    print("== step build"); exec(compile(BUILD2_SRC, "build", "exec"), {"__name__": "__main__"})
    print("== step pack"); exec(compile(PACK_SRC, "pack", "exec"), {"__name__": "__step__"})
