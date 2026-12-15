"""Stage line: route -> centre line -> optimised racing line -> PaceNote Path nodes, corners, crests and dips.

Route finding is the proven one from rrc_stages/pipeline/route.py: a grid over the road, cost preferring the middle of the
free width, bales on the road block a road, corner-cut (CC) bricks and cone/tape chicanes are obstacles, gaps up to
450 studs (bridges) are joined, hand-made note bricks and `via` points are waypoints.

Racing line: the Racing Line Calculator method (claude.ai artifact "Racing Line Calculator"). Each point of the centre line may
slide left or right up to the free width minus MARGIN; the line minimises total bending (curvature squared integrated along
the line, weights 1/h^3 so it is not rewarded for bunching points), solved coarse to fine (32, 16, 8, 4, 2, 1 samples).
Node spacing follows the bend: 0.35 x the local radius, between NODE_MIN and NODE_MAX; extra nodes wherever the road height
leaves the straight chord between two nodes by more than 0.3 studs, so the path stays level with the road.

Corners are graded on the ROAD CENTRE, not the racing line, with the owner's reference-turn scale (new-england-pacenotes-jp-redo.md):
average radius over the corner's core (curvature at least half its peak) -> <60 1, <140 2, <220 3, <320 4, <590 5, <1500 6.
usage: python run.py <map> line [--second]"""
import json, math
import numpy as np
from scipy.spatial import cKDTree
from scipy import sparse
from .maps import cfg_for, is_road
from .extra import read as read_extra

STEP = 3.0            # working spacing of the centre and racing line (studs)
MARGIN = 5.5          # racing line stays this far from the road edge / obstacles (half a car plus safety)
NODE_MIN, NODE_MAX = 9.0, 32.0
CHORD = 0.3           # max height gap between the path chord and the road
GRADE_R = (60, 140, 220, 320, 590, 1500)   # owner's reference turns (.jchen dev space), centre-line average radius


def road_mask(K, M, cfg):
    if cfg.get("mode") == "convert": return np.isin(M, ["P", "A"])
    return np.array([is_road(k, cfg) for k in K])


def racing_line(C, lo, hi, a0=0.0, a1=0.0):
    """minimum-curvature offsets a (left positive along N) with lo <= a <= hi; C is an evenly spaced polyline.
    Vectorised version of the Racing Line Calculator solver (5-colour Gauss-Seidel: an update at i reads i-2..i+2)."""
    m = len(C)
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    N = np.stack([-T[:, 1], T[:, 0]], 1)
    a = np.zeros(m)
    for st in (32, 16, 8, 4, 2, 1):
        idx = np.arange(0, m, st)
        if idx[-1] != m - 1: idx = np.append(idx, m - 1)
        q = len(idx)
        a[0] = np.clip(a0, lo[0], hi[0]); a[-1] = np.clip(a1, lo[-1], hi[-1])
        if q >= 5:
            Ci, Ni, lo_i, hi_i = C[idx], N[idx], lo[idx], hi[idx]
            ai = a[idx]; w = np.ones(q)
            sweeps = 400 if st == 1 else 250
            for it in range(sweeps):
                P = Ci + Ni * ai[:, None]
                if it % 8 == 0:
                    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
                    h = np.maximum(0.5, (seg[:-1] + seg[1:]) / 2)
                    w[1:-1] = 1.0 / h ** 3; w[0] = w[1]; w[-1] = w[-2]
                for col in range(5):
                    u = np.arange(2 + col, q - 2, 5)
                    if not len(u): continue
                    P = Ci + Ni * ai[:, None]
                    X = Ci[u]; n1 = Ni[u]
                    q0 = ((P[u - 2] - 2 * P[u - 1] + X) * n1).sum(1)
                    q1 = ((P[u - 1] + P[u + 1] - 2 * X) * n1).sum(1)
                    q2 = ((P[u + 2] - 2 * P[u + 1] + X) * n1).sum(1)
                    w0, w1, w2 = w[u - 1], w[u], w[u + 1]
                    ai[u] = np.clip((2 * w1 * q1 - w0 * q0 - w2 * q2) / (w0 + 4 * w1 + w2), lo_i[u], hi_i[u])
                ai[1] = np.clip((ai[0] + ai[2]) / 2, lo_i[1], hi_i[1]); ai[-2] = np.clip((ai[-1] + ai[-3]) / 2, lo_i[-2], hi_i[-2])
            a[idx] = ai
        for u in range(q - 1):        # fill between the solved samples for the next, finer level
            i0, i1 = idx[u], idx[u + 1]
            if i1 - i0 > 1:
                f = (np.arange(i0 + 1, i1) - i0) / (i1 - i0)
                a[i0 + 1:i1] = np.clip(a[i0] + (a[i1] - a[i0]) * f, lo[i0 + 1:i1], hi[i0 + 1:i1])
    return C + N * a[:, None], a, N


def bending(P):
    """integral of curvature squared along a polyline (lower is smoother)"""
    d = np.diff(P, axis=0); L = np.linalg.norm(d, axis=1); t = d / np.maximum(L, 1e-9)[:, None]
    ang = np.arctan2(t[:-1, 0] * t[1:, 1] - t[:-1, 1] * t[1:, 0], (t[:-1] * t[1:]).sum(1))
    h = (L[:-1] + L[1:]) / 2
    return float((ang ** 2 / np.maximum(h, 1e-6)).sum())


