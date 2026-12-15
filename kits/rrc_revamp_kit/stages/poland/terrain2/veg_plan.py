"""Poland (DiRT Rally 2.0 Zaróbka look) vegetation plan from the generated TIN.
Card-only (one MeshPart per plant), replacing the heavy old tree models.
In:  tin.pkl / heights.pkl / params.pkl (cwd), OLDVEG=<oldveg.txt: kind,x,z,h,w>
Out: <POLAND_OUT>/veg_trees.txt, veg_bushes.txt, veg_verge.txt, veg_meadow.txt
     lines: kind x y z hs yaw sh [r,g,b]
Look (video 0:48-5:39): sandy two-track road, tall green-yellow wild grass and yellow wildflowers on the verges,
avenues of broadleaf trees (oak, birch, maple/lime) along the road, lone big oaks in meadows, pine woods behind."""
import numpy as np, pickle, os, math
from scipy.spatial import cKDTree
from matplotlib.tri import Triangulation, LinearTriInterpolator
OUT = os.environ.get('POLAND_OUT', '.')
M = pickle.load(open('tin.pkl', 'rb')); H = pickle.load(open('heights.pkl', 'rb')); Pp = pickle.load(open('params.pkl', 'rb'))
tv, tt = M['tv'], M['tt']; y = H['y']; d = H['d']
bp, nrm, W = Pp['bp'], Pp['nrm'], Pp['W']
tri = Triangulation(tv[:, 0], tv[:, 1], tt)
fy = LinearTriInterpolator(tri, y); fd = LinearTriInterpolator(tri, d)
def Y(x, z):
    v = fy(x, z); return np.where(np.ma.getmaskarray(v), np.nan, np.ma.filled(v, np.nan))
def D(x, z):
    v = fd(x, z); return np.where(np.ma.getmaskarray(v), np.nan, np.ma.filled(v, np.nan))
rng = np.random.default_rng(int(os.environ.get('SEED', '27')))

def vnoise(P, scale, seed):
    r = np.random.default_rng(seed); Hh = r.random((512, 512))
    x = P[:, 0] / scale; z = P[:, 1] / scale
    x0 = np.floor(x).astype(int); z0 = np.floor(z).astype(int); fx = x - x0; fz = z - z0
    fx = fx * fx * (3 - 2 * fx); fz = fz * fz * (3 - 2 * fz)
    g = lambda i, j: Hh[i % 512, j % 512]
    a = g(x0, z0) * (1 - fx) + g(x0 + 1, z0) * fx; b = g(x0, z0 + 1) * (1 - fx) + g(x0 + 1, z0 + 1) * fx
    return a * (1 - fz) + b * fz

def pick(mix, n):
    k = [m[0] for m in mix]; w = np.array([m[1] for m in mix], float); w /= w.sum()
    return rng.choice(len(k), n, p=w), k

FOREST = [('pine_a', 3), ('pine_b', 3), ('hbirch', 1.5), ('birch', 1), ('oak', 1), ('hspruce', 1)]
OPEN = [('oak', 4), ('birch', 2), ('maple', 2), ('beech', 1.5), ('hbirch', 1)]
TINT = {'maple': (176, 196, 140), 'oak': (196, 206, 160), 'beech': (190, 204, 150)}
rows = {'trees': [], 'bushes': [], 'verge': [], 'meadow': []}
def emit(group, kind, x, z, yy, hs=None, sh='s'):
    hs = rng.random() if hs is None else hs
    t = TINT.get(kind)
    rows[group].append(f"{kind} {x:.2f} {yy:.2f} {z:.2f} {hs:.3f} {rng.random()*6.283:.3f} {sh}" + (f" {t[0]},{t[1]},{t[2]}" if t else ""))

old = np.loadtxt(os.environ['OLDVEG'], delimiter=',', dtype=str)
kind = old[:, 0]; xz = old[:, 1:3].astype(float)
trees = xz[kind == 'tree']; bushes = xz[kind == 'bush']
# one tree per 4-stud cell (Lejno trees are several wood parts each)
_, ui = np.unique(np.floor(trees / 4).astype(int), axis=0, return_index=True); trees = trees[np.sort(ui)]
# ---- trees: one card per old tree (same X/Z), forest vs open mix from old-tree density
kdo = cKDTree(trees)
dens = np.array([len(l) for l in kdo.query_ball_point(trees, 35)])
td = D(trees[:, 0], trees[:, 1]); ty = Y(trees[:, 0], trees[:, 1])
ok = (~np.isnan(ty)) & (td >= 9)
placed = []
for forest in (True, False):
    sel = np.where(ok & ((dens >= 5) == forest))[0]
    ki, names = pick(FOREST if forest else OPEN, len(sel))
    for i, k in zip(sel, ki):
        emit('trees', names[k], trees[i, 0], trees[i, 1], ty[i]); placed.append(trees[i])
