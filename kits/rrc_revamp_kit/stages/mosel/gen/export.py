import numpy as np, pickle, json, hashlib, math, sys
sys.path.insert(0,'/home/claude/kit')
from rrk.common import normals, add_chunks, markers, write_glb, fbm
g=np.load('ground.npz',allow_pickle=True); V=g['V']; F=g['F'].copy();
_n=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); _fl=_n[:,1]<0; F[_fl]=F[_fl][:,[0,2,1]]; lab=g['lab']; can=g['can']; OFF=g['OFF']; dO=g['dO']
R=pickle.load(open('roads.pkl','rb'))
def h01(*a): return int(hashlib.md5(('_'.join(map(str,a))).encode()).hexdigest()[:8],16)/0xffffffff
# ---- keys: label#variant (variant = tile size and UV rotation per 2,200-stud block, same scan everywhere)
TILE={'pasture':(140,200),'meadow':(90,130),'village':(80,110),'wheat':(110,150),'stubble':(110,150),'maize':(100,140),'plough':(90,130),'forest':(70,110),'canopy':(900,900)}
keys={}; 
def kidx(k):
    if k not in keys: keys[k]=len(keys)
    return keys[k]
cen=V[F].mean(1)
blk=(np.floor(cen[:,0]/2200).astype(int)*7919+np.floor(cen[:,2]/2200).astype(int))
var=np.array([int(h01('v',b)*2) for b in blk])
labc=np.where(can,'canopy',lab)
near_v=(OFF<90)|(dO<90)
coll=near_v[F].all(1)&~can
mid=(~coll)&((np.minimum(OFF,dO)[F].min(1))<900)
meshes=[]
def world_uv(Vx):
    # world-mapped, 38 studs per tile, turned 23 deg so the scan's cracks never line up with the road
    c,s_=math.cos(0.4),math.sin(0.4); return np.stack([Vx[:,0]*c-Vx[:,2]*s_,Vx[:,0]*s_+Vx[:,2]*c],1)/38.0
def box_uv(Vx,Fx,scale,rot):
    """faces flatter than ~35 deg mapped from above, steeper from the side (own vertices)"""
    nn=np.cross(Vx[Fx[:,1]]-Vx[Fx[:,0]],Vx[Fx[:,2]]-Vx[Fx[:,0]]); nn/=np.maximum(np.linalg.norm(nn,axis=1),1e-9)[:,None]
    top=np.abs(nn[:,1])>=0.82; c,s=math.cos(rot),math.sin(rot)
    Vo=[Vx]; UVo=[np.stack([Vx[:,0]*c-Vx[:,2]*s,Vx[:,0]*s+Vx[:,2]*c],1)/scale]; Fo=[Fx[top]]; base=len(Vx)
    side=Fx[~top]
    if len(side):
        v=Vx[side].reshape(-1,3); n=nn[~top]; ax=np.where(np.abs(n[:,0])>np.abs(n[:,2]),2,0); ax=np.repeat(ax,3)
        uv=np.stack([np.where(ax==2,v[:,2],v[:,0]),-v[:,1]],1)/scale
        Vo.append(v); UVo.append(uv); Fo.append(base+np.arange(len(v)).reshape(-1,3))
    Vv=np.vstack(Vo); Ff=np.vstack(Fo); return Vv,normals(Vv,Ff),np.vstack(UVo),Ff
for L in np.unique(labc):
    for vi in range(2):
        sel=(labc==L)&(var==vi)
        if not sel.any(): continue
        tmin,tmax=TILE[L]; scale=tmin+(tmax-tmin)*vi; rot=[0.0,0.83][vi]
        k=kidx(f"G_{L}#{vi}")
        for layer,m in (("FillNear",coll),("FillMid",~coll)):
            Fx=F[sel&m]
            if len(Fx)==0: continue
            if L=='canopy': layer='Canopy'
            used=np.unique(Fx); rm=-np.ones(len(V),int); rm[used]=np.arange(len(used))
            Vv,Nv,UV,Ff=box_uv(V[used],rm[Fx],scale,rot)
            add_chunks(meshes,f"{layer}{k}",Vv,Nv,UV,np.ones((len(Vv),3)),Ff,1500.0)
# ---- roads
for m in R['main']:
    k=kidx("R_main"); add_chunks(meshes,f"ExtTarmac{k}",m['V'],normals(m['V'],m['F']),world_uv(m['V']),np.ones((len(m['V']),3)),m['F'],1000.0)
for sb in R['stubs']:
    paved=sb['hw_kind'] in ('secondary','tertiary','unclassified','residential','service')
    k=kidx("R_lane" if paved else "R_track")
    add_chunks(meshes,f"{'ExtTarmac' if paved else 'ExtRoad'}{k}",sb['V'],normals(sb['V'],sb['F']),world_uv(sb['V']) if paved else sb['UV'],np.ones((len(sb['V']),3)),sb['F'],1000.0)
for kx in pickle.load(open('kitext.pkl','rb')):
    k=kidx("R_lane"); uv=world_uv(kx['V'])
    add_chunks(meshes,f"ExtTarmac{k}",kx['V'],normals(kx['V'],kx['F']),uv,np.ones((len(kx['V']),3)),kx['F'],1000.0)
ul=np.load('underlay.npz'); k=kidx('G_meadow#0')
add_chunks(meshes,f"FillMid{k}",ul['V'],normals(ul['V'],ul['F']),ul['V'][:,[0,2]]/90.0,np.ones((len(ul['V']),3)),ul['F'],1500.0)
sk=np.load('skirt.npz',allow_pickle=True)
for lab_ in np.unique(sk['K']):
    sel=sk['K']==lab_; key='G_forest#0' if lab_=='canopy' else f"G_{lab_}#0"; k=kidx(key)
    Fx=sk['F'][sel]; used=np.unique(Fx); rm=-np.ones(len(sk['V']),int); rm[used]=np.arange(len(used)); Vv=sk['V'][used]
    add_chunks(meshes,f"FillMid{k}",Vv,normals(Vv,rm[Fx]),Vv[:,[0,2]]/90.0,np.ones((len(Vv),3)),rm[Fx],1500.0)
# ---- split into GLB files of at most ~11 MB (one upload each), each with the three markers
def est(m): return len(m[1])*48+len(m[5])*12
groups=[[]]; size=0
order=sorted(meshes,key=lambda m:(m[0].rstrip('0123456789_m').split('_')[0],m[0]))
for m in order:
    if size+est(m)>8.5e6 and groups[-1]: groups.append([]); size=0
    groups[-1].append(m); size+=est(m)
metas={}
for gi,grp in enumerate(groups):
    markers(grp); meta,nb=write_glb(f"out/mosel_m{gi}.glb",grp,"rrc-mosel-gen")
    metas[gi]=meta; print('glb',gi,len(grp)-3,'meshes',round(nb/1e6,1),'MB', 'max size',max(max(v['size'][0],v['size'][2]) for v in meta.values()))
json.dump({"keys":{str(v):k for k,v in keys.items()},"files":{str(k):list(v.keys()) for k,v in metas.items()},"meshes":{k:v for m in metas.values() for k,v in m.items()}},open('out/meta_g.json','w'))
from collections import Counter
c=Counter()
for n,_,_,_,_,f in meshes: c[n.split('_')[0].rstrip('0123456789')]+=len(f)
print(dict(c))
