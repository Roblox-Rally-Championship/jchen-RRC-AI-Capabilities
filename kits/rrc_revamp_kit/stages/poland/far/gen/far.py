import sys, glob, json, os, time, numpy as np, trimesh
from scipy import ndimage
from scipy.spatial import Delaunay
sys.path.insert(0, '/home/claude/gapscan')
t0 = time.time()
stage = sys.argv[1]; OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
EXT = float(os.environ.get('EXT', '5000'))
CS = 8.0

def load_tris(paths):
    T = []
    for p in paths:
        sc = trimesh.load(p, force='scene')
        for node in sc.graph.nodes_geometry:
            if node.startswith('Mark'): continue
            M, gn = sc.graph[node]; g = sc.geometry[gn]
            T.append(trimesh.transform_points(g.vertices, M)[g.faces])
    return np.concatenate(T)

G = load_tris(sorted(glob.glob(f'/mnt/user-data/uploads/rrc_revamp_kit/stages/poland/{stage}_v5/ground_*.glb')))
R = np.loadtxt(f'/home/claude/data_{stage}/road_tris.txt', delimiter=',').reshape(-1, 3, 3)
extra = []
for p in [f'/home/claude/gapscan/seam_{stage}_c_tris.npy']:
    if os.path.exists(p): extra.append(np.load(p))
for p in [f'/home/claude/jump/jump_{stage}.glb', f'/home/claude/jump/trans_{stage}.glb']:
    if os.path.exists(p): extra.append(load_tris([p]))
A = np.concatenate([G, R] + extra)
print(stage, 'tris', len(A), 't', round(time.time() - t0, 1))

# ---- raster of covered area + highest / lowest height per cell
lo = np.floor(A[:, :, [0, 2]].min((0, 1)) / CS) * CS - EXT
hi = np.ceil(A[:, :, [0, 2]].max((0, 1)) / CS) * CS + EXT
nx = int((hi[0] - lo[0]) / CS) + 1; nz = int((hi[1] - lo[1]) / CS) + 1
print('grid', nx, nz)
from gapscan_grid import Grid
gq = Grid(A, 4.0)
# only query cells near the footprint bbox
fl = np.floor((A[:, :, [0, 2]].min((0, 1)) - lo) / CS).astype(int) - 2
fh = np.ceil((A[:, :, [0, 2]].max((0, 1)) - lo) / CS).astype(int) + 2
H = np.full((nz, nx), np.nan)
xs = lo[0] + np.arange(fl[0], fh[0]) * CS; zs = lo[1] + np.arange(fl[1], fh[1]) * CS
for zi0 in range(0, len(zs), 200):
    zz, xx = np.meshgrid(zs[zi0:zi0 + 200], xs, indexing='ij')
    P = np.stack([xx.ravel(), zz.ravel()], 1)
    h = gq.query(P).reshape(zz.shape)
    H[fl[1] + zi0: fl[1] + zi0 + zz.shape[0], fl[0]: fl[0] + zz.shape[1]] = h
cov = np.isfinite(H)
# also count a cell covered if any of 4 corner offsets hit (thin slivers)
print('covered cells', int(cov.sum()), 't', round(time.time() - t0, 1))
# low envelope of ground (for tucking under): min of neighbourhood
Hf = np.where(cov, H, 1e9)
Hmin = ndimage.minimum_filter(Hf, size=7)
dout, (iz, ix) = ndimage.distance_transform_edt(~cov, return_indices=True)   # distance (cells) from uncovered cell to covered
din = ndimage.distance_transform_edt(cov)                                    # distance from covered cell to uncovered
dout *= CS; din *= CS
edgeH = np.where(cov, H, H[iz, ix])            # nearest ground height everywhere
# smooth base far out: blend nearest edge height with a heavily blurred version
def blur_nan(Z, s):
    w = ndimage.gaussian_filter(np.isfinite(Z).astype(float), s); v = ndimage.gaussian_filter(np.nan_to_num(Z), s)
    return v / np.maximum(w, 1e-6)
