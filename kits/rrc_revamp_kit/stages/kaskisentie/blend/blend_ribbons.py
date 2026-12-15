import numpy as np, re, json, pickle, collections, struct, sys
STAGE=sys.argv[1]; TAG=sys.argv[2]; SD='/home/claude/kit/stages/'+STAGE+'/'; NPARTS=int(sys.argv[3]) if len(sys.argv)>3 else 0
from scipy.spatial import cKDTree
from loadglb import load
TILE=112.0; NEAR=450.0
o={}
if NPARTS:
    for _i in range(1,NPARTS+1): o.update(load(SD+STAGE+'_'+TAG+'_p%d.glb'%_i)[0])
else: o,_=load(SD+STAGE+'_'+TAG+'.glb')
KEYS=json.load(open(SD+'meta_'+TAG+'.json'))['keys']; GRASS={k for k,v in KEYS.items() if 'Grass' in v}
FILLAT=(lambda c: c[0]>600 or c[2]>-5000) if STAGE=='elcondor' else ((lambda c: True) if STAGE=='simba' else (lambda c: False))
line=json.load(open(SD+'line.json'))
cxz=np.array(line['centre'])[:,[0,2]]; rtree=cKDTree(cxz)
V=[];N=[];F=[];C=[];off=0
for n,m in o.items():
    mt=re.match(r'(Ground|Steep|FillNear|FillMid|FillFar|FarHills|Road|RoadPlain|ExtRoad)(\d*)(_b)?_',n)
    if not mt or mt.group(3): continue
    P=m['P']; lay=mt.group(1)
    if lay in('Road','RoadPlain','ExtRoad'): c=2
    elif lay in('Ground','Steep'): c=0 if mt.group(2) in GRASS else 1
    else:
        ctr=(P.min(0)+P.max(0))/2; c=0 if FILLAT(ctr) else 1
    V.append(P);N.append(m['N']);F.append(m['I']+off);C.append(np.full(len(m['I']),c));off+=len(P)
V=np.vstack(V);N=np.vstack(N).astype(float);F=np.vstack(F);C=np.concatenate(C)
N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-9)
q=np.round(V*20).astype(np.int64); _,inv=np.unique(q,axis=0,return_inverse=True); inv=inv.ravel(); nv=inv.max()+1
Fw=inv[F]; Vw=np.zeros((nv,3)); Vw[inv]=V
ALLT=np.concatenate([Vw[Fw],N[F]],2)

def edges_between(maskA,maskB):
    """directed edges of faces in A that are shared with a face in B"""
    sel=np.where(maskA|maskB)[0]
    he=np.stack([Fw[sel][:,[0,1]],Fw[sel][:,[1,2]],Fw[sel][:,[2,0]]],1).reshape(-1,2); hf=np.repeat(sel,3)
    key=np.minimum(he[:,0],he[:,1])*nv+np.maximum(he[:,0],he[:,1])
    order=np.argsort(key,kind='stable'); ks=key[order]
    same=np.where(ks[1:]==ks[:-1])[0]; i1=order[same]; i2=order[same+1]
    d=maskA[hf[i1]]!=maskA[hf[i2]]; i1=i1[d]; i2=i2[d]
    g=np.where(maskA[hf[i1]],i1,i2); return he[g]
def open_edges(mask):
    sel=np.where(mask)[0]
    he=np.stack([Fw[sel][:,[0,1]],Fw[sel][:,[1,2]],Fw[sel][:,[2,0]]],1).reshape(-1,2)
    key=np.minimum(he[:,0],he[:,1])*nv+np.maximum(he[:,0],he[:,1])
    u,cnt=np.unique(key,return_counts=True); return he[np.isin(key,u[cnt==1])]
