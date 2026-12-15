"""Fill terrain beyond a hand-made map's edge, shaped like the real place ("the gist"): Panzerplatte, 2026-12-05.

The map is not a survey copy, but a similarity transform (start and the 16.8 km junction pinned to their real places,
0.306 m per stud, rotated 24.9 deg) puts it over the real Baumholder training area, and along the route the map's height
follows the real ground (correlation 0.82, map y = 0.78 x real metres - 443). The fill uses exactly that:
  * at the map edge it starts at the edge height (tucked 0.4 studs under the old ground, so no seam and no overlap),
  * over ~900 studs it blends into the real terrain (EU-DEM via AWS terrarium tiles) scaled the same way,
  * finer triangles near the edge, coarse far away (out to 5000 studs past the map).
Writes <map>_<tag>.glb (chunks under 1,700 studs, three markers), meta_<tag>.json, fill_<tag>.npz (for collision and
vegetation) and landcover_<tag>.npz (forest / open, from OSM + satellite, sampled on the same transform)."""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, map_coordinates, gaussian_filter, binary_closing
from scipy.spatial import cKDTree, Delaunay
from .common import fbm, normals, add_chunks, markers, write_glb

LAT0, LON0 = 49.67, 7.38
CELL = 4.0
CANOPY_H = 0.0       # canopy relief now lives in canopy_geo.py (a separate shell over the woods)
CANOPY_FROM = 380.0  # canopy relief starts this far from the map edge (card trees nearer)


def geo_tools(W):
    G = json.load(open(f"{W}/geo/georef.json"))
    s, th, tx, ty = G["p"]; vk, vb = G["vscale"], G["voff"]
    H = np.load(f"{W}/geo/dem14.npy"); T = G["tiles"]
    R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])

    def to_en(x, z):                        # map x, z -> real east, north (m) around LAT0/LON0
        P = np.stack([x, -z], -1) @ R.T * s + [tx, ty]; return P[..., 0], P[..., 1]

    def dem(E, N):
        lat = LAT0 + N / 110540; lon = LON0 + E / (111320 * math.cos(math.radians(LAT0)))
        n = 2 ** 14; X = (lon + 180) / 360 * n; la = np.radians(lat); Y = (1 - np.log(np.tan(la) + 1 / np.cos(la)) / np.pi) / 2 * n
        return map_coordinates(H, [(Y - T["dy"]) * 256, (X - T["dx"]) * 256], order=1, mode="nearest")

    def real_y(x, z):
        E, N = to_en(x, z); return vk * dem(E, N) + vb
    return to_en, dem, real_y, G


