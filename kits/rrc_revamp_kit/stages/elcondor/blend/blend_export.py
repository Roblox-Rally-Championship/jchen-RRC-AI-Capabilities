import sys, pickle, numpy as np, json
STAGE=sys.argv[1]; BT=sys.argv[2]
sys.path.insert(0,'/mnt/user-data/uploads/rrc_revamp_kit')
from rrk.common import write_glb, markers
R=pickle.load(open('ribbons_'+STAGE+'.pkl','rb'))
meshes=[]
for nm,d in R.items():
    P,N,UV=d['P'],d['N'],d['UV']
    cen=P.mean(1); key=np.floor(cen[:,[0,2]]/1024).astype(int)
    for kx,kz in np.unique(key,axis=0):
        s=np.where((key[:,0]==kx)&(key[:,1]==kz))[0]
        parts=np.array_split(s,int(np.ceil(len(s)/14000)))
        for pi,ss in enumerate(parts):
            A=np.concatenate([P[ss].reshape(-1,3),N[ss].reshape(-1,3),UV[ss].reshape(-1,2)],1)
            q=np.round(A*np.array([50,50,50,200,200,200,2000,2000])).astype(np.int64)
            _,first,inv=np.unique(q,axis=0,return_index=True,return_inverse=True)
            A=A[first]; F=inv.reshape(-1,3)
            name=f"{nm}_{kx}_{kz}".replace('-','m')+(f"_p{pi}" if len(parts)>1 else "")
            meshes.append((name,A[:,:3],A[:,3:6],A[:,6:8],np.ones((len(A),3)),F))
print(len(meshes),'meshes', sum(len(m[5]) for m in meshes),'tris', sum(len(m[1]) for m in meshes),'verts', max((m[1].max(0)-m[1].min(0)).max() for m in meshes))
markers(meshes)
import os; os.makedirs('/mnt/user-data/outputs/elcondor_blend',exist_ok=True)
meta,nb=write_glb('/mnt/user-data/outputs/elcondor_blend/'+STAGE+'_blend_'+BT+'.glb',meshes,'rrc-blend')
json.dump({'meshes':meta},open('/mnt/user-data/outputs/elcondor_blend/'+STAGE+'_meta_blend_'+BT+'.json','w'))
print(nb/1e6,'MB')