def chains_of(segs):
    nxt=collections.defaultdict(list)
    for a,b in segs: nxt[a].append(b)
    indeg=collections.Counter(segs[:,1].tolist()); used=set(); chains=[]
    def walk(a):
        ch=[a]
        while True:
            cand=[b for b in nxt[ch[-1]] if (ch[-1],b) not in used]
            if not cand: break
            b=cand[0]; used.add((ch[-1],b)); ch.append(b)
            if len(nxt[b])!=1 or indeg[b]!=1: break
        return ch
    for a in [a for a in nxt if not(len(nxt[a])==1 and indeg[a]==1)]:
        for _ in range(len(nxt[a])):
            ch=walk(a)
            if len(ch)>1: chains.append(ch)
    for a in list(nxt):
        for b in nxt[a]:
            if (a,b) not in used:
                ch=walk(a)
                if len(ch)>1: chains.append(ch)
    return chains
def samples(chains,seed):
    SP=[];SU=[];ST=[]; rng=np.random.default_rng(seed)
    for ch in chains:
        u0=rng.uniform(0,TILE)
        for a,b in zip(ch[:-1],ch[1:]):
            pa,pb=Vw[a],Vw[b]; l=np.linalg.norm(pb-pa)
            if l<1e-6: continue
            k=max(1,int(np.ceil(l/0.75))); t=(np.arange(k)+0.5)/k
            SP.append(pa+(pb-pa)*t[:,None]); SU.append(u0+l*t); ST.append(np.repeat(((pb-pa)/l)[None],k,0)); u0+=l
    return np.vstack(SP),np.concatenate(SU),np.vstack(ST)