Hc = np.where(cov, H, np.nan)
B1 = blur_nan(Hc, 40)           # ~320 stud scale
B1 = np.where(np.isfinite(B1), B1, np.nanmean(Hc))
B2 = ndimage.gaussian_filter(np.where(np.isfinite(B1), B1, 0), 120)
def sst(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)
w1 = sst(0, 400, dout); w2 = sst(400, 3000, dout)
base = edgeH * (1 - w1) + (B1 * (1 - w2) + B2 * w2) * w1
# hills: fbm noise
rng = np.random.default_rng(7 if stage == 'lejno' else 11)
def fbm(shape, scales, amps):
    Z = np.zeros(shape)
    for s, a in zip(scales, amps):
        n = rng.standard_normal(shape); n = ndimage.gaussian_filter(n, s / CS); n /= n.std() + 1e-9; Z += a * n
    return Z
noise = fbm((nz, nx), [1600, 700, 320, 120], [1.0, 0.6, 0.4, 0.08])
amp = 4 + 42 * sst(150, 1800, dout) + 55 * sst(1800, EXT, dout)    # gentle near, rolling far, horizon hills
rim = 160 * sst(EXT * 0.6, EXT, dout)                               # rise toward the horizon so the edge is hidden
Hfar = base + amp * noise * sst(30, 400, dout) + rim
# near the ground edge: sit just under the ground edge
Hfar = np.where(dout <= 16, edgeH - 0.5, Hfar)
Hin = Hmin - 2.2
# ---- Mazury lakes: elongated noise blobs well away from the stage
ln = fbm((nz, nx), [1400, 500], [1.0, 0.4]); ln /= ln.std()
th = 1.55
lake = (ln > th) & (dout > 900)
lake = ndimage.binary_opening(lake, iterations=4)
lab, nl = ndimage.label(lake)
LAKES = []
for i in range(1, nl + 1):
    m = lab == i
    if m.sum() < 1500: lake[m] = False; continue
    ring = ndimage.binary_dilation(m, iterations=6) & ~m
    lvl = np.percentile(Hfar[ring], 15) - 1.5
    dpt = ndimage.distance_transform_edt(m) * CS
    Hfar = np.where(m, lvl - 2 - 10 * sst(0, 160, dpt), Hfar)
    # banks: pull surrounding land down toward the water level
    db = ndimage.distance_transform_edt(~m) * CS
    near = (db > 0) & (db < 240)
    Hfar = np.where(near, np.minimum(Hfar, lvl + 0.8 + (Hfar - lvl) * sst(0, 240, db)), Hfar)
    LAKES.append((m, lvl))
print('lakes', len(LAKES))
import network
Hfar, EP, EY, ROADS, VILL, HOUSES, VTREES, KEEP, CORR = network.build(stage, lo, CS, nx, nz, cov, dout, Hfar, LAKES, R, rng, sst, EXT, 15 if stage == 'baranowo' else 9)
np.savez_compressed(f'{OUT}/raster.npz', lo=lo, CS=CS, cov=cov, H=H, Hfar=Hfar, dout=dout, din=din)

# ---- points
pts = []; ph = []
def add(mask, step):
    s = int(step / CS)
    m = np.zeros_like(mask); m[::s, ::s] = True; m &= mask
    zi, xi = np.nonzero(m)
    pts.append(np.stack([lo[0] + xi * CS, lo[1] + zi * CS], 1)); return zi, xi
zi, xi = add(cov & (din <= 40), 8); ph.append(Hin[zi, xi])
for d0, d1, st in [(0, 64, 8), (64, 400, 32), (400, 1600, 96), (1600, 1e9, 240)]:
    zi, xi = add(~cov & (dout > d0) & (dout <= d1), st); ph.append(Hfar[zi, xi])
