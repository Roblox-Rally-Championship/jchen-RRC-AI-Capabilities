"""Forest canopy shell for Panzerplatte (2026-12-05): real woods as a raised, textured canopy instead of flat treeline walls.
Where:  inside the old map, the first 58% of the route is forest (owner, from the onboard: the forest ends at 8:42); after that,
        and everywhere in the fill, woods come from the real landcover (OSM forest + DOP/satellite tree cover) through georef.json.
        Only past CARD_D studs from any road: nearer than that the card trees stand (with trunks).
Shape:  ground (old map ground or the fill) + crown height, rising over a 26-stud ramp at the wood edge.
Output: canopy_<tag>.glb (visual only, chunks < 1,700 studs, markers) and canopy_<tag>.npz (mask for the card planting)."""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, map_coordinates, gaussian_filter, binary_opening, binary_closing, binary_dilation
from scipy.spatial import cKDTree, Delaunay
from .common import fbm, normals, add_chunks, markers, write_glb

CELL = 8.0
CARD_D = 170.0
CROWN = 56.0
FOREST_UNTIL = 0.58


def build(W, key, fill_tag="f2", tag="c1", seed=11):
    fz = np.load(f"{W}/fill_{fill_tag}.npz"); Vf, Ff = fz["V"], fz["F"]
    x0, z0 = Vf[:, 0].min(), Vf[:, 2].min(); x1, z1 = Vf[:, 0].max(), Vf[:, 2].max()
    nx, nz = int((x1 - x0) / CELL) + 1, int((z1 - z0) / CELL) + 1
    def px(x, z): return ((x - x0) / CELL, (z - z0) / CELL)
    # ground height raster: fill first, then the old map ground on top
    gimg = Image.new("F", (nx, nz), -9999.0); gd = ImageDraw.Draw(gimg)
    for t in Vf[Ff]: gd.polygon([px(p[0], p[2]) for p in t], fill=float(t[:, 1].mean()))
    rows = [l.split() for l in open(f"{W}/ground_t1.txt")]
    inmap = Image.new("L", (nx, nz), 0); md = ImageDraw.Draw(inmap)
    road = Image.new("L", (nx, nz), 0); rd = ImageDraw.Draw(road)
    for r in rows:
        if r[0] in ("treelines", "bushlines"): continue
        t = np.array([float(v) for v in r[1:10]]).reshape(3, 3); poly = [px(p[0], p[2]) for p in t]
        gd.polygon(poly, fill=float(t[:, 1].mean())); md.polygon(poly, fill=255)
        if r[0] != "grass": rd.polygon(poly, fill=255)
    G = np.asarray(gimg).copy(); IN = np.asarray(inmap) > 0; RD = np.asarray(road) > 0
    G[G < -9000] = np.nan
    dR = distance_transform_edt(~RD) * CELL
    # route position of every cell (nearest centre-line sample) for the 58% rule
    l = json.load(open(f"{W}/line.json")); C = np.array(l["centre"])[:, [0, 2]]; ct = cKDTree(C[::3])
    GX, GZ = np.meshgrid(x0 + np.arange(nx) * CELL, z0 + np.arange(nz) * CELL)
    _, ci = ct.query(np.stack([GX.ravel(), GZ.ravel()], 1)); pct = (ci * 3 / len(C)).reshape(GX.shape)
    lc = np.load(f"{W}/geo/landcover.npz"); Fr = gaussian_filter(lc["F"].astype(float), 1.2)
    Fv = map_coordinates(Fr, [(GZ - float(lc["z0"])) / float(lc["cell"]), (GX - float(lc["x0"])) / float(lc["cell"])], order=1, mode="nearest")
    woods = np.where(IN & (pct < FOREST_UNTIL), 1.0, Fv) > 0.5
    woods &= (dR > CARD_D) & ~np.isnan(G)
    woods = binary_closing(binary_opening(woods, iterations=2), iterations=2)
    inside = distance_transform_edt(woods) * CELL
    print(f"{key}: woods {woods.mean() * 100:.0f}% of {nx}x{nz} cells; in-map woods {(woods & IN).sum() * CELL * CELL / 1e6:.1f} M sq studs")
    np.savez(f"{W}/canopy_{tag}.npz", woods=np.packbits(woods), shape=np.array(woods.shape), x0=x0, z0=z0, cell=CELL)
    # ---------- points ----------
    rng = np.random.default_rng(seed); pts = []
    edge = woods & (inside <= CELL * 1.01); ez, ex = np.nonzero(edge); dRe = dR[ez, ex]; k = ((ez + ex) % 2 == 0) & ((dRe < 900) | ((ez + ex) % 6 == 0))
    pts.append(np.stack([x0 + ex[k] * CELL, z0 + ez[k] * CELL], 1))
    for dmin, dmax, step, rmin, rmax in ((CELL * 1.5, 40, 20.0, 0, 900), (CELL * 1.5, 40, 48.0, 900, 1e9), (40, 1e9, 38.0, 0, 600), (40, 1e9, 90.0, 600, 1800), (40, 1e9, 220.0, 1800, 1e9)):
        gx = np.arange(x0, x1, step); gz = np.arange(z0, z1, step); A, B = np.meshgrid(gx, gz)
        Q = np.stack([A.ravel(), B.ravel()], 1) + rng.uniform(-0.3, 0.3, (A.size, 2)) * step
        i = np.clip(((Q[:, 1] - z0) / CELL).astype(int), 0, nz - 1); j = np.clip(((Q[:, 0] - x0) / CELL).astype(int), 0, nx - 1)
        m = woods[i, j] & (inside[i, j] > dmin) & (inside[i, j] <= dmax) & (dR[i, j] > rmin) & (dR[i, j] <= rmax)
        pts.append(Q[m])
    P = np.vstack(pts)
    i = np.clip(((P[:, 1] - z0) / CELL).round().astype(int), 0, nz - 1); j = np.clip(((P[:, 0] - x0) / CELL).round().astype(int), 0, nx - 1)
    g = map_coordinates(np.nan_to_num(G, nan=np.nanmean(G)), [(P[:, 1] - z0) / CELL, (P[:, 0] - x0) / CELL], order=1, mode="nearest")
    ins = map_coordinates(inside, [(P[:, 1] - z0) / CELL, (P[:, 0] - x0) / CELL], order=1, mode="nearest")
    # crowns rise over ~70 studs at a wood edge, with a ragged, uneven rim (single trees, gaps), not a cliff
    ragged = 0.55 + 0.45 * (fbm(P, seed + 5, 55, 3) * 0.5 + 0.5)
    rise = np.clip((ins - CELL) / (70.0 * ragged), 0, 1); rise = rise * rise * (3 - 2 * rise)
    crown = CROWN * (0.88 + 0.24 * (fbm(P, seed + 1, 120, 3) * 0.5 + 0.5)) + fbm(P, seed + 2, 30, 2) * 4
    y = g - 1.5 + rise * crown
    V = np.stack([P[:, 0], y, P[:, 1]], 1)
    tri = Delaunay(P).simplices
    cen = P[tri].mean(1)
    ci_ = np.clip(((cen[:, 1] - z0) / CELL).astype(int), 0, nz - 1); cj_ = np.clip(((cen[:, 0] - x0) / CELL).astype(int), 0, nx - 1)
    L = np.max(np.linalg.norm(P[tri] - P[np.roll(tri, 1, 1)], axis=2), 1)
    wd = binary_dilation(woods, iterations=4)
    far_ = dR[ci_, cj_] > 900
    F = tri[np.where(far_, wd[ci_, cj_] & (L < 560), woods[ci_, cj_] & (L < 300))]
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); fl = n[:, 1] < 0; F[fl] = F[fl][:, [0, 2, 1]]
    print(f"  canopy points {len(P)}, tris {len(F)}")
    Nv = normals(V, F); meshes = []
    nn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); nn /= np.maximum(np.linalg.norm(nn, axis=1), 1e-9)[:, None]
    top = np.abs(nn[:, 1]) >= 0.45
    add_chunks(meshes, "Canopy", V, Nv, V[:, [0, 2]] / 1000.0, np.ones((len(V), 3)), F[top], 1200.0)
    # wood edges: their own vertices, mapped sideways (crowns seen from the side)
    fe = F[~top]
    if len(fe):
        v = V[fe].reshape(-1, 3); nrm = Nv[fe].reshape(-1, 3)
        side = np.where(np.abs(nn[~top][:, 0]) > np.abs(nn[~top][:, 2]), 2, 0).repeat(3)
        uv = np.stack([np.where(side == 2, v[:, 2], v[:, 0]), -v[:, 1]], 1) / 300.0
        add_chunks(meshes, "WoodEdge", v, nrm, uv, np.ones((len(v), 3)), np.arange(len(v)).reshape(-1, 3), 1200.0)
    markers(meshes)
    meta, nb = write_glb(f"{W}/{key}_{tag}.glb", meshes, "rrc-canopy-geo")
    json.dump({"meshes": meta}, open(f"{W}/meta_{tag}.json", "w"))
    big = max(max(m["size"][0], m["size"][2]) for m in meta.values())
    print(f"  chunks {len(meshes)}, biggest {big:.0f}, glb {nb / 1e6:.1f} MB")