def ribbon(T,sgn,SP,SU,ST,W,lift,tol=0.035,MINE=3.0,BIG=22.0):
    kd=cKDTree(SP)
    def vof(P,s): 
        d,_=kd.query(P); return np.clip(0.5+s*d/(2*W),0,1),d
    done=[];dsg=[]
    while len(T):
        P=T[:,:,:3]; n=len(T)
        e=np.stack([np.linalg.norm(P[:,0]-P[:,1],axis=1),np.linalg.norm(P[:,1]-P[:,2],axis=1),np.linalg.norm(P[:,2]-P[:,0],axis=1)],1); me=e.max(1)
        dc,_=kd.query(P.mean(1))
        keep=dc<W+me*0.67
        T=T[keep];sgn=sgn[keep];e=e[keep];me=me[keep];P=T[:,:,:3]
        if not len(T): break
        vv,_=vof(P.reshape(-1,3),np.repeat(sgn,3)); vv=vv.reshape(-1,3)
        mids=(P+np.roll(P,-1,1))/2
        vm,_=vof(mids.reshape(-1,3),np.repeat(sgn,3)); vm=vm.reshape(-1,3)
        err=np.abs(vm-(vv+np.roll(vv,-1,1))/2).max(1)
        fin=(me<=MINE)|((me<=BIG)&(err<tol))
        done.append(T[fin]);dsg.append(sgn[fin])
        T=T[~fin];sgn=sgn[~fin];e=e[~fin]
        if not len(T): break
        k=e.argmax(1); idx=np.arange(len(T))
        a=T[idx,k]; b=T[idx,(k+1)%3]; c=T[idx,(k+2)%3]; m=(a+b)/2
        T=np.concatenate([np.stack([a,m,c],1),np.stack([m,b,c],1)]); sgn=np.concatenate([sgn,sgn])
    T=np.concatenate(done);sgn=np.concatenate(dsg)
    P=T[:,:,:3].reshape(-1,3); NN=T[:,:,3:].reshape(-1,3); NN/=np.maximum(np.linalg.norm(NN,axis=1,keepdims=True),1e-9)
    d,i=kd.query(P); v=np.clip(0.5+np.repeat(sgn,3)*d/(2*W),0,1).reshape(-1,3)
    # u: distance-weighted mean of the linear extrapolations of the nearby border samples (a plain nearest-sample u collapses
    # to one value in the fan outside a corner, which smears the texture into stripes)
    K=32; dk,ik=kd.query(P,k=K)
    ext=SU[ik]+np.einsum('nkj,nkj->nk',P[:,None,:]-SP[ik],ST[ik])
    d0=np.maximum(1.5,0.5*dk[:,:1]); w=np.exp(-((dk-dk[:,:1])/d0)**2)
    w*=(np.abs(SU[ik]-SU[ik[:,:1]])<3.0*np.linalg.norm(SP[ik]-SP[ik[:,:1]],axis=2)+2.0)
    u=((ext*w).sum(1)/w.sum(1)).reshape(-1,3); ctr=T[:,:,:3].mean(1); dc,ic=kd.query(ctr)
    ul=SU[ic][:,None]+np.einsum('nkj,nj->nk',T[:,:,:3]-ctr[:,None],ST[ic])
    bad=(u.max(1)-u.min(1))>1.6*np.linalg.norm(T[:,:,:3]-ctr[:,None],axis=2).max(1)*2+1
    u[bad]=ul[bad]
    # stretched tris (texture area far from the true area) also take the local, unstretched u
    Pt=T[:,:,:3]; wa=np.linalg.norm(np.cross(Pt[:,1]-Pt[:,0],Pt[:,2]-Pt[:,0]),axis=1)
    us=u/TILE*TILE; vs=v*(2*W)
    ua=np.abs((us[:,1]-us[:,0])*(vs[:,2]-vs[:,0])-(us[:,2]-us[:,0])*(vs[:,1]-vs[:,0]))
    inband=((v>0.03)&(v<0.97)).all(1)
    st=inband&((ua<0.4*wa)|(ua>2.5*wa)); u[st]=ul[st]; bad=bad|st
    vis=~((v<=0.02).all(1)|(v>=0.98).all(1))
    # tris whose mapping is still rank-deficient (u and v change in the same direction: stripes) get u rebuilt
    # at right angles to the v gradient inside the tri plane; the few that stay bad are dropped
    def jac(u):
        e1=Pt[:,1]-Pt[:,0]; e2=Pt[:,2]-Pt[:,0]; l1=np.maximum(np.linalg.norm(e1,axis=1),1e-6); ex=e1/l1[:,None]
        x2=np.einsum('nj,nj->n',e2,ex); ey=e2-ex*x2[:,None]; y2=np.maximum(np.linalg.norm(ey,axis=1),1e-6); ey=ey/y2[:,None]
        vs=v*(2*W); J=np.zeros((len(Pt),2,2))
        J[:,0,0]=(u[:,1]-u[:,0])/l1; J[:,0,1]=((u[:,2]-u[:,0])-(u[:,1]-u[:,0])*x2/l1)/y2
        J[:,1,0]=(vs[:,1]-vs[:,0])/l1; J[:,1,1]=((vs[:,2]-vs[:,0])-(vs[:,1]-vs[:,0])*x2/l1)/y2
        return J,ex,ey
    J,ex,ey=jac(u); sv=np.linalg.svd(J,compute_uv=False)
    gv=np.linalg.norm(J[:,1],axis=1)
    flag=vis&(gv>0.3)&((sv[:,1]<0.35*sv[:,0])|(sv[:,0]>2.4))
    g=J[:,1,0:1]*ex+J[:,1,1:2]*ey; g/=np.maximum(np.linalg.norm(g,axis=1,keepdims=True),1e-9)
    nrm=np.cross(ex,ey); tdir=np.cross(nrm,g)
    sgn_t=np.sign(np.einsum('nj,nj->n',tdir,ST[ic])); sgn_t[sgn_t==0]=1; tdir*=sgn_t[:,None]
    ufix=SU[ic][:,None]+np.einsum('nkj,nj->nk',Pt-ctr[:,None],tdir)
    u[flag]=ufix[flag]
    J,ex,ey=jac(u); sv=np.linalg.svd(J,compute_uv=False)
    # v nearly flat but visible: a face near the border in 3D (a ledge above or below it) that the border does not run along
    flat=(gv<=0.45)&((v>0.12)&(v<0.88)).any(1)
    still=vis&((sv[:,0]>2.6)|((gv>0.3)&(sv[:,1]<0.3*sv[:,0]))|flat)
    print('   flat-v',int((vis&flat).sum()))
    print('   remapped',int(flag.sum()),'dropped',int(still.sum()),'of',int(vis.sum()))
    vis&=~still
    UV=np.stack([u/TILE,v],2); UV[:,:,0]-=np.floor(UV[:,:,0].min(1))[:,None]
    return dict(P=(P+NN*lift).reshape(-1,3,3)[vis],N=NN.reshape(-1,3,3)[vis],UV=UV[vis],sgn=sgn[vis],bad=int(bad.sum()))

