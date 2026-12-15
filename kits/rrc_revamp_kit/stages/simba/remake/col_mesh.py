"""Coarse collision for the ground mesh (within 160 studs of the road) + road-strip extensions where the new strip is wider than the old road.
Error-driven TIN: start sparse, add the worst-fitting ground vertices per round until every vertex is within tolerance.
Writes col_<tag>.txt: 'G x y z x y z x y z' (ground) / 'R ...' (road extension) per triangle, for wedge hitboxes in Studio."""
import numpy as np, sys, time, math
sys.path.insert(0, '.')
from scipy.spatial import cKDTree
import triangle as tr
from matplotlib.tri import Triangulation, LinearTriInterpolator
from shapely import contains_xy
TAG = sys.argv[1] if len(sys.argv) > 1 else 'g1'
OUT = 'stages/simba/remake'; t0 = time.time()
def log(*a): print(round(time.time() - t0, 1), *a, flush=True)
G = np.load(f'{OUT}/ground_{TAG}.npz'); V, F = G['V'], G['F']
Z = np.load(f'{OUT}/strip.npz'); SV = Z['V']; onwood = Z['onwood']; HW = float(Z['HW'])
# distance of every ground vertex to the strip centre line (cheap proxy for road distance)
P = Z['P']; ct = cKDTree(P); dC, _ = ct.query(V[:, [0, 2]]); dn = dC - HW
used = np.unique(F); near = np.zeros(len(V), bool); near[used] = True; near &= dn < 1450
# boundary edges of the ground mesh near the road = the road edge (constraint), keep all their vertices every ~16 studs
from collections import Counter
E = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); ek = E[:, 0].astype(np.int64) * len(V) + E[:, 1]
cnt = Counter(ek.tolist()); bmask = np.array([cnt[k] == 1 for k in ek.tolist()]); BE = E[bmask]
road_edge = BE[(dn[BE[:, 0]] < 2) & (dn[BE[:, 1]] < 2)]
bv = np.unique(road_edge)
log('ground verts near', int(near.sum()), 'road-edge verts', len(bv))
# initial set: road-edge vertices (all: they carry the exact edge), plus a sparse subset of the rest
rng = np.random.default_rng(1)
from scipy.spatial import Delaunay
def interp(idx, Q):
    D = Delaunay(V[idx][:, [0, 2]]); s_ = D.find_simplex(Q); ok = s_ >= 0
    Tm = D.transform[s_[ok]]; b = np.einsum('ijk,ik->ij', Tm[:, :2], Q[ok] - Tm[:, 2]); bc = np.c_[b, 1 - b.sum(1)]
    out = np.full(len(Q), np.nan); out[ok] = (V[idx][D.simplices[s_[ok]]][:, :, 1] * bc).sum(1); return out
cand = np.where(near)[0]
init = np.union1d(bv[::3], cand[rng.random(len(cand)) < np.where(dn[cand] < 40, 0.02, 0.006)])
# base coverage: the ground vertex nearest every 36-stud lattice node (flat ground otherwise gets huge triangles)
_cell = np.where(dn[cand] < 140, 36.0, np.where(dn[cand] < 500, 90.0, 200.0))
gk = np.floor(V[cand][:, [0, 2]] / _cell[:, None]).astype(np.int64) * 10 + (_cell[:, None] > 36) + (_cell[:, None] > 90); gkk = gk[:, 0] * 10_000_000 + gk[:, 1]
_, firstg = np.unique(gkk, return_index=True)
init = np.union1d(init, cand[firstg])
sel = set(init.tolist())
tol = np.where(dn < 12, 0.5, np.where(dn < 40, 1.0, np.where(dn < 160, 1.0 + (np.clip(dn, 40, 160) - 40) / 120 * 1.6, np.where(dn < 500, 4.0, 10.0))))
for rnd in range(12):
    idx = np.array(sorted(sel)); h = interp(idx, V[cand][:, [0, 2]])
    err = np.abs(h - V[cand, 1]); err[np.isnan(err)] = 99
    over = err > tol[cand]
    log('round', rnd, 'points', len(idx), 'over tolerance', int(over.sum()))
    if not over.any(): break
    # add the worst vertex in each 24-stud cell that is over tolerance
    oc = cand[over]; key = np.floor(V[oc][:, [0, 2]] / 24.0).astype(np.int64); kk = key[:, 0] * 10_000_000 + key[:, 1]
    order = np.argsort(-err[over]); _, first = np.unique(kk[order], return_index=True)
    sel.update(oc[order[first]].tolist())
