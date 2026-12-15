"""Simba remake vegetation plan (M.plant lines: kind x y z hscale yaw shadow tint), from the terrain tile fields.
Zones: semi-forest of yellow-fever acacias, green grassland (terrain grass blades do the grass), golden savannah, arid red soil."""
import numpy as np, glob, os, sys
OUT = 'stages/simba/remake'; C = 4.0; TS = 512; N = 128
rng = np.random.default_rng(2026)
lines = {'trees': [], 'shrubs': [], 'grass': []}
FAR_TREES = 520.0          # cards beyond this distance from the road: sparse hill trees only
FP = np.loadtxt('stages/simba/remake/fp.txt', ndmin=2)  # x z r of KE_Buildings
def blocked(x, z, kind):
    if not len(FP): return False
    dd = np.hypot(FP[:, 0] - x, FP[:, 1] - z); pad = 14 if kind.startswith(('acacia', 'bush')) else 2
    return bool((dd < FP[:, 2] + pad).any())
def add(group, kind, x, y, z, hs, shadow, tint):
    if blocked(x, z, kind): return
    lines[group].append(f"{kind} {x:.1f} {y:.2f} {z:.1f} {hs:.2f} {rng.uniform(0, 6.283):.2f} {'s' if shadow else 'n'} {tint}")
cnt = {}
for f in sorted(glob.glob(f'{OUT}/tiles/f_*.npz')):
    ti, tj = map(int, os.path.basename(f)[2:-4].split('_'))
    z = np.load(f); h = z['h'].astype(float); m = z['m']; d = z['d'].astype(float)
    forest = z['forest'].astype(float); arid = z['arid'].astype(float); green = z['green'].astype(float); slope = z['slope'].astype(float)
    x0, z0 = ti * TS, tj * TS
    def scatter(per, mask_fn, group, pick, maxd=1e9, mind=0):
        area = TS * TS; n = rng.poisson(area / per)
        if n == 0: return
        u = rng.random((n, 2)) * TS; ix = np.minimum((u[:, 0] / C).astype(int), N - 1); iz = np.minimum((u[:, 1] / C).astype(int), N - 1)
        dd = d[ix, iz]; ok = (dd >= mind) & (dd <= maxd) & (m[ix, iz] != 0) & mask_fn(ix, iz)
        for k in np.where(ok)[0]:
            kind, hs, sh, tint = pick(ix[k], iz[k], dd[k])
            if kind is None: continue
            # bilinear height
            fx = u[k, 0] / C - 0.5; fz = u[k, 1] / C - 0.5; a = int(np.clip(np.floor(fx), 0, N - 2)); b = int(np.clip(np.floor(fz), 0, N - 2)); tx = np.clip(fx - a, 0, 1); tz = np.clip(fz - b, 0, 1)
            y = (h[a, b] * (1 - tx) + h[a + 1, b] * tx) * (1 - tz) + (h[a, b + 1] * (1 - tx) + h[a + 1, b + 1] * tx) * tz
            add(group, kind, x0 + u[k, 0], y, z0 + u[k, 1], hs, sh, tint); cnt[kind] = cnt.get(kind, 0) + 1
    flat = lambda ix, iz: slope[ix, iz] < 30
    # yellow-fever acacia semi-forest (tall, yellow-green bark tint in the crown card), denser near the road for the photo look
    scatter(1100, lambda ix, iz: (forest[ix, iz] > 0.5) & flat(ix, iz), 'trees',
            lambda ix, iz, dd: (('acacia_a' if rng.random() < 0.6 else 'acacia_b'), rng.uniform(0.9, 1.5), dd < 260, '214,228,150'), maxd=FAR_TREES, mind=13)
    scatter(1500, lambda ix, iz: (forest[ix, iz] > 0.5) & flat(ix, iz), 'shrubs',
            lambda ix, iz, dd: ('bush', rng.uniform(0.3, 1.0), False, '120,140,80'), maxd=FAR_TREES, mind=6)
    # open savannah: scattered umbrella acacias in loose clumps
    def sav(ix, iz): return (forest[ix, iz] <= 0.5) & (arid[ix, iz] <= 0.5) & flat(ix, iz)
    scatter(5200, sav, 'trees', lambda ix, iz, dd: (('acacia_b' if rng.random() < 0.55 else 'acacia_a'), rng.uniform(0.2, 1.0), dd < 260, '200,206,150' if green[ix, iz] < 0.5 else '170,196,120'), maxd=FAR_TREES, mind=13)
    scatter(2600, sav, 'shrubs', lambda ix, iz, dd: ('bush', rng.uniform(0.2, 0.9), False, '150,140,90'), maxd=FAR_TREES, mind=6)
    # golden savannah grass tufts near the road (green zones get terrain grass blades instead)
    scatter(220, lambda ix, iz: (m[ix, iz] == 2), 'grass', lambda ix, iz, dd: (('straw_tuft' if rng.random() < 0.6 else 'grass_tall_dry'), rng.random(), False, ''), maxd=90, mind=3.5)
    scatter(2200, lambda ix, iz: (m[ix, iz] == 2), 'grass', lambda ix, iz, dd: ('straw_tuft', rng.random(), False, ''), maxd=FAR_TREES, mind=90)
    # arid: dry acacias, thorn shrubs, sparse dry grass
    def ar(ix, iz): return (arid[ix, iz] > 0.5) & flat(ix, iz)
    scatter(14000, ar, 'trees', lambda ix, iz, dd: ('acacia_dry', rng.uniform(0.0, 1.0), dd < 260, ''), maxd=FAR_TREES, mind=13)
    scatter(3200, ar, 'shrubs', lambda ix, iz, dd: ('bush', rng.uniform(0.1, 0.6), False, '160,128,84'), maxd=FAR_TREES, mind=6)
    scatter(1500, ar, 'grass', lambda ix, iz, dd: ('grass_dry', rng.random(), False, '220,196,150'), maxd=120, mind=3.5)
    # far hill trees (sparse, no shadow)
    scatter(42000, lambda ix, iz: flat(ix, iz), 'trees', lambda ix, iz, dd: (('acacia_a' if forest[ix, iz] > 0.5 else 'acacia_b'), rng.uniform(0.6, 1.3), False, '190,200,140'), mind=FAR_TREES)
