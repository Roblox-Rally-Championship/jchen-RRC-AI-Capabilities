"""Finland vegetation plan on the new TIN ground (run in a stage dir after heights.py).
Writes veg_plan.txt: 'kind x y z hs yaw shadow' per card, read by RRC_FI_Terrain.lua T.plant.
Mix from Finnish forest statistics (southern Finland: pine ~45 %, spruce ~40 %, birch ~15 %),
spruce-dominated patches; verge = grass, fireweed-type tall grass, birch/alder brush (Street View Ouninpohjantie)."""
import numpy as np, pickle, os, math
DENS = float(os.environ.get('DENS', '0.5'))
M = pickle.load(open('tin.pkl', 'rb')); H = pickle.load(open('heights.pkl', 'rb'))
tv, tt = M['tv'], M['tt']; y = H['y']; d = H['d']
P3 = np.stack([tv[:, 0], y, tv[:, 1]], 1)
A, B, C = P3[tt[:, 0]], P3[tt[:, 1]], P3[tt[:, 2]]
cr = np.cross(B - A, C - A); area = np.linalg.norm(cr, axis=1) / 2
ny = np.abs(cr[:, 1]) / (2 * area + 1e-9)
dt = d[tt]
rng = np.random.default_rng(20261210)

def noise2(x, z, s, seed):
    r = np.random.default_rng(seed); g = r.random((257, 257))
    u, v = x / s, z / s; i, j = np.floor(u).astype(int), np.floor(v).astype(int); fu, fv = u - i, v - j
    fu = fu * fu * (3 - 2 * fu); fv = fv * fv * (3 - 2 * fv)
    G = lambda a, b: g[a % 257, b % 257]
    return (G(i, j) * (1 - fu) + G(i + 1, j) * fu) * (1 - fv) + (G(i, j + 1) * (1 - fu) + G(i + 1, j + 1) * fu) * fv

def sample(mask, per):
    idx = np.where(mask)[0]
    lam = area[idx] / per
    n = rng.poisson(lam)
    ti = np.repeat(idx, n)
    a, b = rng.random(len(ti)), rng.random(len(ti)); f = a + b > 1; a[f], b[f] = 1 - a[f], 1 - b[f]
    p = A[ti] * (1 - a - b)[:, None] + B[ti] * a[:, None] + C[ti] * b[:, None]
    dd = dt[ti, 0] * (1 - a - b) + dt[ti, 1] * a + dt[ti, 2] * b
    return p, dd

def pick(list_, n):
    k = np.array([w for _, w in list_], float); k /= k.sum()
    return np.array([nm for nm, _ in list_])[rng.choice(len(list_), n, p=k)]

kf = 'keepflat_boxes.txt'
BX = np.loadtxt(kf, delimiter=',', ndmin=2) if os.path.exists(kf) and os.path.getsize(kf) > 2 else np.zeros((0, 4))
def outside_buildings(p):
    ok = np.ones(len(p), bool)
    for x0, z0, x1, z1 in BX: ok &= ~((p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 2] > z0) & (p[:, 2] < z1))
    return ok

lines = []
def emit(kinds, p, shadow_r=160):
    hs = rng.random(len(p)); yaw = rng.random(len(p)) * 2 * math.pi
    for k, q, h, w, dd in zip(kinds, p, hs, yaw, shadow_r):
        lines.append(f"{k} {q[0]:.1f} {q[1]:.2f} {q[2]:.1f} {h:.2f} {w:.2f} {'s' if dd < 160 else 'n'}")

# trees: flat-ish ground, >= 10 studs from the road edge, woodland noise with clear-cut openings
p, dd = sample((ny > 0.72) & (dt.min(1) > 8), 520 / DENS)
wood = (noise2(p[:, 0], p[:, 2], 520, 7) * 0.65 + noise2(p[:, 0], p[:, 2], 170, 2) * 0.35) > 0.30
keep = (dd > 10) & wood & outside_buildings(p); p, dd = p[keep], dd[keep]
patch = noise2(p[:, 0], p[:, 2], 420, 3) > 0.62
main = [("fi_pine_a", 15), ("fi_pine_b", 15), ("fi_pine_c", 15), ("fi_spruce_a", 20), ("fi_spruce_b", 20), ("fi_birch_a", 9), ("fi_birch_b", 6)]
spr = [("fi_spruce_a", 5), ("fi_spruce_b", 5), ("fi_birch_a", 1), ("fi_pine_b", 1)]
k = np.where(patch, pick(spr, len(p)), pick(main, len(p)))
# birches favour the forest edge along the road (Street View: birch/alder line in front of the conifers)
edge = dd < 40; k[edge & (rng.random(len(p)) < 0.3)] = 'fi_birch_a'
emit(k, p, dd); ntree = len(p)
# undergrowth
p, dd = sample((ny > 0.72) & (dt.max(1) > 6), 700 / DENS)
keep = (dd > 6) & outside_buildings(p); p, dd = p[keep], dd[keep]
emit(pick([("fi_spruce_young", 3), ("fi_brush_a", 3), ("fi_brush_b", 2), ("fern", 2), ("grass_tall", 1)], len(p)), p, dd); nund = len(p)
# verge: ditch and grass strip 1.8-9 studs from the road edge
p, dd = sample((dt.min(1) < 10) & (dt.max(1) > 1.5), 95)
keep = (dd > 1.8) & (dd < 9) & outside_buildings(p); p, dd = p[keep], dd[keep]
k = pick([("grass_strip", 5), ("grass_tall", 3), ("fi_brush_a", 1.2), ("fi_brush_b", 1), ("fern", 1)], len(p))
k[(dd < 3.2) & np.isin(k, ["fi_brush_a", "fi_brush_b"])] = "grass_strip"   # no brush right on the road edge
emit(k, p, dd); nver = len(p)
open('veg_plan.txt', 'w').write('\n'.join(lines))
print('trees', ntree, 'under', nund, 'verge', nver, 'total', len(lines))