out={}
if STAGE not in ('simba','finland','kaskisentie'):   # forest maps: road edge only (one ground scan)
    # ---- grass | rock: border = parts of grass-face edges that lie on a rock-face edge in 3D (ground parts are not edge-matched,
    #      and road-side banks are steep, so neither shared edges nor a top-down raster finds them all)
    def edge_pts(faces,step):
        A=Vw[faces][:,[0,1,2]].reshape(-1,3); B=Vw[faces][:,[1,2,0]].reshape(-1,3)
        L=np.linalg.norm(B-A,axis=1); n=np.maximum(1,np.ceil(L/step).astype(int))
        eid=np.repeat(np.arange(len(A)),n+1); k=np.concatenate([np.arange(x+1) for x in n]); t=k/np.repeat(n,n+1)
        return A[eid]+(B-A)[eid]*t[:,None],eid,t,A,B,L
    fc=Vw[Fw].mean(1); nearf=rtree.query(fc[:,[0,2]])[0]<NEAR+150
    RP,_,_,_,_,_=edge_pts(Fw[(C==1)&nearf],0.8); kr=cKDTree(RP)
    GP,eid,t,A,B,L=edge_pts(Fw[(C==0)&nearf],0.75)
    hit=kr.query(GP,distance_upper_bound=0.5)[0]<0.5
    # runs of hits inside each edge -> sub-segments
    segsA=[];segsB=[]
    chg=np.flatnonzero(np.diff(np.concatenate([[0],hit.astype(int),[0]]))); st=chg[0::2]; en=chg[1::2]-1
    for s0,e0 in zip(st,en):
        # split runs that cross an edge change
        i=s0
        while i<=e0:
            j=i
            while j<e0 and eid[j+1]==eid[i]: j+=1
            if j>i and (t[j]-t[i])*L[eid[i]]>=1.4:
                segsA.append(GP[i]);segsB.append(GP[j])
            i=j+1
    segsA=np.array(segsA);segsB=np.array(segsB)
    mid=(segsA+segsB)/2; k=rtree.query(mid[:,[0,2]])[0]<NEAR; segsA=segsA[k];segsB=segsB[k]
    sl=np.linalg.norm(segsB-segsA,axis=1); print('GR border segments',len(segsA),'length',round(sl.sum()))
    # chain by end points
    qa=[tuple(x) for x in np.round(segsA/0.4).astype(int)]; qb=[tuple(x) for x in np.round(segsB/0.4).astype(int)]
    startat=collections.defaultdict(list)
    for i,q_ in enumerate(qa): startat[q_].append(i)
    endset=collections.Counter(qb)
    u0=np.full(len(segsA),np.nan); rng=np.random.default_rng(5)
    order=[i for i in range(len(segsA)) if endset[qa[i]]==0]+list(range(len(segsA)))
    for i in order:
        if not np.isnan(u0[i]): continue
        u=rng.uniform(0,TILE); j=i
        while j is not None and np.isnan(u0[j]):
            u0[j]=u; u+=sl[j]; nx=[k for k in startat[qb[j]] if np.isnan(u0[k])]; j=nx[0] if nx else None
    SP=[];SU=[];ST=[]
    for i in range(len(segsA)):
        n=max(1,int(np.ceil(sl[i]/0.75))); tt=(np.arange(n)+0.5)/n; d_=(segsB[i]-segsA[i])/sl[i]
        SP.append(segsA[i]+(segsB[i]-segsA[i])*tt[:,None]); SU.append(u0[i]+sl[i]*tt); ST.append(np.repeat(d_[None],n,0))
    SP=np.vstack(SP);SU=np.concatenate(SU);ST=np.vstack(ST)
    sel=((C==0)|(C==1))&nearf
    R=ribbon(ALLT[sel],np.where(C[sel]==1,1.0,-1.0),SP,SU,ST,14.0,0.12,tol=0.07,MINE=5.0)
    print('GR tris',len(R['P']),'local-u',R['bad']); out['BlendGR']=R
    
