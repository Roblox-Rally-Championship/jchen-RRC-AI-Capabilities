"""Panzerplatte tree density from the real landcover (2026-12-05). Writes trees_plan.txt for Studio:
  R x z            remove the tall card at x, z (open heath, or hidden inside the canopy shell)
  A kind x y z h   add a card (y = ground height guess; Studio re-seats it on the hitboxes where it can)"""
import json, math, hashlib
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates, gaussian_filter, distance_transform_edt
from scipy.spatial import cKDTree

TALL = {"beech", "birch", "hbirch", "maple", "spruce", "hspruce", "fir"}
HEATH_MIX = [("beech", 3), ("birch", 3), ("hbirch", 2), ("maple", 1.5), ("spruce", 1), ("hspruce", 0.6)]
FOREST_MIX = [("spruce", 4), ("hspruce", 3), ("fir", 1.5), ("beech", 2), ("birch", 0.6)]
H = {"beech": 62, "birch": 66, "hbirch": 60, "maple": 60, "spruce": 76, "hspruce": 70, "fir": 38}

def h01(*v): return int(hashlib.md5(("%.1f,%.1f" % v[:2]).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF

def run(W, canopy_tag="c1", fill_tag="f2", seed=3):
    rng = np.random.default_rng(seed)
    lc = np.load(f"{W}/geo/landcover.npz"); Fr = gaussian_filter(lc["F"].astype(float), 1.2)
    def Fat(x, z): return map_coordinates(Fr, [(z - float(lc["z0"])) / float(lc["cell"]), (x - float(lc["x0"])) / float(lc["cell"])], order=1, mode="nearest")
    cz = np.load(f"{W}/canopy_{canopy_tag}.npz"); shp = tuple(cz["shape"]); woods = np.unpackbits(cz["woods"])[:shp[0] * shp[1]].reshape(shp).astype(bool)
    cx0, cz0, cc = float(cz["x0"]), float(cz["z0"]), float(cz["cell"])
    def woods_at(x, z):
        i = np.clip(((z - cz0) / cc).astype(int), 0, shp[0] - 1); j = np.clip(((x - cx0) / cc).astype(int), 0, shp[1] - 1); return woods[i, j]
    l = json.load(open(f"{W}/line.json")); C = np.array(l["centre"])[:, [0, 2]]; ct = cKDTree(C)
    rows = [r.split() for r in open(f"{W}/tris.txt")]
    RT = np.array([[float(v) for v in r[1:10]] for r in rows]).reshape(-1, 3, 3)
    rtree = cKDTree(RT.mean(1)[:, [0, 2]])
    def droad(P):        # distance to the nearest road triangle centre, minus a typical half triangle size
        return rtree.query(P)[0]
    veg = [r.split() for r in open(f"{W}/veg_t1.txt")]
    V = np.array([[float(v) for v in r[2:6]] for r in veg]); fol = np.array([r[0] for r in veg]); kind = np.array([r[1] for r in veg])
    tall = np.isin(kind, list(TALL)) & np.isin(fol, ["Trees", "ForestEdge", "ForestRoadside", "Heath", "Hedges"])
    _, ci = ct.query(V[:, [0, 2]]); pct = ci / len(C)
    dr = droad(V[:, [0, 2]]); f = Fat(V[:, 0], V[:, 2]); wd = woods_at(V[:, 0], V[:, 2])
    open_heath = tall & (pct >= 0.58) & (f < 0.35) & np.array([h01(x, z) > 0.17 for x, z in V[:, [0, 2]]])
    hidden = tall & wd & (dr > 195)
    rem = open_heath | hidden
    print(f"tall cards {tall.sum()}: remove {open_heath.sum()} in open heath (keep 1 in 6), {(hidden & ~open_heath).sum()} hidden in the canopy shell")
    keep_xy = V[tall & ~rem][:, [0, 2]]
    # ---------- adds: real woods within the card belt (14..175 studs from the road) in the heath part, Poisson-ish fill ----------
    x0, x1 = C[:, 0].min() - 400, C[:, 0].max() + 400; z0, z1 = C[:, 1].min() - 400, C[:, 1].max() + 400
    cand = np.stack([rng.uniform(x0, x1, 900000), rng.uniform(z0, z1, 900000)], 1)
    d_c = droad(cand); m = (d_c > 22) & (d_c < 178)
    cand = cand[m]; d_c = d_c[m]; _, cci = ct.query(cand); cp = cci / len(C); fc = Fat(cand[:, 0], cand[:, 1])
    want = (cp >= 0.58) & (fc > 0.6)                                          # heath woods only (the forest part already has its roadside cards)
    cand = cand[want]; cp = cp[want]
    # canopy edge row (any part of the route): just outside the shell, facing the road, within 700 studs
    ew = woods & ~np.roll(woods, 1, 0) | woods & ~np.roll(woods, -1, 0) | woods & ~np.roll(woods, 1, 1) | woods & ~np.roll(woods, -1, 1)
    ez, ex = np.nonzero(ew); E = np.stack([cx0 + ex * cc, cz0 + ez * cc], 1)
    E = E[(droad(E) < 900)]; E = E[rng.permutation(len(E))]
    allp = np.vstack([keep_xy]); tree = cKDTree(allp); adds = []
    taken = []
    def ok(p, sp):
        if tree.query(p)[0] < sp: return False
        if taken and cKDTree(np.array(taken)).query(p)[0] < sp: return False
        return True
    # greedy with a grid hash for speed
    grid = {}
    def near_taken(p, sp):
        gx, gz = int(p[0] // 30), int(p[1] // 30)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for q in grid.get((gx + a, gz + b), ()):
                    if (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 < sp * sp: return True
        return False
    def take(p, mix):
        ks, ws = zip(*mix); k = rng.choice(ks, p=np.array(ws) / sum(ws)); adds.append((k, p[0], p[1]))
        grid.setdefault((int(p[0] // 30), int(p[1] // 30)), []).append(p)
    for p in E:
        if tree.query(p)[0] > 16 and not near_taken(p, 20): take(p, FOREST_MIX if ct.query(p)[1] / len(C) < 0.58 else HEATH_MIX)
    n_edge = len(adds)
    for p, q in zip(cand, cp):
        if tree.query(p)[0] > 17 and not near_taken(p, 18): take(p, FOREST_MIX if q < 0.58 else HEATH_MIX)
    print(f"adds: {n_edge} along wood edges, {len(adds) - n_edge} in the card belt")
    # ground height guess (Studio re-seats on hitboxes): fill / map ground raster
    fz = np.load(f"{W}/fill_{fill_tag}.npz"); Vf, Ff = fz["V"], fz["F"]
    gx0, gz0 = Vf[:, 0].min(), Vf[:, 2].min(); nx, nz = int((Vf[:, 0].max() - gx0) / 4) + 1, int((Vf[:, 2].max() - gz0) / 4) + 1
    img = Image.new("F", (nx, nz), -999.0); d = ImageDraw.Draw(img)
    for t in Vf[Ff]: d.polygon([((p[0] - gx0) / 4, (p[2] - gz0) / 4) for p in t], fill=float(t[:, 1].mean()))
    for r in open(f"{W}/ground_t1.txt"):
        s = r.split()
        if s[0] in ("treelines", "bushlines"): continue
        t = np.array([float(v) for v in s[1:10]]).reshape(3, 3); d.polygon([((p[0] - gx0) / 4, (p[2] - gz0) / 4) for p in t], fill=float(t[:, 1].mean()))
    G = np.asarray(img)
    with open(f"{W}/trees_plan.txt", "w") as fh:
        for x, z in V[rem][:, [0, 2]]: fh.write(f"R {x:.1f} {z:.1f}\n")
        for k, x, z in adds:
            y = float(G[int((z - gz0) / 4), int((x - gx0) / 4)])
            hh = H[k] * (0.85 + 0.3 * rng.random()); fh.write(f"A {k} {x:.1f} {y:.1f} {z:.1f} {hh:.1f} {float(droad(np.array([[x, z]]))[0]):.0f}\n")
    return rem.sum(), len(adds)
