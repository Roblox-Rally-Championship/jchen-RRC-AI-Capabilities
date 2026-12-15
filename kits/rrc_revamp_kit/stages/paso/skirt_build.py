"""Paso seam skirt: closes cracks between the old ground edge and the new fill (playbook 4.4: 4 studs inside at -0.35,
the edge itself at -0.35, 7 studs outside at -2, outer row kept under the fill). Non-colliding visual mesh."""
import sys, os, numpy as np
from collections import Counter
from scipy.spatial import cKDTree
HERE=os.path.dirname(os.path.abspath(__file__)); KIT=os.path.abspath(os.path.join(HERE,'..','..','..')); sys.path.insert(0,KIT)
from rrk.common import tri_height, add_chunks, markers, write_glb, normals
W=os.path.join(KIT,'stages','paso'); tag=sys.argv[1] if len(sys.argv)>1 else 's1'
b=np.load(os.path.join(W,'base.npz'),allow_pickle=True); V,F,K=b['V'],b['F'],b['K']
d=np.load(os.path.join(W,'final.npz')); Vn,Fn,Vf,Ff=d['Vn'],d['Fn'],d['Vf'],d['Ff']
isgrass=np.array(['Grass' in str(k) for k in K])
ec=Counter(); owner={}
for t,f in enumerate(F):
    for a,c in ((f[0],f[1]),(f[1],f[2]),(f[2],f[0])):
        e=(min(a,c),max(a,c)); ec[e]+=1; owner[e]=t
bnd=[(e,owner[e]) for e,n in ec.items() if n==1]
oc=cKDTree(V[F].mean(1)[:,[0,2]]); nc=cKDTree(Vn[Fn].mean(1)[:,[0,2]]); fc=cKDTree(Vf[Ff].mean(1)[:,[0,2]])
rows_in,rows_e,rows_out,cls=[],[],[],[]
for (a,c),t in bnd:
    pa,pc=V[a],V[c]; L=np.linalg.norm((pc-pa)[[0,2]])
    if L<0.05: continue
    n=int(np.ceil(L/6.0))
    opp=V[[x for x in F[t] if x not in (a,c)][0]]
    dirv=(pc-pa)[[0,2]]/L; nrm=np.array([-dirv[1],dirv[0]])
    if np.dot(opp[[0,2]]-pa[[0,2]],nrm)<0: nrm=-nrm   # points inside the old ground
    mid=(pa+pc)/2; probe=np.array([[mid[0]-nrm[0]*1.6,mid[2]-nrm[1]*1.6]])
    if not np.isnan(tri_height(V,F,oc,probe)[0]): continue   # internal seam between old triangles, not the outer edge
    for s in np.linspace(0,1,n+1):
        p=pa+(pc-pa)*s; rows_e.append(p); rows_in.append(np.array([p[0]+nrm[0]*4,p[1],p[2]+nrm[1]*4])); rows_out.append(np.array([p[0]-nrm[0]*7,p[1],p[2]-nrm[1]*7]))
    cls.append((len(rows_e)-n-1,n+1,isgrass[t]))
E_=np.array(rows_e); I=np.array(rows_in); O=np.array(rows_out)
hi=tri_height(V,F,oc,I[:,[0,2]]); I[:,1]=np.where(np.isnan(hi),E_[:,1],hi)-0.35
E_[:,1]-=0.35
# outside: keep under fill (near fill, else far fill); if the outside point is still over old ground it's an interior crack: stay under that
ho=tri_height(V,F,oc,O[:,[0,2]]); hn=tri_height(Vn,Fn,nc,O[:,[0,2]],keep="max"); hf=tri_height(Vf,Ff,fc,O[:,[0,2]])
cover=np.where(~np.isnan(hn),hn,np.where(~np.isnan(hf),hf,np.nan)); cover=np.where(~np.isnan(ho),np.fmin(cover,ho) if True else ho,cover)
O[:,1]=np.fmin(np.where(np.isnan(cover),E_[:,1],cover),E_[:,1])-2.0
layers={True:([],[]),False:([],[])}
for st,cnt,g in cls:
    Vs,Fs=layers[bool(g)]
    for i in range(st,st+cnt-1):
        base=len(Vs)*0; 
        q=[I[i],E_[i],O[i],I[i+1],E_[i+1],O[i+1]]; o=sum(len(x) for x in Vs)
        Vs.append(np.array(q)); 
        # quads (in,e)-(in1,e1) and (e,out)-(e1,out1), wound so normals face up
        for tri in ((0,3,1),(1,3,4),(1,4,2),(2,4,5)):
            Fs.append([o+tri[0],o+tri[1],o+tri[2]])
meshes=[]; tot=0
for g,(Vs,Fs) in layers.items():
    if not Vs: continue
    Vx=np.concatenate(Vs); Fx=np.array(Fs)
    nrm=np.cross(Vx[Fx[:,1]]-Vx[Fx[:,0]],Vx[Fx[:,2]]-Vx[Fx[:,0]]); flip=nrm[:,1]<0; Fx[flip]=Fx[flip][:,[0,2,1]]
    Nx=normals(Vx,Fx); UV=Vx[:,[0,2]]/(100.0 if g else 90.0); Cx=np.ones((len(Vx),3))
    add_chunks(meshes,'SkirtG' if g else 'SkirtR',Vx,Nx,UV,Cx,Fx,tile=1500.0); tot+=len(Fx)
# hole / crack patches (patch_build.py)
# crack patches are off (2026-12-06: they showed as stray slivers); the shell (shell_build.py) closes cracks instead
sys.path.insert(0,HERE); from patch_build import build as patch
Vp,Fp,Cp=(patch(V,F,K) if '--patches' in sys.argv else (np.zeros((0,3)),np.zeros((0,3),int),np.zeros(0,str)))
for c,nm in (('G','PatchG'),('R','PatchR'),('P','PatchP')):
    f=Fp[Cp==c]
    if len(f): add_chunks(meshes,nm,Vp,normals(Vp,Fp),Vp[:,[0,2]]/(100.0 if c=='G' else 90.0 if c=='R' else 40.0),np.ones((len(Vp),3)),f,tile=1500.0); print(nm,len(f))
# real holes (hole_fill.py): exact edge heights, painted as Patch layers
from hole_fill import build as holes
Vh,Fh,Ch=holes(V,F,K)
for c,nm in (('G','PatchG'),('R','PatchR'),('P','PatchP')):
    f=Fh[Ch==c]
    if len(f): add_chunks(meshes,nm,Vh,normals(Vh,Fh),Vh[:,[0,2]]/(100.0 if c=='G' else 90.0 if c=='R' else 40.0),np.ones((len(Vh),3)),f,tile=1500.0); print('hole',nm,len(f))
markers(meshes)
meta,size=write_glb(os.path.join(W,f'skirt_{tag}.glb'),meshes,'rrc paso skirt')
import json; json.dump(meta,open(os.path.join(W,f'meta_skirt_{tag}.json'),'w'))
print('boundary edges',len(bnd),'skirt tris',tot,'meshes',len(meshes),'MB',round(size/1e6,2))
