import sys, glob, numpy as np, trimesh, json
def load_tris(paths, keep=None):
    T=[]
    for p in paths:
        sc=trimesh.load(p,force='scene')
        for node in sc.graph.nodes_geometry:
            if node.startswith(('Mark','Marker')): continue
            if keep and not node.startswith(keep): continue
            M,gn=sc.graph[node]; g=sc.geometry[gn]
            V=trimesh.transform_points(g.vertices,M); T.append(V[g.faces])
    return np.concatenate(T)
class Grid:
    def __init__(s,T,cs=8.0):
        s.T=T; s.cs=cs; xz=T[:,:,[0,2]]; lo=np.floor(xz.min(1)/cs).astype(np.int64); hi=np.floor(xz.max(1)/cs).astype(np.int64)
        s.o=lo.min(0)-1; lo-=s.o; hi-=s.o; s.W=int(hi[:,0].max()+3)
        nx=hi[:,0]-lo[:,0]+1; nz=hi[:,1]-lo[:,1]+1; n=nx*nz
        ti=np.repeat(np.arange(len(T)),n); k=np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n)
        cx=np.repeat(lo[:,0],n)+k%np.repeat(nx,n); cz=np.repeat(lo[:,1],n)+k//np.repeat(nx,n)
        key=cz*s.W+cx; o=np.argsort(key,kind='stable'); s.key=key[o]; s.ti=ti[o]
    def query(s,P):  # P: (n,2) xz -> height of highest covering triangle, or nan
        c=np.floor(P/s.cs).astype(np.int64)-s.o; key=c[:,1]*s.W+c[:,0]
        a=np.searchsorted(s.key,key,'left'); b=np.searchsorted(s.key,key,'right'); n=b-a
        qi=np.repeat(np.arange(len(P)),n); idx=np.repeat(a,n)+np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n)
        t=s.T[s.ti[idx]]; p=P[qi]
        A=t[:,0,[0,2]];B=t[:,1,[0,2]];C=t[:,2,[0,2]]
        v0=B-A;v1=C-A;v2=p-A; d=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; ok=np.abs(d)>1e-12
        u=np.where(ok,(v2[:,0]*v1[:,1]-v1[:,0]*v2[:,1])/np.where(ok,d,1),-1); v=np.where(ok,(v0[:,0]*v2[:,1]-v2[:,0]*v0[:,1])/np.where(ok,d,1),-1)
        e=-1e-4; hit=(u>=e)&(v>=e)&(u+v<=1-e)&ok
        h=t[:,0,1]+u*(t[:,1,1]-t[:,0,1])+v*(t[:,2,1]-t[:,0,1])
        out=np.full(len(P),np.nan); hh=np.where(hit,h,-np.inf); np.maximum.at(out:=np.full(len(P),-np.inf),qi,hh)
        out[~np.isfinite(out)]=np.nan; return out
stage=sys.argv[1]; road=sys.argv[2]; grounds=sorted(glob.glob(sys.argv[3]))
R=load_tris([road]); G=load_tris(grounds)
import os
if os.environ.get("SKIRT"): G=np.concatenate([G,np.load(os.environ["SKIRT"])]); stage=stage+"_withseam"
print(stage,'road tris',len(R),'ground tris',len(G))
gr=Grid(R); gg=Grid(G)
# outline edges: edges used once within the road soup (by rounded vertex keys)
E=np.concatenate([R[:,[0,1]],R[:,[1,2]],R[:,[2,0]]]); k=np.round(E[:,:,[0,2]]*20).astype(np.int64)
ka=np.concatenate([k[:,0],k[:,1]],1); kb=np.concatenate([k[:,1],k[:,0]],1); key=np.where((ka<kb).any(1)[:,None]&~((ka>kb).any(1)&False)[:,None],ka,ka)
# canonical undirected key
sw=(k[:,0,0]>k[:,1,0])|((k[:,0,0]==k[:,1,0])&(k[:,0,1]>k[:,1,1])); ck=np.where(sw[:,None],np.concatenate([k[:,1],k[:,0]],1),np.concatenate([k[:,0],k[:,1]],1))
_,inv,cnt=np.unique(ck,axis=0,return_inverse=True,return_counts=True); bnd=E[cnt[inv.ravel()]==1]
# sample every 1 stud along boundary edges
L=np.linalg.norm(bnd[:,1][:,[0,2]]-bnd[:,0][:,[0,2]],axis=1); n=np.maximum(1,np.ceil(L).astype(int))
ei=np.repeat(np.arange(len(bnd)),n); f=(np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n)+0.5)/np.repeat(n,n)
P0=bnd[ei,0]+(bnd[ei,1]-bnd[ei,0])*f[:,None]
dxz=(bnd[ei,1][:,[0,2]]-bnd[ei,0][:,[0,2]]); dxz/=np.linalg.norm(dxz,axis=1,keepdims=True); N=np.stack([-dxz[:,1],dxz[:,0]],1)
# outward side = the side that is off the road
pa=P0[:,[0,2]]+N*1.6; pb=P0[:,[0,2]]-N*1.6; ra=np.isnan(gr.query(pa)); rb=np.isnan(gr.query(pb))
real=ra^rb; N=np.where(ra[:,None],N,-N); P0=P0[real]; N=N[real]; ei=ei[real]
print('outline samples',len(P0),'(seam edges dropped',int((~real).sum()),')')
res={}
for d in (0.15,0.5,1.0,2.0):
    q=P0[:,[0,2]]+N*d; h=gg.query(q); res[d]=h
rq15=gr.query(P0[:,[0,2]]+N*0.15); rq5=gr.query(P0[:,[0,2]]+N*0.5)
hole=(np.isnan(res[0.15])&np.isnan(rq15))|(np.isnan(res[0.5])&np.isnan(rq5))
dh=res[0.15]-P0[:,1]
slot=(dh>0.25); drop=(dh<-0.6)
print('holes (no ground 0.15-0.5 out):',int(hole.sum()),'| slot (ground edge above road edge >0.25):',int(slot.sum()),'| drop (< -0.6):',int(drop.sum()))
for nm,m in (('hole',hole),('slot',slot),('drop',drop)):
    if m.any(): print(' ',nm,'dh pct',np.nanpercentile(dh[m],[50,90,99]).round(2) if nm!='hole' else '')
# cluster flagged samples into spots (8-stud grid)
bad=hole|slot
pts=P0[bad][:,[0,2]]; kind=np.where(hole[bad],'hole','slot')
cells={}
for (x,z),kd,hh in zip(pts,kind,np.where(np.isnan(dh[bad]),-99,dh[bad])):
    c=(int(x//12),int(z//12)); e=cells.setdefault(c,[x,z,0,kd,hh]); e[2]+=1; e[4]=max(e[4],hh)
spots=sorted(cells.values(),key=lambda e:-e[2])
print('spots',len(spots)); 
for s in spots[:15]: print('  %.0f,%.0f n=%d %s max dh %.2f'%tuple(s))
json.dump({'spots':[[round(s[0],1),round(s[1],1),s[2],s[3],round(float(s[4]),2)] for s in spots]},open(f'/home/claude/gapscan/{stage}_spots.json','w'))
np.savez(f'/home/claude/gapscan/{stage}_samples.npz',P=P0,N=N,dh=dh,hole=hole,slot=slot,drop=drop)