if len(EP): pts.append(EP); ph.append(EY)
P = np.concatenate(pts); Y = np.concatenate(ph)
print('points', len(P), 't', round(time.time() - t0, 1))
tri = Delaunay(P); F = tri.simplices
C = P[F].mean(1); ci = np.clip(((C - lo) / CS).astype(int), 0, [nx - 1, nz - 1])
ccov = cov[ci[:, 1], ci[:, 0]]; cdin = din[ci[:, 1], ci[:, 0]]
L = np.max(np.linalg.norm(P[F] - P[F[:, [1, 2, 0]]], axis=2), 1)
keep = ~(ccov & (cdin > 24)) & ~(ccov & (L > 40))
F = F[keep]
V = np.c_[P[:, 0], Y, P[:, 1]]
# orient up
n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); F[n[:, 1] < 0] = F[n[:, 1] < 0][:, [0, 2, 1]]
print('far tris', len(F), 't', round(time.time() - t0, 1))
# ---- poke check: far surface vs ground at covered sample points
from gapscan_grid import Grid as G2
fg = G2(V[F], 16.0)
zi, xi = np.nonzero(cov & (din <= 40))
Q = np.stack([lo[0] + xi * CS + 3, lo[1] + zi * CS + 3], 1)
hf = fg.query(Q); hg = gq.query(Q)
bad = np.isfinite(hf) & np.isfinite(hg) & (hf > hg - 0.05)
print('poke-through samples', int(bad.sum()), 'of', len(Q), 'max', np.nanmax(np.where(bad, hf - hg, np.nan)) if bad.any() else 0)
from scipy.spatial import cKDTree
kd = cKDTree(V[:, [0, 2]])
for it in range(4):
    if not bad.any(): break
    for q, g in zip(Q[bad], hg[bad]):
        for j in kd.query_ball_point(q, 26): V[j, 1] = min(V[j, 1], g - 2.5)
    fg = G2(V[F], 16.0); hf = fg.query(Q)
    bad = np.isfinite(hf) & np.isfinite(hg) & (hf > hg - 0.05)
    print('  fix pass', it, 'poke', int(bad.sum()))
np.save(f'{OUT}/far_V.npy', V); np.save(f'{OUT}/far_F.npy', F)
json.dump({'lo': lo.tolist(), 'nx': nx, 'nz': nz}, open(f'{OUT}/meta.json', 'w'))

# ================= forests, field types, export
def bil(Z, x, z):
    fx = (x - lo[0]) / CS; fz = (z - lo[1]) / CS
    x0 = np.clip(np.floor(fx).astype(int), 0, nx - 2); z0 = np.clip(np.floor(fz).astype(int), 0, nz - 2)
    tx = np.clip(fx - x0, 0, 1); tz = np.clip(fz - z0, 0, 1)
    return (Z[z0, x0] * (1 - tx) * (1 - tz) + Z[z0, x0 + 1] * tx * (1 - tz) + Z[z0 + 1, x0] * (1 - tx) * tz + Z[z0 + 1, x0 + 1] * tx * tz)
