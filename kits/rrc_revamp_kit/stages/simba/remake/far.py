"""Far landscape for the Simba remake: from under the terrain edge (1,250 studs from the road) out to ~9,000 studs.
Same height formula as the terrain tiles at the edge, then Rift Valley escarpments and one snow-capped volcano."""
import numpy as np, json, sys, os
sys.path.insert(0, '.')
from scipy.spatial import cKDTree, Delaunay
from scipy import ndimage
from rrk.common import tri_height, write_glb, markers
src = open('stages/simba/remake/tiles.py').read()
exec(src[src.index('rng = np.random'):src.index('# material ids')])
OUT = 'stages/simba/remake'
rc = np.load(f'{OUT}/roadcells.npz'); RP = (rc['rk'] + 0.5) * 4.0; rh = rc['rh']
rtree = cKDTree(RP[::3]); rhs = rh[::3]
b = np.load('stages/simba/base.npz', allow_pickle=True); OV, OF, OK = b['V'], b['F'], b['K']
d = np.load('stages/simba/final.npz')
road_k = np.array([('Pebble' in k) or ('Wood' in k) for k in OK])
GV = np.vstack([OV, d['Vn'], d['Vf']]); n1 = len(OV); n2 = n1 + len(d['Vn'])
GF = np.vstack([OF[~road_k], d['Fn'] + n1, d['Ff'] + n2]); gtree = cKDTree(GV[GF].mean(1)[:, [0, 2]])
mn = RP.min(0) - 9000; mx = RP.max(0) + 9000
# volcano: farthest-from-route point near the middle, at least 5,000 studs from the road
cx = (RP.min(0) + RP.max(0)) / 2
best = None
for ang in np.linspace(0, 2 * np.pi, 72, endpoint=False):
    for r in (6000, 8000, 10000, 12000):
        p = cx + r * np.array([np.cos(ang), np.sin(ang)]); dd = rtree.query(p)[0]
        if dd > 5200 and (best is None or r < best[0] or (r == best[0] and dd > best[2])): best = (r, p, dd)
VOL = best[1]; print('volcano at', VOL.round(), 'dist to road', round(best[2]))
pts = []
for spacing, lo, hi in ((70, 1250, 2200), (160, 2200, 4500), (320, 4500, 20000)):
    gx = np.arange(mn[0], mx[0], spacing); gz = np.arange(mn[1], mx[1], spacing)
    X, Z = np.meshgrid(gx, gz, indexing='ij'); P = np.stack([X.ravel(), Z.ravel()], 1)
    P = P + (np.random.default_rng(spacing).random(P.shape) - 0.5) * spacing * 0.5
    dd = rtree.query(P)[0]; keep = (dd >= lo) & (dd < hi)
    pts.append(P[keep])
# extra detail on the volcano
ang = np.random.default_rng(3).random(40000) * 2 * np.pi; rr = np.sqrt(np.random.default_rng(4).random(40000)) * 5200
pts.append(VOL + np.stack([np.cos(ang) * rr, np.sin(ang) * rr], 1))
P = np.vstack(pts); dd, ii = rtree.query(P); P = P[dd >= 1250]; dd = dd[dd >= 1250]
print('far points', len(P))
X, Z = P[:, 0], P[:, 1]
H0 = tri_height(GV, GF, gtree, P, k=24)
nn = np.isnan(H0)
if nn.any():
    ok = ~nn; H0[nn] = H0[ok][cKDTree(P[ok]).query(P[nn])[1]]
