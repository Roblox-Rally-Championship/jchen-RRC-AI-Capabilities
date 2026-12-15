"""Simba's Trail remake: smooth-terrain heights + materials on a 4-stud grid, written as tiles for Studio WriteVoxels.
Road surface (old Pebble/Wood triangles + ExtRoad stubs) is kept; terrain sits 1.2 under it and meets the edge 0.25 below.
Beyond the edge: smoothed old landscape + gentle bumps + zone relief; far relief grows with distance."""
import numpy as np, json, sys, os, base64, struct
sys.path.insert(0, '.')
from scipy.spatial import cKDTree
from scipy import ndimage
from rrk.common import tri_height
OUT = 'stages/simba/remake'
C = 4.0; R = 1400.0; TS = 512  # cell, reach from road, tile size in studs
b = np.load('stages/simba/base.npz', allow_pickle=True); OV, OF, OK = b['V'], b['F'], b['K']
d = np.load('stages/simba/final.npz')
road_k = np.array([('Pebble' in k) or ('Wood' in k) for k in OK])
RT = np.vstack([OV[OF[road_k]], d['EV'][d['EF']]])           # road triangles (n,3,3)
GT = np.vstack([OV[OF[~road_k]], d['Vn'][d['Fn']], d['Vf'][d['Ff']]])  # existing landscape
print('road tris', len(RT), 'ground tris', len(GT))
# ---- road raster (4 studs): every cell centre inside a road triangle, keep highest
cells = {}
for t in RT:
    mn = np.floor(t[:, [0, 2]].min(0) / C).astype(int); mx = np.ceil(t[:, [0, 2]].max(0) / C).astype(int)
    xs = (np.arange(mn[0], mx[0] + 1) + 0.5) * C; zs = (np.arange(mn[1], mx[1] + 1) + 0.5) * C
    X, Z = np.meshgrid(xs, zs, indexing='ij'); P = np.stack([X.ravel(), Z.ravel()], 1)
    a, bb, c = t[0], t[1], t[2]
    v0 = (bb - a)[[0, 2]]; v1 = (c - a)[[0, 2]]; v2 = P - a[[0, 2]]
    den = v0[0] * v1[1] - v1[0] * v0[1]
    if abs(den) < 1e-9: continue
    u = (v2[:, 0] * v1[1] - v1[0] * v2[:, 1]) / den; v = (v0[0] * v2[:, 1] - v2[:, 0] * v0[1]) / den
    ins = (u >= -0.02) & (v >= -0.02) & (u + v <= 1.02)
    h = a[1] + u * (bb[1] - a[1]) + v * (c[1] - a[1])
    for (ix, iz), hh in zip(np.floor(P[ins] / C).astype(int), h[ins]):
        k = (ix, iz)
        if k not in cells or hh > cells[k]: cells[k] = hh
rk = np.array(list(cells.keys())); rh = np.array(list(cells.values()))
print('road cells', len(rk))
np.savez(f'{OUT}/roadcells.npz', rk=rk, rh=rh)