fn = fbm((nz, nx), [900, 350, 120], [1.0, 0.5, 0.25]); fn /= fn.std()
NEAR = float(os.environ.get('NEAR', '1400'))
woods = (fn > 0.2) & (dout > 200) | (fn > -0.1) & (dout > EXT * 0.55)
woods &= ~ndimage.binary_dilation(KEEP, iterations=8)
forest = woods & (dout > NEAR)
copse = woods & (fn > 0.55) & (dout <= NEAR) & (dout > 150)
for m_, _ in LAKES: forest &= ~ndimage.binary_dilation(m_, iterations=4)   # far rim mostly wooded -> treeline horizon
fieldf = ndimage.gaussian_filter(forest.astype(float), 3.0)
# parcel types
ang = 0.35 if stage == 'lejno' else -0.5
ZZ, XX = np.mgrid[0:nz, 0:nx]; X = lo[0] + XX * CS; Z = lo[1] + ZZ * CS
u = X * np.cos(ang) + Z * np.sin(ang); v = -X * np.sin(ang) + Z * np.cos(ang)
wob = fbm((nz, nx), [600], [1.0]) * 90
pu = np.floor((u + wob) / 380).astype(np.int64); off = ((pu * 7919) % 997) / 997 * 900
pv = np.floor((v + off - wob) / (600 + (pu * 31 % 7) * 90)).astype(np.int64)
h = (pu * 73856093 ^ pv * 19349663) % 1000 / 1000.0
ptype = np.select([h < 0.30, h < 0.52, h < 0.66, h < 0.78], [1, 2, 3, 4], 0)   # 1 wheat 2 meadow 3 plowed 4 rapeseed(stubble) 0 grass
ptype = np.where((dout < 90) | forest, 0, ptype)
ptype = np.where(copse, 2, ptype)
ptype = np.where(CORR, 0, ptype)
for m_, _ in LAKES: ptype[ndimage.binary_dilation(m_, iterations=3)] = 0
TYPES = ['Grass', 'Wheat', 'Meadow', 'Plowed', 'Stubble']
# far triangles: type by centroid
Cw = V[F].mean(1); ci = np.clip(((Cw[:, [0, 2]] - lo) / CS).astype(int), 0, [nx - 1, nz - 1])
tt = ptype[ci[:, 1], ci[:, 0]]; tdo = dout[ci[:, 1], ci[:, 0]]
TS = 1500.0
GEO = []
def mk(name, Vv, Ff):
    used, inv = np.unique(Ff, return_inverse=True); Vu = Vv[used]; Fu = inv.reshape(-1, 3)
    m = trimesh.Trimesh(Vu, Fu, process=False)
    m.visual = trimesh.visual.TextureVisuals(uv=np.stack([Vu[:, 0] / 90.0, Vu[:, 2] / 90.0], 1) - np.floor(np.stack([Vu[:, 0] / 90.0, Vu[:, 2] / 90.0], 1).min(0)))
    GEO.append((name, m))
def split(name, Vv, Ff, cx, cz, size):
    if len(Ff) <= 18000: mk(name, Vv, Ff); return
    c = Vv[Ff].mean(1); h2 = size / 2
    for a in (0, 1):
        for b in (0, 1):
            s = ((c[:, 0] >= cx + a * h2) & (c[:, 0] < cx + (a + 1) * h2) & (c[:, 2] >= cz + b * h2) & (c[:, 2] < cz + (b + 1) * h2))
            if s.any(): split(f'{name}{a}{b}', Vv, Ff[s], cx + a * h2, cz + b * h2, h2)
tx_ = np.floor(Cw[:, 0] / TS).astype(int); tz_ = np.floor(Cw[:, 2] / TS).astype(int)
for key in np.unique(np.stack([tx_, tz_, tt], 1), axis=0):
    s = (tx_ == key[0]) & (tz_ == key[1]) & (tt == key[2])
    near = tdo[s].min() < 700
    split(f"Far{'N' if near else 'F'}_{TYPES[key[2]]}_{key[0]}_{key[1]}_", V, F[s], key[0] * TS, key[1] * TS, TS)
nfar = len(GEO)
# canopy: 48-stud grid where field>0.04
CG = 64
gx = np.arange(lo[0], hi[0], CG); gz = np.arange(lo[1], hi[1], CG)
GZ, GX = np.meshgrid(gz, gx, indexing='ij')
ff = bil(fieldf, GX, GZ); hf_ = bil(Hfar, GX, GZ); cn = bil(noise, GX, GZ)
gfine = rng.standard_normal(GX.shape) * 2.5
gfine = rng.uniform(-4, 4, GX.shape)
Hc_ = np.where(ff > 0.04, hf_ - 3 + (40 + 5 * cn + gfine) * sst(0.30, 0.55, ff), hf_ - 3)
Hc_ = np.where(ff <= 0.30, hf_ - 4, Hc_)
on = ff > 0.30
cell = on[:-1, :-1] | on[1:, :-1] | on[:-1, 1:] | on[1:, 1:]
idx = np.arange(GX.size).reshape(GX.shape)
zi, xi = np.nonzero(cell)
a = idx[zi, xi]; b = idx[zi, xi + 1]; c = idx[zi + 1, xi]; d = idx[zi + 1, xi + 1]
FC = np.concatenate([np.stack([a, c, b], 1), np.stack([b, c, d], 1)])
VC = np.stack([GX.ravel(), Hc_.ravel(), GZ.ravel()], 1)
nn = np.cross(VC[FC[:, 1]] - VC[FC[:, 0]], VC[FC[:, 2]] - VC[FC[:, 0]]); FC[nn[:, 1] < 0] = FC[nn[:, 1] < 0][:, [0, 2, 1]]
cc = VC[FC].mean(1); kx = np.floor(cc[:, 0] / TS).astype(int); kz = np.floor(cc[:, 2] / TS).astype(int)
for k in np.unique(np.stack([kx, kz], 1), axis=0):
    s = (kx == k[0]) & (kz == k[1]); split(f'Forest_{k[0]}_{k[1]}_', VC, FC[s], k[0] * TS, k[1] * TS, TS)
