import os
import math
"""Overlay builder (method A, test stages): the original triangles are kept exactly (they stay as the hitboxes);
this writes a textured overlay of them plus new fill terrain, road-end extensions, far hills and boulder meshes.
Ported unchanged from rrc_stages/pipeline/build2_v3.py (same input gives the same GLB, byte for byte)."""
import json, math
from collections import defaultdict
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union
from shapely import contains_xy, prepare
from .common import fbm, normals, write_glb
from .maps import is_road


def build(W, stage, cfg, seed=7, tag="t1"):
    """W: stage work folder holding base.npz and line.json. Writes <stage>_<tag>.glb, meta_<tag>.json, roaduv.npz, final.npz."""
    LOOK = dict(hill=cfg.get("hill", 120.0), rough=cfg.get("rough", 10.0), slope_keep=cfg.get("slope_keep", 1.0))
    rng = np.random.default_rng(seed)
    z = np.load(f"{W}/base.npz"); V0, F0, K0 = z["V"], z["F"], z["K"]
    road0 = np.array([is_road(k, cfg) for k in K0])
    tar0 = np.array([is_road(k, cfg) and not k.startswith("Pebble") for k in K0])
    # one layer per material+colour (the top-level folder a triangle came from does not matter), roads and ground kept apart
    K0 = np.array([("R" if r else "G") + "_" + "_".join(k.split("_")[:2]) for k, r in zip(K0, road0)])
    if cfg.get("key_smooth"):
        # no lone triangles of another ground texture (owner: players want 4+ sided patches, not single triangles):
        # a ground face takes the majority key of its edge neighbours when fewer than 2 of them share its own key
        from collections import defaultdict as _dd, Counter as _Ct
        e2f = _dd(list)
        for fi, f in enumerate(F0):
            for k_ in range(3): e2f[tuple(sorted((int(f[k_]), int(f[(k_ + 1) % 3]))))].append(fi)
        nb_ = [[] for _ in range(len(F0))]
        for fs in e2f.values():
            for x_ in fs:
                for y_ in fs:
                    if x_ != y_: nb_[x_].append(y_)
        changed = 0
        for _ in range(int(cfg["key_smooth"])):
            Kn = K0.copy()
            for fi in range(len(F0)):
                if road0[fi]: continue
                gn = [K0[j] for j in nb_[fi] if not road0[j]]
                if len(gn) >= 2 and sum(1 for k_ in gn if k_ == K0[fi]) < 2:
                    top = _Ct(gn).most_common(1)[0]
                    if top[1] >= 2: Kn[fi] = top[0]
            changed += int((Kn != K0).sum()); K0 = Kn
        print("  key smoothing: faces relabelled", changed)

    # ---------- polygons ----------
    def poly_of(mask, buf=0.35):
        ps = [Polygon(V0[f][:, [0, 2]]).buffer(buf, join_style=2) for f in F0[mask]]
        return unary_union([p for p in ps if p.area > 1e-3]).buffer(-buf * 0.6, join_style=2).simplify(0.08)
    RoadP = poly_of(road0); AllP = poly_of(np.ones(len(F0), bool), 0.6); prepare(RoadP); prepare(AllP)
    def rings_of(P, min_hole=40.0):
        out = []
        for g in (P.geoms if hasattr(P, "geoms") else [P]):
            out.append(np.array(g.exterior.coords))
            for h in g.interiors:
                if Polygon(h).area > min_hole: out.append(np.array(h.coords))
        return out
    def sample_rings(rings, step):
        pts, nrm = [], []
        for r in rings:
            ccw = Polygon(r).exterior.is_ccw
            for a, b in zip(r[:-1], r[1:]):
                L = np.linalg.norm(b - a)
                if L < 1e-6: continue
                t = (b - a) / L; n = np.array([t[1], -t[0]]) if ccw else np.array([-t[1], t[0]])
                for s in np.arange(0, L, step): pts.append(a + t * s); nrm.append(n)
        return np.array(pts), np.array(nrm)
    road_b, _ = sample_rings(rings_of(RoadP, 12.0), 2.0); road_bt = cKDTree(road_b)

    # ---------- height lookup on the original triangles ----------
    tcen = V0[F0].mean(1); tct = cKDTree(tcen[:, [0, 2]]); trad = np.linalg.norm(V0[F0] - tcen[:, None], axis=2).max(1)
    KQ = min(24, len(F0))
    def height(P2):
        """highest original surface under each xz point (nan where there is none)"""
        out = np.full(len(P2), np.nan)
        _, cand = tct.query(P2, k=KQ)
        for q in range(KQ):
            tri = V0[F0[cand[:, q]]]; a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
            v0, v1, v2 = (b - a)[:, [0, 2]], (c - a)[:, [0, 2]], P2 - a[:, [0, 2]]
            den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
            den = np.where(np.abs(den) < 1e-9, 1e-9, den)
            u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den; v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
            ins = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1 + 1e-4)
            y = a[:, 1] + u * (b[:, 1] - a[:, 1]) + v * (c[:, 1] - a[:, 1])
            out = np.where(ins & (np.isnan(out) | (y > out)), y, out)
        return out

    # ---------- refine the original triangles (flat: positions stay on the original surface) ----------
    P = [tuple(v) for v in V0]; tris = [[int(f[0]), int(f[1]), int(f[2]), t] for t, f in enumerate(F0)]
    def tlen(mid, is_r):
        if is_r: return float(cfg.get("road_tri_len", 22.0))
        dr = road_bt.query(mid[[0, 2]])[0]
        return 34.0 if dr < 50 else 70.0 if dr < 160 else 150.0
    for _pass in range(14):
        edge_tris = defaultdict(list)
        for ti, (i, j, k, par) in enumerate(tris):
            for a, b in ((i, j), (j, k), (k, i)): edge_tris[(min(a, b), max(a, b))].append(ti)
        split = []
        for ti, (i, j, k, par) in enumerate(tris):
            es = [(i, j), (j, k), (k, i)]; ls = [math.dist(P[a], P[b]) for a, b in es]; m = int(np.argmax(ls)); a, b = es[m]
            if ls[m] > tlen((np.array(P[a]) + np.array(P[b])) / 2, bool(road0[par])) * 1.35: split.append(((min(a, b), max(a, b)), ls[m]))
        if not split: break
        done = set(); new = []
        for e, _ in sorted(set(split), key=lambda x: -x[1]):
            ts = edge_tris[e]
            if any(t in done for t in ts): continue
            a, b = e; m = len(P); P.append(tuple((np.array(P[a]) + np.array(P[b])) / 2))
            for t in ts:
                i, j, k, par = tris[t]; done.add(t)
                for _ in range(3):
                    if {i, j} == {a, b}: break
                    i, j, k = j, k, i
                new.append([i, m, k, par]); new.append([m, j, k, par])
        tris = [t for ti, t in enumerate(tris) if ti not in done] + new
    Vs = np.array(P); T = np.array(tris); Fr = T[:, :3]; par = T[:, 3]; road_f = road0[par]; tar_f = tar0[par]; nv = len(Vs)
    # owner exceptions: paving-material triangles that are really gravel (e.g. Baranowo layby) -> rutted gravel road
    _gz = np.zeros(len(Fr), bool)
    for (gx, gz, gr) in cfg.get("gravel_zones", []):
        _c = Vs[Fr].mean(1); _gz |= np.hypot(_c[:, 0] - gx, _c[:, 2] - gz) < gr
    tar_f = tar_f & ~_gz
    print(stage, "refined verts", nv, "tris", len(Fr), "road", int(road_f.sum()))
    d_edge = road_bt.query(Vs[:, [0, 2]])[0]
    v_road = np.zeros(nv, bool); v_road[np.unique(Fr[road_f])] = True
    inroad_v = contains_xy(RoadP, Vs[:, 0], Vs[:, 2])
    d_edge_g = np.where(inroad_v, 0.0, d_edge)      # ground: distance to the road edge (0 on the road)

    Nall = normals(Vs, Fr)

    # ---------- road UVs: along = distance along the road from the stage start, across = distance from the edge ----------
    G = 5.0
    rb = np.array(RoadP.bounds); gx = np.arange(rb[0], rb[2] + G, G); gz = np.arange(rb[1], rb[3] + G, G)
    GX, GZ = np.meshgrid(gx, gz, indexing="ij"); ins = contains_xy(RoadP, GX.ravel(), GZ.ravel()).reshape(GX.shape)
    ii, jj = np.where(ins); gp = np.stack([gx[ii], gz[jj]], 1); gclear = road_bt.query(gp)[0]
    gid = -np.ones(GX.shape, int); gid[ii, jj] = np.arange(len(gp))
    from scipy import sparse
    from scipy.sparse.csgraph import dijkstra as _dj
    rows, cols, wts = [], [], []
    for da, db in ((1, 0), (0, 1), (1, 1), (1, -1)):
        a = gid[max(0, -da):gid.shape[0] - max(0, da), max(0, -db):gid.shape[1] - max(0, db)]
        b = gid[max(0, da):, max(0, db):gid.shape[1] + min(0, db)] if db >= 0 else gid[max(0, da):, :gid.shape[1] + db]
        if db < 0: a = gid[:gid.shape[0] - da, -db:]
        m = (a >= 0) & (b >= 0); rows += [a[m], b[m]]; cols += [b[m], a[m]]; wts += [np.full(m.sum() * 2, G * math.hypot(da, db))]
    Wg = sparse.csr_matrix((np.concatenate(wts), (np.concatenate(rows), np.concatenate(cols))), shape=(len(gp), len(gp)))
    gt = cKDTree(gp)
    ncomp, lab = sparse.csgraph.connected_components(Wg, directed=False)
    Dg = np.full(len(gp), np.nan); src = int(gt.query(np.array(cfg["start"], float))[1])
    for c in range(ncomp):
        mine = np.where(lab == c)[0]
        s = src if lab[src] == c else int(mine[0])
        dd = _dj(Wg, directed=False, indices=s); Dg[mine] = dd[mine]
    half_w = float(np.percentile(gclear, 92)); print("road half width ~", round(half_w, 1), "components", ncomp)
    loc_hw = np.array([gclear[l].max() if l else half_w for l in gt.query_ball_point(Vs[:, [0, 2]], half_w * 1.4)])
    _, gi = gt.query(Vs[:, [0, 2]], k=4); along = np.nanmean(Dg[gi], axis=1)
    ROAD_V_TILE = 34.0
    # signed across-road coordinate: offset from the nearest mid-road cell, measured across the direction the road runs
    Dfill = np.where(np.isnan(Dg), np.nanmax(Dg), Dg)
    _, nb8 = gt.query(gp, k=9)
    dxy = gp[nb8[:, 1:]] - gp[:, None, :]; dD = Dfill[nb8[:, 1:]] - Dfill[:, None]
    okn = np.abs(dD) < 4 * G                                             # ignore neighbours across a distance seam
    w8 = okn / np.maximum((dxy ** 2).sum(2), 1e-6)
    grad = (dxy * (dD * w8)[:, :, None]).sum(1); gl = np.linalg.norm(grad, axis=1); grad = grad / np.maximum(gl, 1e-9)[:, None]
    locmax = np.array([gclear[l].max() for l in gt.query_ball_point(gp, half_w * 1.3)])
    ridge = np.where((gclear >= 0.82 * locmax) & (gl > 1e-6))[0]
    rt_ = cKDTree(gp[ridge]); _, ri = rt_.query(Vs[:, [0, 2]]); rc = ridge[ri]
    tdir = grad[rc]; ndir = np.stack([-tdir[:, 1], tdir[:, 0]], 1)
    lat = ((Vs[:, [0, 2]] - gp[rc]) * ndir).sum(1); hwv = np.maximum(gclear[rc], 4.0)
    uv_road = np.stack([0.5 + 0.5 * np.clip(lat / hwv, -1.0, 1.0), along / ROAD_V_TILE], 1)
    # smoother direction field for side roads
    grad_s = np.array([grad[l].mean(0) for l in gt.query_ball_point(gp, 22.0)]); grad_s /= np.maximum(np.linalg.norm(grad_s, axis=1), 1e-9)[:, None]
    tdir = grad_s[rc]; ndir = np.stack([-tdir[:, 1], tdir[:, 0]], 1)
    lat = ((Vs[:, [0, 2]] - gp[rc]) * ndir).sum(1)
    uv_road = np.stack([0.5 + 0.5 * np.clip(lat / hwv, -1.0, 1.0), along / ROAD_V_TILE], 1)
    # the stage road itself: mapped from its own smooth centre line (line.json), so ruts run true for the whole route
    _lj = json.load(open(f"{W}/line.json")); CL = np.array(_lj["centre"])[:, [0, 2]]
    CS = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(CL, axis=0), axis=1))])
    CT = np.gradient(CL, axis=0); CT /= np.maximum(np.linalg.norm(CT, axis=1), 1e-9)[:, None]; CN = np.stack([-CT[:, 1], CT[:, 0]], 1)
    chw = road_bt.query(CL)[0]; kk = np.ones(15) / 15; chw = np.maximum(np.convolve(np.pad(chw, 7, mode="edge"), kk, mode="valid"), 5.0)
    clt = cKDTree(CL); dC, iC = clt.query(Vs[:, [0, 2]])
    dp = Vs[:, [0, 2]] - CL[iC]; lat_r = (dp * CN[iC]).sum(1); along_r = CS[iC] + (dp * CT[iC]).sum(1)
    if cfg.get("ruts_on_line") and "line" in _lj:
        # ruts follow the racing line (owner: grooves must follow the line): the line maps to u = 0.5 and each road edge to
        # 0 or 1, so the ruts sit under the line without wrapping or smearing at the edges
        LLx = np.array(_lj["line"])[:, [0, 2]]
        off = ((LLx - CL) * CN).sum(1); ker = np.ones(61) / 61; off = np.convolve(np.pad(off, 30, mode="edge"), ker, mode="valid")
        off = np.convolve(np.pad(off, 30, mode="edge"), ker, mode="valid")          # twice: no kinks in the rut line
        off = np.clip(off, -0.4 * chw, 0.4 * chw)
        ov = off[iC]; l2 = lat_r - ov
        # one constant rut spacing (owner: no zigzag grooves): the ruts keep a fixed distance from the line whatever the width
        RW = float(cfg.get("rut_half", 12.0)); uu = l2 / RW
        far_rut = np.abs(uu) > 1.0          # beyond the rut texture: these faces go plain (world-mapped), never clamped/stretched
        # past the road edge (hairpin aprons, wide verges) the edge band is squeezed softly instead of clamped,
        # so those faces keep a real UV and stay rutted-texture gravel instead of turning into plain triangles
        uv_route = np.stack([0.5 + 0.5 * np.clip(uu, -1, 1), along_r / ROAD_V_TILE], 1)
    else:
        uv_route = np.stack([0.5 + 0.5 * np.clip(lat_r / chw[iC], -1.0, 1.0), along_r / ROAD_V_TILE], 1)
    on_route_v = np.abs(lat_r) < chw[iC] * cfg.get("route_lat", 1.35) + cfg.get("route_lat_add", 2.0)
    hwV = chw[iC].copy()
    # rut_branches (Argentina test stage, owner 2026-12-05 "dont forget these ruts"): road before START (spawn lot, approach)
    # and after FINISH gets ruts too. Each branch = waypoints (x, z) starting at a route end; traced along the middle of the road
    # on the road grid, smoothed, ruts centred. A vertex takes the branch when it is nearer to it than to the route centre line.
    # owner 2026-12-10 (Simba start line): "the road grooves should continue along the road, not disappear off the road".
    # The racing line stops at the start / finish bricks, so the road behind START and after FINISH had no line and the ruts
    # wandered to the edge. Every map now gets automatic branches: from each route end, along the road away from the route,
    # to the farthest road cell within end_rut_max studs (only cells lying behind the start / beyond the finish).
    branches = list(cfg.get("rut_branches", ()))
    if cfg.get("auto_end_ruts", True) and cfg.get("ruts_on_line"):
        dCg, iCg = clt.query(gp); alg = CS[iCg] + ((gp - CL[iCg]) * CT[iCg]).sum(1)
        for end_i, allow in ((0, alg < 2.0), (len(CL) - 1, alg > CS[-1] - 2.0)):
            if any(np.linalg.norm(np.array(b[0], float) - CL[end_i]) < 60 for b in branches): continue   # a hand-made branch covers it
            sub = np.where(allow)[0]
            if len(sub) < 10: continue
            Ws = Wg[sub][:, sub]; e0 = int(np.argmin(np.linalg.norm(gp[sub] - CL[end_i], axis=1)))
            dd = _dj(Ws, directed=False, indices=e0); dd[~np.isfinite(dd)] = -1; dd[dd > float(cfg.get("end_rut_max", 1500.0))] = -1
            far = int(np.argmax(dd))
            if dd[far] > 40: branches.append([tuple(CL[end_i]), tuple(gp[sub][far])]); print(f"  auto end-rut branch at {'start' if end_i == 0 else 'finish'}: {dd[far]:.0f} studs")
    for bi_, wps in enumerate(branches):
        cost = Wg.copy(); cw = 1.0 + (half_w / (gclear + 0.5)) ** 2
        cost.data = cost.data * 0.5 * (cw[cost.indices] + np.repeat(cw, np.diff(cost.indptr)))
        cells = []
        for a_, b_ in zip(wps[:-1], wps[1:]):
            ia = int(gt.query(np.array(a_, float))[1]); ib = int(gt.query(np.array(b_, float))[1])
            _, pred = _dj(cost, directed=False, indices=ia, return_predecessors=True)
            seg = [ib]
            while seg[-1] != ia and pred[seg[-1]] >= 0: seg.append(int(pred[seg[-1]]))
            cells += seg[::-1] if not cells else seg[::-1][1:]
        P = gp[cells].astype(float)
        is_start = np.linalg.norm(np.array(wps[0], float) - CL[0]) < np.linalg.norm(np.array(wps[0], float) - CL[-1])
        pin = 0
        if is_start and cfg.get("ruts_on_line") and "off" in dir():
            # owner 2026-12-10 (Ouninpohja, "grooves at start should be more straight"): the branch starts exactly on the rut
            # line at the start and leaves it straight along the road's own direction behind the start, then follows the middle
            A0 = CL[0] + float(off[0]) * CN[0]
            dP_ = np.linalg.norm(P - CL[0], axis=1); blen = float(dP_.max()); elen = min(60.0, 0.5 * blen)
            k0 = min(6, len(CL) - 1); t0 = CL[k0] - CL[0]; t0 /= max(np.linalg.norm(t0), 1e-9)
            sel_ = (dP_ > 40) & (dP_ < 90)
            if sel_.any(): tb = P[sel_].mean(0) - CL[0]; tb /= max(np.linalg.norm(tb), 1e-9); t0 = -tb
            ext = np.array([A0 - t0 * d for d in np.arange(0, elen, 3.0)])
            far_ = dP_ > elen
            P = np.vstack([ext, P[np.argmax(far_):]]) if far_.any() else ext; pin = len(ext) // 2
        kw_ = 15 if pin else 6      # start branch: wider smoothing so the lead-out runs into the road middle without a wave
        for _ in range(4 if pin else 3):
            P = np.stack([np.convolve(np.pad(P[:, k], kw_, mode="edge"), np.ones(2 * kw_ + 1) / (2 * kw_ + 1), mode="valid") for k in (0, 1)], 1)
            if pin: P[:pin] = ext[:pin]
        if not pin: P[0] = np.array(wps[0], float)
        sl = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        ss = np.arange(0, sl[-1], 3.0); P = np.stack([np.interp(ss, sl, P[:, 0]), np.interp(ss, sl, P[:, 1])], 1)
        BT = np.gradient(P, axis=0); BT /= np.maximum(np.linalg.norm(BT, axis=1), 1e-9)[:, None]; BN = np.stack([-BT[:, 1], BT[:, 0]], 1)
        bhw = np.maximum(np.convolve(np.pad(road_bt.query(P)[0], 7, mode="edge"), np.ones(15) / 15, mode="valid"), 5.0)
        base = 0.0 if np.linalg.norm(P[0] - CL[0]) < np.linalg.norm(P[0] - CL[-1]) else CS[-1]
        dB, iB = cKDTree(P).query(Vs[:, [0, 2]]); dpb = Vs[:, [0, 2]] - P[iB]
        # 2026-12-10 (Simba start, owner: "weird texture stretching at start"): a branch behind START runs backwards from the
        # route, so it must use the route's own frame (tangent pointing along the stage) and NEGATIVE distance. Measuring it as
        # +distance gave faces across the start line the same v on both sides (mirror) and the texture smeared.
        if base == 0.0: BT = -BT; BN = -BN; alongb = -ss[iB] + (dpb * BT[iB]).sum(1)
        else: alongb = base + ss[iB] + (dpb * BT[iB]).sum(1)
        latb = (dpb * BN[iB]).sum(1)
        # no sideways step where the branch meets the route: start the branch ruts at the route's own rut offset
        # (racing line offset at that end, measured in the branch frame) and ease it back to the road centre over 160 studs
        if "off" in dir() and cfg.get("ruts_on_line") and not pin:   # a pinned start branch already starts on the rut line
            e_ = 0 if base == 0.0 else len(CL) - 1
            o_end = float(off[e_]) * float(np.sign(np.dot(CN[e_], BN[0])) or 1.0)
            latb = latb - o_end * np.clip(1.0 - ss[iB] / 160.0, 0.0, 1.0)
        take = (dB < dC) & (np.abs(latb) < bhw[iB] * cfg.get("route_lat", 1.35) + cfg.get("route_lat_add", 2.0))
        RWb = float(cfg.get("rut_half", 12.0))
        uv_route[take] = np.stack([0.5 + 0.5 * np.clip(latb[take] / RWb, -1, 1), alongb[take] / ROAD_V_TILE], 1)
        on_route_v |= take; lat_r = np.where(take, latb, lat_r); along_r = np.where(take, alongb, along_r)
        hwV = np.where(take, bhw[iB], hwV)
        try: far_rut = np.where(take, np.abs(latb / RWb) > 1.0, far_rut)
        except NameError: pass
        print(f"  rut branch {bi_}: {sl[-1]:.0f} studs, vertices {int(take.sum())}")
    Frd = Fr[road_f & ~tar_f]
    route_face = on_route_v[Frd].all(1) & (np.ptp(along_r[Frd], axis=1) < 90.0)
    # per-face UVs: corners are split so a route face and a side-road face never share a UV
    UVF = np.where(route_face[:, None, None], uv_route[Frd], uv_road[Frd])
    hwF = np.where(route_face[:, None], hwV[Frd], hwv[Frd])
    bad = np.zeros(len(Frd), bool)
    for k in range(3):
        L = np.linalg.norm(Vs[Frd[:, k]] - Vs[Frd[:, (k + 1) % 3]], axis=1); dv = np.abs(UVF[:, k, 1] - UVF[:, (k + 1) % 3, 1]) * ROAD_V_TILE
        bad |= dv > L * 1.5 + 2.0
    if len(Frd):
        hwf = hwF.mean(1)
        pu = UVF[:, :, 0] * (2 * hwf)[:, None]; pv = UVF[:, :, 1] * ROAD_V_TILE
        a_uv = np.abs((pu[:, 1] - pu[:, 0]) * (pv[:, 2] - pv[:, 0]) - (pu[:, 2] - pu[:, 0]) * (pv[:, 1] - pv[:, 0])) / 2
        p3 = Vs[Frd]; a_3d = np.linalg.norm(np.cross(p3[:, 1] - p3[:, 0], p3[:, 2] - p3[:, 0]), axis=1) / 2
        ratio = a_uv / np.maximum(a_3d, 1e-6)
        lim = np.where(route_face, cfg.get("route_uv_min", 0.2), 0.33)
        bad |= (ratio < lim) | (ratio > 2.6)
    bad |= (loc_hw[Frd].max(1) > half_w * 1.7) & ~route_face
    if cfg.get("side_plain"): bad |= ~route_face
    if cfg.get("ruts_on_line") and "far_rut" in dir(): pass
    try: bad |= route_face & far_rut[Frd].any(1)
    except NameError: pass      # side roads and junction aprons: rut-free gravel (owner: ruts messed up at junctions)
    print("  route faces", int(route_face.sum()), "of", len(Frd), "| plain on route", int((bad & route_face).sum()), "plain elsewhere", int((bad & ~route_face).sum()))
    # unshare vertices: one vertex per face corner for the rutted layer
    RV = Vs[Frd].reshape(-1, 3); RN = Nall[Frd].reshape(-1, 3); RUV = UVF.reshape(-1, 2); RC = None; RF = np.arange(len(Frd) * 3).reshape(-1, 3)
    _skip = """
    for k in range(3):
        i0, i1 = Frd[:, k], Frd[:, (k + 1) % 3]
        L = np.linalg.norm(Vs[i0] - Vs[i1], axis=1); dv = np.abs(uv_road[i0, 1] - uv_road[i1, 1]) * ROAD_V_TILE
        bad |= dv > L * 1.5 + 2.0
    # texture area against real area: a rutted face must not be stretched or squeezed
    if len(Frd):
        hwf = hwv[Frd].mean(1)
        pu = (uv_road[Frd][:, :, 0]) * (2 * hwf)[:, None]; pv = uv_road[Frd][:, :, 1] * ROAD_V_TILE
        a_uv = np.abs((pu[:, 1] - pu[:, 0]) * (pv[:, 2] - pv[:, 0]) - (pu[:, 2] - pu[:, 0]) * (pv[:, 1] - pv[:, 0])) / 2
        p3 = Vs[Frd]; a_3d = np.linalg.norm(np.cross(p3[:, 1] - p3[:, 0], p3[:, 2] - p3[:, 0]), axis=1) / 2
        ratio = a_uv / np.maximum(a_3d, 1e-6)
        print('  uv/3d area ratio pcts', np.percentile(ratio, [5, 25, 50, 75, 95]).round(2), 'flag dv', int(bad.sum()), 'flag ratio', int(((ratio < 0.33) | (ratio > 2.6)).sum()), 'wide', int((loc_hw[Frd].max(1) > half_w * 1.7).sum()))
        bad |= (ratio < 0.33) | (ratio > 2.6)
    bad |= loc_hw[Frd].max(1) > half_w * 1.7
    """
    print("gravel road faces rutted", int((~bad).sum()), "plain", int(bad.sum()), "tarmac faces", int(tar_f.sum()))

    # ---------- outer boundary of all original terrain, with the slope the terrain has there ----------
    ob, on = sample_rings(rings_of(AllP, 400.0), 18.0)
    h_in = height(ob - on * 5.0); h_in2 = height(ob - on * 32.0); h_edge = height(ob - on * 0.45)
    ok = ~np.isnan(h_in)
    if (~ok).any():
        nn = cKDTree(ob[ok]).query(ob[~ok])[1]; h_in[~ok] = h_in[ok][nn]
    h_in2 = np.where(np.isnan(h_in2), h_in, h_in2); h_edge = np.where(np.isnan(h_edge), h_in, h_edge)
    slope = np.clip((h_in - h_in2) / 27.0, -0.7, 0.7) * LOOK["slope_keep"]
    obt = cKDTree(ob)
    sm = np.array([slope[l].mean() for l in obt.query_ball_point(ob, 90.0)]); hm = h_edge.copy()
    bk = None
    if cfg.get("bank_pts"):
        # 2026-12-06 (Paso): where an old edge bank was removed, the fill runs downhill away from the road edge
        bp = np.loadtxt(os.path.join(W, cfg["bank_pts"]))[:, [0, 2]]
        bk = cKDTree(bp).query(ob)[0] < 14.0
        sm[bk] = -float(cfg.get("bank_down", 0.3)); print("  edge samples turned downhill (removed banks):", int(bk.sum()))
    def fill_height(gxz, lower_inside=True):
        dO, iO = obt.query(gxz, k=6)
        w = 1.0 / (dO + 0.5) ** 2; w /= w.sum(1)[:, None]
        eh = (hm[iO] * w).sum(1); es = (sm[iO] * w).sum(1); d = dO[:, 0]
        if cfg.get("edge_hold"):
            # 2026-12-06 (Paso "paper-thin wall"): next to the edge, hold the HIGHEST edge height within 24 studs instead of the
            # weighted mean, so the top of a cut bank does not stand up as a wall over a fill pulled down by the foot of the cut.
            # Blends back to the weighted mean over 90 studs.
            near = obt.query_ball_point(gxz, 24.0)
            ehx = np.array([hm[l].max() if l else e for l, e in zip(near, eh)])
            if bk is not None: ehx = np.where(bk[iO[:, 0]], hm[iO[:, 0]], ehx)   # removed banks: follow the road edge, no hold
            bw = np.clip(d / 90.0, 0, 1); bw = bw * bw * (3 - 2 * bw)
            eh = ehx * (1 - bw) + eh * bw
        run = 150.0 * (1 - np.exp(-d / 150.0))
        rise = np.clip(d / 1300.0, 0, 1); rise = rise * rise * (3 - 2 * rise)
        hills = (fbm(gxz, seed + 11, 2600, 3) * 0.5 + 0.55) * LOOK["hill"] + fbm(gxz, seed + 13, 700, 3) * LOOK["hill"] * 0.25
        y = eh + es * run + rise * hills + np.clip(d / 160, 0, 1) * (fbm(gxz, seed + 17, 300, 3) * LOOK["rough"] + fbm(gxz, seed + 19, 70, 2) * LOOK["rough"] * 0.18)
        inside = contains_xy(AllP, gxz[:, 0], gxz[:, 1])
        if lower_inside and inside.any():
            hin = height(gxz[inside]); y[inside] = np.where(np.isnan(hin), eh[inside], hin) - 5.0 - np.minimum(d[inside], 80) * 0.2
        return y, d, inside

    # ---------- road ends that stop at the edge of the terrain -> extensions ("junctions cut short") ----------
    allb = unary_union([LineString(r) for r in rings_of(AllP, 400.0)])
    rb_pts, rb_n = sample_rings(rings_of(RoadP, 12.0), 2.0)
    from shapely import distance as _dist, points as _pts
    openm = _dist(_pts(rb_pts), allb) < 1.2
    runs = []; cur = []
    for i in range(len(rb_pts)):
        if openm[i] and (not cur or np.linalg.norm(rb_pts[i] - rb_pts[cur[-1]]) < 4.5): cur.append(i)
        else:
            if len(cur) >= 4: runs.append(cur)
            cur = [i] if openm[i] else []
    if len(cur) >= 4: runs.append(cur)
    line = np.array(json.load(open(f"{W}/line.json"))["line"]); lt = cKDTree(line[:, [0, 2]])
    exts = []; ext_polys = []
    for run in runs:
        p = rb_pts[run]; width = float(np.linalg.norm(p[-1] - p[0]))
        if not (12.0 <= width <= 75.0): continue
        mid = p.mean(0); nrm = rb_n[run].mean(0); nrm /= np.linalg.norm(nrm) + 1e-9
        # heading of the road as it arrives: from the road's own cells behind the end
        back = gp[gt.query_ball_point(mid, max(width * 2.2, 45.0))]
        if len(back) > 6:
            hd = mid - back.mean(0); hd /= np.linalg.norm(hd) + 1e-9
            if hd @ nrm > 0.25: nrm = (hd * 0.7 + nrm * 0.3); nrm /= np.linalg.norm(nrm)
        y0 = float(np.nanmean(height(p - nrm * 2.0))) if not np.isnan(height(p - nrm * 2.0)).all() else float(hm[obt.query(mid)[1]])
        yb = height((mid - nrm * 30.0)[None])[0]; s0 = 0.0 if np.isnan(yb) else float(np.clip((y0 - yb) / 28.0, -0.18, 0.18))
        onroute = lt.query(mid)[0] < 60
        Lx = float(rng.uniform(300, 420)) if not onroute else 260.0
        r_ = np.random.default_rng(int(abs(mid[0] * 13 + mid[1] * 7)) % 100000)
        curv = r_.uniform(-1, 1) * 0.0022; pts = [mid.copy()]; hdg = math.atan2(nrm[1], nrm[0]); okk = True
        for s in np.arange(8.0, Lx + 1, 8.0):
            hdg += curv * 8.0 + 0.0009 * math.sin(s / 55.0 + r_.uniform(0, 6))
            q = pts[-1] + 8.0 * np.array([math.cos(hdg), math.sin(hdg)])
            if s > 24 and (contains_xy(AllP, q[0], q[1]) or any(ep.contains(Point(q)) for ep in ext_polys)): okk = s > 120; break
            pts.append(q)
        if len(pts) < 12: continue
        pts = np.array(pts); n = len(pts); S = np.arange(n) * 8.0
        t = np.gradient(pts, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; nn_ = np.stack([-t[:, 1], t[:, 0]], 1)
        hw = np.full(n, min(width, 34.0) / 2); tail = S > S[-1] - 60; hw[tail] *= 0.55 + 0.45 * (S[-1] - S[tail]) / 60
        gy, _, _ = fill_height(pts, False)
        bl = np.clip(S / 140.0, 0, 1); bl = bl * bl * (3 - 2 * bl)
        y = (y0 + s0 * 70 * (1 - np.exp(-S / 70))) * (1 - bl) + gy * bl
        for _ in range(6): y[1:-1] = (y[:-2] + 2 * y[1:-1] + y[2:]) / 4
        y[0] = y0
        if cfg.get("ext_grade"):
            # 2026-12-06 (owner: side road 'way too steep, can't be a real road'): hold the grade, and end the road where
            # it would run more than ext_dev studs above / below the ground beside it instead of climbing the hill.
            gmax = float(cfg["ext_grade"]) * 8.0; dev = float(cfg.get("ext_dev", 6.0))
            for i_ in range(1, n): y[i_] = float(np.clip(y[i_], y[i_ - 1] - gmax, y[i_ - 1] + gmax))
            bad_ = np.where((np.abs(y - gy) > dev) & (S > 60))[0]
            if len(bad_):
                n = int(bad_[0])
                if n < 12: continue
                pts, nn_, hw, y, S, gy = pts[:n], nn_[:n], np.full(n, min(width, 34.0) / 2), y[:n], S[:n], gy[:n]
                tail = S > S[-1] - 60; hw[tail] *= 0.55 + 0.45 * (S[-1] - S[tail]) / 60
        if cfg.get("ext_back"):
            # 2026-12-06: start the side road ext_back studs back towards the main road so the mouth overlaps it (no dirt gap)
            eb = float(cfg["ext_back"]); t0 = (pts[1] - pts[0]); t0 /= np.linalg.norm(t0) + 1e-9
            pre = np.array([pts[0] - t0 * eb, pts[0] - t0 * eb / 2])
            pts = np.vstack([pre, pts]); nn_ = np.vstack([nn_[:1], nn_[:1], nn_]); y = np.concatenate([[y[0], y[0]], y])
            S = np.concatenate([[-eb, -eb / 2], S]); hw = np.concatenate([hw[:1], hw[:1], hw]); n = len(pts)
        if cfg.get("ext_flare"):
            # 2026-12-06 (owner: junction connection should be smooth): the side road widens into the main road over its
            # first ext_flare[1] studs by up to ext_flare[0] studs a side (quadratic), a rounded fillet at both corners
            fa, fl = cfg["ext_flare"]; hw = hw + fa * np.clip(1 - S / fl, 0, 1) ** 2
        exts.append(dict(pts=pts, nrm=nn_, hw=hw, y=y, S=S, width=width, onroute=bool(onroute), tar=bool(tar0[tct.query(mid - nrm * 6)[1]])))
        ext_polys.append(LineString(pts).buffer(float(hw.max()) + 2))
    print("road ends extended:", len(exts), [round(e["width"]) for e in exts], "of", len(runs), "open road-edge runs")
    ext_c = np.vstack([e["pts"] for e in exts]) if exts else np.zeros((0, 2)); ext_y = np.concatenate([e["y"] for e in exts]) if exts else np.zeros(0)
    ext_hw = np.concatenate([e["hw"] for e in exts]) if exts else np.zeros(0); ext_t = cKDTree(ext_c) if len(ext_c) else None
    def with_roads(gxz, y):
        """fill terrain follows the extension roads: level across the strip, blending out over 70 studs"""
        if ext_t is None: return y, np.full(len(gxz), 1e9)
        d, i = ext_t.query(gxz); off = np.maximum(d - ext_hw[i], 0.0)
        w = np.clip(1 - off / 70.0, 0, 1); w = w * w * (3 - 2 * w)
        return y * (1 - w) + (ext_y[i] - 0.35 * np.clip(off / 6.0, 0, 1)) * w, off

    # ---------- fill terrain: fine near the stage (collidable), coarse beyond ----------
    mn, mx = Vs[:, [0, 2]].min(0), Vs[:, [0, 2]].max(0)
    def grid(step, marg, jitter=0.2):
        xs = np.arange(mn[0] - marg, mx[0] + marg + step, step); zs = np.arange(mn[1] - marg, mx[1] + marg + step, step)
        X, Z = np.meshgrid(xs, zs, indexing="ij"); g = np.stack([X.ravel(), Z.ravel()], 1); g += rng.uniform(-step * jitter, step * jitter, g.shape)
        idx = np.arange(len(xs) * len(zs)).reshape(len(xs), len(zs))
        q00, q10, q01, q11 = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel()
        return g, np.concatenate([np.stack([q00, q01, q10], 1), np.stack([q10, q01, q11], 1)])
    def build_fill(step, marg, dmin, dmax, drop):
        g, f = grid(step, marg); y, d, inside = fill_height(g); y, off = with_roads(g, y)
        y = y - drop
        keep = ((~inside) | (d < step * 1.3)) & (d < dmax) & ((d > dmin) | False)
        f = f[keep[f].all(1)]
        used = np.unique(f); remap = -np.ones(len(g), int); remap[used] = np.arange(len(used))
        Vf = np.stack([g[used, 0], y[used], g[used, 1]], 1)
        dr = np.minimum(np.where(inside[used], 0.0, road_bt.query(g[used])[0]), off[used])
        return Vf, remap[f], d[used], dr
    FILL_NEAR = 260.0
    from scipy.spatial import Delaunay
    def build_near(step, dmax):
        g, _ = grid(step, dmax + 80, 0.28)
        d0 = obt.query(g)[0]; ins0 = contains_xy(AllP, g[:, 0], g[:, 1])
        corr = (ext_t.query(g)[0] < 160.0) if (cfg.get("ext_corridor") and ext_t is not None) else np.zeros(len(g), bool)
        g = g[(~ins0) & (d0 > step * 0.42) & ((d0 < dmax + step) | corr)]
        if cfg.get("ext_corridor") and ext_t is not None:
            # 2026-12-06 (Paso junctions covered): the fill must not span over an extension road. Drop grid points on or next to
            # the strips and add rows of points pinned to the road edges, so every fill triangle stops at the road side.
            de_, ie_ = ext_t.query(g); g = g[de_ > ext_hw[ie_] + 9.0]
            erow = []; ey = []
            for e in exts:
                for i_ in range(0, len(e["pts"]), 1):
                    for side in (-1, 1):
                        for off_ in (2.0, 7.0):
                            q = e["pts"][i_] + e["nrm"][i_] * side * (e["hw"][i_] + off_)
                            erow.append(q); ey.append(e["y"][i_] - 0.25 - 0.15 * off_)
                    erow.append(e["pts"][i_]); ey.append(e["y"][i_] - 0.6)
            erow = np.array(erow); ey = np.array(ey)
            okr = ~contains_xy(AllP, erow[:, 0], erow[:, 1]) & (obt.query(erow)[0] > 2.5)
            erow, ey = erow[okr], ey[okr]
        else:
            erow = np.zeros((0, 2)); ey = np.zeros(0)
        # an extra ring of points 14 studs out keeps the first row of triangles short and well shaped
        ring = ob + on * 14.0; ring = ring[~contains_xy(AllP, ring[:, 0], ring[:, 1]) & (obt.query(ring)[0] > 11.0)][::2]
        pts = np.vstack([ob, ring, g, erow]); nb_ = len(ob)
        y, d, _ = fill_height(pts, False); y[:nb_] = h_edge; d[:nb_] = 0.0
        y2, off = with_roads(pts, y); y = np.where(np.arange(len(pts)) < nb_, y, y2)
        if len(erow): y[-len(erow):] = ey; off[-len(erow):] = 0.0
        tri = Delaunay(pts).simplices
        cen = pts[tri].mean(1)
        L = np.stack([np.linalg.norm(pts[tri[:, k]] - pts[tri[:, (k + 1) % 3]], axis=1) for k in range(3)], 1).max(1)
        ecorr = (ext_t.query(cen)[0] < 165.0) if (cfg.get("ext_corridor") and ext_t is not None) else np.zeros(len(cen), bool)
        keep = (~contains_xy(AllP, cen[:, 0], cen[:, 1])) & (L < step * 3.2) & ((d[tri].max(1) < dmax + step) | ecorr)
        # a triangle made only of boundary samples spans a notch in the edge; keep it only if it is small
        keep &= ~((tri < nb_).all(1) & (L > (cfg.get('notch_max', 40.0))))
        tri = tri[keep]
        V3 = np.stack([pts[:, 0], y, pts[:, 1]], 1)
        nrm_ = np.cross(V3[tri[:, 1]] - V3[tri[:, 0]], V3[tri[:, 2]] - V3[tri[:, 0]]); fl = nrm_[:, 1] < 0; tri[fl] = tri[fl][:, [0, 2, 1]]
        used = np.unique(tri); remap = -np.ones(len(pts), int); remap[used] = np.arange(len(used))
        dr = np.minimum(road_bt.query(pts[used])[0], off[used])
        return V3[used], remap[tri], d[used], dr
    Vn, Fn, dn, drn = build_near(42.0, FILL_NEAR)
    Vf, Ff, df, drf = build_fill(140.0, 1900.0, FILL_NEAR - 150.0, 1900.0, 0.0)
    if cfg.get("edge_slope"):
        # 2026-12-06 (Paso walls): the fill may not fall away from the old edge faster than edge_slope (rise/run), so a high
        # bank top never stands up as a thin wall over low fill. y >= max over edge samples within 80 studs of (h - k*d).
        k_ = float(cfg["edge_slope"])
        for Vx in (Vn, Vf):
            nb = obt.query_ball_point(Vx[:, [0, 2]], 80.0)
            nearx = (ext_t.query(Vx[:, [0, 2]])[0] < 45.0) if ext_t is not None else np.zeros(len(Vx), bool)
            for i, l in enumerate(nb):
                if not l or nearx[i]: continue   # leave the fill under road extensions alone
                if bk is not None and bk[l[int(np.argmin(np.linalg.norm(ob[l] - Vx[i, [0, 2]], axis=1)))]]:
                    l = [q for q in l if bk[q]]   # next to a removed bank only the road edge counts (downhill fill)
                d_ = np.linalg.norm(ob[l] - Vx[i, [0, 2]], axis=1)
                lo = float((hm[l] - 0.4 - k_ * d_).max())
                if Vx[i, 1] < lo: Vx[i, 1] = lo
    if cfg.get("hole_interp"):
        # 2026-12-06 (Paso holes): fill inside an enclosed hole of the old ground follows ONLY that hole's own rim, blended by
        # inverse distance, instead of the edge-hold / slope rules made for the outer edge. Those rules lifted hole fill to the
        # highest rim (a lid 20 studs over a gorge floor) and left open slots under it that showed the sky.
        hole_rings = []
        for g_ in (AllP.geoms if hasattr(AllP, "geoms") else [AllP]):
            for h_ in g_.interiors:
                if Polygon(h_).area > 400.0: hole_rings.append(np.array(h_.coords))
        nfix = 0
        for r_ in hole_rings:
            hp = Polygon(r_); prepare(hp)
            rp_, rn_ = sample_rings([r_], 2.0)
            rh = height(rp_ - rn_ * 0.45); okh = ~np.isnan(rh)
            if okh.sum() < 3: continue
            rp_, rh = rp_[okh], rh[okh]; rt = cKDTree(rp_)
            for Vx in (Vn, Vf):
                sel = contains_xy(hp, Vx[:, 0], Vx[:, 2])
                if not sel.any(): continue
                k_ = min(48, len(rp_)); dd, ii = rt.query(Vx[sel][:, [0, 2]], k=k_)
                w_ = 1.0 / np.maximum(dd, 0.5) ** 2; Vx[sel, 1] = (rh[ii] * w_).sum(1) / w_.sum(1) - 0.15; nfix += int(sel.sum())
        print("  hole fill vertices re-levelled from their own rim:", nfix, "holes", len(hole_rings))
    if cfg.get("notch_interp"):
        # 2026-12-06 (Paso holes under lids): a fill point in a notch of the old ground (old edge on several sides of it, e.g.
        # the gorge under a bridge) takes the inverse-distance blend of ALL rim heights round it, not the highest rim, so it
        # cannot stand as a lid over the lower side.
        R_ = float(cfg.get("notch_r", 45.0)); nfix = 0
        for Vx in (Vn, Vf):
            ls = obt.query_ball_point(Vx[:, [0, 2]], R_)
            nearE = (ext_t.query(Vx[:, [0, 2]])[0] < 45.0) if ext_t is not None else np.zeros(len(Vx), bool)
            for i, l in enumerate(ls):
                if len(l) < 4 or nearE[i]: continue
                dv = ob[l] - Vx[i, [0, 2]]; ang = np.sort(np.arctan2(dv[:, 1], dv[:, 0]))
                gaps = np.diff(np.concatenate([ang, ang[:1] + 2 * np.pi]))
                if gaps.max() > np.radians(200): continue          # old ground on one side only: a plain edge, leave it
                dd = np.linalg.norm(dv, axis=1); w_ = 1.0 / np.maximum(dd, 0.5) ** 2
                y_ = float((h_edge[l] * w_).sum() / w_.sum()) - 0.15
                Vx[i, 1] = y_; nfix += 1
        print("  notch fill vertices blended from all rims:", nfix)
    if cfg.get("ext_corridor") and ext_t is not None:
        de_, ie_ = ext_t.query(Vf[:, [0, 2]]); cz_ = de_ < 175.0
        Vf[cz_, 1] = np.minimum(Vf[cz_, 1], ext_y[ie_[cz_]] - 4.0 - 0.05 * np.maximum(de_[cz_] - ext_hw[ie_[cz_]], 0))
    # the coarse layer sits a little lower where it overlaps the fine one
    Vf[:, 1] -= np.clip((FILL_NEAR + 40 - df) / 60.0, 0, 1) * 7.0
    # drop fill faces covered by an extension road strip (the strip is the surface there)
    print("fill near tris", len(Fn), "far tris", len(Ff))

    # ---------- extension road meshes ----------
    EV, EF, EUV, Etar = [], [], [], []
    for e in exts:
        base = sum(len(v) for v in EV); n = len(e["pts"]); cols = 5
        for c in range(cols):
            lat = (c / (cols - 1) * 2 - 1)
            xy = e["pts"] + e["nrm"] * (e["hw"] * lat)[:, None]
            yy = e["y"] + 0.12 - 0.10 * abs(lat) ** 2
            EV.append(np.stack([xy[:, 0], yy, xy[:, 1]], 1)); EUV.append(np.stack([np.full(n, 0.5 + 0.5 * lat), e["S"] / ROAD_V_TILE], 1))
        for c in range(cols - 1):
            for i in range(n - 1):
                a, b, c2, d2 = base + c * n + i, base + c * n + i + 1, base + (c + 1) * n + i, base + (c + 1) * n + i + 1
                EF += [[a, b, c2], [b, d2, c2]]; Etar += [e["tar"], e["tar"]]
    if EV:
        EV = np.vstack(EV); EF = np.array(EF); EUV = np.vstack(EUV); Etar = np.array(Etar)
        nrm_ = np.cross(EV[EF[:, 1]] - EV[EF[:, 0]], EV[EF[:, 2]] - EV[EF[:, 0]]); fl = nrm_[:, 1] < 0; EF[fl] = EF[fl][:, [0, 2, 1]]

    SV, SF = [], []

    # ---------- vertex colours: red/blue = near the road (verge), green = far from it (scatter reads these) ----------
    def ground_col(xz, d_road, seed):
        tv = np.clip(1 - d_road / 14.0, 0, 1) ** 1.5 * 0.8
        shade = 0.86 + 0.14 * (fbm(xz, seed, 260, 3) * 0.5 + 0.5)
        c = np.ones((len(xz), 3)); c[:, 2] = 1 - tv * 0.45; c *= shade[:, None]
        fw = np.clip((d_road - 120.0) / 300.0, 0, 1); fw = fw * fw * (3 - 2 * fw); c[:, 1] *= (1 - 0.15 * fw)
        return np.clip(c, 0, 1)
    col_g = ground_col(Vs[:, [0, 2]], d_edge_g, seed + 3)
    col_r = np.repeat((0.9 + 0.1 * (fbm(Vs[:, [0, 2]], seed + 5, 150, 3) * 0.5 + 0.5))[:, None], 3, 1)

    # ---------- chunks ----------
    meshes = []
    def add_chunks(prefix, Vx, Nx, UVx, Cx, Fx, tile=1000.0):
        if len(Fx) == 0: return
        cen = Vx[Fx].mean(1); key = np.floor(cen[:, [0, 2]] / tile).astype(int)
        for kx, kz in np.unique(key, axis=0):
            f = Fx[(key[:, 0] == kx) & (key[:, 1] == kz)]; used = np.unique(f); remap = -np.ones(len(Vx), int); remap[used] = np.arange(len(used))
            meshes.append((f"{prefix}_{kx}_{kz}".replace("-", "m"), Vx[used], Nx[used], UVx[used], Cx[used], remap[f]))
    def add_box(prefix, Vx, Nx, Cx, Fx, scale=30.0, tile=1000.0, rot=0.0):
        """ground-type layer with box mapping, so textures never smear down a slope"""
        if len(Fx) == 0: return
        n = np.cross(Vx[Fx[:, 1]] - Vx[Fx[:, 0]], Vx[Fx[:, 2]] - Vx[Fx[:, 0]]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        top = np.abs(n[:, 1]) >= 0.82; xs = (~top) & (np.abs(n[:, 0]) > np.abs(n[:, 2])); zs = (~top) & ~xs
        UVt = Vx[:, [0, 2]] / scale
        Vo, No, UVo, Co, Fo = [Vx], [Nx], [UVt], [Cx], [Fx[top]]
        base = len(Vx)
        for sel, ax in ((xs, 2), (zs, 0)):
            f = Fx[sel]
            if len(f) == 0: continue
            v = Vx[f].reshape(-1, 3)
            Vo.append(v); No.append(Nx[f].reshape(-1, 3)); Co.append(Cx[f].reshape(-1, 3)); UVo.append(np.stack([v[:, ax], -v[:, 1]], 1) / scale)
            Fo.append(base + np.arange(len(f) * 3).reshape(-1, 3)); base += len(f) * 3
        UVa = np.vstack(UVo)
        if rot:
            ca, sa_ = math.cos(math.radians(rot)), math.sin(math.radians(rot)); UVa = UVa @ np.array([[ca, -sa_], [sa_, ca]])
        add_chunks(prefix, np.vstack(Vo), np.vstack(No), UVa, np.vstack(Co), np.vstack(Fo), tile)
    gkeys = sorted(set(K0[~road0])); rkeys = sorted(set(K0[road0])); kindex = {k: i for i, k in enumerate(sorted(set(K0)))}
    planar = Vs[:, [0, 2]] / 64.0
    fkey = K0[par].copy()
    if _gz.any():
        _pk = [k for k in rkeys if k.startswith("R_Pebble")]
        if _pk: fkey[_gz] = max(_pk, key=lambda k: int((fkey == k).sum()))
    if cfg.get("village_clean"):
        # owner 2026-12-09: village stretches were gravel and cobble/slate triangles alternating ("dirt swept onto the cobble" that
        # read as triangles). Each village stretch becomes one clean surface: along the route, the tarmac share is measured in
        # 8-stud bins, smoothed, thresholded and gap-closed; the stretch takes its majority paving. Off-route yards follow the
        # paving share within 20 studs. Hitboxes are the original wedges and stay untouched (visual only).
        fa = np.linalg.norm(np.cross(Vs[Fr[:, 1]] - Vs[Fr[:, 0]], Vs[Fr[:, 2]] - Vs[Fr[:, 0]]), axis=1) / 2
        isr = road_f; peb_key = max((k for k in rkeys if k.startswith("R_Pebble")), key=lambda k: fa[fkey == k].sum())
        fal = along_r[Fr].mean(1); onr = on_route_v[Fr].all(1) & isr & (np.ptp(along_r[Fr], axis=1) < 90.0)
        B = 8.0; nb = int(fal[onr].max() // B) + 2; bi = np.clip((fal // B).astype(int), 0, nb - 1)
        tot = np.bincount(bi[onr], fa[onr], nb); tar = np.bincount(bi[onr & tar_f], fa[onr & tar_f], nb)
        ker = np.ones(5) / 5; frac = np.convolve(tar, ker, "same") / np.maximum(np.convolve(tot, ker, "same"), 1e-6)
        vil = frac > float(cfg.get("village_frac", 0.3))
        idx = np.where(vil)[0]                                   # close gaps under 80 studs, drop stretches under 32 studs
        for a_, b_ in zip(idx[:-1], idx[1:]):
            if 1 < b_ - a_ <= 10: vil[a_:b_] = True
        lab = np.cumsum(np.r_[vil[0], vil[1:] & ~vil[:-1]]) * vil
        nsp = 0
        for L in range(1, lab.max() + 1):
            bins = np.where(lab == L)[0]
            if len(bins) * B < 32: continue
            sel = onr & np.isin(bi, bins); tk = [k for k in set(fkey[sel & tar_f])]
            if not tk: continue
            best = max(tk, key=lambda k: fa[sel & (fkey == k)].sum()); fkey[sel] = best; nsp += 1
        # off-route road faces (yards, lanes): majority surface within 20 studs
        off = isr & ~onr; cen2 = Vs[Fr].mean(1)[:, [0, 2]]
        if off.any():
            rt = cKDTree(cen2[isr]); ridx = np.where(isr)[0]
            for fi in np.where(off)[0]:
                nb_ = ridx[rt.query_ball_point(cen2[fi], 20.0)]
                tsh = fa[nb_][tar_f[nb_]].sum() / max(fa[nb_].sum(), 1e-6)
                if tsh > 0.5:
                    ks = fkey[nb_][tar_f[nb_]]; fkey[fi] = max(set(ks), key=lambda k: fa[nb_][fkey[nb_] == k].sum())
                elif tsh < 0.2: fkey[fi] = peb_key
        print("  village stretches cleaned:", nsp, "| road faces now paved", int((isr & ~np.char.startswith(fkey.astype(str), "R_Pebble")).sum()), "of", int(isr.sum()))
    tar_now = road_f & ~np.char.startswith(fkey.astype(str), "R_Pebble")
    for k in rkeys:
        selk = (fkey == k)
        if k.startswith("R_Pebble"):
            g_sel = selk[road_f & ~tar_f]
            add_chunks(f"Road{kindex[k]}", RV, RN, RUV, col_r[Frd].reshape(-1, 3), RF[g_sel & ~bad])
            add_chunks(f"RoadPlain{kindex[k]}", Vs, Nall, Vs[:, [0, 2]] / ROAD_V_TILE, col_r, np.vstack([Frd[g_sel & bad], Fr[selk & tar_f]]))
        else:
            ts_ = float(cfg.get("tarmac_tile", {}).get(k.split("_")[1], 26.0))   # studs per texture tile for this paving
            add_chunks(f"Tarmac{kindex[k]}", Vs, Nall, Vs[:, [0, 2]] / ts_, col_r, Fr[selk & road_f])
    fnrm = np.cross(Vs[Fr[:, 1]] - Vs[Fr[:, 0]], Vs[Fr[:, 2]] - Vs[Fr[:, 0]]); fny = np.abs(fnrm[:, 1]) / np.maximum(np.linalg.norm(fnrm, axis=1), 1e-9)
    steep_f = fny < 0.80                                        # steeper than about 37 degrees
    # texture variants (owner: one rock texture repeated every 30 studs "looks like a kids blanket"): large noise patches of
    # the ground get another scan / tile size / UV rotation. Each variant is its own key "<key>#<n>" so the look can paint it.
    GV = cfg.get("ground_variants", {})
    def variant_of(xz, key):
        vs = GV.get(key)
        if not vs: return np.zeros(len(xz), int)
        nz = fbm(xz, 911, cfg.get("variant_wl", 650.0), 3)
        nz = (np.argsort(np.argsort(nz)) + 0.5) / len(nz)      # equal-area patches, still spatially coherent
        w = np.cumsum([v[3] for v in vs]); w = w / w[-1]
        return np.searchsorted(w, np.clip(nz, 0, 0.9999))
    for k in gkeys:
        for v in GV.get(k, []):
            kk = f"{k}#{v[0]}"
            if kk not in kindex: kindex[kk] = len(kindex)
    def backfaces(Fx):
        """reversed copies with their own flat normals (a smooth normal turned round lit the copy black)"""
        Fb = Fx[:, [0, 2, 1]]; Vb = Vs[Fb].reshape(-1, 3)
        fn = np.cross(Vb[1::3] - Vb[0::3], Vb[2::3] - Vb[0::3]); fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-9)[:, None]
        return Vb, np.repeat(fn, 3, 0), col_g[Fb].reshape(-1, 3), np.arange(len(Vb)).reshape(-1, 3)
    fcen = Vs[Fr].mean(1)[:, [0, 2]]
    for k in gkeys:
        vk = variant_of(fcen, k); vs = GV.get(k) or [(None, 30.0, 0.0, 1)]
        for vi, v in enumerate(vs):
            idx = kindex[f"{k}#{v[0]}"] if v[0] is not None else kindex[k]
            sel = (K0[par] == k) & (vk == vi)
            add_box(f"Ground{idx}", Vs, Nall, col_g, Fr[sel & ~steep_f], v[1], rot=v[2])
            add_box(f"Steep{idx}", Vs, Nall, col_g, Fr[sel & steep_f], v[1], rot=v[2])
            if cfg.get("steep_backfaces") and (sel & steep_f).any():   # cliff faces seen from behind were culled and showed the sky
                Vb, Nb, Cb, Fb = backfaces(Fr[sel & steep_f]); add_box(f"Steep{idx}_b", Vb, Nb, Cb, Fb, v[1], rot=v[2])
    COLLIDE_D = 150.0
    nearsel = dn[Fn].max(1) < COLLIDE_D
    Nn = normals(Vn, Fn); Cn = ground_col(Vn[:, [0, 2]], drn, seed + 3)
    far_sel = df[Ff].mean(1) > 900
    fk = cfg.get("fill_variant_key")
    if fk and fk in GV:
        cn_ = Vn[Fn].mean(1)[:, [0, 2]]; vn_ = variant_of(cn_, fk); cf_ = Vf[Ff].mean(1)[:, [0, 2]]; vf_ = variant_of(cf_, fk)
        for vi, v in enumerate(GV[fk]):
            idx = kindex[f"{fk}#{v[0]}"]
            add_box(f"FillNear{idx}", Vn, Nn, Cn, Fn[nearsel & (vn_ == vi)], v[1], rot=v[2])
            add_box(f"FillMid{idx}", Vn, Nn, Cn, Fn[~nearsel & (vn_ == vi)], v[1], rot=v[2])
            add_box(f"FillFar{idx}", Vf, normals(Vf, Ff), ground_col(Vf[:, [0, 2]], drf, seed + 3), Ff[~far_sel & (vf_ == vi)], v[1] * 2, 1500.0, rot=v[2])
            add_box(f"FarHills{idx}", Vf, normals(Vf, Ff), ground_col(Vf[:, [0, 2]], drf, seed + 3), Ff[far_sel & (vf_ == vi)], v[1] * 4, 1500.0, rot=v[2])
    else:
        add_box("FillNear", Vn, Nn, Cn, Fn[nearsel])
        add_box("FillMid", Vn, Nn, Cn, Fn[~nearsel])
        add_box("FillFar", Vf, normals(Vf, Ff), ground_col(Vf[:, [0, 2]], drf, seed + 3), Ff[~far_sel], 60.0, 1500.0)
        add_box("FarHills", Vf, normals(Vf, Ff), ground_col(Vf[:, [0, 2]], drf, seed + 3), Ff[far_sel], 140.0, 1500.0)
    if len(EV):
        En = normals(EV, EF)
        add_chunks("ExtRoad", EV, En, EUV, np.full((len(EV), 3), 0.95), EF[~Etar]); add_chunks("ExtTarmac", EV, En, EV[:, [0, 2]] / 26.0, np.full((len(EV), 3), 0.95), EF[Etar])
    if len(SV): add_chunks("Skirt", SV, normals(SV, SF), SV[:, [0, 2]] / 64.0, np.ones((len(SV), 3)), SF)
    def boulder(seed):
        r = np.random.default_rng(seed); t = (1 + 5 ** 0.5) / 2
        v = np.array([[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]], float)
        f = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
        v /= np.linalg.norm(v, axis=1)[:, None]
        for _ in range(2):
            cache = {}; vl = list(map(tuple, v)); nf = []
            def mid(a, b):
                k = (min(a, b), max(a, b))
                if k not in cache:
                    m = (np.array(vl[a]) + np.array(vl[b])) / 2; vl.append(tuple(m / np.linalg.norm(m))); cache[k] = len(vl) - 1
                return cache[k]
            for a, b, c in f:
                ab, bc, ca = mid(a, b), mid(b, c), mid(c, a); nf += [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]]
            v = np.array(vl); f = np.array(nf)
        d = np.zeros(len(v))
        for _ in range(7):
            ax = r.normal(size=3); ax /= np.linalg.norm(ax); d += r.uniform(0.08, 0.2) * np.tanh((v @ ax) * r.uniform(1.5, 4.0) + r.uniform(-1, 1))
        v = v * (1 + d)[:, None] * np.array([r.uniform(4.5, 6.5), r.uniform(2.8, 4.2), r.uniform(4.0, 6.0)])
        v[:, 1] = np.maximum(v[:, 1], -v[:, 1].max() * 0.35)      # flat-ish base that sits in the ground
        n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); fl = (n * v[f].mean(1)).sum(1) < 0; f[fl] = f[fl][:, [0, 2, 1]]
        return v, f
    for bi, nm in enumerate(("BoulderA", "BoulderB", "BoulderC")):
        bv_, bf_ = boulder(101 + bi)
        # 2026-12-06 (Paso: boulders looked like hay bales): per-face planar UVs. Each face gets its own corners, projected along its
        # dominant axis; a single skewed projection stretched the scan into stripes on the sides. Normals stay smooth (shared).
        nv = normals(bv_, bf_); fv = bv_[bf_].reshape(-1, 3); fn = nv[bf_].reshape(-1, 3)
        fnrm = np.cross(bv_[bf_[:, 1]] - bv_[bf_[:, 0]], bv_[bf_[:, 2]] - bv_[bf_[:, 0]]); ax = np.abs(fnrm).argmax(1).repeat(3)
        uv = np.where((ax == 0)[:, None], fv[:, [2, 1]], np.where((ax == 1)[:, None], fv[:, [0, 2]], fv[:, [0, 1]])) / 9.0
        meshes.append((nm + "_0_0", fv + np.array([200.0 * (bi + 1), -400.0, 0.0]), fn, uv, np.ones((len(fv), 3)), np.arange(len(fv)).reshape(-1, 3)))
    for mname, mp in (("MarkerA", (0, 0, 0)), ("MarkerB", (500, 0, 0)), ("MarkerC", (0, 0, 500))):
        mv = np.array([[-1, 0, -1], [1, 0, -1], [1, 0, 1], [-1, 0, 1]], float) + np.array(mp, float)
        meshes.append((mname, mv, np.tile([0.0, 1.0, 0.0], (4, 1)), np.zeros((4, 2)), np.ones((4, 3)), np.array([[0, 2, 1], [0, 3, 2]])))


    if cfg.get("road_only"):   # stage keeps its own terrain: export only the gravel road (Road / RoadPlain) and the markers
        meshes = [m for m in meshes if m[0].startswith(("Road", "Tarmac", "Marker"))]
    meta, nbytes = write_glb(f"{W}/{stage}_{tag}.glb", meshes, "rrc-build2")
    layers = defaultdict(int)
    for n_, m in meta.items(): layers[n_.split("_")[0]] += m["tris"]
    out = {"meshes": meta, "keys": {str(i): k for k, i in kindex.items()}, "half_width": half_w, "layers": dict(layers), "mode": "overlay",
           "exts": [dict(start=e["pts"][0].round(1).tolist(), end=e["pts"][-1].round(1).tolist(), width=round(e["width"], 1), length=float(e["S"][-1]), onroute=e["onroute"], tarmac=e["tar"]) for e in exts]}
    json.dump(out, open(f"{W}/meta_{tag}.json", "w"))
    np.savez(f"{W}/roaduv.npz", Vs=RV, Frd=RF, uv=RUV, bad=bad, EV=EV if len(EV) else np.zeros((0, 3)), EF=EF if len(EV) else np.zeros((0, 3), int), EUV=EUV if len(EV) else np.zeros((0, 2)))
    np.savez(f"{W}/final.npz", Vn=Vn, Fn=Fn, Vf=Vf, Ff=Ff, EV=EV if len(EV) else np.zeros((0, 3)), EF=EF if len(EV) else np.zeros((0, 3), int))
    print("chunks", len(meshes), "max chunk size", max(max(m["size"]) for m in meta.values()), "max chunk tris", max(m["tris"] for m in meta.values()), "layers", dict(layers), "glb MB", round(nbytes / 1e6, 2))
    return out
