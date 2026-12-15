import numpy as np, sys
sys.path.insert(0, '.')
from scipy.spatial import cKDTree
from rrk.common import tri_height
d = np.load('stages/simba/fillnear.npz'); V = d['V'].astype(float); F = d['F'].astype(int)
b = np.load('stages/simba/base.npz', allow_pickle=True); OV, OF = b['V'], b['F']
# old-ground footprint boundary samples: points just outside old ground = fill vertices with no old tri under them but an old tri within 3 studs
ot = cKDTree(OV[OF].mean(1)[:, [0, 2]])
cen = V[F].mean(1)
# distance to old ground: sample old-tri edges densely
pts = []
for a, c in ((0, 1), (1, 2), (2, 0)):
    A = OV[OF[:, a]][:, [0, 2]]; B = OV[OF[:, c]][:, [0, 2]]
    L = np.linalg.norm(B - A, axis=1); n = np.maximum(1, (L / 6).astype(int)); m = n.max()
    t = (np.arange(m + 1)[None, :] / n[:, None]); t = np.minimum(t, 1.0)
    pts.append((A[:, None, :] * (1 - t[..., None]) + B[:, None, :] * t[..., None]).reshape(-1, 2))
O = cKDTree(np.unique(np.round(np.vstack(pts), 1), axis=0))
dn = O.query(cen[:, [0, 2]])[0]
nearF = F[dn < 8]
s = np.load('stages/simba/fillcol_nb25000.npz'); SV = s['V'].astype(float).copy(); SF = s['F'].astype(int)
SV[:, 1] -= 0.5
# error of lowered coarse vs visual
P = np.vstack([V, cen]); trr = cKDTree(SV[SF].mean(1)[:, [0, 2]]); h = tri_height(SV, SF, trr, P[:, [0, 2]], k=16)
dv = h - P[:, 1]; ok = ~np.isnan(dv)
print('exact edge tris', len(nearF), 'coarse', len(SF), 'coarse above visual max', round(dv[ok].max(), 2), 'p99 above', round(np.percentile(dv[ok], 99), 2), 'below p1', round(np.percentile(dv[ok], 1), 2))
# coverage: visual points not covered by either layer
ntr = cKDTree(V[nearF].mean(1)[:, [0, 2]]); hn = tri_height(V, nearF, ntr, P[:, [0, 2]], k=16)
print('uncovered visual samples', int((np.isnan(h) & np.isnan(hn)).sum()), 'of', len(P))
# patch: original triangles whose centroid is covered by neither layer and lies within 40 studs of the old ground
nV = len(V); unc_c = (np.isnan(h) & np.isnan(hn))[nV:]
patch = F[unc_c & (dn < 40)]
print('patch tris', len(patch))
nearF = np.vstack([nearF, patch])
with open('stages/simba/fillcol.txt', 'w') as fh:
    for t in nearF: fh.write(' '.join(f'{x:.2f}' for x in V[t].ravel()) + '\n')
    for t in SF: fh.write(' '.join(f'{x:.2f}' for x in SV[t].ravel()) + '\n')
print('total tris', len(nearF) + len(SF), 'wedges', 2 * (len(nearF) + len(SF)))
unc = np.isnan(h) & np.isnan(hn)
du = O.query(P[unc][:, [0, 2]])[0]
print('uncovered by distance to old ground: <10', int((du < 10).sum()), '10-40', int(((du >= 10) & (du < 40)).sum()), '>=40', int((du >= 40).sum()))