for i, (m_, lvl) in enumerate(LAKES):
    mm = ndimage.binary_dilation(m_, iterations=3)[::4, ::4]
    zi, xi = np.nonzero(mm[:-1, :-1] | mm[1:, :-1] | mm[:-1, 1:] | mm[1:, 1:])
    W = 4 * CS; H0, W0 = mm.shape
    gx_ = lo[0] + np.arange(W0) * W; gz_ = lo[1] + np.arange(H0) * W
    GZ_, GX_ = np.meshgrid(gz_, gx_, indexing='ij'); ii = np.arange(GX_.size).reshape(GX_.shape)
    a = ii[zi, xi]; b = ii[zi, xi + 1]; c = ii[zi + 1, xi]; d = ii[zi + 1, xi + 1]
    FW = np.concatenate([np.stack([a, c, b], 1), np.stack([b, c, d], 1)])
    VW = np.stack([GX_.ravel(), np.full(GX_.size, lvl), GZ_.ravel()], 1)
    split(f'Lake_{i}_', VW, FW, lo[0], lo[1], 4096)

# ---- fringe trees along forest edges (card trees, cloned in Studio) so woods read as woods up close
TR = []
def poisson(msk, spc, row):
    zi, xi = np.nonzero(msk)
    if len(zi) == 0: return
    pp = np.stack([lo[0] + xi * CS, lo[1] + zi * CS], 1) + rng.uniform(-4, 4, (len(zi), 2))
    pp = pp[rng.permutation(len(pp))]
    kdt = cKDTree(pp); taken = np.zeros(len(pp), bool); blocked = np.zeros(len(pp), bool)
    for i in range(len(pp)):
        if blocked[i]: continue
        taken[i] = True
        for j in kdt.query_ball_point(pp[i], spc): blocked[j] = True
    pp = pp[taken]; hh = fg.query(pp)
    for (x, z), y in zip(pp, hh):
        if np.isfinite(y): TR.append([round(float(x), 1), round(float(y) - 1.0, 1), round(float(z), 1), row])
# copses near the stage: real trees, dense at the edge, thinner inside
ce = copse & ~ndimage.binary_erosion(copse, iterations=3)
poisson(ce, 26, 0); poisson(copse & ~ce, 44, 1)
# canopy foot ring beyond NEAR
foot = (fieldf > 0.22) & (fieldf < 0.34) & (dout < NEAR + 1000)
poisson(foot, 30, 2)
if len(VTREES):
    vt = np.array(VTREES); hh = fg.query(vt[:, :2])
    for (x, z, r_), y in zip(vt, hh):
        if np.isfinite(y): TR.append([round(float(x), 1), round(float(y) - 1.0, 1), round(float(z), 1), int(r_)])