# boma thorn-bush rings around manyattas (ring sits just outside the FootprintR 40 circle)
import json
for x, z, r in FP:
    if r < 40: continue
    hy = None
    for f in [f'{OUT}/tiles/f_{int(x // TS)}_{int(z // TS)}.npz']:
        if os.path.exists(f):
            zz = np.load(f); hy = zz['h']; ox, oz = int(x // TS) * TS, int(z // TS) * TS
    if hy is None: continue
    for k in range(34):
        a = k / 34 * 6.283 + rng.uniform(-0.05, 0.05); if_gap = (k in (0, 1))  # gate
        if if_gap: continue
        bx, bz = x + np.cos(a) * (r + 6), z + np.sin(a) * (r + 6)
        ix = int(np.clip((bx - ox) / C, 0, N - 1)); iz = int(np.clip((bz - oz) / C, 0, N - 1))
        lines['shrubs'].append(f"bush {bx:.1f} {float(hy[ix, iz]):.2f} {bz:.1f} {rng.uniform(0.25, 0.5):.2f} {rng.uniform(0, 6.283):.2f} n 150,120,80"); cnt['boma'] = cnt.get('boma', 0) + 1
print(cnt, {k: len(v) for k, v in lines.items()})
os.makedirs(f'{OUT}/veg', exist_ok=True)
for g, L in lines.items():
    for i in range(0, len(L), 20000):
        open(f'{OUT}/veg/{g}_{i // 20000}.txt', 'w').write('\n'.join(L[i:i + 20000]) + '\n')
print(sorted(os.listdir(f'{OUT}/veg')))
