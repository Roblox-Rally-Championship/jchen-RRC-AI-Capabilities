import numpy as np, json, sys, os, base64, struct, time
sys.path.insert(0, '.')
from scipy.spatial import cKDTree
from scipy import ndimage
from rrk.common import tri_height
OUT = 'stages/simba/remake'; os.makedirs(f'{OUT}/tiles', exist_ok=True)
C = 4.0; R = 1400.0; TS = 512; N = int(TS / C); PAD = 48
rc = np.load(f'{OUT}/roadcells.npz'); rk, rh = rc['rk'], rc['rh']
RP = (rk + 0.5) * C; rtree = cKDTree(RP)
b = np.load('stages/simba/base.npz', allow_pickle=True); OV, OF, OK = b['V'], b['F'], b['K']
d = np.load('stages/simba/final.npz')
road_k = np.array([('Pebble' in k) or ('Wood' in k) for k in OK])
GV = np.vstack([OV, d['Vn'], d['Vf']]); n1 = len(OV); n2 = n1 + len(d['Vn'])
GF = np.vstack([OF[~road_k], d['Fn'] + n1, d['Ff'] + n2])
gtree = cKDTree(GV[GF].mean(1)[:, [0, 2]])
# fBm from seeded gradient-free value noise (smooth, deterministic, vectorised)
rng = np.random.default_rng(7); PERM = rng.integers(0, 2**31 - 1, size=8192)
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
def sm(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
# material ids (Studio side maps them): 1 Grass(green) 2 LeafyGrass(golden savannah) 3 Ground(red soil) 4 Sand(arid pale) 5 Rock 6 Mud(forest floor)
# tile list
tx = np.unique(np.floor(RP / TS).astype(int), axis=0)
need = set()
r_t = int(np.ceil(R / TS)) + 1
for a, c in tx:
    for i in range(-r_t, r_t + 1):
        for j in range(-r_t, r_t + 1): need.add((a + i, c + j))
need = sorted(need); print('candidate tiles', len(need))
index = []; t0 = time.time(); kept = 0
for n_, (ti, tj) in enumerate(need):
    x0, z0 = ti * TS, tj * TS
    xs = x0 + (np.arange(-PAD, N + PAD) + 0.5) * C; zs = z0 + (np.arange(-PAD, N + PAD) + 0.5) * C
    X, Z = np.meshgrid(xs, zs, indexing='ij'); P = np.stack([X.ravel(), Z.ravel()], 1)
    dr, ir = rtree.query(P, distance_upper_bound=R + PAD * C + 50)
    if not np.isfinite(dr[(PAD * (N + 2 * PAD)):]).any() and np.isinf(dr).all(): continue
    core = np.zeros(X.shape, bool); core[PAD:PAD + N, PAD:PAD + N] = True
    if np.isinf(dr.reshape(X.shape)[core]).all() or dr.reshape(X.shape)[core].min() > R: continue
    ir = np.where(np.isfinite(dr), ir, 0); dr = np.where(np.isfinite(dr), dr, 1e9)
    # road cells exactly: is the cell centre itself a road cell?
    key = np.floor(P / C).astype(int)
    onroad = (dr < 0.01)
    dist = np.maximum(dr - C * 0.5, 0).reshape(X.shape); edgeH = rh[ir].reshape(X.shape); onroad = onroad.reshape(X.shape)
    H0 = tri_height(GV, GF, gtree, P, k=24).reshape(X.shape)
    if np.isnan(H0).all(): H0[:] = np.nanmean(edgeH)
    msk = np.isnan(H0)
    if msk.any():
        idx = ndimage.distance_transform_edt(msk, return_distances=False, return_indices=True); H0 = H0[tuple(idx)]
    H0s = ndimage.gaussian_filter(H0, 5.0)
    # zones
    Zn = fbm(X, Z, 2600.0, 3, 11) + 0.25 * fbm(X, Z, 700.0, 2, 17)
    forest = sm(Zn, 0.18, 0.34); arid = sm(-Zn, 0.18, 0.34)
    # bumps (a little bumpy) and relief
    bump = (1.3 * fbm(X, Z, 60.0, 1, 3) + 0.6 * fbm(X, Z, 26.0, 1, 5) + 0.28 * fbm(X, Z, 11.0, 1, 7)) * (1 + 0.4 * arid - 0.2 * forest)
    amp = sm(dist, 3.0, 26.0)
    hills = 46.0 * fbm(X, Z, 950.0, 3, 21) * sm(dist, 160.0, 900.0)
    ridge = (1 - np.abs(fbm(X, Z, 1700.0, 2, 31))) ** 3 * 160.0 * sm(dist, 700.0, 1400.0)   # rocky ridges toward the horizon
    T = H0s + bump * amp + hills + ridge * (0.6 + 0.6 * arid)
    w = sm(dist, 2.0, 22.0)
    h = (edgeH - 0.25) * (1 - w) + T * w
    h = np.where(onroad, edgeH - 1.2, h)
    # slope
    gy, gx = np.gradient(h, C); slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    # materials
    m = np.full(X.shape, 2, np.uint8)                                   # golden savannah
    green = sm(Zn, -0.02, 0.12)
    nz = fbm(X, Z, 90.0, 2, 41)
    m[(green > 0.5) & (nz > -0.35)] = 1                                 # green grass (decoration blades)
    m[(forest > 0.5) & (nz > 0.35)] = 6                                  # forest floor patches under yellow-fever woods
    m[(forest > 0.5) & (nz <= 0.35)] = 1
    m[(arid > 0.5)] = 3                                                 # red laterite soil
    m[(arid > 0.5) & (nz > 0.25)] = 4                                   # pale sandy patches
    m[(arid > 0.2) & (arid <= 0.5) & (nz > 0.2)] = 3
    m[slope > 27] = 3; m[slope > 36] = 5
    vrg = dist < (3.0 + 2.5 * (nz + 1))                                  # dusty verge, ragged width 3-8
    m[vrg & ~onroad] = 3
    m[onroad] = 3
    sl = (slice(PAD, PAD + N), slice(PAD, PAD + N))
    hc = h[sl]; mc = m[sl]; dc = dist[sl]
    use = dc <= R
    if not use.any(): continue
    hb = float(np.floor(hc[use].min() - 10.0))
    hq = np.clip(np.round((hc - hb) * 10), 0, 65000).astype(np.uint16); hq[~use] = 65535
    mc = mc.copy(); mc[~use] = 0
    open(f'{OUT}/tiles/t_{ti}_{tj}.bin', 'wb').write(struct.pack('<iiff', ti, tj, hb, C) + hq.tobytes(order='F') + mc.tobytes(order='F'))
    np.savez_compressed(f'{OUT}/tiles/f_{ti}_{tj}.npz', h=hc.astype(np.float32), m=mc, d=dc.astype(np.float32), forest=forest[sl].astype(np.float16), arid=arid[sl].astype(np.float16), green=green[sl].astype(np.float16), slope=slope[sl].astype(np.float16))
    index.append([ti, tj, hb, float(hc[use].max())]); kept += 1
    if kept % 50 == 0: print(kept, 'tiles', round(time.time() - t0), 's', flush=True)
json.dump(index, open(f'{OUT}/tiles/index.json', 'w'))
print('tiles kept', kept, 'time', round(time.time() - t0))
