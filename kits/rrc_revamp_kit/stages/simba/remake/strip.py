"""Simba full-mesh rebuild, step 1: a clean road strip.
Smoothed centre line (old line.json centre, displacement capped), constant half width, 9 columns across,
heights = old road collision surface (exact), extrapolated across where the new strip is wider than the old road.
Writes remake/strip.npz and stages/simba_s/tris.txt (strip as Pebble triangles + side roads + bridge + ground) for build_overlay road_only."""
import numpy as np, json, os, sys
sys.path.insert(0, '.')
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import contains_xy, prepare
from rrk.common import tri_height
from rrk.load import read_dump
W_ = 'stages/simba'; OUT = f'{W_}/remake'
keys, T = read_dump(f'{W_}/tris.txt')
isroad = np.array([k.startswith(('Pebble', 'Wood', 'Slate')) for k in keys]); iswood = np.array([k.startswith('Wood') for k in keys])
RT = T[isroad]; RK = keys[isroad]
RV = RT.reshape(-1, 3); RF = np.arange(len(RV)).reshape(-1, 3); rtree = cKDTree(RT.mean(1)[:, [0, 2]])
RoadP = unary_union([Polygon(t[:, [0, 2]]).buffer(0.3, join_style=2) for t in RT]).buffer(-0.2, join_style=2); prepare(RoadP)
WoodP = unary_union([Polygon(t[:, [0, 2]]).buffer(1.0, join_style=2) for t in T[iswood]]); prepare(WoodP)
L = json.load(open(f'{W_}/line.json')); C0 = np.array(L['centre'])
xz = C0[:, [0, 2]]
# ---- extend the ends along the old road (straight), so the strip runs past start and finish
# ---- extend the ends: walk along the old road + the t1 road extensions (ExtRoad), re-centring on the road at every step
_fin = np.load(f'{W_}/final.npz'); EXT = _fin['EV'][_fin['EF']]
ExtP = unary_union([Polygon(t[:, [0, 2]]).buffer(0.3, join_style=2) for t in EXT]).buffer(-0.2, join_style=2)
EndP = unary_union([RoadP, ExtP]); prepare(EndP)
RT = np.vstack([RT, EXT]); RV = RT.reshape(-1, 3); RF = np.arange(len(RV)).reshape(-1, 3); rtree = cKDTree(RT.mean(1)[:, [0, 2]])
def extend(p, d, maxlen=1200.0):
    out = []; p = p.copy(); d = d / np.linalg.norm(d)
    lat_ = np.arange(-40, 40.01, 0.5)
    for _ in range(int(maxlen / 3)):
        q = p + d * 3.0; n = np.array([-d[1], d[0]])
        pts = q[None] + n[None] * lat_[:, None]; ins = contains_xy(EndP, pts[:, 0], pts[:, 1])
        if not ins[len(lat_) // 2 - 6:len(lat_) // 2 + 7].any(): break          # road gone within 3 studs of the line
        # inside run nearest to the line
        idx = np.where(ins)[0]; c = idx[np.argmin(np.abs(lat_[idx]))]
        a = c
        while a > 0 and ins[a - 1]: a -= 1
        b = c
        while b < len(lat_) - 1 and ins[b + 1]: b += 1
        mid = 0.5 * (lat_[a] + lat_[b])
        q = q + n * np.clip(mid, -1.0, 1.0) * 0.6                              # gentle re-centring
        nd = q - p; nd /= np.linalg.norm(nd); d = 0.75 * d + 0.25 * nd; d /= np.linalg.norm(d)
        out.append(q.copy()); p = q
    return np.array(out).reshape(-1, 2)
d0 = xz[0] - xz[8]; d0 /= np.linalg.norm(d0); d1 = xz[-1] - xz[-9]; d1 /= np.linalg.norm(d1)
pre = extend(xz[0], d0)[::-1]; post = extend(xz[-1], d1)
xz = np.vstack([pre, xz, post]); print('extended', len(pre), len(post))
# ---- smooth (sigma 15 studs, twice), displacement capped at 2.5
sm_ = gaussian_filter1d(gaussian_filter1d(xz, 5, axis=0, mode='nearest'), 5, axis=0, mode='nearest')
dv = sm_ - xz; dl = np.linalg.norm(dv, axis=1); cap = np.minimum(1, 2.5 / np.maximum(dl, 1e-9)); sm_ = xz + dv * cap[:, None]
sm_ = gaussian_filter1d(sm_, 2, axis=0, mode='nearest')
print('smooth displacement p99', np.percentile(np.linalg.norm(sm_ - xz, axis=1), 99))
# ---- resample every 4 studs
seg = np.linalg.norm(np.diff(sm_, axis=0), axis=1); S = np.concatenate([[0], np.cumsum(seg)])
st = np.arange(0, S[-1], 4.0); P = np.stack([np.interp(st, S, sm_[:, 0]), np.interp(st, S, sm_[:, 1])], 1)
Tg = np.gradient(P, axis=0); Tg /= np.linalg.norm(Tg, axis=1)[:, None]; Nn = np.stack([-Tg[:, 1], Tg[:, 0]], 1)
# ---- old half widths
lat = np.arange(0.5, 32, 0.5)
def side(sign):
    q = P[:, None, :] + sign * Nn[:, None, :] * lat[None, :, None]
    ins = contains_xy(RoadP, q[..., 0].ravel(), q[..., 1].ravel()).reshape(q.shape[:2])
    first_out = np.where(~ins.all(1), np.argmin(ins, axis=1), len(lat) - 1)
    return lat[np.maximum(first_out - 1, 0)]
wl, wr = side(1), side(-1); tw = wl + wr
print('old width percentiles 10/50/90', np.percentile(tw, [10, 50, 90]))
HW = float(np.round(np.percentile(tw, 50) / 2 * 2) / 2); print('half width', HW)
# ---- bridge stations excluded
onwood = contains_xy(WoodP, P[:, 0], P[:, 1]); print('bridge (concrete/wood slab) stations', int(onwood.sum()), '-> strip runs over it')
onwood[:] = False
# ---- columns + heights
NC = 9; off = np.linspace(-HW, HW, NC)
G = P[:, None, :] + Nn[:, None, :] * off[None, :, None]                   # (S, NC, 2)
H = tri_height(RV, RF, rtree, G.reshape(-1, 2), k=32).reshape(G.shape[:2])
yc = np.interp(st, S, np.interp(np.linspace(0, 1, len(sm_)), np.linspace(0, 1, len(C0) + len(pre) + len(post)), np.concatenate([np.full(len(pre), C0[0, 1]), C0[:, 1], np.full(len(post), C0[-1, 1])])))
nfix = 0
for i in range(len(P)):
    ok = ~np.isnan(H[i])
    if ok.all(): continue
    nfix += 1
    if ok.sum() >= 3:
        a, b = np.polyfit(off[ok], H[i, ok], 1); H[i, ~ok] = a * off[~ok] + b
    elif ok.sum() >= 1: H[i, ~ok] = H[i, ok].mean()
    else: H[i] = np.nan
# stations with no road under them at all: interpolate along
bad = np.isnan(H).any(1)
for c in range(NC): H[bad, c] = np.interp(np.where(bad)[0], np.where(~bad)[0], H[~bad, c])
print('stations', len(P), 'extrapolated', nfix, 'no road under', int(bad.sum()))
V3 = np.dstack([G[..., 0], H, G[..., 1]])
np.savez(f'{OUT}/strip.npz', P=P, T=Tg, N=Nn, off=off, V=V3, onwood=onwood, HW=HW, st=st, old_inside=contains_xy(RoadP, G[..., 0].ravel(), G[..., 1].ravel()).reshape(G.shape[:2]))
# ---- synthetic dump for the overlay road builder
lines = []
def tri(a, b, c, key='Pebble_9c856e_TriangleTerrain'): lines.append(key + ' ' + ' '.join(f'{v:.3f}' for v in (*a, *b, *c)))
SI = list(range(0, len(P) - 1, 2)) + [len(P) - 1]; CI = [0, 2, 4, 6, 8]
for i0, i1 in zip(SI[:-1], SI[1:]):
    if onwood[i0:i1 + 1].any(): continue
    for c0, c1 in zip(CI[:-1], CI[1:]):
        a, b, cc, d = V3[i0, c0], V3[i0, c1], V3[i1, c1], V3[i1, c0]
        tri(a, b, cc); tri(a, cc, d)
# side roads: the old road outline minus the strip, opened (r 4.5) so slivers along the stage road and the old saw-tooth
# edges go; each remaining piece (junction mouths, side roads) is re-triangulated with heights from the old road surface
import triangle as trg
strip_poly = unary_union([Polygon(np.vstack([V3[a:b + 1, 0][:, [0, 2]], V3[a:b + 1, -1][:, [0, 2]][::-1]])).buffer(0) for a, b in [(0, len(P) - 1)]])
OldOpen = RoadP.buffer(-4.5, join_style=1).buffer(4.5, join_style=1)
Sp = OldOpen.difference(strip_poly.buffer(0.02)).difference(ExtP.buffer(0.5)).buffer(-4.5, join_style=1).buffer(4.5, join_style=1).intersection(OldOpen).difference(strip_poly)
_ctp = cKDTree(P)
geoms = [g for g in (Sp.geoms if hasattr(Sp, 'geoms') else [Sp]) if g.area > 400 and (_ctp.query(np.array(g.exterior.coords))[0] - HW).max() > 25]   # aprons/wide spots along the stage road are dropped
nsp = 0
def nudge_h(Q):
    h = tri_height(RV, RF, rtree, Q, k=32)
    for r_ in (0.3, 0.8, 1.6, 3.0):
        for a_ in np.linspace(0, 2 * np.pi, 8, endpoint=False):
            m = np.isnan(h)
            if not m.any(): return h
            h[m] = tri_height(RV, RF, rtree, Q[m] + r_ * np.array([np.cos(a_), np.sin(a_)]), k=32)
    m = np.isnan(h)
    if m.any(): _, j = cKDTree(RV[:, [0, 2]]).query(Q[m]); h[m] = RV[j, 1]
    return h
for g in geoms:
    g = g.simplify(0.3)
    if g.geom_type != 'Polygon' or g.is_empty: continue
    rings_ = [np.array(g.exterior.coords)[:-1]] + [np.array(h.coords)[:-1] for h in g.interiors]
    verts, segs = [], []
    for rg in rings_:
        pts = []
        for a, b in zip(rg, np.roll(rg, -1, 0)):
            Ln = np.linalg.norm(b - a); n = max(1, int(np.ceil(Ln / 6.0)))
            for k_ in range(n): pts.append(a + (b - a) * k_ / n)
        b0 = sum(len(v) for v in verts); verts.append(np.array(pts)); m_ = len(pts)
        segs.append(np.stack([np.arange(m_), (np.arange(m_) + 1) % m_], 1) + b0)
    holes = [np.array(Polygon(h).representative_point().coords[0]) for h in g.interiors]
    dct = {'vertices': np.vstack(verts), 'segments': np.vstack(segs)}
    if holes: dct['holes'] = np.array(holes)
    A_ = trg.triangulate(dct, 'pq25a60')
    Vt, Ft = A_['vertices'], A_['triangles']
    Ht = nudge_h(Vt)
    for f in Ft:
        a, b, c = (np.array([Vt[i, 0], Ht[i], Vt[i, 1]]) for i in f)
        tri(a, b, c, key='Pebble_9c856e_SideRoad'); nsp += 1
print('side-road pieces', len(geoms), 'tris', nsp)
for t, k in zip(T[~isroad], keys[~isroad]): tri(*t, key=k)
os.makedirs('stages/simba_s', exist_ok=True)
open('stages/simba_s/tris.txt', 'w').write('\n'.join(lines) + '\n')
Lj = dict(L); Lj['centre'] = [[float(x), float(y), float(z)] for (x, z), y in zip(P, V3[:, NC // 2, 1])]
# keep the racing line, resampled to the new centre count by nearest point along
lt = cKDTree(np.array(L['line'])[:, [0, 2]]); _, li = lt.query(P); Lj['line'] = [L['line'][j] for j in li]
Lj['hw'] = HW
json.dump(Lj, open('stages/simba_s/line.json', 'w'))
print('wrote', len(lines), 'tris')
