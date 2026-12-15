"""Visible-ground sample points for Studio gates (MeshPart rays hit collision hulls, not the visible surface,
so the visible height comes from the generated TIN): x,y,z,d,nx,ny,nz per line -> <OUT>/vis_samples.txt"""
import numpy as np,pickle,os
OUT=os.environ.get('POLAND_OUT','.')
M=pickle.load(open('tin.pkl','rb'));H=pickle.load(open('heights.pkl','rb'))
tv,tt=M['tv'],M['tt'];y=H['y'];d=H['d']
P3=np.stack([tv[:,0],y,tv[:,1]],1)
A,B,C=P3[tt[:,0]],P3[tt[:,1]],P3[tt[:,2]]
n=np.cross(B-A,C-A); ar=np.linalg.norm(n,axis=1)/2; ok=ar>1e-3
tt,A,B,C,n,ar=tt[ok],A[ok],B[ok],C[ok],n[ok],ar[ok]
n/=np.linalg.norm(n,axis=1,keepdims=True); n[n[:,1]<0]*=-1
dc=d[tt].mean(1)
rng=np.random.default_rng(int(os.environ.get('SEED','3')))
rows=[]
for mask,N in [(dc<14,30000),(dc>=14,20000)]:
    idx=np.where(mask)[0]; w=ar[idx]/ar[idx].sum()
    pick=rng.choice(idx,N,p=w)
    u=rng.random(N);v=rng.random(N);f=u+v>1;u[f]=1-u[f];v[f]=1-v[f]
    P=A[pick]+(B[pick]-A[pick])*u[:,None]+(C[pick]-A[pick])*v[:,None]
    dd=d[tt[pick]].mean(1)
    rows.append(np.c_[P,dd,n[pick]])
R=np.vstack(rows)
np.savetxt(OUT+'/vis_samples.txt',R,fmt='%.3f',delimiter=',')
print('vis samples',len(R))