def build(W, key, second=False, out_name=None):
    cfg = cfg_for(key, second)
    z = np.load(f"{W}/base.npz"); V, F, K = z["V"], z["F"], z["K"]; M = z["M"] if "M" in z.files else np.array(["P"] * len(F))
    # bridge decks are props, not road triangles: add each deck as two road triangles so the route can cross it and the
    # racing line stays on the planks (El Condor, owner 2026-12-05: "you ignore going over the bridge")
    for (cx, cy, cz, lx, lz, Ld, Wd) in cfg.get("decks", ()):
        t_ = np.array([lx, lz]) / np.hypot(lx, lz); n_ = np.array([-t_[1], t_[0]]); c_ = np.array([cx, cz])
        q = [c_ - t_ * Ld / 2 - n_ * Wd / 2, c_ + t_ * Ld / 2 - n_ * Wd / 2, c_ + t_ * Ld / 2 + n_ * Wd / 2, c_ - t_ * Ld / 2 + n_ * Wd / 2]
        b0 = len(V); V = np.vstack([V, [[x_, cy, z_] for x_, z_ in q]])
        F = np.vstack([F, [[b0, b0 + 1, b0 + 2], [b0, b0 + 2, b0 + 3]]]); K = np.concatenate([K, ["Pebble_6c584b_Deck"] * 2]); M = np.concatenate([M, ["P", "P"]])
    ex = read_extra(W)
    road = road_mask(K, M, cfg); rf = np.where(road)[0]
    starts = [t["pos"][[0, 2]] for t in ex["T"] if t["name"] == "Start"]
    if cfg.get("start") is None and starts: cfg = dict(cfg, start=tuple(starts[0]))
    if cfg.get("finish") is None and len(starts) > 1: cfg = dict(cfg, finish=tuple(starts[1]))
    assert cfg.get("start") is not None and cfg.get("finish") is not None, "start/finish unknown: set them in maps.py"
    # ---- road polygon (robust to unwelded / T-junction triangles)
    from shapely.geometry import Polygon, LineString
    from shapely.ops import unary_union
    from shapely import contains_xy, prepare
    polys = [Polygon(V[F[t]][:, [0, 2]]).buffer(0.35) for t in rf]
    Rg = unary_union([p for p in polys if p.area > 1e-3]).buffer(-0.2)
    prepare(Rg)
    rings = []
    for g in (Rg.geoms if hasattr(Rg, "geoms") else [Rg]):
        rings.append(np.array(g.exterior.coords))
        for h in g.interiors:
            if Polygon(h).area > 12: rings.append(np.array(h.coords))
    segA = np.vstack([r[:-1] for r in rings]); segB = np.vstack([r[1:] for r in rings])
    tids = rf; tc = V[F[rf]].mean(1); kt = cKDTree(tc[:, [0, 2]])
    def inroad(p): return bool(contains_xy(Rg, p[0], p[1]))
    # ---- cut aprons (stages/<map>/cuts.txt, same line format as tris.txt): dirt inside a corner that drivers may use.
    # They never move the route or the centre line; only the racing line may use them, and a corner whose line does gets "Cut".
    import os as _os
    Cg = None; cut_pins = []; _cp = f"{W}/cuts.txt"
    if _os.path.exists(_cp):
        _ct = [np.array(l.split()[1:10], float).reshape(3, 3) for l in open(_cp) if len(l.split()) >= 10]
        _cpol = [Polygon(t[:, [0, 2]]).buffer(0.35) for t in _ct]
        Cg = unary_union([q for q in _cpol if q.area > 1e-3]).buffer(-0.2); prepare(Cg)
        print(f"  cut aprons: {len(_ct)} triangles, {Cg.area:.0f} sq studs")
    bpt = []
    for a_, b_ in zip(segA, segB):
        n_ = max(2, int(np.linalg.norm(a_ - b_) / 2))
        for s_ in np.linspace(0, 1, n_): bpt.append(a_ * (1 - s_) + b_ * s_)
    bpt = np.array(bpt); btree = cKDTree(bpt)
    obst = []
    for b_ in ex["B"] + ex["O"]:
        if b_["name"] in cfg.get("ignore_obst", ()): continue   # El Condor: cones beside a cattle grid, not a chicane
        p = b_["pos"][[0, 2]]
        if inroad(p) and btree.query(p)[0] > 3.0:
            r = max(3.0, min(max(b_["size"][0], b_["size"][2]) / 2, 9.0)); obst.append((p, r, b_["name"]))
    ccs = [t["rect"] for t in ex["T"] if t["name"] == "CC"]
    if cfg.get("cc_skip"):   # CC walls that cross the stage road itself (El Condor): not obstacles for the route
        from shapely.geometry import Polygon as _PP
        ccs = [rc for i_, rc in enumerate(ccs) if i_ not in cfg["cc_skip"]]
    oseg = []
    for p, r, _ in obst:
        ang = np.linspace(0, 2 * np.pi, 9)
        ring = np.stack([p[0] + np.cos(ang) * r, p[1] + np.sin(ang) * r], 1)
        for i in range(8): oseg.append((ring[i], ring[i + 1]))
    for rc in ccs:
        for i in range(4): oseg.append((rc[i], rc[(i + 1) % 4]))
    opts_ = []
    if oseg:
        oa = np.array([s_[0] for s_ in oseg]); ob = np.array([s_[1] for s_ in oseg])
        segA = np.vstack([segA, oa]); segB = np.vstack([segB, ob])
        for a_, b_ in zip(oa, ob):
            for s_ in np.linspace(0, 1, max(2, int(np.linalg.norm(a_ - b_) / 2))): opts_.append(a_ * (1 - s_) + b_ * s_)
    alltree = cKDTree(np.vstack([bpt, np.array(opts_)]) if opts_ else bpt)
    smid = (segA + segB) / 2; slen = np.linalg.norm(segA - segB, axis=1); stree = cKDTree(smid)
    # ---- grid graph inside the road, cost prefers the middle of the free width
    G = 5.0
    mn, mx = V[F[rf]].reshape(-1, 3)[:, [0, 2]].min(0), V[F[rf]].reshape(-1, 3)[:, [0, 2]].max(0)
    gx = np.arange(mn[0], mx[0] + G, G); gz = np.arange(mn[1], mx[1] + G, G)
    GX, GZ = np.meshgrid(gx, gz, indexing="ij")
    inside = contains_xy(Rg, GX.ravel(), GZ.ravel()).reshape(GX.shape)
    ii, jj = np.where(inside)
    gp = np.stack([gx[ii], gz[jj]], 1)
    clear = alltree.query(gp)[0]
    from shapely.geometry import Polygon as _P
    for rc in ccs:
        pg = _P(rc)
        if pg.is_valid: clear[contains_xy(pg, gp[:, 0], gp[:, 1])] = 0
    for p, r, _ in obst: clear[np.hypot(gp[:, 0] - p[0], gp[:, 1] - p[1]) < r] = 0
    ok = clear > 2.0
    ii, jj, gp, clear = ii[ok], jj[ok], gp[ok], clear[ok]
    gid = {(int(a_), int(b_)): k for k, (a_, b_) in enumerate(zip(ii, jj))}
    balep = np.array([o[0] for o in obst if "bale" in o[2].lower() or "bail" in o[2].lower()]).reshape(-1, 2)
    pen = np.zeros(len(gp))
    if len(balep): pen[cKDTree(balep).query(gp)[0] < 12] = 4000.0
    nbr = [[] for _ in range(len(gp))]
    for k, (a_, b_) in enumerate(zip(ii, jj)):
        for da, db in ((1, 0), (0, 1), (1, 1), (1, -1)):
            q = gid.get((int(a_) + da, int(b_) + db))
            if q is not None:
                w = G * math.hypot(da, db) * (1 + 14.0 / (min(clear[k], clear[q]) + 0.5)) + pen[q] + pen[k]
                nbr[k].append((q, w)); nbr[q].append((k, w))
    # components, joined across gaps of up to 450 studs (bridges are props, not road triangles)
    comp = -np.ones(len(gp), int); nc = 0
    for k0 in range(len(gp)):
        if comp[k0] >= 0: continue
        comp[k0] = nc; st = [k0]
        while st:
            q = st.pop()
            for w_, _ in nbr[q]:
                if comp[w_] < 0: comp[w_] = nc; st.append(w_)
        nc += 1
    gtree = cKDTree(gp); nb = 0
    sizes = np.bincount(comp)
    for c0 in range(nc):
        if sizes[c0] < 8: continue
        mine = np.where(comp == c0)[0]
        dd, qq = gtree.query(gp[mine], k=min(int(cfg.get("join_k", 60)), len(gp)), distance_upper_bound=float(cfg.get("join_max", 450)))
        best = {}
        for r_ in range(len(mine)):
            for dq, iq in zip(dd[r_], qq[r_]):
                if iq < len(gp) and comp[iq] != c0 and sizes[comp[iq]] >= 8 and dq < 450:
                    if comp[iq] not in best or dq < best[comp[iq]][0]: best[comp[iq]] = (dq, int(mine[r_]), int(iq))
                    break
        for c1, (dq, ka, kb) in best.items():
            if c1 > c0: nbr[ka].append((kb, dq * 3)); nbr[kb].append((ka, dq * 3)); nb += 1; print("  join", c0, c1, round(dq))
    def near(p): return int(gtree.query(np.array(p, float))[1])
    from scipy.sparse.csgraph import dijkstra as _dj
    eu = np.array([k for k in range(len(gp)) for _ in nbr[k]]); ev = np.array([q for k in range(len(gp)) for q, _ in nbr[k]]); ew = np.array([w_ for k in range(len(gp)) for _, w_ in nbr[k]])
    usedpen = np.zeros(len(gp))
    def sp(a_):
        W = sparse.csr_matrix((ew + usedpen[eu] + usedpen[ev], (eu, ev)), shape=(len(gp), len(gp)))
        return _dj(W, directed=True, indices=a_, return_predecessors=True)
    def walk(pred, a_, b_):
        out_ = [b_]
        while out_[-1] != a_:
            p_ = pred[out_[-1]]
            if p_ < 0: return None
            out_.append(int(p_))
        return out_[::-1]
    def mark(leg):
        if len(leg) > 30:
            for lst in gtree.query_ball_point(gp[np.array(leg[8:-14])], 13.0): usedpen[lst] = 400.0
            usedpen[leg[-14:]] = 0
    targets = [("via", np.array(p, float)) for p in cfg.get("via", [])]
    if ex["N"] and not cfg.get("notes") == "generate":
        npos = np.array([q["pos"][[0, 2]] for q in ex["N"]]); ny = np.array([q["pos"][1] for q in ex["N"]])
        nt_ = cKDTree(npos); crowd = np.array([len(l_) for l_ in nt_.query_ball_point(npos, 45.0)])
        ry = []
        for p in npos:
            _, ci_ = kt.query(p, k=1); ry.append(tc[ci_][1])
        onr = np.array([inroad(p) for p in npos]) & (crowd <= 6) & (np.abs(ny - np.array(ry) - 7) < 12)
        npos = npos[onr]
        cl = []
        for p in npos:
            for c_ in cl:
                if np.linalg.norm(c_[0] / c_[1] - p) < 45: c_[0] += p; c_[1] += 1; break
            else: cl.append([p.copy(), 1])
        targets += [("note", c_[0] / c_[1]) for c_ in cl]
    tk = [near(p) for _, p in targets]
    cur = near(cfg["start"]); fin = near(cfg["finish"]); route = [cur]; order = []
    remaining = list(range(len(targets)))
    # a note or split right at the start / finish line is not a waypoint
    remaining = [r_ for r_ in remaining if np.linalg.norm(gp[tk[r_]] - gp[cur]) > 60 and np.linalg.norm(gp[tk[r_]] - gp[fin]) > 60]
    while remaining:
        dist, pred = sp(cur)
        r_ = min(remaining, key=lambda q: dist[tk[q]])
        leg = walk(pred, cur, tk[r_]); assert leg, "unreachable waypoint"
        mark(leg); route += leg[1:]; cur = tk[r_]; order.append(targets[r_][0]); remaining.remove(r_)
        # anything the leg already passed is done
        lt_ = cKDTree(gp[np.array(leg)])
        remaining = [q for q in remaining if lt_.query(gp[tk[q]])[0] > 25]
    dist, pred = sp(cur); leg = walk(pred, cur, fin)
    if not leg:
        print("DEBUG comps", "start", comp[near(cfg["start"])], "fin", comp[fin], "cur", comp[cur], "order", order, "ncomp", nc, "sizes>=8", int((sizes>=8).sum()))
        for c0 in range(nc):
            if sizes[c0] >= 8: m_ = gp[comp == c0]; print("  comp", c0, sizes[c0], m_.min(0).round(), m_.max(0).round())
    assert leg, "finish unreachable"
    route += leg[1:]
    P = gp[route]
    # drop back-tracking at the two ends (start/finish brick may sit a little inside the first/last triangle)
    def resample(Pp, step):
        seg = np.linalg.norm(np.diff(Pp, axis=0), axis=1); keep = np.concatenate([[True], seg > 1e-6]); Pp = Pp[keep]
        cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Pp, axis=0), axis=1))])
        ss = np.arange(0, cum[-1], step)
        return np.stack([np.interp(ss, cum, Pp[:, 0]), np.interp(ss, cum, Pp[:, 1])], 1)
    def smooth(Pp, it):
        Pp = Pp.copy()
        for _ in range(it): Pp[1:-1] = (Pp[:-2] + 2 * Pp[1:-1] + Pp[2:]) / 4
        return Pp
    def frame(Pp):
        t = np.gradient(Pp, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
        return t, np.stack([-t[:, 1], t[:, 0]], 1)
    def extents(Pp, N, reach=70.0):
        L = np.full(len(Pp), np.nan); R = np.full(len(Pp), np.nan)
        cand = stree.query_ball_point(Pp, reach + slen.max() / 2 if len(slen) else reach)
        for i, lst in enumerate(cand):
            if not lst: continue
            a, b = segA[lst], segB[lst]; d = b - a; p = Pp[i]; n = N[i]
            den = n[0] * d[:, 1] - n[1] * d[:, 0]
            ok = np.abs(den) > 1e-9
            w = a - p
            t = (w[:, 0] * d[:, 1] - w[:, 1] * d[:, 0]) / np.where(ok, den, 1)
            u = (w[:, 0] * n[1] - w[:, 1] * n[0]) / np.where(ok, den, 1)
            hit = ok & (u >= -1e-6) & (u <= 1 + 1e-6) & (np.abs(t) <= reach)
            tp = t[hit & (t > 0)]; tn = t[hit & (t < 0)]
            if len(tp): L[i] = tp.min()
            if len(tn): R[i] = -tn.max()
        return L, R
    def resample(Pp, step):
        seg = np.linalg.norm(np.diff(Pp, axis=0), axis=1); keep = np.concatenate([[True], seg > 1e-6]); Pp = Pp[keep]
        cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Pp, axis=0), axis=1))])
        ss = np.arange(0, cum[-1], step)
        return np.stack([np.interp(ss, cum, Pp[:, 0]), np.interp(ss, cum, Pp[:, 1])], 1)

    def smooth(Pp, it):
        Pp = Pp.copy()
        for _ in range(it): Pp[1:-1] = (Pp[:-2] + 2 * Pp[1:-1] + Pp[2:]) / 4
        return Pp

    def frame(Pp):
        t = np.gradient(Pp, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
        return t, np.stack([-t[:, 1], t[:, 0]], 1)

    def extents(Pp, N, reach=70.0):
        """free width to the left (L) and right (R) of each point: road edge, obstacles and CC bricks"""
        L = np.full(len(Pp), np.nan); R = np.full(len(Pp), np.nan)
        cand = stree.query_ball_point(Pp, reach + slen.max() / 2 if len(slen) else reach)
        for i, lst in enumerate(cand):
            if not lst: continue
            a, b = segA[lst], segB[lst]; d = b - a; p = Pp[i]; n = N[i]
            den = n[0] * d[:, 1] - n[1] * d[:, 0]; ok = np.abs(den) > 1e-9; w = a - p
            t = (w[:, 0] * d[:, 1] - w[:, 1] * d[:, 0]) / np.where(ok, den, 1)
            u = (w[:, 0] * n[1] - w[:, 1] * n[0]) / np.where(ok, den, 1)
            hit = ok & (u >= -1e-6) & (u <= 1 + 1e-6) & (np.abs(t) <= reach)
            tp = t[hit & (t > 0)]; tn = t[hit & (t < 0)]
            if len(tp): L[i] = tp.min()
            if len(tn): R[i] = -tn.max()
        return L, R
    # ---- centre line: the route, smoothed and pushed to the middle of the free width (as route.py, at 8 studs)
    C = smooth(resample(P, 8.0), 6)
    for _ in range(4):
        T, N = frame(C); L, R = extents(C, N)
        hw = np.nanmedian(np.concatenate([L, R])); cap = hw * 1.7
        Lc = np.where(np.isnan(L) | (L > cap), np.nan, L); Rc = np.where(np.isnan(R) | (R > cap), np.nan, R)
        both = ~np.isnan(Lc) & ~np.isnan(Rc)
        shift = np.zeros(len(C)); shift[both] = (Lc[both] - Rc[both]) / 2
        onlyL = ~np.isnan(Lc) & np.isnan(Rc); onlyR = np.isnan(Lc) & ~np.isnan(Rc)
        shift[onlyL] = Lc[onlyL] - hw; shift[onlyR] = hw - Rc[onlyR]
        shift = np.clip(shift, -6, 6); shift[0] = shift[-1] = 0
        k = np.ones(9) / 9; shift = np.convolve(np.pad(shift, 4, mode="edge"), k, mode="valid")
        C = C + N * shift[:, None]; C = smooth(resample(C, 8.0), 2)
    # ---- straighten false wiggles: where the heading at both ends of a ~330 stud window agrees within 9 degrees and the
    # chord stays inside the road, the centre is the chord (long thin road triangles made the centre jog on real straights)
    def _straighten(Cc, W=42, ang=9.0, maxdev=34.0):
        Cc = Cc.copy(); i = 0; n_ = 0
        while i + W < len(Cc):
            j = i + W; ta = Cc[min(i + 2, j)] - Cc[max(i - 2, 0)]; tb = Cc[min(j + 2, len(Cc) - 1)] - Cc[j - 2]; ch = Cc[j] - Cc[i]
            def _a(u, w): return np.degrees(np.arccos(np.clip(u @ w / (np.linalg.norm(u) * np.linalg.norm(w) + 1e-9), -1, 1)))
            if _a(ta, tb) < ang and _a(ta, ch) < ang and _a(tb, ch) < ang:
                chord = Cc[i] + np.linspace(0, 1, W + 1)[:, None] * ch; dev = np.linalg.norm(Cc[i:j + 1] - chord, axis=1).max()
                if 0.4 < dev < maxdev and all(inroad(q) for q in chord[::2]):
                    Cc[i:j + 1] = chord; n_ += 1
            i += W // 3
        return Cc, n_
    C8 = resample(C, 8.0); C8, _ns = _straighten(C8); C8, _ns2 = _straighten(C8, W=20, ang=6.0, maxdev=20.0)
    print(f"  straightened windows: {_ns} + {_ns2}")
    C = smooth(C8, 2)
    C = resample(C, STEP)
    # ---- racing line
    T, N = frame(C); L, R = extents(C, N)
    hw = float(np.nanmedian(np.concatenate([L, R])))
    L0r, R0r = L.copy(), R.copy()
    L = np.where(np.isnan(L), hw, np.minimum(L, hw * 1.7)); R = np.where(np.isnan(R), hw, np.minimum(R, hw * 1.7))
    if Cg is not None:
        # free width again with the cut aprons joined to the road; only where it is wider, and at most 40 studs more
        _RC = Rg.union(Cg.buffer(0.6)).buffer(-0.3)
        _rings = []
        for g in (_RC.geoms if hasattr(_RC, "geoms") else [_RC]):
            _rings.append(np.array(g.exterior.coords)); _rings += [np.array(h.coords) for h in g.interiors if Polygon(h).area > 12]
        _sA = np.vstack([r[:-1] for r in _rings]); _sB = np.vstack([r[1:] for r in _rings])
        if oseg: _sA = np.vstack([_sA, np.array([q[0] for q in oseg])]); _sB = np.vstack([_sB, np.array([q[1] for q in oseg])])
        _keep = (segA, segB, smid, slen, stree)
        segA, segB = _sA, _sB; smid = (segA + segB) / 2; slen = np.linalg.norm(segA - segB, axis=1); stree = cKDTree(smid)
        L1, R1 = extents(C, N)
        segA, segB, smid, slen, stree = _keep
        # widen only where the cut itself adds width (compare with the raw road-only width, not the capped one)
        wl = ~np.isnan(L1) & (np.isnan(L0r) | (L1 > np.nan_to_num(L0r, nan=0) + 1.0)); wr = ~np.isnan(R1) & (np.isnan(R0r) | (R1 > np.nan_to_num(R0r, nan=0) + 1.0))
        # on a cut apron the line may run closer to the dirt's edge than to a road edge (wheels over the verge are fine there)
        L = np.where(wl, np.minimum(L1 + 3.5, L + 40), L); R = np.where(wr, np.minimum(R1 + 3.5, R + 40), R)
        print(f"  cut aprons widen the free width at {int(wl.sum() + wr.sum())} of {len(C)} samples")
        import os as _o
        if _o.environ.get("CUTDBG"):
            for _i in np.where(np.hypot(C[:,0]+2320, C[:,1]+2670) < 40)[0]: print("   dbg", _i, C[_i].round(1), round(float(L[_i]),1), round(float(R[_i]),1), L0r[_i], L1[_i], R0r[_i], R1[_i])
    # free width narrows smoothly into an obstacle instead of stepping, so the line threads chicanes
    L = np.minimum.reduce([np.roll(L, k) for k in range(-2, 3)]); R = np.minimum.reduce([np.roll(R, k) for k in range(-2, 3)])
    hi = np.maximum(L - MARGIN, 0.0); lo = -np.maximum(R - MARGIN, 0.0)
    nend = int(24 / STEP); hi[:nend] = lo[:nend] = 0; hi[-nend:] = lo[-nend:] = 0
    RL, a, N = racing_line(C, lo, hi)
    import os as _o2
    if Cg is not None and (wl.any() or wr.any()):
        # the global coarse-to-fine solve barely notices a short widening; re-solve a local window around each cut apron
        wide = np.where(wl | wr)[0]; spans = []
        for i_ in wide:
            if spans and i_ - spans[-1][1] < 40: spans[-1][1] = i_
            else: spans.append([i_, i_])
        from scipy.optimize import lsq_linear
        cut_pins = []
        for i0_, i1_ in spans:
            w0, w1 = max(i0_ - 120, 0), min(i1_ + 120, len(C) - 1)
            Cw, Nw = C[w0:w1 + 1], N[w0:w1 + 1]; m_ = len(Cw)
            # exact box-constrained least squares on the second difference (bending) of P = C + N a, ends held
            D = sparse.diags([np.ones(m_ - 2), -2 * np.ones(m_ - 2), np.ones(m_ - 2)], [0, 1, 2], shape=(m_ - 2, m_))
            A_ = sparse.vstack([D @ sparse.diags(Nw[:, 0]), D @ sparse.diags(Nw[:, 1])]).tocsr()
            b_ = -np.concatenate([D @ Cw[:, 0], D @ Cw[:, 1]])
            lw, hw_ = lo[w0:w1 + 1].copy(), hi[w0:w1 + 1].copy()
            for e_ in (slice(0, 4), slice(m_ - 4, m_)): lw[e_] = a[w0:w1 + 1][e_] - 1e-6; hw_[e_] = a[w0:w1 + 1][e_] + 1e-6
            # pull the line into the apron when it is on the inside of a real bend
            pulls = []
            g_l = np.where(wl[w0:w1 + 1], L[w0:w1 + 1] - np.nan_to_num(np.minimum(L0r[w0:w1 + 1], hw * 1.7), nan=hw), 0)
            g_r = np.where(wr[w0:w1 + 1], R[w0:w1 + 1] - np.nan_to_num(np.minimum(R0r[w0:w1 + 1], hw * 1.7), nan=hw), 0)
            for gside, gg in ((1, g_l), (-1, g_r)):
                if gg.max() < 6: continue
                k_ = int(gg.argmax()); kk = w0 + k_
                t_a = C[min(kk + 15, len(C) - 1)] - C[max(kk - 15, 0)]; t_0 = C[max(kk - 13, 0)] - C[max(kk - 17, 0)]; t_1 = C[min(kk + 17, len(C) - 1)] - C[min(kk + 13, len(C) - 1)]
                turn_ = math.degrees(math.atan2(t_0[0] * t_1[1] - t_0[1] * t_1[0], t_0 @ t_1))   # +: towards +N
                if abs(turn_) < 20 or np.sign(turn_) != gside: continue                         # apron on the outside: not a cut
                base_ = (np.minimum(L0r[kk], hw * 1.7) if gside > 0 else np.minimum(R0r[kk], hw * 1.7)); base_ = hw if np.isnan(base_) else base_
                # soft pull towards the far side of the apron on every widened sample (hard pins made kinks)
                for j_ in np.where(gg > 3)[0]:
                    if 4 <= j_ < m_ - 4:
                        b0 = (np.minimum(L0r[w0 + j_], hw * 1.7) if gside > 0 else np.minimum(R0r[w0 + j_], hw * 1.7)); b0 = hw if np.isnan(b0) else b0
                        pulls.append((j_, gside * (b0 + min(0.5 * gg[j_], gg[j_] - MARGIN))))
                # through a cut corner the line stays inside the normal road width on the outside (no swinging wide into a junction mouth)
                ji = np.where(gg > 0)[0]; ja, jb = max(int(ji.min()) - 25, 4), min(int(ji.max()) + 25, m_ - 5)
                if gside > 0: lw[ja:jb] = np.maximum(lw[ja:jb], -(hw - MARGIN))
                else: hw_[ja:jb] = np.minimum(hw_[ja:jb], hw - MARGIN)
                cut_pins.append((kk, gside, round(float(gg[k_]), 1), round(turn_)))
            lw = np.minimum(lw, hw_ - 1e-6)
            if not pulls: continue            # no cut on the inside here: keep the global solve
            Wp = float(_o2.environ.get("CUTPULL", "0.06"))
            Pr = np.zeros((len(pulls), m_)); pb = np.zeros(len(pulls))
            for q_, (j_, tg) in enumerate(pulls): Pr[q_, j_] = Wp; pb[q_] = Wp * tg
            r_ = lsq_linear(np.vstack([A_.toarray(), Pr]), np.concatenate([b_, pb]), bounds=(lw, hw_), method="bvls", max_iter=5000)
            if _o2.environ.get("CUTDBG"): print("   local", w0, w1, r_.status, [round(float(x),1) for x in r_.x[::12]])
            a[w0:w1 + 1] = r_.x
            if _o2.environ.get("CUTDBG") and w0 < 4565 < w1:
                np.save("/home/claude/dbgA.npy", np.c_[Cw, Nw, lw, hw_, r_.x])
        RL = C + N * a[:, None]
        print(f"  cut pins (sample, side, extra width, turn): {cut_pins}")
    import os as _o2
    if _o2.environ.get("CUTDBG"):
        for _i in range(4550,4590,3): print("   adbg", _i, round(float(lo[_i]),1), round(float(hi[_i]),1), round(float(a[_i]),1))
    # ---- standing start (owner 2026-12-10, Ouninpohja screenshot): the car launches straight down the middle of the road,
    # so the line (and the ruts mapped from it) stays on the road centre for start_hold studs, then eases into the
    # optimised line over start_blend studs (smoothstep). cfg start_hold=0 turns it off.
    hold, blend = float(cfg.get("start_hold", 120.0)), float(cfg.get("start_blend", 260.0))
    if hold > 0 and not cfg.get("loop"):
        Sc_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        u_ = np.clip((Sc_ - hold) / max(blend, 1.0), 0, 1); w_ = u_ * u_ * (3 - 2 * u_)
        # hold on the true middle of the road (the start brick, and so C[0], can sit off-centre): midpoint of the free width
        mid_ = np.nan_to_num((lo + hi) / 2.0)
        k_ = max(int(np.searchsorted(Sc_, hold + blend)) + 40, 60)
        mh_ = mid_[:k_].copy()
        for _ in range(4): mh_ = np.convolve(np.pad(mh_, 20, mode="edge"), np.ones(41) / 41, mode="valid")
        mid_[:k_] = mh_
        a = mid_ * (1 - w_) + a * w_; RL = C + N * a[:, None]
        print(f"  standing start: line on the centre for {hold:.0f} studs, eased in over {blend:.0f}")
    n = len(RL)
    # ---- heights from the road surface (road triangles first, then any triangle)
    from .common import tri_height
    rtree = cKDTree(V[F[rf]].mean(1)[:, [0, 2]]); atree = cKDTree(V[F].mean(1)[:, [0, 2]])
    def surf(P2):
        y = tri_height(V, F[rf], rtree, P2, 16)
        bad = np.isnan(y)
        if bad.any(): y[bad] = tri_height(V, F, atree, P2[bad], 16)
        return y
    Y = surf(RL); off = int(np.isnan(Y).sum()); idx = np.arange(n); good = ~np.isnan(Y); Y = np.interp(idx, idx[good], Y[good])
    Yc = surf(C); g2 = ~np.isnan(Yc); Yc = np.interp(idx, idx[g2], Yc[g2])
    line = np.stack([RL[:, 0], Y, RL[:, 1]], 1)
    S = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(RL, axis=0), axis=1))])
    # ---- path nodes: 0.35 x local radius between NODE_MIN and NODE_MAX, plus chord refinement on height
    def curv(Pp, i, g=3):
        A_, B_, C_ = Pp[i - g], Pp[i], Pp[i + g]; ax, az = B_ - A_; bx, bz = C_ - B_
        la, lb = math.hypot(ax, az), math.hypot(bx, bz)
        return 0.0 if la < 1e-6 or lb < 1e-6 else abs(ax * bz - az * bx) / (la * lb) / ((la + lb) / 2)
    keep = [0]; acc = 0.0
    for i in range(3, n - 3):
        acc += S[i] - S[i - 1]
        want = max(NODE_MIN, min(NODE_MAX, 0.35 / max(curv(RL, i), 1e-4)))
        if acc >= want: acc = 0.0; keep.append(i)
    if keep[-1] != n - 1: keep.append(n - 1)
    def refine(i0, i1, out):
        if i1 - i0 < 2: return
        ss = (S[i0 + 1:i1] - S[i0]) / max(S[i1] - S[i0], 1e-9); chord = Y[i0] + ss * (Y[i1] - Y[i0])
        dev = np.abs(chord - Y[i0 + 1:i1]); m = int(dev.argmax())
        if dev[m] > CHORD:
            mid = i0 + 1 + m; refine(i0, mid, out); out.append(mid); refine(mid, i1, out)
    nodes = []
    for a_, b_ in zip(keep[:-1], keep[1:]):
        nodes.append(a_); ex_ = []; refine(a_, b_, ex_); nodes += ex_
    nodes.append(keep[-1])
    # ---- corners on the road centre (owner's reference scale)
    Sc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    sig = 4                                      # ~12 studs Gaussian: removes the grid zigzag, keeps a 40-stud hairpin
    kx = np.exp(-0.5 * (np.arange(-3 * sig, 3 * sig + 1) / sig) ** 2); kx /= kx.sum()
    Cs = np.stack([np.convolve(np.pad(C[:, j], 3 * sig, mode="edge"), kx, mode="valid") for j in range(2)], 1)
    Tc = np.gradient(Cs, axis=0); head = np.unwrap(np.arctan2(Tc[:, 1], Tc[:, 0]))
    kap = np.gradient(head, Sc)                  # signed curvature, 1/studs
    K_IN, K_OUT = 1.0 / GRADE_R[-1], 1.0 / (GRADE_R[-1] * 1.6)
    runs = []; i = 0
    while i < n:
        if abs(kap[i]) > K_IN:
            sg = np.sign(kap[i]); j = i
            while j + 1 < n and kap[j + 1] * sg > K_OUT: j += 1
            if runs and runs[-1][2] == sg and (Sc[i] - Sc[runs[-1][1]]) < 20: runs[-1][1] = j
            else: runs.append([i, j, sg])
            i = j + 1
        else: i += 1
    corners = []
    for i0, i1, sg in runs:
        turn = abs(math.degrees(head[i1] - head[i0]))
        if turn < 8: continue
        seg = np.abs(kap[i0:i1 + 1]); peak = seg.max(); core = seg >= peak / 2
        core_len = float(core.sum() * STEP); core_ang = float((seg[core] * STEP).sum())
        r_core = core_len / max(core_ang, 1e-6)
        grade = next((g + 1 for g, lim in enumerate(GRADE_R) if r_core < lim), 7)
        if turn < 12: grade += 1                      # barely a turn: one easier
        if grade > 6: continue
        length = float(Sc[i1] - Sc[i0])
        kind = str(grade)
        if grade <= 2 and turn >= 135: kind = "Hp"
        elif grade <= 2 and 75 <= turn <= 112 and core_len < 110: kind = "Sq"
        # +curvature turns towards +N = (-tz, tx); in Roblox x/z (y up) that is a right-hand turn
        side = "R" if sg > 0 else "L"
        apex = int(i0 + np.argmax(seg))
        corners.append(dict(i0=int(i0), i1=int(i1), s0=float(Sc[i0]), s1=float(Sc[i1]), turn=turn, r=r_core, num=grade, kind=kind, side=side,
                            long=bool(length > 250 and turn > 80), apex=apex))
    # ---- bale / cone chicanes: obstacles at alternating sides of the road within a short stretch are one "Chicane" feature.
    # Corners are graded on the road centre, so the weave through the bales never showed up as a corner (owner, 2026-12-05).
    obs = []
    for b_ in ex["B"] + ex["O"]:
        if b_["name"] in cfg.get("ignore_obst", ()): continue
        p = b_["pos"][[0, 2]]; dd, ii = cKDTree(C).query(p)
        T_, N_ = frame(C[max(ii - 2, 0):ii + 3]); off = float((p - C[ii]) @ N_[min(2, len(N_) - 1)])
        sz = b_.get("size") or [6, 6, 6]; reach = max(sz[0], sz[2]) / 2
        # only obstacles whose inner edge reaches into the normal road width (decor bales on a wide apron or the verge don't count)
        if abs(off) - reach < hw + 2: obs.append((float(Sc[ii]), off, int(ii)))
    obs.sort(); chic = []; grp = []
    for o in obs:
        if grp and o[0] - grp[-1][0] > 130:
            chic.append(grp); grp = []
        grp.append(o)
    if grp: chic.append(grp)
    n_ch = 0
    for g in chic:
        if len(g) < 2 or not (any(o[1] > 0 for o in g) and any(o[1] < 0 for o in g)): continue
        sa, sb = g[0][0] - 35, g[-1][0] + 35
        corners = [c for c in corners if c["s1"] < sa or c["s0"] > sb]
        i0 = int(np.searchsorted(Sc, sa)); i1 = int(min(np.searchsorted(Sc, sb), n - 1))
        # +N is the driver's right (N = (-tz, tx)); first obstacle on the right -> the car goes left first
        side = "L" if g[0][1] > 0 else "R"
        corners.append(dict(i0=i0, i1=i1, s0=float(Sc[i0]), s1=float(Sc[i1]), turn=90.0, r=60.0, num=2, kind="Ch", side=side, long=False,
                            apex=int((i0 + i1) // 2), dontcut=False, cut=False, bales=len(g)))
        n_ch += 1
    corners.sort(key=lambda c: c["s0"])
    print(f"  chicanes (alternating bales/cones): {n_ch} at {[round(c['s0']) for c in corners if c['kind'] == 'Ch']} {[c['side'] for c in corners if c['kind'] == 'Ch']}")
    # ---- crests, jumps and dips from the road-centre height profile
    slope = np.gradient(Yc, Sc); h40 = int(40 / STEP)
    dsl = np.zeros(n); dsl[h40:n - h40] = slope[:n - 2 * h40] - slope[2 * h40:]
    feats = []
    order = np.argsort(-np.abs(dsl))
    for i in order:
        d = dsl[i]
        if abs(d) < cfg.get('crest_min', 0.08): break   # Paso 2026-12-06: 0.15, coarse old triangles made every facet kink a crest
        if any(abs(Sc[i] - Sc[f["i"]]) < 180 for f in feats): continue
        kind = ("Jp" if d >= 0.26 and slope[max(0, i - h40)] > 0.02 else "Cr") if d > 0 else "Dp"
        feats.append(dict(i=int(i), s=float(Sc[i]), kind=kind, d=float(d)))
    feats.sort(key=lambda f: f["s"])
    # ---- don't cut: a ditch (2.5+ studs down) or an object within 10 studs of the inside edge at the apex
    objs = np.array([o["pos"][[0, 2]] for k_ in "BOSA" for o in ex[k_]]).reshape(-1, 2)
    otree = cKDTree(objs) if len(objs) else None
    Tn, Nn = frame(C); Lc_, Rc_ = extents(C, Nn)
    for c in corners:
        if c["kind"] == "Ch": continue
        i = c["apex"]; inside = -1.0 if c["side"] == "L" else 1.0      # N = (-tz, tx): a left turn's inside is -N (fixed 2026-12-05)
        e = (Lc_[i] if inside > 0 else Rc_[i]); e = hw if np.isnan(e) else e
        edge = C[i] + Nn[i] * inside * e
        probe = np.array([C[i] + Nn[i] * inside * (e + d) for d in (3.0, 6.0, 9.0)])
        ye = surf(edge[None])[0]; yp = surf(probe)
        ditch = bool(np.nanmax(ye - yp) >= 2.5) if not np.isnan(ye) and np.isfinite(yp).any() else False
        near = bool(otree is not None and len(otree.query_ball_point(edge + Nn[i] * inside * 5.0, 7.0)) > 0)
        c["dontcut"] = ditch or near
    if Cg is not None:
        for c in corners:
            seg_ = RL[max(c["i0"] - 10, 0):c["i1"] + 11]
            use = [bool(contains_xy(Cg, q[0], q[1])) and not inroad(q) for q in seg_]
            # a corner with a dirt apron on its inside is a "Cut" corner (the owner: drivers may use it), whether or not the line needs much of it
            c["cut"] = sum(use) >= 3 or any(c["i0"] - 10 <= kk <= c["i1"] + 10 for kk, *_ in cut_pins)
            if c["cut"]: c["dontcut"] = False
        print(f"  corners using a cut apron: {[round(c['s0']) for c in corners if c.get('cut')]}")
    out = dict(map=key, second=second, mode=cfg.get("mode"), length=float(S[-1]), hw=hw, off_road_samples=off,
               centre=np.stack([C[:, 0], Yc, C[:, 1]], 1).round(2).tolist(), line=line.round(2).tolist(),
               nodes=[line[i].round(2).tolist() for i in nodes], corners=corners, crests=feats,
               max_shift=float(np.abs(a).max()), mean_shift=float(np.abs(a).mean()),
               bending_centre=bending(C), bending_line=bending(RL), margin=MARGIN)
    json.dump(out, open(f"{W}/{out_name or ('line_b' if second else 'line')}.json", "w"))
    # ---- checks
    from shapely.geometry import LineString as _LS, Polygon as _PG
    dmin = alltree.query(RL)[0]
    ins = float(np.mean([inroad(p) for p in RL[::4]]))
    ccin = 0
    try:
        ls = _LS(RL); ccin = sum(1 for rc in ccs if _PG(rc).is_valid and ls.intersects(_PG(rc)))
    except Exception: ccin = -1
    kinds = {}
    for c in corners: kk = c["kind"]; kinds[kk] = kinds.get(kk, 0) + 1
    print(f"{key}{' B' if second else ''}: {S[-1]:.0f} studs, half-width {hw:.1f}, nodes {len(nodes)}, corners {dict(sorted(kinds.items()))}, "
          f"crests/dips {len(feats)}, dont-cut {sum(c['dontcut'] for c in corners)}, line inside road {ins * 100:.1f}%, min clearance to edge/obstacle {dmin.min():.1f}, "
          f"shift mean {np.abs(a).mean():.1f} max {np.abs(a).max():.1f}, bending centre {out['bending_centre']:.3f} -> line {out['bending_line']:.3f}, CC crossed {ccin}/{len(ccs)}")
    return out
