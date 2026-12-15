import numpy as np, json, math
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union
from geo import *
from center import T, road, resample
from gen_road import natural, profile, sm, E
import junc
HW=12.0          # new road half width (24 studs)
STUB_HW=8.5
def section(name):
    C=np.load(name+'.npy'); y=np.load(name+'_y.npy')
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(C,axis=0),axis=1))]
    hw=np.full(len(C),HW)
    if name=='pre':  jw=E['N']['w']/2; hw+= (jw-HW)*sm(1-(s[-1]-s)/260)
    else:            jw=E['S']['w']/2; hw+= (jw-HW)*sm(1-s/260)
    t=np.gradient(C,axis=0); t=np.stack([gaussian_filter1d(t[:,k],2,mode='nearest') for k in (0,1)],1); t/=np.linalg.norm(t,axis=1)[:,None]
    n=np.stack([-t[:,1],t[:,0]],1)          # left normal (x,z): N = (-tz, tx)
    return dict(name=name,C=C,y=y,s=s,hw=hw,t=t,n=n)
def stations(S, devxz=0.22, devy=0.03, maxlen=80.0):
    C,y,hw,s=S['C'],S['y'],S['hw'],S['s']; keep=[0]; k=0; N=len(C)
    while k<N-1:
        j=k+1; best=j
        while j<N and s[j]-s[k]<=maxlen:
            a,b=C[k],C[j]; ab=b-a; L=np.linalg.norm(ab)+1e-9; m=np.arange(k+1,j)
            if len(m):
                lat=np.abs((C[m]-a)@np.array([-ab[1],ab[0]])/L)
                f=(s[m]-s[k])/(s[j]-s[k]); yl=np.abs(y[m]-(y[k]+(y[j]-y[k])*f)); wl=np.abs(hw[m]-(hw[k]+(hw[j]-hw[k])*f))
                # edges deviate more than the centre in bends: lateral*(1+hw/R) ~ include via heading change
                dth=np.abs(np.arctan2(*S['t'][j][::-1])-np.arctan2(*S['t'][k][::-1])); dth=min(dth,2*np.pi-dth)
                if lat.max()>devxz or yl.max()>devy or wl.max()>0.15 or dth*hw[k]>0.9: break
            best=j; j+=1
        keep.append(best); k=best
    return np.array(keep)
if __name__=='__main__':
    for nm in ('pre','post'):
        S=section(nm); st=stations(S); print(nm,'stations',len(st),'of',len(S['C']),'tris',2*(len(st)-1), 'mean len',np.diff(S['s'][st]).mean().round(1))

def edges(S, st):
    C,y,hw,n=S['C'][st],S['y'][st],S['hw'][st],S['n'][st]
    L=np.c_[C+n*hw[:,None]]; R=np.c_[C-n*hw[:,None]]
    # snap the join to the old road's open end edge
    e=E['N'] if S['name']=='pre' else E['S']; idx=-1 if S['name']=='pre' else 0
    a=np.array(e['a'])[[0,2]]; b=np.array(e['b'])[[0,2]]; mid=(a+b)/2
    if np.dot(a-mid,n[idx])>0: L[idx],R[idx]=a,b
    else: L[idx],R[idx]=b,a
    poly=Polygon(np.vstack([L,R[::-1]])).buffer(0)
    return dict(poly=poly,C=C,y=y,hw=hw,n=n,L=L,R=R,s=S['s'][st],yL=y.copy(),yR=y.copy(),insL=[[] for _ in st],insR=[[] for _ in st])

def make_stubs(S, ED, allC, oldfoot, taken, allSec=None, allS=None):
    """side roads where OSM tracks leave the route; Panzerplatte style: a stub of the side road, flared mouth"""
    J=junc.find(S['name'],S['C']); out=[]
    Lsec=S['s'][-1]; tree_all=cKDTree(allC)
    J=sorted([j for j in J if j['dist']<80 and 350<j['s']<Lsec-350],key=lambda j:j['s'])
    for j in J:
        i=j['i']; c=S['C'][i]; t=S['t'][i]; n=S['n'][i]
        P=j['pts']-j['pts'][0]+c                     # side way geometry anchored on the route centre
        P=resample(P,6.0)
        if len(P)<8: continue
        d0=P[min(6,len(P)-1)]-c; d0/=np.linalg.norm(d0)
        side=1 if np.dot(d0,n)>0 else -1
        ang=math.degrees(math.acos(min(1,abs(np.dot(d0,t)))))
        if ang<38: continue
        if any(abs(j['s']-q)<140 and sd==side for q,sd in taken): continue
        # start at the main road edge
        k=np.argmax(np.linalg.norm(P-c,axis=1)>S['hw'][i]+1.0); P=P[k:]
        if len(P)<6: continue
        P=np.vstack([c+d0*(S['hw'][i]+0.0),P]); P=resample(P,6.0)
        # stop before another road / the old map
        keep=[0]
        for q in range(1,len(P)):
            hits=tree_all.query_ball_point(P[q],STUB_HW+HW+14)
            if any(not (allSec[h]==S['name'] and abs(allS[h]-j['s'])<220) for h in hits): break
            if oldfoot.contains(Point(P[q])): break
            if q*6>380: break
            keep.append(q)
        P=P[keep]
        if len(P)<12: continue
        taken.append((j['s'],side))
        out.append(dict(i=i,s=j['s'],side=side,P=P,hw_kind=j['hw'],ang=ang))
    return out