print('old trees', len(trees), 'kept as cards', ok.sum(), 'dropped (road/bank face or no ground)', (~ok).sum())
# ---- avenues: broadleaf rows 11-14 studs off the gravel where a noise field says so
kdp = cKDTree(np.array(placed)) if placed else None
step = 36  # bp samples ~0.75 studs apart -> one tree per ~27 studs
idx = np.arange(0, len(bp), step)
av = vnoise(bp[idx], 380, 91) > 0.52
cand = bp[idx] + nrm[idx] * rng.uniform(11, 14.5, len(idx))[:, None]
cd = D(cand[:, 0], cand[:, 1]); cy = Y(cand[:, 0], cand[:, 1])
newp = []
for j in np.where(av & ~np.isnan(cy) & (cd > 9.5))[0]:
    p = cand[j]
    if kdp is not None and kdp.query(p)[0] < 15: continue
    if newp and min(np.hypot(*(np.array(newp) - p).T)) < 15: continue
    ki, names = pick(OPEN, 1); emit('trees', names[ki[0]], p[0], p[1], cy[j], 0.5 + 0.5 * rng.random()); newp.append(p)
print('avenue trees', len(newp))
allt = np.array(placed + newp)
kdt = cKDTree(allt)
# ---- lone meadow oaks
mn, mx = tv.min(0), tv.max(0)
area = M['DOM'].area
n = int(area / 30000)
P = rng.uniform(mn, mx, (n * 4, 2)); pd = D(P[:, 0], P[:, 1]); py = Y(P[:, 0], P[:, 1])
P, py = P[(pd > 35) & ~np.isnan(py)], py[(pd > 35) & ~np.isnan(py)]
lone = 0
for p, yy in zip(P[:n], py[:n]):
    if kdt.query(p)[0] > 90: emit('trees', 'oak', p[0], p[1], yy, 0.75 + 0.25 * rng.random()); lone += 1
print('lone oaks', lone)
# ---- bushes: 60 % of the old bush spots
bd = D(bushes[:, 0], bushes[:, 1]); by = Y(bushes[:, 0], bushes[:, 1])
sel = np.where((~np.isnan(by)) & (bd >= 5) & (rng.random(len(bushes)) < 0.6))[0]
for i in sel:
    k = 'bush' if rng.random() < 0.65 else 'hbush'
    emit('bushes', k, bushes[i, 0], bushes[i, 1], by[i], None, 'n')
    rows['bushes'][-1] += ' 150,172,112' if k == 'bush' else ''
print('bushes', len(sel), 'of', len(bushes))
# ---- verge: one clump every ~6.5 studs of road edge, placed by the roadside profile
flower = lambda P: vnoise(P, 160, 17) > 0.6
idx = np.arange(0, len(bp), 9)
typ = W[idx].argmax(1)  # 0 bank, 1 ditch, 2 flat
dd = np.where(typ == 0, rng.uniform(4.8, 8.5, len(idx)), np.where(typ == 1, np.where(rng.random(len(idx)) < 0.5, rng.uniform(0.9, 1.5, len(idx)), rng.uniform(6.2, 9.5, len(idx))), rng.uniform(1.4, 7.5, len(idx))))
Q = bp[idx] + nrm[idx] * dd[:, None] + rng.normal(0, 0.6, (len(idx), 2))
qd = D(Q[:, 0], Q[:, 1]); qy = Y(Q[:, 0], Q[:, 1]); fl = flower(Q)
VERGE = [('grass_strip', 3), ('grass_tall', 2.5), ('grass_tall_dry', 1.2)]
good = np.where(~np.isnan(qy) & (qd > 0.7))[0]
for j in good:
    if fl[j] and rng.random() < 0.22: k = 'goldenrod'
    else: ki, names = pick(VERGE, 1); k = names[ki[0]]
    emit('verge', k, Q[j, 0], Q[j, 1], qy[j], None, 'n')
print('verge clumps', len(good))
# ---- meadow: tall grass and wildflowers 9-70 studs out, away from trees
n = int(area * 0.35 / 700)
P = rng.uniform(mn, mx, (n * 6, 2)); pd = D(P[:, 0], P[:, 1]); py = Y(P[:, 0], P[:, 1])
m = (pd > 9) & (pd < 70) & ~np.isnan(py)
P, py = P[m][:n], py[m][:n]
far = kdt.query(P)[0] > 18
fl = flower(P)
MEAD = [('grass_tall_dry', 2), ('grass_tall', 2), ('grass_strip', 1)]
cnt = 0
for p, yy, f, ff in zip(P, py, far, fl):
    if not f: continue
    if ff and rng.random() < 0.25: k = 'goldenrod'
    else: ki, names = pick(MEAD, 1); k = names[ki[0]]
    emit('meadow', k, p[0], p[1], yy, None, 'n'); cnt += 1
print('meadow clumps', cnt)
for g, r in rows.items():
    open(f'{OUT}/veg_{g}.txt', 'w').write('\n'.join(r))
print({g: len(r) for g, r in rows.items()}, 'total', sum(len(r) for r in rows.values()))