def build(W, key, tag="f1", margin=5000.0, blend=900.0, seed=5):
    to_en, dem, real_y, G = geo_tools(W)
    rows = [l.split() for l in open(f"{W}/ground_t1.txt")]
    keep = [r for r in rows if r[0] not in ("treelines", "bushlines")]
    if os.path.exists(f"{W}/cuts.txt"): keep += [l.split() for l in open(f"{W}/cuts.txt")]
    T3 = np.array([[float(v) for v in r[1:10]] for r in keep]).reshape(-1, 3, 3)
    x0, z0 = T3[:, :, 0].min() - margin, T3[:, :, 2].min() - margin
    x1, z1 = T3[:, :, 0].max() + margin, T3[:, :, 2].max() + margin
    nx, nz = int((x1 - x0) / CELL) + 1, int((z1 - z0) / CELL) + 1
    print(f"{key}: {len(T3)} ground tris, raster {nx}x{nz} ({CELL} studs)")
    img = Image.new("L", (nx, nz), 0); dr = ImageDraw.Draw(img)
    for t in T3:
        dr.polygon([((p[0] - x0) / CELL, (p[2] - z0) / CELL) for p in t], fill=255)
    occ = np.asarray(img) > 0
    occ = binary_closing(occ, iterations=1)                                   # close hairline cracks between wedges
    # height of the old ground at occupied cells: nearest triangle vertex (vertices are at most a few studs apart at the edge)
    Vt = T3.reshape(-1, 3); vtree = cKDTree(Vt[:, [0, 2]])
    dist, idx = distance_transform_edt(~occ, return_indices=True)
    d = dist * CELL
    # ---------- sample points ----------
    rng = np.random.default_rng(seed)
    # edge points: occupied cells that touch free cells, thinned to ~10 studs, moved 1 stud under the edge
    edge = occ & ~(np.roll(occ, 1, 0) & np.roll(occ, -1, 0) & np.roll(occ, 1, 1) & np.roll(occ, -1, 1))
    ez, ex = np.nonzero(edge); keep_e = (ez + ex) % 3 == 0; ez, ex = ez[keep_e], ex[keep_e]
    EP = np.stack([x0 + ex * CELL + CELL / 2, z0 + ez * CELL + CELL / 2], 1)
    pts = [EP]; kinds = [np.zeros(len(EP), int)]
    for dmin, dmax, step in ((0, 120, 14.0), (120, 450, 30.0), (450, 1400, 60.0), (1400, 2800, 100.0), (2800, 1e9, 170.0)):
        gx = np.arange(x0, x1, step); gz = np.arange(z0, z1, step)
        GX, GZ = np.meshgrid(gx, gz); P = np.stack([GX.ravel(), GZ.ravel()], 1) + rng.uniform(-0.3, 0.3, (GX.size, 2)) * step
        ci = np.clip(((P[:, 1] - z0) / CELL).astype(int), 0, nz - 1); cj = np.clip(((P[:, 0] - x0) / CELL).astype(int), 0, nx - 1)
        dd = d[ci, cj]; m = (dd > max(dmin, 3.0)) & (dd <= dmax)
        pts.append(P[m]); kinds.append(np.ones(m.sum(), int))
    P = np.vstack(pts); kind = np.concatenate(kinds)
    ci = np.clip(((P[:, 1] - z0) / CELL).astype(int), 0, nz - 1); cj = np.clip(((P[:, 0] - x0) / CELL).astype(int), 0, nx - 1)
    dP = d[ci, cj]
    # edge height at each point = old ground height at the nearest occupied cell
    nci, ncj = idx[0][ci, cj], idx[1][ci, cj]
    ecx, ecz = x0 + ncj * CELL + CELL / 2, z0 + nci * CELL + CELL / 2
    _, vi = vtree.query(np.stack([ecx, ecz], 1)); eh = Vt[vi, 1]
    # the nearest-edge height jumps where the nearest edge changes (radial ridges): away from the edge use a blurred version
    S = 4; Hs, Ws = occ.shape[0] // S, occ.shape[1] // S
    ci2, cj2 = idx[0][::S, ::S][:Hs, :Ws], idx[1][::S, ::S][:Hs, :Ws]
    _, vi2 = vtree.query(np.stack([x0 + cj2.ravel() * CELL, z0 + ci2.ravel() * CELL], 1))
    EH = Vt[vi2, 1].reshape(Hs, Ws)
    gxs = x0 + np.arange(Ws) * CELL * S; gzs = z0 + np.arange(Hs) * CELL * S
    GXs, GZs = np.meshgrid(gxs, gzs); RY = real_y(GXs, GZs)
    DIFF = gaussian_filter(EH - RY, 350 / (CELL * S), mode="nearest")      # how far the map sits from the real ground, locally
    EHb = gaussian_filter(EH, 220 / (CELL * S), mode="nearest")
    def samp(A, Q): return map_coordinates(A, [(Q[:, 1] - z0) / (CELL * S), (Q[:, 0] - x0) / (CELL * S)], order=1, mode="nearest")
    ry = real_y(P[:, 0], P[:, 1])
    a = np.clip(dP / 260, 0, 1); a = a * a * (3 - 2 * a)
    e_edge = eh * (1 - a) + samp(EHb, P) * a
    w = np.clip(dP / blend, 0, 1); w = w * w * (3 - 2 * w)
    y = e_edge * (1 - w) + (ry + samp(DIFF, P) * np.clip(1 - dP / 3500, 0, 1)) * w
    y += (fbm(P, seed + 1, 260, 3) * 7 + fbm(P, seed + 2, 60, 2) * 1.5) * np.clip(dP / 200, 0, 1)
    # real forests rise as canopy relief past the near belt (card trees cover the near belt instead)
    lc = np.load(f"{W}/geo/landcover.npz") if os.path.exists(f"{W}/geo/landcover.npz") else None
    canopy = np.zeros(len(P))
    if lc is not None:
        Fs = gaussian_filter(lc["F"].astype(float), 1.6)
        fv = map_coordinates(Fs, [(P[:, 1] - float(lc["z0"])) / float(lc["cell"]), (P[:, 0] - float(lc["x0"])) / float(lc["cell"])], order=1, mode="nearest")
        ramp = np.clip((dP - CANOPY_FROM) / 300, 0, 1)
        canopy = np.clip((fv - 0.35) / 0.3, 0, 1) * ramp
        y += canopy * CANOPY_H * (0.85 + 0.3 * (fbm(P, seed + 7, 90, 2) * 0.5 + 0.5))
    y[kind == 0] = eh[kind == 0] - 0.4
    V = np.stack([P[:, 0], y, P[:, 1]], 1)
    tri = Delaunay(P).simplices
    # drop triangles over the old map (centroid or any edge midpoint on an occupied cell)
    def occ_at(Q):
        a = np.clip(((Q[:, 1] - z0) / CELL).astype(int), 0, nz - 1); b = np.clip(((Q[:, 0] - x0) / CELL).astype(int), 0, nx - 1); return occ[a, b]
    cen = P[tri].mean(1); bad = occ_at(cen)
    for a, b in ((0, 1), (1, 2), (2, 0)): bad |= occ_at((P[tri[:, a]] + P[tri[:, b]]) / 2) & (kind[tri[:, a]] + kind[tri[:, b]] > 0)
    L = np.max(np.linalg.norm(P[tri] - P[np.roll(tri, 1, 1)], axis=2), 1)
    bad |= (L > 600)                                   # sliver triangles across the hull
    # cracks along the edge: a triangle made only of edge points (tucked under the old ground) may stay if it is small and
    # touches no road (its corners sit 0.4 under the grass, so it only shows where the old ground has a gap)
    roadimg = Image.new("L", (nx, nz), 0); rdr = ImageDraw.Draw(roadimg)
    for r in keep:
        if r[0] not in ("grass",):
            t = np.array([float(v) for v in r[1:10]]).reshape(3, 3); rdr.polygon([((p[0] - x0) / CELL, (p[2] - z0) / CELL) for p in t], fill=255)
    roadm = np.asarray(roadimg) > 0
    def road_at(Q):
        a_ = np.clip(((Q[:, 1] - z0) / CELL).astype(int), 0, nz - 1); b_ = np.clip(((Q[:, 0] - x0) / CELL).astype(int), 0, nx - 1); return roadm[a_, b_]
    alledge = (kind[tri] == 0).all(1) & (L < 40)
    rescue = alledge & ~road_at(cen)
    for a, b in ((0, 1), (1, 2), (2, 0)): rescue &= ~road_at((P[tri[:, a]] + P[tri[:, b]]) / 2)
    bad &= ~rescue
    # triangular holes along the seam (owner, 2026-12-05): a triangle with a corner on the edge whose edge midpoint dips over
    # the old ground was dropped -> keep it unless its centroid is well inside the old map or over a road (edge corners are
    # tucked under the old grass, so the part over the old ground stays hidden)
    din = distance_transform_edt(occ) * CELL
    def din_at(Q):
        a_ = np.clip(((Q[:, 1] - z0) / CELL).astype(int), 0, nz - 1); b_ = np.clip(((Q[:, 0] - x0) / CELL).astype(int), 0, nx - 1); return din[a_, b_]
    seam = (kind[tri] == 0).any(1) & (din_at(cen) < 6) & (L < 90) & ~road_at(cen)
    for a, b in ((0, 1), (1, 2), (2, 0)): seam &= ~road_at((P[tri[:, a]] + P[tri[:, b]]) / 2)
    bad &= ~seam
    F = tri[~bad]
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); fl = n[:, 1] < 0; F[fl] = F[fl][:, [0, 2, 1]]
    dF = dP[F].mean(1)
    print(f"  points {len(P)} (edge {int((kind == 0).sum())}), fill tris {len(F)}, height {y.min():.0f}..{y.max():.0f}")
    # ---------- landcover on the same transform: forest from OSM landuse/natural=wood + dark satellite ----------
    np.savez(f"{W}/fill_{tag}.npz", V=V, F=F, dP=dP, canopy=canopy, x0=x0, z0=z0, cell=CELL, occ=np.packbits(occ), shape=np.array(occ.shape))
    # ---------- mesh ----------
    Nv = normals(V, F)
    meshes = []
    def add_box(prefix, Fx, scale, tile):
        if len(Fx) == 0: return
        nn = np.cross(V[Fx[:, 1]] - V[Fx[:, 0]], V[Fx[:, 2]] - V[Fx[:, 0]]); nn /= np.maximum(np.linalg.norm(nn, axis=1), 1e-9)[:, None]
        top = np.abs(nn[:, 1]) >= 0.82; xs = (~top) & (np.abs(nn[:, 0]) > np.abs(nn[:, 2])); zs = (~top) & ~xs
        Vo, No, UVo, Co, Fo = [V], [Nv], [V[:, [0, 2]] / scale], [np.ones((len(V), 3))], [Fx[top]]; base = len(V)
        for sel, ax in ((xs, 2), (zs, 0)):
            f = Fx[sel]
            if len(f) == 0: continue
            v = V[f].reshape(-1, 3); Vo.append(v); No.append(Nv[f].reshape(-1, 3)); Co.append(np.ones((len(v), 3)))
            UVo.append(np.stack([v[:, ax], -v[:, 1]], 1) / scale); Fo.append(base + np.arange(len(f) * 3).reshape(-1, 3)); base += len(f) * 3
        add_chunks(meshes, prefix, np.vstack(Vo), np.vstack(No), np.vstack(UVo), np.vstack(Co), np.vstack(Fo), tile)
    cF = (canopy[F].mean(1) > 0.5) & (CANOPY_H > 0)
    add_box("FillNear", F[(dF < 450) & ~cF], 48.0, 1200.0)          # same 48-stud tiling as the old grass
    add_box("FillMid", F[(dF >= 450) & (dF < 1400) & ~cF], 48.0, 1200.0)
    add_box("FillFar", F[(dF >= 1400) & ~cF], 96.0, 1200.0)
    add_box("Canopy", F[cF], 1000.0, 1200.0)                        # real orthophoto forest canopy, 1000 studs per tile
    markers(meshes)
    meta, nb = write_glb(f"{W}/{key}_{tag}.glb", meshes, "rrc-fill-geo")
    json.dump({"meshes": meta, "georef": G["p"]}, open(f"{W}/meta_{tag}.json", "w"))
    big = max(max(m["size"][0], m["size"][2]) for m in meta.values())
    print(f"  chunks {len(meshes)}, biggest {big:.0f} studs, glb {nb / 1e6:.1f} MB")
    return V, F, dP