import triangle as TR
def interp_edge(ED, side, sq):
    """point on the main road's left/right edge at centre arc length sq (linear between stations)"""
    s=ED['s']; k=int(np.clip(np.searchsorted(s,sq)-1,0,len(s)-2)); f=(sq-s[k])/(s[k+1]-s[k])
    Pe=ED['L'] if side>0 else ED['R']; ye=ED['yL'] if side>0 else ED['yR']
    return k, Pe[k]+(Pe[k+1]-Pe[k])*f, ye[k]+(ye[k+1]-ye[k])*f
def stub_geometry(S, ED, sb):
    i=sb['i']; side=sb['side']; sj=S['s'][i]
    mw=min(STUB_HW/math.sin(math.radians(sb["ang"]))+13.0, 34.0)
    m1=interp_edge(ED,side,sj-mw); m2=interp_edge(ED,side,sj+mw)
    for (k,p,yv) in (m1,m2):
        (ED['insL'] if side>0 else ED['insR'])[k].append((float(np.dot(p-ED['C'][k],ED['n'][k]*0)+0), p, yv))
    Pe=ED['L'] if side>0 else ED['R']; ye=ED['yL'] if side>0 else ED['yR']
    mid=[(Pe[k],ye[k]) for k in range(len(ED['s'])) if sj-mw<ED['s'][k]<sj+mw]
    mouth=[(m1[1],m1[2])]+mid+[(m2[1],m2[2])]
    P=resample(sb['P'],12.0); n_=len(P)
    t=np.gradient(P,axis=0); t/=np.linalg.norm(t,axis=1)[:,None]; nn=np.stack([-t[:,1],t[:,0]],1)
    ds=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
    # height: from the main road edge, blend into the ground over 120 studs, grade cap 12 %
    y0=(m1[2]+m2[2])/2; yn=natural(P[:,0],P[:,1]); w=sm(ds/120.0); y=y0*(1-w)+yn*w
    for q in range(1,n_): y[q]=np.clip(y[q],y[q-1]-0.12*(ds[q]-ds[q-1]),y[q-1]+0.12*(ds[q]-ds[q-1]))
    hw=np.full(n_,STUB_HW); tail=ds>ds[-1]-40; hw[tail]*=0.6+0.4*(ds[-1]-ds[tail])/40
    Lp=P+nn*hw[:,None]; Rp=P-nn*hw[:,None]
    # first section = the two mouth points (left/right as seen walking out along the stub)
    a,b=m1[1],m2[1]
    if np.dot(a-P[0],nn[0])>0: Lp[0],Rp[0]=a,b; yl0,yr0=m1[2],m2[2]
    else: Lp[0],Rp[0]=b,a; yl0,yr0=m2[2],m1[2]; mouth=mouth[::-1]
    # second section halfway between flare and normal width
    for q,f in ((1,0.55),(2,0.22)):
        if n_>q+2: Lp[q]=P[q]+nn[q]*(hw[q]+(mw-hw[q])*f); Rp[q]=P[q]-nn[q]*(hw[q]+(mw-hw[q])*f)
    # no stub vertex may sit on (or within 2 studs of) the main road: pull flare points in, then move the section out
    MP=ED.get('poly')
    if MP is not None:
        from shapely.geometry import Point as _P
        for q in range(1,min(n_,6)):
            for _ in range(40):
                bad=[MP.distance(_P(Lp[q]))<2.0, MP.distance(_P(Rp[q]))<2.0]
                if not any(bad): break
                hwq=np.linalg.norm(Lp[q]-Rp[q])/2
                if hwq>hw[q]+0.2:
                    hwq=max(hw[q],hwq-1.0); Lp[q]=P[q]+nn[q]*hwq; Rp[q]=P[q]-nn[q]*hwq
                else:
                    P[q]=P[q]+(P[q]-P[q-1])/max(np.linalg.norm(P[q]-P[q-1]),1e-6)*1.5
                    Lp[q]=P[q]+nn[q]*hwq; Rp[q]=P[q]-nn[q]*hwq
    yL=y.copy(); yR=y.copy(); yL[0]=yl0; yR[0]=yr0
    sb.update(L=Lp,R=Rp,yL=yL,yR=yR,y=y,C=P,ds=ds,hw=hw,mouth=(m1[1],m2[1]),mouthpoly=mouth)
    return sb