json.dump(HOUSES, open(f'{OUT}/houses.json', 'w'))
json.dump(TR, open(f'{OUT}/fringe.json', 'w'))
print('fringe trees', len(TR))
for ri, r in enumerate(ROADS):
    p = r['pts']; hc = r['hc']
    if len(p) < 3: continue
    t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; nn_ = np.stack([-t[:, 1], t[:, 0]], 1)
    if r['end'] is not None:   # first row exactly across the old road end
        e = r['end']; nn_[0] = np.array([-e['d'][1], e['d'][0]])
    lat = np.array([-1.3, -1.0, -0.5, 0, 0.5, 1.0, 1.3]); crown = np.array([-0.7, -0.05, 0.08, 0.12, 0.08, -0.05, -0.7])
    hw = r['w'] / 2
    XY = p[:, None, :] + nn_[:, None, :] * (hw * lat)[None, :, None]
    Hh = hc[:, None] + crown[None]
    sacc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    Vr = np.c_[XY.reshape(-1, 2)[:, 0], Hh.ravel(), XY.reshape(-1, 2)[:, 1]]
    nl = len(lat); rows = len(p)
    q = np.arange(nl - 1); base_ = np.arange(rows - 1)[:, None] * nl + q[None]
    Fr = np.concatenate([np.stack([base_, base_ + nl, base_ + 1], -1).reshape(-1, 3), np.stack([base_ + 1, base_ + nl, base_ + nl + 1], -1).reshape(-1, 3)])
    nrm_ = np.cross(Vr[Fr[:, 1]] - Vr[Fr[:, 0]], Vr[Fr[:, 2]] - Vr[Fr[:, 0]]); Fr[nrm_[:, 1] < 0] = Fr[nrm_[:, 1] < 0][:, [0, 2, 1]]
    UV = np.stack([np.tile((lat + 1) / 2, rows), np.repeat(sacc / 40.0, nl)], 1)
    # split into ~150-row pieces
    for a0 in range(0, rows - 1, 150):
        sel = (Fr // nl >= a0).all(1) & (Fr // nl <= a0 + 150).all(1)
        used, inv = np.unique(Fr[sel], return_inverse=True)
        mm = trimesh.Trimesh(Vr[used], inv.reshape(-1, 3), process=False); mm.visual = trimesh.visual.TextureVisuals(uv=UV[used] - np.floor(UV[used].min(0)))
        GEO.append((f"FRoad{r['kind']}_{ri}_{a0}", mm))
print('far meshes', nfar, 'forest meshes', len(GEO) - nfar, 'forest tris', len(FC), 't', round(time.time() - t0, 1))
# write GLBs ~7MB each
sizes = [m.vertices.shape[0] * 20 + m.faces.shape[0] * 12 for _, m in GEO]
ng = max(1, int(np.ceil(sum(sizes) / 7e6))); groups = [[] for _ in range(ng)]; acc = [0] * ng
for (nm, m), sz in sorted(zip(GEO, sizes), key=lambda t: -t[1]):
    k = int(np.argmin(acc)); groups[k].append((nm, m)); acc[k] += sz
for k, g in enumerate(groups):
    sc = trimesh.Scene()
    for nm, m in g: sc.add_geometry(m, node_name=nm, geom_name=nm)
    for nm, pos in [('MarkA', (0, 0, 0)), ('MarkB', (500, 0, 0)), ('MarkC', (0, 0, 500))]:
        bx = trimesh.creation.box(extents=(2, 2, 2)); bx.apply_translation(pos); sc.add_geometry(bx, node_name=nm, geom_name=nm)
    sc.export(f'{OUT}/far_{k}.glb'); print(f'far_{k}.glb', len(g), round(os.path.getsize(f"{OUT}/far_{k}.glb") / 1e6, 2), 'MB')
# preview
import cv2
img = np.zeros((nz, nx, 3), np.uint8)
pal = np.array([(70, 140, 80), (90, 190, 215), (60, 120, 60), (60, 90, 120), (120, 200, 200)], np.uint8)
img[:] = pal[ptype]; img[forest] = (40, 70, 35); img[cov] = (80, 80, 80)
for m_, _ in LAKES: img[m_] = (150, 110, 60)
cv2.imwrite(f'{OUT}/prev.jpg', cv2.resize(img, (nx // 3, nz // 3))[::-1])
