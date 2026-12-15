"""Simba full-mesh rebuild, step 2: ground mesh that meets the new road strip exactly (shared edge vertices), plus coarse collision.
Heights: same landscape field as the smooth-terrain remake (tiles/f_*.npz), eased onto the road edge over 18 studs.
Constrained Delaunay (triangle) over: road-polygon rings (strip edges + side roads) as constraints, band rows along the edge,
an LOD lattice (6 / 12 / 24 studs by distance). Zones re-evaluated per triangle; layers Ground / FillMid / FillFar.
Outputs: simba_g<tag>.glb (+ markers), meta_g<tag>.json, collision tris colN.txt, hq.npz (height helper inputs)."""
import numpy as np, json, os, sys, glob, time, math
sys.path.insert(0, '.')
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union
from shapely import contains_xy, prepare
import triangle as tr
from rrk.common import tri_height, normals, write_glb, fbm as cfbm
from rrk.load import read_dump
TAG = sys.argv[1] if len(sys.argv) > 1 else 'g1'
OUT = 'stages/simba/remake'; t0 = time.time()
def log(*a): print(round(time.time() - t0, 1), *a, flush=True)
def sm(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
# ---------------- noise (identical to tiles.py) ----------------
def vnoise(x, z, seed):
    xi = np.floor(x).astype(np.int64); zi = np.floor(z).astype(np.int64); fx = x - xi; fz = z - zi
    def h(i, j):
        x = (i.astype(np.uint64) * np.uint64(374761393) + j.astype(np.uint64) * np.uint64(668265263) + np.uint64(seed * 1442695041 % 4294967296)) & np.uint64(0xffffffff)
        x = ((x ^ (x >> np.uint64(13))) * np.uint64(1274126177)) & np.uint64(0xffffffff)
        x = x ^ (x >> np.uint64(16))
        return (x & np.uint64(0xffff)).astype(np.float64) / 32768.0 - 1.0
    sx = fx * fx * (3 - 2 * fx); sz = fz * fz * (3 - 2 * fz)
    a = h(xi, zi); b_ = h(xi + 1, zi); c = h(xi, zi + 1); d_ = h(xi + 1, zi + 1)
    return (a + (b_ - a) * sx) + ((c + (d_ - c) * sx) - (a + (b_ - a) * sx)) * sz
def fbm(x, z, wl, oct=3, seed=1):
    s, amp, tot, f = 0, 1.0, 0, 1.0
    for o in range(oct):
        s = s + amp * vnoise(x * f / wl, z * f / wl, seed + o); tot += amp; amp *= 0.5; f *= 2.0
    return s / tot
# ---------------- landscape field from the tiles ----------------
TS = 512; C = 4.0; N = 128
HT = {}
for f in glob.glob(f'{OUT}/tiles/f_*.npz'):
    ti, tj = map(int, os.path.basename(f)[2:-4].split('_')); HT[(ti, tj)] = np.load(f)['h'].astype(np.float32)
log('tiles', len(HT))
def field(P):
    """bilinear landscape height (nan outside tiles)"""
    gx = P[:, 0] / C - 0.5; gz = P[:, 1] / C - 0.5
    x0 = np.floor(gx).astype(int); z0 = np.floor(gz).astype(int); fx = gx - x0; fz = gz - z0
    out = np.zeros(len(P)); ok = np.ones(len(P), bool)
    for dx, dz, w in ((0, 0, (1 - fx) * (1 - fz)), (1, 0, fx * (1 - fz)), (0, 1, (1 - fx) * fz), (1, 1, fx * fz)):
        cx = x0 + dx; cz = z0 + dz; ti = np.floor_divide(cx, N); tj = np.floor_divide(cz, N); ix = cx - ti * N; iz = cz - tj * N
        v = np.full(len(P), np.nan)
        keys = ti * 100003 + tj
        for k in np.unique(keys):
            s = keys == k; a = HT.get((int(ti[s][0]), int(tj[s][0])))
            if a is not None: v[s] = a[ix[s], iz[s]]
        out += np.nan_to_num(v) * w; ok &= ~np.isnan(v)
    out[~ok] = np.nan
    return out
# ---------------- road polygons ----------------
Z = np.load(f'{OUT}/strip.npz'); SV = Z['V']; onwood = Z['onwood']; HW = float(Z['HW'])
SI = list(range(0, len(SV) - 1, 2)) + [len(SV) - 1]
pieces, cur = [], []
for i in SI:
    if onwood[max(0, i - 2):i + 3].any():
        if len(cur) > 1: pieces.append(cur)
        cur = []
    else: cur.append(i)
if len(cur) > 1: pieces.append(cur)
strip_polys = []
for pc in pieces:
    L = SV[pc, 0][:, [0, 2]]; R = SV[pc, -1][:, [0, 2]]
    strip_polys.append(Polygon(np.vstack([L, R[::-1]])).buffer(0))
keys, T = read_dump('stages/simba_s/tris.txt')
spur = np.array([k.startswith(('Pebble', 'Slate')) for k in keys]) & ~np.array([k == 'Pebble_9c856e_TriangleTerrain' for k in keys])
# strip triangles carry the plain Pebble key; side roads kept from the original dump carry their own key too, so tell them apart by distance
road_all = np.array([k.startswith(('Pebble', 'Slate', 'Wood')) for k in keys])
RT = T[road_all]; RTk = keys[road_all]
ct = cKDTree(Z['P']); dd, ii = ct.query(RT.mean(1)[:, [0, 2]])
latc = np.abs(((RT.mean(1)[:, [0, 2]] - Z['P'][ii]) * Z['N'][ii]).sum(1))
is_strip = (latc <= HW + 0.5) & (RTk == 'Pebble_9c856e_TriangleTerrain') & (dd < HW + 2)
is_wood = np.array([k.startswith('Wood') for k in RTk])
spur_t = RT[~is_strip & ~is_wood]; wood_t = RT[is_wood]
_fin = np.load('stages/simba/final.npz')
EXT_T = _fin['EV'][_fin['EF']] if len(_fin['EF']) else np.zeros((0, 3, 3))      # road extensions (ExtRoad meshes) kept from the t1 build
if len(EXT_T):   # extensions the strip now runs over (behind the start, past the finish) are dropped; their ExtRoad meshes get hidden
    _de, _ = cKDTree(Z['P']).query(EXT_T.mean(1)[:, [0, 2]]); EXT_T = EXT_T[_de >= 20]
spur_t = np.vstack([spur_t, EXT_T]) if len(EXT_T) else spur_t
log('spur tris', len(spur_t), 'wood tris', len(wood_t))
RoadU = unary_union(strip_polys + [Polygon(t[:, [0, 2]]).buffer(0.05, join_style=2) for t in spur_t]).buffer(0)
RoadU = RoadU.simplify(0.05); prepare(RoadU)
HAVE_WOOD = len(wood_t) > 0
if HAVE_WOOD: WoodU = unary_union([Polygon(t[:, [0, 2]]).buffer(0.2, join_style=2) for t in wood_t]); prepare(WoodU)
# road surface height lookup (strip tris + spurs + wood)
RT = np.vstack([RT, EXT_T]) if len(EXT_T) else RT
RV = RT.reshape(-1, 3); RF = np.arange(len(RV)).reshape(-1, 3); rtree = cKDTree(RT.mean(1)[:, [0, 2]])
def road_h(P): return tri_height(RV, RF, rtree, P, k=32)
# rings -> constraint vertices (segments densified to 8 studs)
rings = []
for g in (RoadU.geoms if hasattr(RoadU, 'geoms') else [RoadU]):
    rings.append(np.array(g.exterior.coords)[:-1])
    for h in g.interiors:
        if Polygon(h).area > 30: rings.append(np.array(h.coords)[:-1])
cv, cseg = [], []
for r in rings:
    pts = []
    for a, b in zip(r, np.roll(r, -1, 0)):
        L = np.linalg.norm(b - a); n = max(1, int(math.ceil(L / 8.0)))
        for k in range(n): pts.append(a + (b - a) * k / n)
    pts = np.array(pts); base = len(cv) and sum(len(x) for x in cv)
    cv.append(pts); m = len(pts); cseg.append(np.stack([np.arange(m), (np.arange(m) + 1) % m], 1) + base)
CV = np.vstack(cv); CS = np.vstack(cseg)
CVh = road_h(CV)
miss = np.isnan(CVh)
def nudge_fill(P, h):
    # points a hair outside every triangle (polygon simplify / union): sample just inside, in 8 directions, 0.3 then 0.8 studs
    for r_ in (0.3, 0.8, 1.6):
        m = np.isnan(h)
        if not m.any(): break
        for a_ in np.linspace(0, 2 * np.pi, 8, endpoint=False):
            m = np.isnan(h)
            if not m.any(): break
            h[m] = road_h(P[m] + r_ * np.array([np.cos(a_), np.sin(a_)]))
    m = np.isnan(h)
    if m.any():
        nt = cKDTree(RV[:, [0, 2]]); _, j = nt.query(P[m]); h[m] = RV[j, 1]
    return h
if miss.any(): CVh = nudge_fill(CV, CVh)
log('ring vertices', len(CV), 'missing heights fixed', int(miss.sum()))
# dense ring samples: distance-to-road and edge height for every point
ds, dh = [], []
for r in rings:
    for a, b in zip(r, np.roll(r, -1, 0)):
        L = np.linalg.norm(b - a); n = max(1, int(math.ceil(L / 1.5)))
        t = np.arange(n)[:, None] / n; ds.append(a + (b - a) * t)
DS = np.vstack(ds); DSh = nudge_fill(DS, road_h(DS))
dtree = cKDTree(DS)
def road_dist(P):
    d, j = dtree.query(P); ins = contains_xy(RoadU, P[:, 0], P[:, 1]); return np.where(ins, -d, d), DSh[j]
# bridge: ground under/around the wood deck follows the ORIGINAL ground triangles (the gully), not the road
gk = np.array([k.startswith('Grass') for k in keys]); GT_ = T[gk]; GV_ = GT_.reshape(-1, 3); GF_ = np.arange(len(GV_)).reshape(-1, 3); gtree = cKDTree(GT_.mean(1)[:, [0, 2]])
if HAVE_WOOD:
    wood_b = np.array(WoodU.exterior.coords) if WoodU.geom_type == 'Polygon' else np.vstack([np.array(g.exterior.coords) for g in WoodU.geoms])
    wtree = cKDTree(wood_b)
def height(P, dn=None, hr=None, ring=False):
    if dn is None: dn, hr = road_dist(P)
    hf = field(P)
    bad = np.isnan(hf)
    if bad.any(): hf[bad] = hr[bad]
    w = sm(dn, 0.0, 18.0)
    h = (hr - 0.03) * (1 - w) + hf * w
    if not HAVE_WOOD: return h
    dw = wtree.query(P)[0]; inw = contains_xy(WoodU, P[:, 0], P[:, 1]); dw = np.where(inw, 0, dw)
    near = dw < 60
    if near.any() and not ring:
        hg = tri_height(GV_, GF_, gtree, P[near], k=24)
        wb = 1 - sm(dw[near], 20, 60); ok = ~np.isnan(hg)
        hn = h[near]; hn[ok] = hn[ok] * (1 - wb[ok]) + hg[ok] * wb[ok]; h[near] = hn
    return h
# ---------------- points ----------------
P_list = [CV]
# band rows along every ring, outward
for r in rings:
    pts = []
    for a, b in zip(r, np.roll(r, -1, 0)):
        L = np.linalg.norm(b - a); n = max(1, int(math.ceil(L / 8.0)))
        for k in range(n): pts.append(a + (b - a) * k / n)
    pts = np.array(pts)
    tng = np.roll(pts, -1, 0) - np.roll(pts, 1, 0); tng /= np.maximum(np.linalg.norm(tng, axis=1), 1e-9)[:, None]
    nrm = np.stack([tng[:, 1], -tng[:, 0]], 1)
    probe = pts + nrm * 1.0; flip = contains_xy(RoadU, probe[:, 0], probe[:, 1]); nrm[flip] *= -1
    for off in (1.6, 5.0, 11.0, 18.0):
        q = pts + nrm * off; d, _ = road_dist(q); ok = (np.abs(d - off) < 0.6)
        if off > 6: ok &= (np.arange(len(q)) % 2 == 0)
        P_list.append(q[ok])
BP = np.vstack(P_list[1:]); log('band points', len(BP))
# LOD lattice
lat = []
for (ti, tj) in HT:
    x0, z0 = ti * TS, tj * TS
    for sp, lo, hi in ((12.0, 23, 100), (28.0, 100, 400), (60.0, 400, 1400)):
        g = np.arange(0, TS, sp) + sp / 2
        X, Zz = np.meshgrid(x0 + g, z0 + g, indexing='ij'); P = np.stack([X.ravel(), Zz.ravel()], 1)
        P = P + (np.random.default_rng(abs(ti * 7919 + tj * 31 + int(sp)) + 1).random(P.shape) - 0.5) * sp * 0.3   # slight jitter: no grid look
        d, _ = dtree.query(P, distance_upper_bound=1500); d = np.where(np.isfinite(d), d, 1e9)
        lat.append(P[(d >= lo) & (d < hi)])
LP = np.vstack(lat)
LP = LP[~contains_xy(RoadU, LP[:, 0], LP[:, 1])]
log('lattice points', len(LP))
ALL = np.vstack([CV, BP, LP])
# drop near-duplicates of constraint vertices
_, uq = np.unique(np.round(ALL / 0.4).astype(np.int64), axis=0, return_index=True); uq = np.sort(uq)
keep = np.zeros(len(ALL), bool); keep[uq] = True; keep[:len(CV)] = True
remap = -np.ones(len(ALL), int); remap[keep] = np.arange(keep.sum()); ALLk = ALL[keep]
log('triangulating', len(ALLk))
A = tr.triangulate({'vertices': ALLk, 'segments': remap[CS]}, 'pc')
V2 = A['vertices']; F = A['triangles']; log('tris', len(F), 'verts', len(V2))
nseed = len(CV)
# heights (constraint ring vertices exactly the road edge, 0.03 under it)
dn, hr = road_dist(V2)
isring = np.zeros(len(V2), bool); isring[:len(CV)] = True
# triangle may add Steiner points on segments: treat any vertex within 0.05 of the ring as ring
isring |= np.abs(dn) < 0.05
H = height(V2, np.maximum(dn, 0), hr)
H[isring] = hr[isring] - 0.03
H[:len(CV)] = CVh - 0.03
# tuck the ground edge 0.4 studs under the road edge (overlap instead of a hairline slit), 0.05 under the road surface
V2o = V2.copy(); ri = np.where(isring)[0]
eps = 0.25
gx = (road_dist(V2[ri] + [eps, 0])[0] - road_dist(V2[ri] - [eps, 0])[0]) / (2 * eps)
gz = (road_dist(V2[ri] + [0, eps])[0] - road_dist(V2[ri] - [0, eps])[0]) / (2 * eps)
gn = np.stack([gx, gz], 1); gl = np.linalg.norm(gn, axis=1); okg = gl > 0.3
tuck = V2[ri] - 0.4 * gn / np.maximum(gl, 1e-9)[:, None]
ht = nudge_fill(tuck, road_h(tuck))
mv = okg & ~np.isnan(ht)
V2 = V2.copy(); V2[ri[mv]] = tuck[mv]; H[ri[mv]] = ht[mv] - 0.05
log('ring vertices tucked under the road', int(mv.sum()), 'of', len(ri))
# drop triangles inside road polygons and bridging long gaps
cen = V2o[F].mean(1)
inroad = contains_xy(RoadU, cen[:, 0], cen[:, 1])
e = np.stack([np.linalg.norm(V2[F[:, k]] - V2[F[:, (k + 1) % 3]], axis=1) for k in range(3)], 1).max(1)
dc, _ = dtree.query(cen)
too_long = e > np.where(dc < 100, 40, np.where(dc < 400, 70, 130))
F = F[~inroad & ~too_long & (dc <= 1420)]
log('ground tris', len(F))
V3 = np.stack([V2[:, 0], H, V2[:, 1]], 1)
_n = np.cross(V3[F[:, 1]] - V3[F[:, 0]], V3[F[:, 2]] - V3[F[:, 0]]); F = np.where((_n[:, 1] < 0)[:, None], F[:, [0, 2, 1]], F); log('faces flipped up', int((_n[:, 1] < 0).sum()))
np.savez(f'{OUT}/ground_{TAG}.npz', V=V3, F=F)
# ---------------- materials ----------------
cen = V3[F].mean(1); X, Zc = cen[:, 0], cen[:, 2]
fn = np.cross(V3[F[:, 1]] - V3[F[:, 0]], V3[F[:, 2]] - V3[F[:, 0]]); fny = np.abs(fn[:, 1]) / np.maximum(np.linalg.norm(fn, axis=1), 1e-9)
slope = np.degrees(np.arccos(np.clip(fny, -1, 1)))
Zn = fbm(X, Zc, 2600.0, 3, 11) + 0.25 * fbm(X, Zc, 700.0, 2, 17)
forest = sm(Zn, 0.18, 0.34); arid = sm(-Zn, 0.18, 0.34); green = sm(Zn, -0.02, 0.12); nz = fbm(X, Zc, 90.0, 2, 41)
dcen, _ = road_dist(cen[:, [0, 2]])
zone = np.full(len(F), 'sav', object)
zone[(green > 0.5) & (nz > -0.35)] = 'grn'
zone[(forest > 0.5) & (nz > 0.35)] = 'for'
zone[(forest > 0.5) & (nz <= 0.35)] = 'grn'
zone[arid > 0.5] = 'red'
zone[(arid > 0.5) & (nz > 0.25)] = 'snd'
zone[(arid > 0.2) & (arid <= 0.5) & (nz > 0.2)] = 'red'
zone[slope > 27] = 'red'; zone[slope > 36] = 'rck'
_dvv, _ = road_dist(V3[:, [0, 2]]); _dmax = np.maximum(_dvv, 0)[F].max(1)
zone[_dmax <= 5.5] = 'vrg'     # dusty shoulder = exactly the first two band rows: a clean line along the road, no zigzag
var = (fbm(X, Zc, 520.0, 3, 77) > 0.0).astype(int)        # two texture variants per zone (scale / rotation), big patches
SCALE = {'sav': (30.0, 44.0), 'grn': (28.0, 40.0), 'for': (24.0, 34.0), 'red': (26.0, 38.0), 'snd': (30.0, 42.0), 'rck': (22.0, 30.0), 'vrg': (18.0, 26.0)}
ROT = (0.0, 37.0)
keylist = sorted({f'KE_{z}#{v}' for z, v in zip(zone, var)}); kidx = {k: i + 1 for i, k in enumerate(keylist)}
fkey = np.array([kidx[f'KE_{z}#{v}'] for z, v in zip(zone, var)])
band = np.where(dcen < 150, 0, np.where(dcen < 600, 1, 2))
log('zones', {k: int((fkey == i).sum()) for k, i in kidx.items()})
ZC = {'grn': 1, 'for': 2, 'sav': 3, 'snd': 4, 'rck': 5, 'red': 6, 'vrg': 7}
_zcode = np.array([ZC[k[3:].split('#')[0]] for k in keylist])[fkey - 1]
_dvert, _ = road_dist(V3[:, [0, 2]])
np.savez(f'{OUT}/ground_{TAG}_zones.npz', zone=_zcode, dn=_dvert)
# ---------------- vertex colours (soft shade + verge dust) ----------------
dv, _ = road_dist(V3[:, [0, 2]]); dv = np.maximum(dv, 0)
shade = 0.86 + 0.14 * (cfbm(V3[:, [0, 2]], 10, 260, 3) * 0.5 + 0.5)
col = np.ones((len(V3), 3)) * shade[:, None]
tv = np.clip(1 - dv / 10.0, 0, 1) ** 1.5 * 0.35; col[:, 2] *= 1 - tv; col[:, 1] *= 1 - tv * 0.4
col = np.clip(col, 0, 1)
# ---------------- meshes ----------------
meshes = []
def add_chunks(prefix, Vx, Nx, UVx, Cx, Fx, tile):
    if len(Fx) == 0: return
    cc = Vx[Fx].mean(1); key = np.floor(cc[:, [0, 2]] / tile).astype(int)
    for kx, kz in np.unique(key, axis=0):
        f = Fx[(key[:, 0] == kx) & (key[:, 1] == kz)]
        parts = [f] if len(f) <= 18000 else np.array_split(f[np.argsort(Vx[f].mean(1)[:, 0])], int(math.ceil(len(f) / 18000)))
        for pi, ff in enumerate(parts):
            idx = ff.ravel(); kk = np.round(np.hstack([Vx[idx] * 100, UVx[idx] * 2000])).astype(np.int64)
            _, first, inv = np.unique(kk, axis=0, return_index=True, return_inverse=True)
            src = idx[first]
            meshes.append((f"{prefix}_{kx}_{kz}_{pi}".replace('-', 'm'), Vx[src], Nx[src], UVx[src], Cx[src], inv.reshape(-1, 3)))
NV = normals(V3, F)
def box(Fx, scale, rot):
    n = np.cross(V3[Fx[:, 1]] - V3[Fx[:, 0]], V3[Fx[:, 2]] - V3[Fx[:, 0]]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    v = V3[Fx].reshape(-1, 3); nn = NV[Fx].reshape(-1, 3); cc = col[Fx].reshape(-1, 3)
    top = np.repeat(np.abs(n[:, 1]) >= 0.82, 3); xs = np.repeat((np.abs(n[:, 1]) < 0.82) & (np.abs(n[:, 0]) > np.abs(n[:, 2])), 3)
    uv = np.where(top[:, None], v[:, [0, 2]], np.where(xs[:, None], np.stack([v[:, 2], -v[:, 1]], 1), np.stack([v[:, 0], -v[:, 1]], 1))) / scale
    if rot:
        ca, sa_ = math.cos(math.radians(rot)), math.sin(math.radians(rot)); uv = uv @ np.array([[ca, -sa_], [sa_, ca]])
    return v, nn, uv, cc
GROUP = {'sav': 'sav', 'grn': 'grn', 'for': 'for', 'red': 'red', 'vrg': 'red', 'snd': 'snd', 'rck': 'rck'}
zf = np.array([k[3:].split('#')[0] for k in keylist]); vf = np.array([int(k.split('#')[1]) for k in keylist])
fz = zf[fkey - 1]; fv = vf[fkey - 1]; fg = np.array([GROUP[z] for z in fz])
groups = sorted(set(GROUP.values())); gidx = {g: i + 1 for i, g in enumerate(groups)}
for g in groups:
    for b, (lname, tile, mul) in enumerate((('Ground', 1000.0, 1.0), ('FillMid', 1800.0, 1.0), ('FillFar', 1800.0, 2.0))):
        Vs_, Ns_, Us_, Cs_ = [], [], [], []
        for z in sorted({z for z, gg in GROUP.items() if gg == g}):
            for v in (0, 1):
                sel = (fz == z) & (fv == v) & (band == b)
                if not sel.any(): continue
                a, n_, u, c = box(F[sel], SCALE[z][v] * mul, ROT[v]); Vs_.append(a); Ns_.append(n_); Us_.append(u); Cs_.append(c)
        if not Vs_: continue
        Va = np.vstack(Vs_); add_chunks(f'{lname}{gidx[g]}', Va, np.vstack(Ns_), np.vstack(Us_), np.vstack(Cs_), np.arange(len(Va)).reshape(-1, 3), tile)
kidx = {f'KE_{g}': i for g, i in gidx.items()}
for mname, mp in (("MarkerA", (0, 0, 0)), ("MarkerB", (500, 0, 0)), ("MarkerC", (0, 0, 500))):
    mv = np.array([[-1, 0, -1], [1, 0, -1], [1, 0, 1], [-1, 0, 1]], float) + np.array(mp, float)
    meshes.append((mname, mv, np.tile([0.0, 1.0, 0.0], (4, 1)), np.zeros((4, 2)), np.ones((4, 3)), np.array([[0, 2, 1], [0, 3, 2]])))
log('meshes', len(meshes), 'tris', sum(len(m[5]) for m in meshes))
# split into GLB parts under ~12 MB each
parts, cur, cb = [], [], 0
for m in meshes:
    sz = len(m[1]) * 48 + len(m[5]) * 12
    if cb + sz > 11e6 and cur: parts.append(cur); cur, cb = [], 0
    cur.append(m); cb += sz
parts.append(cur)
mk = [m for m in meshes if m[0].startswith('Marker')]
allmeta = {}
for pi, pm in enumerate(parts):
    if not any(m[0].startswith('Marker') for m in pm): pm = pm + mk
    meta, nb = write_glb(f'{OUT}/simba_{TAG}_p{pi + 1}.glb', pm, 'rrc-simba-ground'); allmeta.update(meta)
    log('part', pi + 1, 'meshes', len(pm), 'MB', round(nb / 1e6, 2))
json.dump({'meshes': allmeta, 'keys': {str(i): k for k, i in kidx.items()}, 'parts': len(parts)}, open(f'{OUT}/meta_{TAG}.json', 'w'))
log('max chunk size', max(max(m['size']) for m in allmeta.values()), 'max tris', max(m['tris'] for m in allmeta.values()))