# smooth H0 a bit (neighbour mean)
t = cKDTree(P); nb = t.query(P, k=8)[1]; H0s = H0[nb].mean(1)
forest = sm(fbm(X, Z, 2600.0, 3, 11) + 0.25 * fbm(X, Z, 700.0, 2, 17), 0.18, 0.34); arid = sm(-(fbm(X, Z, 2600.0, 3, 11) + 0.25 * fbm(X, Z, 700.0, 2, 17)), 0.18, 0.34)
hills = 46.0 * fbm(X, Z, 950.0, 3, 21)
ridge = (1 - np.abs(fbm(X, Z, 1700.0, 2, 31))) ** 3 * 160.0
h = H0s + hills + ridge * (0.6 + 0.6 * arid) - 4.0 * (1 - sm(dd, 1250, 1500))            # tucked under the terrain edge
h += 320.0 * sm(dd, 1800, 4200) * (0.75 + 0.35 * fbm(X, Z, 2200.0, 2, 51)) + 140 * sm(dd, 4200, 8000) * (0.5 + 0.5 * fbm(X, Z, 3000.0, 2, 61))
# volcano: concave cone, eroded, crater
rv = np.hypot(X - VOL[0], Z - VOL[1]); cone = np.clip(1 - rv / 5200, 0, 1) ** 1.6 * 2300.0
cone *= 1 + 0.08 * fbm(X, Z, 500.0, 3, 71) * np.clip(rv / 1500, 0, 1)
crater = -160.0 * np.clip(1 - rv / 420, 0, 1) ** 2
h = np.maximum(h, h + cone + crater * (cone > 1500))
tri = Delaunay(P); F = tri.simplices
L = np.max([np.linalg.norm(P[F[:, a]] - P[F[:, c]], axis=1) for a, c in ((0, 1), (1, 2), (2, 0))], axis=0)
cen = P[F].mean(1); dcen = rtree.query(cen)[0]
F = F[(L < 650) & (dcen >= 1230)]
V = np.c_[X, h, Z]
n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); F[n[:, 1] < 0] = F[n[:, 1] < 0][:, [0, 2, 1]]
# layer per face: snow (cone high), rock (steep or high), savannah
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); fn /= np.linalg.norm(fn, axis=1, keepdims=True)
fy = V[F][:, :, 1].mean(1); rvf = np.hypot(cen[F[:, 0] * 0 + np.arange(len(F))][:, 0] if False else V[F][:, :, 0].mean(1) - VOL[0], V[F][:, :, 2].mean(1) - VOL[1])
base_here = H0s[F].mean(1)
snow = (rvf < 2600) & (fy - base_here > 1700 + 120 * fbm(V[F][:, :, 0].mean(1), V[F][:, :, 2].mean(1), 300.0, 2, 81))
rock = ~snow & ((fn[:, 1] < 0.72) | ((rvf < 4200) & (fy - base_here > 900)))
layer = np.where(snow, 2, np.where(rock, 1, 0))
names = ['FarSav', 'FarRock', 'FarSnow']
# normals per vertex
vn = np.zeros_like(V); np.add.at(vn, F.ravel(), np.repeat(fn, 3, 0)); vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
meshes = []
key = np.floor(V[F].mean(1)[:, [0, 2]] / 1000).astype(int)
for L_ in range(3):
    selL = layer == L_
    for kx, kz in np.unique(key[selL], axis=0):
        s = np.where(selL & (key[:, 0] == kx) & (key[:, 1] == kz))[0]
        for pi, ss in enumerate(np.array_split(s, int(np.ceil(len(s) / 15000)))):
            Fi = F[ss]; u, inv = np.unique(Fi.ravel(), return_inverse=True)
            Vi = V[u]; uv = Vi[:, [0, 2]] / (90.0 * (4 if L_ == 0 else 3))
            meshes.append((f'{names[L_]}_{kx}_{kz}_{pi}'.replace('-', 'm'), Vi, vn[u], uv, np.ones((len(u), 3)), inv.reshape(-1, 3)))
print('meshes', len(meshes), 'tris', sum(len(m[5]) for m in meshes), 'max size', max((m[1].max(0) - m[1].min(0))[[0, 2]].max() for m in meshes))
# parts under 12 MB
parts = [[]]; sz = 0
for m in meshes:
    bsz = m[1].nbytes + m[2].nbytes + m[3].nbytes + len(m[1]) * 16 + m[5].size * 4
    if sz + bsz > 12e6 and parts[-1]: parts.append([]); sz = 0
    parts[-1].append(m); sz += bsz
os.makedirs(f'{OUT}/far', exist_ok=True)
for i, p in enumerate(parts, 1):
    mk = []; markers(mk); _, nb = write_glb(f'{OUT}/far/simba_far_f1_p{i}.glb', p + mk, 'rrc-far'); print('part', i, len(p), round(nb / 1e6, 2), 'MB')
json.dump({'volcano': VOL.tolist(), 'parts': len(parts)}, open(f'{OUT}/far/far_f1.json', 'w'))
# preview
from PIL import Image
S = 900; img = np.zeros((S, S, 3), np.uint8)
ix = ((V[:, 0] - mn[0]) / (mx[0] - mn[0]) * (S - 1)).astype(int); iz = ((V[:, 2] - mn[1]) / (mx[1] - mn[1]) * (S - 1)).astype(int)
hh = (h - h.min()) / np.ptp(h); img[iz, ix] = (np.stack([hh, hh, hh], 1) * 255).astype(np.uint8)
rx = ((RP[:, 0] - mn[0]) / (mx[0] - mn[0]) * (S - 1)).astype(int); rz = ((RP[:, 1] - mn[1]) / (mx[1] - mn[1]) * (S - 1)).astype(int); img[rz, rx] = (255, 60, 30)
Image.fromarray(img).save(f'{OUT}/far/prev_far.png')