idx = np.array(sorted(sel)); Ft = Delaunay(V[idx][:, [0, 2]]).simplices
# drop collision triangles over the road (centroid inside the strip) and long slivers outside the band
Vc = V[idx]; cen = Vc[Ft].mean(1); dc, ic = ct.query(cen[:, [0, 2]]); lat = np.abs(((cen[:, [0, 2]] - P[ic]) * Z['N'][ic]).sum(1))
onroad = (lat < HW - 0.3) & (dc < HW)
e = np.stack([np.linalg.norm(Vc[Ft[:, k]] - Vc[Ft[:, (k + 1) % 3]], axis=1) for k in range(3)], 1).max(1)
keep = ~onroad & (e < np.where(dc - HW < 90, 110, np.where(dc - HW < 500, 300, 700))) & (dc - HW < 1450)
# triangles that lie over the bridge gully / road holes: also drop if centroid is far below or above the fine mesh? keep simple
Ft = Ft[keep]
log('ground collision tris', len(Ft))
lines = ['G ' + ' '.join(f'{x:.2f}' for x in Vc[t].ravel()) for t in Ft]
# road-strip extension: quads whose corners are outside the old road (old_inside False), coarse 8 studs x half-columns
from rrk.load import read_dump
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import prepare
keys, Tt = read_dump('stages/simba/tris.txt')
rr = np.array([k.startswith(('Pebble', 'Wood', 'Slate')) for k in keys])
OldP = unary_union([Polygon(t[:, [0, 2]]).buffer(0.0, join_style=2) for t in Tt[rr]]).buffer(0); prepare(OldP)
NC = SV.shape[1]; nr = 0
OI = contains_xy(OldP, SV[..., 0].ravel(), SV[..., 2].ravel()).reshape(SV.shape[:2])
SI = list(range(0, len(SV) - 1, 4)) + [len(SV) - 1]
for i0, i1 in zip(SI[:-1], SI[1:]):
    if onwood[i0:i1 + 1].any(): continue
    for c0, c1 in ((0, 2), (2, 4), (4, 6), (6, 8)):
        if OI[i0, c0] and OI[i0, c1] and OI[i1, c0] and OI[i1, c1]: continue
        a, b, c, d = SV[i0, c0], SV[i0, c1], SV[i1, c1], SV[i1, c0]
        lines.append('R ' + ' '.join(f'{x:.2f}' for x in np.concatenate([a, b, c]))); lines.append('R ' + ' '.join(f'{x:.2f}' for x in np.concatenate([a, c, d]))); nr += 2
# edge band (both sides): from 2 studs inside the edge to 1.5 outside, every 6 stations (24 studs) -> no sliver gaps for wheel rays
Pn = Z['P']; Nn = Z['N']
def at(i, off, c):   # point at lateral offset off, height of the strip edge column c
    return np.array([Pn[i, 0] + Nn[i, 0] * off, SV[i, c, 1] - (0.05 if abs(off) > HW else 0.0), Pn[i, 1] + Nn[i, 1] * off])
SE = list(range(0, len(SV) - 1, 6)) + [len(SV) - 1]
nb = 0
for i0, i1 in zip(SE[:-1], SE[1:]):
    if onwood[i0:i1 + 1].any(): continue
    for c, sg in ((0, -1), (8, 1)):
        a, b, cc, d = at(i0, sg * (HW - 2), c), at(i0, sg * (HW + 1.5), c), at(i1, sg * (HW + 1.5), c), at(i1, sg * (HW - 2), c)
        lines.append('R ' + ' '.join(f'{x:.2f}' for x in np.concatenate([a, b, cc]))); lines.append('R ' + ' '.join(f'{x:.2f}' for x in np.concatenate([a, cc, d]))); nb += 2
log('edge band tris', nb)
open(f'{OUT}/col_{TAG}.txt', 'w').write('\n'.join(lines) + '\n')
log('road extension tris', nr, 'total', len(lines))
