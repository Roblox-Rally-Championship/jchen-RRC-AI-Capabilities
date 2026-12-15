import os
import numpy as np, pickle, shapely, trimesh, os
M=pickle.load(open('tin.pkl','rb')); RU=M['RU']
bad_names=[]; pieces=[]; singles=[]
def split(T):
    hull=shapely.MultiPoint(T.reshape(-1,3)[:,[0,2]]).convex_hull
    if hull.intersection(RU).area<=0.3: pieces.append(T); return
    if len(T)<=2:
        singles.extend(T); return
    c=T.mean(1); ext=c.max(0)-c.min(0); ax=0 if ext[0]>=ext[2] else 2
    o=np.argsort(c[:,ax]); h=len(T)//2
    split(T[o[:h]]); split(T[o[h:]])
for f in [os.environ.get('POLAND_OUT','/mnt/user-data/outputs/poland')+'/col/poland_col_a.glb',os.environ.get('POLAND_OUT','/mnt/user-data/outputs/poland')+'/col/poland_col_b.glb']:
    s=trimesh.load(f)
    for n,g in s.geometry.items():
        if not n.startswith('Col_'): continue
        V=np.asarray(g.vertices); hull=shapely.MultiPoint(V[:,[0,2]]).convex_hull
        if hull.intersection(RU).area>0.3:
            bad_names.append(n); split(V[np.asarray(g.faces)])
sc=trimesh.Scene()
for i,T in enumerate(pieces):
    V=T.reshape(-1,3); F=np.arange(len(V)).reshape(-1,3)
    m=trimesh.Trimesh(vertices=V,faces=F,process=True)
    sc.add_geometry(m,node_name=f'ColFix_{i}',geom_name=f'ColFix_{i}')
for nm,pos in [('MarkA',(0,0,0)),('MarkB',(500,0,0)),('MarkC',(0,0,500))]:
    bx=trimesh.creation.box(extents=(2,2,2)); bx.apply_translation(pos); sc.add_geometry(bx,node_name=nm,geom_name=nm)
sc.export(os.environ.get('POLAND_OUT','/mnt/user-data/outputs/poland')+'/col/poland_colfix.glb')
S=np.array(singles).reshape(-1,9) if singles else np.zeros((0,9))
np.savetxt(os.environ.get('POLAND_OUT','/mnt/user-data/outputs/poland')+'/col/wedge_tris.txt',S,fmt='%.3f',delimiter=',')
open(os.environ.get('POLAND_OUT','/mnt/user-data/outputs/poland')+'/col/wedge_chunks.txt','w').write('\n'.join(bad_names))
print('bad chunks',len(bad_names),'pieces',len(pieces),'single tris',len(singles),'MB',round(os.path.getsize(os.environ.get('POLAND_OUT','/mnt/user-data/outputs/poland')+'/col/poland_colfix.glb')/1e6,2))
