"""Convert builder (method B, New England): refine the stage triangles, smooth ONLY the ground (road vertices stay exactly on
the original flat triangles, so no micro bumps), add rolling relief and capped backdrop hills, centreline road UVs, the RoadCol
layer (original road triangles, for the hitboxes) and route-based junction sign positions.
Ported unchanged from rally_new_england/pipeline/build.py (same input gives the same GLB, byte for byte)."""
import json, heapq
from collections import defaultdict
import numpy as np
from scipy.spatial import cKDTree
from .common import fbm, normals, write_glb


def build(W, name, seed, road=15, near=30, far=80, amp=7.0, hill=140.0, tile=1000.0, start="", finish="", verge="0.80,0.68,0.50"):
    """W: stage folder with base.npz (V, F, M). Writes <name>.glb, meta.json and final.npz into W."""
    P_seed, P_road, P_near, P_far, P_amp, P_hill, P_tile, P_start, P_finish, P_verge = seed, road, near, far, amp, hill, tile, start, finish, verge
    rng = np.random.default_rng(P_seed)

    d = np.load(f"{W}/base.npz")
    V0, F0, M0 = d["V"], d["F"], d["M"]
    isroad0 = np.isin(M0, ["P", "A"])
    istar0 = M0 == "A"
    iswat0 = M0 == "W"

    # ---------- vertex normals of the base mesh (area weighted) ----------
    fn = np.cross(V0[F0[:, 1]] - V0[F0[:, 0]], V0[F0[:, 2]] - V0[F0[:, 0]])
    N0 = np.zeros_like(V0)
    for k in range(3):
        np.add.at(N0, F0[:, k], fn)
    N0 /= np.linalg.norm(N0, axis=1)[:, None] + 1e-9
    Nr = np.zeros_like(V0)
    for k in range(3):
        np.add.at(Nr, F0[isroad0][:, k], fn[isroad0])
    rl = np.linalg.norm(Nr, axis=1)
    is_rv0 = rl > 1e-9
    N0[is_rv0] = Nr[is_rv0] / rl[is_rv0][:, None]

    # ---------- distance of base vertices to road (for refinement sizing) ----------
    road_vid = np.unique(F0[isroad0])
    rt = cKDTree(V0[road_vid][:, [0, 2]])


    def dist_road_xz(p):
        return rt.query(p[:, [0, 2]])[0]

    # ---------- longest-edge bisection, tracking parent tri + barycentrics ----------
    # vertices: flat position; tris: (i,j,k, parent, material)
    P = [tuple(v) for v in V0]
    bary = {}  # vertex -> (parent, (b0,b1,b2)) one representative
    tris = []
    for t, f in enumerate(F0):
        tris.append([int(f[0]), int(f[1]), int(f[2]), t])
    for t, f in enumerate(F0):
        for k in range(3):
            bary.setdefault(int(f[k]), (t, tuple(1.0 if q == k else 0.0 for q in range(3))))


    def tri_bary(parent, vid):
        """barycentric of vertex vid in parent triangle (computed geometrically, flat)."""
        a, b, c = V0[F0[parent]]
        p = np.array(P[vid])
        v0, v1, v2 = b - a, c - a, p - a
        d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
        d20, d21 = v2 @ v0, v2 @ v1
        den = d00 * d11 - d01 * d01
        v = (d11 * d20 - d01 * d21) / den
        w = (d00 * d21 - d01 * d20) / den
        return (1 - v - w, v, w)


    def target_len(i, j, mat_road):
        if mat_road:
            return P_road
        mid = (np.array(P[i]) + np.array(P[j])) / 2
        dr = rt.query(mid[[0, 2]])[0]
        if dr < 45:
            return P_near
        if dr < 140:
            return (P_near + P_far) / 2
        return P_far


    mid_cache = {}
    changed = True
    passes = 0
    while changed and passes < 12:
        changed = False
        passes += 1
        # edge -> needs split?  An edge is split if too long for any adjacent tri
        edge_tris = defaultdict(list)
        for ti, (i, j, k, par) in enumerate(tris):
            for a, b in ((i, j), (j, k), (k, i)):
                edge_tris[(min(a, b), max(a, b))].append(ti)
        split = {}
        for ti, (i, j, k, par) in enumerate(tris):
            road = bool(isroad0[par])
            es = [(i, j), (j, k), (k, i)]
            ls = [np.linalg.norm(np.array(P[a]) - np.array(P[b])) for a, b in es]
            m = int(np.argmax(ls))
            a, b = es[m]
            if ls[m] > target_len(a, b, road) * 1.35:
                split[(min(a, b), max(a, b))] = True
        if not split:
            break
        # only split edges that are the longest edge in ALL adjacent triangles this pass,
        # or propagate: process greedily one edge per triangle
        done_tri = set()
        new_tris = []
        order = sorted(split.keys(), key=lambda e: -np.linalg.norm(np.array(P[e[0]]) - np.array(P[e[1]])))
        for e in order:
            ts = edge_tris[e]
            if any(t in done_tri for t in ts):
                continue
            a, b = e
            m = len(P)
            P.append(tuple((np.array(P[a]) + np.array(P[b])) / 2))
            bary[m] = None
            for t in ts:
                i, j, k, par = tris[t]
                done_tri.add(t)
                # rotate so edge is (i,j)
                for _ in range(3):
                    if {i, j} == {a, b}:
                        break
                    i, j, k = j, k, i
                new_tris.append([i, m, k, par])
                new_tris.append([m, j, k, par])
                if bary[m] is None:
                    bary[m] = (par, None)
            changed = True
        tris = [t for ti, t in enumerate(tris) if ti not in done_tri] + new_tris

    Pn = np.array(P)
    T = np.array(tris)
    Fr = T[:, :3]
    par = T[:, 3]
    road_f = isroad0[par]
    print("refined verts", len(Pn), "tris", len(Fr), "road tris", int(road_f.sum()), "passes", passes)

    # ---------- Phong tessellation: smooth positions through base vertices ----------
    ALPHA = 0.6
    Vs = Pn.copy()
    _on_road = np.zeros(len(Pn), bool)
    _on_road[np.unique(Fr[road_f])] = True
    wat_f = iswat0[par]
    tar_f = istar0[par]
    _on_road[np.unique(Fr[wat_f])] = True   # lake surfaces stay flat too   # the road keeps its original flat triangles exactly
    for vid in range(len(V0), len(Pn)):
        if _on_road[vid]:
            continue
        p_par = bary[vid][0]
        b = np.array(tri_bary(p_par, vid))
        b = np.clip(b, 0, 1)
        b /= b.sum()
        p = Pn[vid]
        acc = np.zeros(3)
        for q in range(3):
            vi = F0[p_par][q]
            n = N0[vi]
            acc += b[q] * (p - ((p - V0[vi]) @ n) * n)
        al = 0.45 if isroad0[p_par] else ALPHA
        Vs[vid] = (1 - al) * p + al * acc

    _rv = np.unique(Fr[road_f]) if 'Fr' in dir() else None
    # ---------- per-vertex road flags + distance from road edge ----------
    nv = len(Vs)
    v_road = np.zeros(nv, bool)
    v_road[np.unique(Fr[road_f])] = True
    v_grass = np.zeros(nv, bool)
    v_grass[np.unique(Fr[~road_f])] = True
    # road boundary edges: used by exactly one road tri
    ecount = defaultdict(int)
    for f in Fr[road_f]:
        for k in range(3):
            a, b = int(f[k]), int(f[(k + 1) % 3])
            ecount[(min(a, b), max(a, b))] += 1
    bedges = np.array([e for e, c in ecount.items() if c == 1])
    # sample boundary densely
    samp = []
    for a, b in bedges:
        L = np.linalg.norm(Vs[a] - Vs[b])
        n = max(2, int(L / 2))
        for s in np.linspace(0, 1, n):
            samp.append(Vs[a] * (1 - s) + Vs[b] * s)
    samp = np.array(samp)
    bt = cKDTree(samp[:, [0, 2]])
    d_edge = bt.query(Vs[:, [0, 2]])[0]
    half_w = np.percentile(d_edge[v_road & ~v_grass], 90) if (v_road & ~v_grass).any() else 12.0
    print("road half width ~", round(float(half_w), 1))
    _dev = np.abs(Vs[:, 1] - Pn[:, 1])[v_road]
    print("road surface deviation from original flat triangles: mean %.3f p95 %.3f max %.3f" % (_dev.mean(), np.percentile(_dev, 95), _dev.max()))

    # ---------- rolling relief on the grass (zero at road, grows with distance) ----------


    v_wat = np.zeros(nv, bool)
    v_wat[np.unique(Fr[wat_f])] = True
    only_grass = ~v_road & ~v_wat
    w = np.clip((d_edge - 10) / 110, 0, 1)
    w = w * w * (3 - 2 * w)
    relief = fbm(Vs[:, [0, 2]], P_seed, 420) * P_amp + fbm(Vs[:, [0, 2]], P_seed + 7, 90, 2) * P_amp * 0.22
    # shallow drainage dip just off the road shoulder
    dip = -0.9 * np.exp(-((d_edge - 9) / 6.0) ** 2)
    Vs[only_grass, 1] += (relief * w + dip * (d_edge > 2))[only_grass]

    # ---------- UVs ----------
    # road: centreline from the dual graph of the base road strip
    rf_idx = np.where(isroad0)[0]
    e2t = defaultdict(list)
    for t in rf_idx:
        f = F0[t]
        for k in range(3):
            a_, b_ = int(f[k]), int(f[(k + 1) % 3])
            e2t[(min(a_, b_), max(a_, b_))].append(int(t))
    dual = defaultdict(list)   # tri -> [(tri, midpoint)]
    for e, ts in e2t.items():
        if len(ts) == 2:
            mid = (V0[e[0]] + V0[e[1]]) / 2
            dual[ts[0]].append((ts[1], mid))
            dual[ts[1]].append((ts[0], mid))
    tcen = {int(t): V0[F0[t]].mean(0) for t in rf_idx}


    def far(start, allowed):
        prev = {start: None}
        dq = [start]
        last = start
        while dq:
            u = dq.pop(0)
            last = u
            for v2, _ in dual[u]:
                if v2 in allowed and v2 not in prev:
                    prev[v2] = u
                    dq.append(v2)
        return last, prev


    polys = []
    remaining = set(int(t) for t in rf_idx)
    while remaining:
        st = next(iter(remaining))
        a_, _ = far(st, remaining)
        b_, prev = far(a_, remaining)
        path = []
        u = b_
        while u is not None:
            path.append(u)
            u = prev[u]
        comp = set(prev.keys())
        if len(path) >= 3:
            pts = []
            for i in range(len(path) - 1):
                for v2, mid in dual[path[i]]:
                    if v2 == path[i + 1]:
                        pts.append(mid)
                        break
            pts = np.array(pts)
            # extend to the ends of the strip
            pts = np.vstack([tcen[path[0]] * 2 - pts[0] if False else pts[0] + (pts[0] - pts[1]), pts, pts[-1] + (pts[-1] - pts[-2])])
            for _ in range(3):
                pts[1:-1] = (pts[:-2] + 2 * pts[1:-1] + pts[2:]) / 4
            polys.append(pts)
            remaining -= set(path)
        else:
            remaining -= comp if len(comp) < 3 else set(path)
    print("centrelines", len(polys), [len(p) for p in polys][:8])
    signs = []
    if P_start and P_finish:
        import heapq as _hq
        sx, sz = [float(x) for x in P_start.split(",")]
        fx, fz = [float(x) for x in P_finish.split(",")]
        tids = np.array(sorted(tcen.keys()))
        tc = np.array([tcen[t] for t in tids])
        t_s = int(tids[np.argmin(np.hypot(tc[:, 0] - sx, tc[:, 2] - sz))])
        t_f = int(tids[np.argmin(np.hypot(tc[:, 0] - fx, tc[:, 2] - fz))])
        compid = {}
        for t0 in tids:
            t0 = int(t0)
            if t0 in compid:
                continue
            compid[t0] = t0
            stk = [t0]
            while stk:
                q = stk.pop()
                for w2, _ in dual[q]:
                    if w2 not in compid:
                        compid[w2] = t0
                        stk.append(w2)
        cid = np.array([compid[int(t)] for t in tids])
        kt = cKDTree(tc[:, [0, 2]])
        for cc0 in np.unique(cid):
            mine = np.where(cid == cc0)[0]
            dd_, ii_ = kt.query(tc[mine][:, [0, 2]], k=min(40, len(tids)))
            best_ = {}
            for r_ in range(len(mine)):
                for dq, iq in zip(np.atleast_1d(dd_[r_]), np.atleast_1d(ii_[r_])):
                    if cid[iq] != cc0 and dq < 450:
                        if cid[iq] not in best_ or dq < best_[cid[iq]][0]:
                            best_[cid[iq]] = (dq, int(tids[mine[r_]]), int(tids[iq]))
                        break
            for _, (dq, ta, tb) in best_.items():
                mid_ = (tcen[ta] + tcen[tb]) / 2
                dual[ta].append((tb, mid_))
                dual[tb].append((ta, mid_))
        distd = {t_s: 0.0}
        prevd = {t_s: None}
        pq = [(0.0, t_s)]
        while pq:
            dd, u = _hq.heappop(pq)
            if u == t_f:
                break
            if dd > distd.get(u, 1e18):
                continue
            for v2, _ in dual[u]:
                nd = dd + float(np.linalg.norm(tcen[u] - tcen[v2]))
                if nd < distd.get(v2, 1e18):
                    distd[v2] = nd
                    prevd[v2] = u
                    _hq.heappush(pq, (nd, v2))
        if t_f in prevd:
            route = []
            u = t_f
            while u is not None:
                route.append(u)
                u = prevd[u]
            route.reverse()
            on = set(route)
            rp = np.array([tcen[t] for t in route])
            for _ in range(4):
                rp[1:-1] = (rp[:-2] + 2 * rp[1:-1] + rp[2:]) / 4
            rs = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(rp[:, [0, 2]], axis=0), axis=1))])

            def at(sv):
                sv = float(np.clip(sv, 0, rs[-1]))
                return np.array([np.interp(sv, rs, rp[:, 0]), np.interp(sv, rs, rp[:, 1]), np.interp(sv, rs, rp[:, 2])])

            last_s = -1e9
            for i, t in enumerate(route):
                for v2, _ in dual[t]:
                    if v2 in on:
                        continue
                    comp = {v2}
                    st_ = [v2]
                    while st_ and len(comp) < 400:
                        q = st_.pop()
                        for w2, _ in dual[q]:
                            if w2 not in on and w2 not in comp:
                                comp.add(w2)
                                st_.append(w2)
                    cc = np.array([tcen[c] for c in comp])
                    reach = np.hypot(cc[:, 0] - tcen[t][0], cc[:, 2] - tcen[t][2]).max()
                    if len(comp) < 4 or reach < 70:
                        continue
                    sj = rs[i]
                    if sj - last_s < 150 or sj < 120:
                        continue
                    last_s = sj
                    h0 = at(sj - 15) - at(sj - 75)
                    h1 = at(sj + 80) - at(sj + 20)
                    ang = np.degrees(np.arctan2(h0[0] * h1[2] - h0[2] * h1[0], h0[0] * h1[0] + h0[2] * h1[2]))
                    # which side the wrong road leaves on
                    bd = cc.mean(0) - tcen[t]
                    side = np.sign(h0[0] * bd[2] - h0[2] * bd[0])
                    for back in (135.0, 60.0):
                        p_ = at(sj - back)
                        d_ = at(sj - back + 8) - at(sj - back - 8)
                        dl = np.hypot(d_[0], d_[2]) + 1e-9
                        signs.append([round(float(p_[0]), 1), round(float(p_[2]), 1), round(float(d_[0] / dl), 3), round(float(d_[2] / dl), 3), round(float(ang), 0), int(side)])
            print("route length", round(float(rs[-1])), "junction signs", len(signs) // 2)
        else:
            print("ROUTE NOT FOUND between start and finish")
    ROAD_V_TILE = 34.0
    bt2 = bt
    uv_per_poly = []
    poly_trees = []
    s_off = 0.0
    for pts in polys:
        seg = np.linalg.norm(np.diff(pts[:, [0, 2]], axis=0), axis=1)
        cum = np.concatenate([[0], np.cumsum(seg)])
        ss = np.arange(0, cum[-1], 1.5)
        px = np.interp(ss, cum, pts[:, 0])
        pz = np.interp(ss, cum, pts[:, 2])
        tx = np.gradient(px)
        tz = np.gradient(pz)
        tl = np.hypot(tx, tz) + 1e-9
        cp = np.stack([px, pz], 1)
        ctan = np.stack([tx / tl, tz / tl], 1)
        hw = bt2.query(cp)[0]
        kk = np.ones(15) / 15
        hw = np.convolve(np.pad(hw, 7, mode="edge"), kk, mode="valid")
        tr = cKDTree(cp)
        _, ci = tr.query(Vs[:, [0, 2]])
        dv = Vs[:, [0, 2]] - cp[ci]
        lat = dv[:, 0] * ctan[ci, 1] - dv[:, 1] * ctan[ci, 0]
        along = ss[ci] + s_off + dv[:, 0] * ctan[ci, 0] + dv[:, 1] * ctan[ci, 1]
        lat_n = lat / (np.abs(lat) + d_edge + 1e-6) * 0.98
        uv_per_poly.append(np.stack([0.5 + lat_n * 0.5, along / ROAD_V_TILE], 1))
        poly_trees.append(tr)
        s_off += np.ceil(cum[-1] / ROAD_V_TILE) * ROAD_V_TILE + ROAD_V_TILE
    # each road face picks the centreline nearest its centroid; corners are split per face group
    Frd = Fr[road_f]
    fc = Vs[Frd].mean(1)[:, [0, 2]]
    fd_all = np.stack([t.query(fc)[0] for t in poly_trees], 1)
    fpid = fd_all.argmin(1)
    pair = Frd.astype(np.int64) * len(polys) + fpid[:, None]
    upair, inv_pair = np.unique(pair.ravel(), return_inverse=True)
    rv_src = (upair // len(polys)).astype(int)
    rv_pid = (upair % len(polys)).astype(int)
    Frd2 = inv_pair.reshape(-1, 3)
    uv_road2 = np.stack(uv_per_poly, 0)[rv_pid, rv_src]
    poly_len = np.array([np.linalg.norm(np.diff(p[:, [0, 2]], axis=0), axis=1).sum() for p in polys])
    bad = poly_len[fpid] < 220.0
    print("  bad: short centreline", int(bad.sum()))
    Pw = Vs[rv_src]
    # per-vertex local half width along the chosen centreline, to judge stretch in real units
    hw_face = np.maximum(d_edge[Frd].max(1), 6.0)
    for k in range(3):
        i0, i1 = Frd2[:, k], Frd2[:, (k + 1) % 3]
        L = np.linalg.norm(Pw[i0] - Pw[i1], axis=1)
        dv = np.abs(uv_road2[i0, 1] - uv_road2[i1, 1]) * ROAD_V_TILE
        bad |= dv > L * 1.7 + 2.0            # along-road coordinate jumps (junctions, hairpin insides)
        bad |= (uv_road2[i0, 0] < -0.08) | (uv_road2[i0, 0] > 1.08)
    print("  bad: + jumps/outside", int(bad.sum()))
    # sections much wider than a normal road (pads, junction aprons)
    u_span = np.ptp(uv_road2[Frd2][:, :, 0], axis=1)
    wide = np.zeros(len(Frd), bool)
    loc_hw = np.zeros(nv)
    np.maximum.at(loc_hw, Frd.ravel(), np.repeat(hw_face, 3))
    wide = loc_hw[Frd].max(1) > half_w * 1.55
    bad |= wide
    lh = loc_hw[Frd].max(1)
    for k in range(3):
        i0, i1 = Frd2[:, k], Frd2[:, (k + 1) % 3]
        L = np.linalg.norm(Pw[i0] - Pw[i1], axis=1)
        du = np.abs(uv_road2[i0, 0] - uv_road2[i1, 0]) * 2 * lh
        dv = np.abs(uv_road2[i0, 1] - uv_road2[i1, 1]) * ROAD_V_TILE
        r_ = np.hypot(du, dv) / np.maximum(L, 0.1)
        bad |= (r_ < 0.4) | (r_ > 2.3)
    print("  bad: + stretch", int(bad.sum()))
    print("  bad: + wide", int(bad.sum()))
    bv = np.zeros(nv, bool)
    bv[np.unique(Frd[bad])] = True
    bad = bv[Frd].any(1)
    # drop tiny rutted islands
    print("road faces rutted", int((~bad).sum()), "plain", int(bad.sum()))
    uv_ground = Vs[:, [0, 2]] / 64.0

    # ---------- vertex colours for the ground ----------
    verge = np.array([float(x) for x in P_verge.split(",")])
    base = np.array([1.0, 1.0, 1.0])
    tv = np.clip(1 - d_edge / 14.0, 0, 1) ** 1.5 * 0.8
    patch = fbm(Vs[:, [0, 2]], P_seed + 3, 260, 3) * 0.5 + 0.5
    shade = 0.86 + 0.14 * patch
    col_ground = (base[None] * (1 - tv[:, None]) + verge[None] * tv[:, None]) * shade[:, None]
    _fw = np.clip((d_edge - 120.0) / 300.0, 0, 1)
    _fw = _fw * _fw * (3 - 2 * _fw)
    col_ground[:, 1] *= (1 - 0.15 * _fw)     # green channel carries "far from the road" for the scenery scatter
    col_ground = np.clip(col_ground, 0, 1)
    rshade = 0.9 + 0.1 * (fbm(Vs[:, [0, 2]], P_seed + 5, 150, 3) * 0.5 + 0.5)
    col_road = np.repeat(rshade[:, None], 3, 1)

    # ---------- backdrop hills (visual only) ----------
    gb = defaultdict(int)
    for f in Fr:
        for k in range(3):
            a, b = int(f[k]), int(f[(k + 1) % 3])
            gb[(min(a, b), max(a, b))] += 1
    outer = np.array([e for e, c in gb.items() if c == 1])
    osamp = []
    for a, b in outer:
        L = np.linalg.norm(Vs[a] - Vs[b])
        n = max(2, int(L / 12))
        for s in np.linspace(0, 1, n):
            osamp.append(Vs[a] * (1 - s) + Vs[b] * s)
    osamp = np.array(osamp)
    ot = cKDTree(osamp[:, [0, 2]])
    allt = cKDTree(Vs[:, [0, 2]])
    STEP = 130.0
    MARG = 1700.0
    mn, mx = Vs.min(0), Vs.max(0)
    xs = np.arange(mn[0] - MARG, mx[0] + MARG + STEP, STEP)
    zs = np.arange(mn[2] - MARG, mx[2] + MARG + STEP, STEP)
    GX, GZ = np.meshgrid(xs, zs, indexing="ij")
    gxz = np.stack([GX.ravel(), GZ.ravel()], 1)
    gxz += rng.uniform(-STEP * 0.22, STEP * 0.22, gxz.shape)
    dO, iO = ot.query(gxz)
    # inside test: point-in-any-triangle via nearest vertex heuristic + barycentric on nearby tris
    tri_c = Vs[Fr].mean(1)
    tct = cKDTree(tri_c[:, [0, 2]])
    inside = np.zeros(len(gxz), bool)
    _, cand = tct.query(gxz, k=12)
    A2 = Vs[Fr][:, :, [0, 2]]
    for q in range(cand.shape[1]):
        t = A2[cand[:, q]]
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        v0, v1, v2 = b - a, c - a, gxz - a
        den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        uu = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / (den + 1e-12)
        vv = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / (den + 1e-12)
        inside |= (uu >= -1e-6) & (vv >= -1e-6) & (uu + vv <= 1 + 1e-6)
    edge_h = osamp[iO, 1]
    rise = np.clip(dO / 1300.0, 0, 1)
    rise = rise * rise * (3 - 2 * rise)
    hills = (fbm(gxz, P_seed + 11, 2600, 3) * 0.5 + 0.62) * P_hill + fbm(gxz, P_seed + 13, 700, 3) * P_hill * 0.22
    gy = edge_h - 2.5 + rise * hills + np.clip(dO / 200, 0, 1) * fbm(gxz, P_seed + 17, 300, 2) * 10
    gy[inside] = edge_h[inside] - 6.0 - np.minimum(dO[inside], 60) * 0.25
    vt_all = cKDTree(Vs[:, [0, 2]])
    nbrs = vt_all.query_ball_point(gxz, 2.2 * STEP)
    capped = 0
    for i, lst in enumerate(nbrs):
        if lst:
            cap = Vs[lst, 1].min() - (6.0 if inside[i] else 2.0)
            if gy[i] > cap:
                gy[i] = cap
                capped += 1
    print("backdrop vertices capped under corridor", capped)
    keep_v = (~inside) | (dO < 150)
    keep_v &= dO < MARG
    nx, nz = len(xs), len(zs)
    idx = np.arange(nx * nz).reshape(nx, nz)
    q00, q10, q01, q11 = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel()
    bf = np.concatenate([np.stack([q00, q01, q10], 1), np.stack([q10, q01, q11], 1)])
    bf = bf[keep_v[bf].all(1)]
    BV = np.stack([gxz[:, 0], gy, gxz[:, 1]], 1)
    def backdrop_over(BVx, bfx):
        over = 0
        worst = 0.0
        for f in bfx:
            t = BVx[f]
            lo, hi = t[:, [0, 2]].min(0), t[:, [0, 2]].max(0)
            cand = vt_all.query_ball_point((lo + hi) / 2, np.linalg.norm(hi - lo) / 2 + 1)
            if not cand:
                continue
            p = Vs[cand]
            a_, b_, c_ = t[0], t[1], t[2]
            v0, v1 = (b_ - a_)[[0, 2]], (c_ - a_)[[0, 2]]
            v2 = p[:, [0, 2]] - a_[[0, 2]]
            den = v0[0] * v1[1] - v1[0] * v0[1]
            if abs(den) < 1e-9:
                continue
            uu = (v2[:, 0] * v1[1] - v1[0] * v2[:, 1]) / den
            vv = (v0[0] * v2[:, 1] - v2[:, 0] * v0[1]) / den
            m = (uu >= 0) & (vv >= 0) & (uu + vv <= 1)
            if m.any():
                yb = a_[1] + uu[m] * (b_[1] - a_[1]) + vv[m] * (c_[1] - a_[1])
                d_ = yb - p[m, 1]
                over += int((d_ > -0.3).sum())
                worst = max(worst, float(d_.max()))
        return over, worst


    print("QA corridor vertices under backdrop (count, worst studs):", backdrop_over(BV, bf))
    far_t = np.clip(dO / 1500.0, 0, 1)
    bpatch = fbm(gxz, P_seed + 3, 260, 3) * 0.5 + 0.5
    col_back = np.repeat((0.86 + 0.14 * bpatch)[:, None], 3, 1)
    uv_back = gxz / 64.0
    print("backdrop tris", len(bf))

    # ---------- chunk + write GLB ----------


    Nall = normals(Vs, Fr)   # shared normals across road/ground so the seam shades smoothly
    Nb = normals(BV, bf)

    meshes = []  # (name, V, N, UV, COL, F)


    def add_chunks(prefix, Vx, Nx, UVx, Cx, Fx, tile):
        cen = Vx[Fx].mean(1)
        key = np.floor(cen[:, [0, 2]] / tile).astype(int)
        for kx, kz in np.unique(key, axis=0):
            sel = (key[:, 0] == kx) & (key[:, 1] == kz)
            f = Fx[sel]
            used = np.unique(f)
            remap = -np.ones(len(Vx), int)
            remap[used] = np.arange(len(used))
            meshes.append((f"{prefix}_{kx}_{kz}".replace("-", "m"), Vx[used], Nx[used], UVx[used], Cx[used], remap[f]))


    tar_r = tar_f[road_f]
    add_chunks("Road", Vs[rv_src], Nall[rv_src], uv_road2, col_road[rv_src], Frd2[~bad & ~tar_r], P_tile)
    add_chunks("RoadPlain", Vs, Nall, Vs[:, [0, 2]] / ROAD_V_TILE, col_road, Frd[bad & ~tar_r], P_tile)
    if tar_r.any():
        add_chunks("RoadTarmac", Vs, Nall, Vs[:, [0, 2]] / ROAD_V_TILE, col_road, Frd[tar_r], P_tile)
    if wat_f.any():
        add_chunks("Water", Vs, Nall, Vs[:, [0, 2]] / 64.0, np.ones((nv, 3)), Fr[wat_f], P_tile)
    def split_big(Vb, Fb, lim=700.0):
        Vl = [tuple(v) for v in Vb]
        Fl = [list(f) for f in Fb]
        out = []
        while Fl:
            f = Fl.pop()
            p = np.array([Vl[i] for i in f])
            L = [np.linalg.norm(p[k] - p[(k + 1) % 3]) for k in range(3)]
            k = int(np.argmax(L))
            if L[k] <= lim:
                out.append(f)
                continue
            m = len(Vl)
            Vl.append(tuple((p[k] + p[(k + 1) % 3]) / 2))
            a_, b_, c_ = f[k], f[(k + 1) % 3], f[(k + 2) % 3]
            Fl.append([a_, m, c_])
            Fl.append([m, b_, c_])
        return np.array(Vl), np.array(out)


    for nm, sel in (("RoadCol", isroad0 & ~istar0), ("RoadColT", istar0)):
        if sel.any():
            Vc, Fc = split_big(V0, F0[sel])
            nrm_c = np.tile([0.0, 1.0, 0.0], (len(Vc), 1))
            add_chunks(nm, Vc, nrm_c, np.zeros((len(Vc), 2)), np.ones((len(Vc), 3)), Fc, P_tile)
    add_chunks("Ground", Vs, Nall, uv_ground, col_ground, Fr[~road_f & ~wat_f], P_tile)
    fd = dO[bf].mean(1)
    add_chunks("Hills", BV, Nb, uv_back, col_back, bf[fd <= 520], 1500.0)
    add_chunks("FarHills", BV, Nb, uv_back, col_back, bf[fd > 520], 1500.0)

    for mname, mp in (("MarkerA", (0, 0, 0)), ("MarkerB", (500, 0, 0)), ("MarkerC", (0, 0, 500))):
        mv = np.array([[-1, 0, -1], [1, 0, -1], [1, 0, 1], [-1, 0, 1]], float) + np.array(mp, float)
        meshes.append((mname, mv, np.tile([0.0, 1.0, 0.0], (4, 1)), np.zeros((4, 2)), np.ones((4, 3)), np.array([[0, 2, 1], [0, 3, 2]])))


    MATS = ("Road", "Ground", "Hills", "FarHills", "RoadPlain")

    def mat_of(nm):
        return 4 if nm.startswith("RoadPlain") else 0 if nm.startswith("Road") else (1 if nm.startswith("Ground") else (3 if nm.startswith("Far") else 2))
    meta, nbytes = write_glb(f"{W}/{name}.glb", meshes, "rrc-ne-build", MATS, mat_of)
    out = {"meshes": meta, "signs": signs, "half_width": float(half_w), "mode": "convert"}
    json.dump(out, open(f"{W}/meta.json" if name == "__legacy__" else f"{W}/meta_{name}.json", "w"))
    tot = {p: sum(m["tris"] for n, m in meta.items() if n.startswith(p)) for p in ("Road_", "RoadPlain", "Ground", "Hills", "FarHills")}
    print("max chunk size", max(max(m["size"]) for m in meta.values()))
    print("chunks", len(meshes), "tris by layer", tot, "glb bytes", nbytes)
    np.savez(f"{W}/final.npz", V=Vs, F=Fr, road=road_f, BV=BV, BF=bf, colg=col_ground, d_edge=d_edge)
    return out