def ladder(Lp,Rp,yL,yR,ins=None, sL=None):
    """triangles of a road strip; ins = per quad inserted edge points (left list, right list)"""
    V=[];F=[];UV=[]
    def add(p,yv,u,v): V.append([p[0],yv,p[1]]); UV.append([u,v]); return len(V)-1
    sL = sL if sL is not None else np.r_[0,np.cumsum(np.linalg.norm(np.diff((Lp+Rp)/2,axis=0),axis=1))]
    for k in range(len(Lp)-1):
        poly=[(Lp[k],yL[k],-1,sL[k])]
        if ins: poly+= [(p,yv,-1,None) for (_,p,yv) in sorted(ins[0][k],key=lambda e: np.linalg.norm(e[1]-Lp[k]))]
        poly+=[(Lp[k+1],yL[k+1],-1,sL[k+1]),(Rp[k+1],yR[k+1],1,sL[k+1])]
        if ins: poly+= [(p,yv,1,None) for (_,p,yv) in sorted(ins[1][k],key=lambda e: -np.linalg.norm(e[1]-Rp[k]))]
        poly+=[(Rp[k],yR[k],1,sL[k])]
        idx=[]
        for (p,yv,side,sv) in poly:
            if sv is None:   # inserted: arc position by projection
                a=(Lp[k] if side<0 else Rp[k]); b=(Lp[k+1] if side<0 else Rp[k+1]); f=np.clip(np.dot(p-a,b-a)/max(np.dot(b-a,b-a),1e-9),0,1); sv=sL[k]+(sL[k+1]-sL[k])*f
            hw_=np.linalg.norm(Lp[k]-Rp[k])/2
            idx.append(add(p,yv,side*hw_/24.0+0.5,sv/24.0))
        if len(poly)==4:
            a,b,c,d=idx   # L_k, L_k1, R_k1, R_k
            if np.linalg.norm(Lp[k]-Rp[k+1])<np.linalg.norm(Lp[k+1]-Rp[k]): F+=[[a,c,b],[a,d,c]]
            else: F+=[[a,d,b],[b,d,c]]
        else:
            pts=np.array([[V[i][0],V[i][2]] for i in idx]); seg=[[q,(q+1)%len(idx)] for q in range(len(idx))]
            try:
                tr=TR.triangulate(dict(vertices=pts,segments=seg),'pQ')
                if len(tr['vertices'])!=len(pts): raise ValueError
                for f_ in tr['triangles']: F.append([idx[f_[0]],idx[f_[1]],idx[f_[2]]])
            except Exception:
                for q in range(1,len(idx)-1): F.append([idx[0],idx[q],idx[q+1]])
    V=np.array(V);F=np.array(F);UV=np.array(UV)
    nrm=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); fl=nrm[:,1]<0; F[fl]=F[fl][:,[0,2,1]]
    return V,F,UV
def build_roads():
    old=unary_union([Polygon(t[:,[0,2]]).buffer(1) for t in T]).buffer(10)
    secs=[section(n) for n in ('pre','post')]
    allC=np.vstack([S['C'] for S in secs]); allSec=np.concatenate([[S['name']]*len(S['C']) for S in secs]); allS=np.concatenate([S['s'] for S in secs])
    out=dict(main=[],stubs=[])
    for S in secs:
        st=stations(S); ED=edges(S,st); taken=[]
        stubs=make_stubs(S,ED,allC,old,taken,allSec,allS)
        stubs=[stub_geometry(S,ED,sb) for sb in stubs]
        V,F,UV=ladder(ED['L'],ED['R'],ED['yL'],ED['yR'],(ED['insL'],ED['insR']),ED['s'])
        out['main'].append(dict(name=S['name'],V=V,F=F,UV=UV,ED=ED,S=S))
        for sb in stubs:
            v,f,uv=ladder(sb['L'][1:],sb['R'][1:],sb['yL'][1:],sb['yR'][1:])
            mp=sb['mouthpoly']; ring=[(p,yv) for p,yv in mp]+[(sb['R'][1],sb['yR'][1]),(sb['L'][1],sb['yL'][1])]
            pts=np.array([p for p,_ in ring]); seg=[[q,(q+1)%len(ring)] for q in range(len(ring))]
            try:
                tr=TR.triangulate(dict(vertices=pts,segments=seg),'pQ'); tf=tr['triangles']
                assert len(tr['vertices'])==len(pts)
            except Exception:
                tf=np.array([[0,q,q+1] for q in range(1,len(ring)-1)])
            b=len(v); mv=np.array([[p[0],yv,p[1]] for p,yv in ring]); muv=np.c_[mv[:,0],mv[:,2]]/24.0
            tf=np.array(tf)+b
            nrm=np.cross(mv[tf[:,1]-b]-mv[tf[:,0]-b],mv[tf[:,2]-b]-mv[tf[:,0]-b]); fl=nrm[:,1]<0; tf[fl]=tf[fl][:,[0,2,1]]
            v=np.vstack([v,mv]); f=np.vstack([f,tf]); uv=np.vstack([uv,muv])
            sb.update(V=v,F=f,UV=uv,sec=S['name']); out['stubs'].append(sb)
    return out