# ---- road edge
rd=C==2
segs=open_edges(rd)
# keep only true outline edges: a point 1.6 studs outside must not be on any road triangle (road parts are not edge-matched)
RT=Vw[Fw[rd]][:,:,[0,2]]; x0=RT[...,0].min()-4; z0=RT[...,1].min()-4
gw=int(RT[...,0].max()-x0+8); gh=int(RT[...,1].max()-z0+8); ras=np.zeros((gh,gw),bool)
for t in RT:
    mn=np.floor(t.min(0)-[x0,z0]).astype(int); mx=np.ceil(t.max(0)-[x0,z0]).astype(int)+1
    xs=np.arange(mn[0],mx[0])+0.5+x0; zs=np.arange(mn[1],mx[1])+0.5+z0; X,Z=np.meshgrid(xs,zs)
    def sd(a,b): return (X-a[0])*(b[1]-a[1])-(Z-a[1])*(b[0]-a[0])
    d1=sd(t[0],t[1]);d2=sd(t[1],t[2]);d3=sd(t[2],t[0])
    ins=((d1>=-0.3)&(d2>=-0.3)&(d3>=-0.3))|((d1<=0.3)&(d2<=0.3)&(d3<=0.3))
    ras[mn[1]:mx[1],mn[0]:mx[0]]|=ins
a=Vw[segs[:,0]][:,[0,2]]; b=Vw[segs[:,1]][:,[0,2]]; mid=(a+b)/2; t=b-a; t/=np.maximum(np.linalg.norm(t,axis=1,keepdims=True),1e-9); nrm=np.stack([-t[:,1],t[:,0]],1)
def onroad(p):
    ix=np.clip((p[:,0]-x0).astype(int),0,gw-1); iz=np.clip((p[:,1]-z0).astype(int),0,gh-1); return ras[iz,ix]
o1=onroad(mid+nrm*1.6); o2=onroad(mid-nrm*1.6)
segs=segs[o1!=o2]
print('road edge len',np.linalg.norm(Vw[segs[:,0]]-Vw[segs[:,1]],axis=1).sum())
SP,SU,ST=samples(chains_of(segs),9)
fcen=Vw[Fw].mean(1); fsz=np.linalg.norm(Vw[Fw]-fcen[:,None],axis=2).max(1)
skd=cKDTree(SP); dF=skd.query(fcen)[0]; nearF=dF<7.0+fsz+2
print('faces near road edge',int(nearF.sum()),'of',len(Fw))
TILE2=3000.0; key=np.floor(SP[:,[0,2]]/TILE2).astype(int); acc={'P':[],'N':[],'UV':[]}; nb=0
fidx=np.where(nearF)[0]; fkey=np.floor(fcen[fidx][:,[0,2]]/TILE2).astype(int)
for kx,kz in np.unique(key,axis=0):
    ms=(np.abs(key[:,0]-kx)<=1)&(np.abs(key[:,1]-kz)<=1)        # samples from neighbouring tiles too (no seam in v)
    mf=(fkey[:,0]==kx)&(fkey[:,1]==kz)
    if not mf.any(): continue
    sel=fidx[mf]
    R=ribbon(ALLT[sel],np.where(C[sel]==2,1.0,-1.0),SP[ms],SU[ms],ST[ms],7.0,0.2,tol=0.14,MINE=9.0,BIG=26.0)
    for k_ in acc: acc[k_].append(R[k_])
    nb+=R['bad']
R={k_:np.concatenate(v_) for k_,v_ in acc.items()}
print('road tris',len(R['P']),'local-u',nb)
out['Verge']=R
pickle.dump(out,open('ribbons_'+STAGE+'.pkl','wb'))
