# far road network: extend every road that runs into the map edge, route it to a village, link villages,
# flatten the land under roads and village pads, place houses / barns / churches / avenue trees
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import minimum_spanning_tree
from scipy.ndimage import gaussian_filter1d


def build(stage, lo, CS, nx, nz, cov, dout, Hfar, LAKES, R, rng, sst, EXT, nvill):
    from gapscan_grid import Grid
    rq = Grid(R, 4.0)
    lakeM = np.zeros_like(cov)
    for m, _ in LAKES: lakeM |= m
    lakeD = ndimage.distance_transform_edt(~lakeM) * CS
    _, (iz, ix) = ndimage.distance_transform_edt(cov, return_indices=True)   # nearest uncovered cell for covered cells
    def cell(p):
        q = ((np.asarray(p) - lo) / CS).astype(int); return np.clip(q[..., 1], 0, nz - 1), np.clip(q[..., 0], 0, nx - 1)
    def bil(Z, x, z):
        fx = (x - lo[0]) / CS; fz = (z - lo[1]) / CS
        x0 = np.clip(np.floor(fx).astype(int), 0, nx - 2); z0 = np.clip(np.floor(fz).astype(int), 0, nz - 2)
        tx = np.clip(fx - x0, 0, 1); tz = np.clip(fz - z0, 0, 1)
        return Z[z0, x0] * (1 - tx) * (1 - tz) + Z[z0, x0 + 1] * tx * (1 - tz) + Z[z0 + 1, x0] * (1 - tx) * tz + Z[z0 + 1, x0 + 1] * tx * tz
    # ---------- road ends at the footprint edge
    zi, xi = np.nonzero(cov & (ndimage.distance_transform_edt(cov) * CS <= 24))
    Pc = np.stack([lo[0] + xi * CS, lo[1] + zi * CS], 1)
    onroad = np.isfinite(rq.query(Pc))
    rmask = np.zeros_like(cov); rmask[zi[onroad], xi[onroad]] = True
    edge = rmask & ndimage.binary_dilation(~cov, iterations=2)
    lab, nl = ndimage.label(ndimage.binary_dilation(edge, iterations=2) & rmask)
    ENDS = []
    for i in range(1, nl + 1):
        zz, xx = np.nonzero(lab == i)
        if len(zz) < 2: continue
        c = np.array([lo[0] + xx.mean() * CS, lo[1] + zz.mean() * CS])
        out = np.stack([ix[zz, xx] - xx, iz[zz, xx] - zz], 1).astype(float).mean(0)
        if np.linalg.norm(out) < 1e-6: continue
        d = out / np.linalg.norm(out); nrm = np.array([-d[1], d[0]])
        # precise cross-section 10 studs back from the edge
        best = None
        for back in (6, 10, 16, 24):
            s = np.arange(-40, 40.5, 1.0); Q = c - d * back + nrm[None] * s[:, None]
            h = rq.query(Q); ok = np.isfinite(h)
            if ok.sum() < 5: continue
            # contiguous run nearest the centre
            k0 = np.argmin(np.where(ok, np.abs(s), 1e9)); a = b = k0
            while a > 0 and ok[a - 1]: a -= 1
            while b < len(s) - 1 and ok[b + 1]: b += 1
            w = s[b] - s[a]
            if 6 <= w <= 40: best = (c - d * back + nrm * (s[a] + s[b]) / 2, w, np.nanmedian(h[a:b + 1]), back); break
        if best is None: continue
        p0, w, h0, back = best
        # walk forward to the real road end
        t = 0
        while t < 40 and np.isfinite(rq.query((p0 + d * (t + 1))[None]))[0]: t += 1
        p0 = p0 + d * t
        h0 = rq.query((p0 - d * 1.0)[None])[0]
        if not np.isfinite(h0): continue
        if any(np.linalg.norm(p0 - e['p']) < 40 for e in ENDS): continue
        ENDS.append(dict(p=p0, d=d, w=float(min(w, 22)), h=float(h0)))
    print('road ends at map edge', len(ENDS))
    # ---------- village sites
    ok = (dout > 700) & (dout < 4600) & (lakeD > 260)
    def valid(p):
        a, b = cell(p); return ok[a, b]
    V = []
    for e in ENDS:
        for tries in range(40):
            L_ = rng.uniform(900, 1900); ang = rng.uniform(-0.6, 0.6)
            dd = np.array([np.cos(ang) * e['d'][0] - np.sin(ang) * e['d'][1], np.sin(ang) * e['d'][0] + np.cos(ang) * e['d'][1]])
            p = e['p'] + dd * L_
            if valid(p) and all(np.linalg.norm(p - v) > 1500 for v in V): V.append(p); break
            if any(np.linalg.norm(p - v) < 1500 for v in V): break
    zc, xc = np.nonzero(ok[::25, ::25])
    cand = np.stack([lo[0] + xc * 25 * CS, lo[1] + zc * 25 * CS], 1); cand = cand[rng.permutation(len(cand))]
    for p in cand:
        if len(V) >= nvill: break
        if all(np.linalg.norm(p - v) > 1800 for v in V): V.append(p)
    V = np.array(V)
    print('villages', len(V))
    # ---------- routing
    def route(p, d, target, maxlen=7000, straight=120):
        pts = [p.copy()]; head = np.arctan2(d[1], d[0]); s = 0; wig = rng.uniform(0, 100)
        while s < maxlen:
            pos = pts[-1]
            if target is not None and np.linalg.norm(target - pos) < 30: pts.append(target.copy()); break
            if s > straight and target is not None:
                want = np.arctan2(*(target - pos)[::-1]); dh = (want - head + np.pi) % (2 * np.pi) - np.pi
                head += np.clip(dh, -0.05, 0.05)
            head += 0.012 * np.sin(s / 170 + wig)
            for look in (60, 120):
                q = pos + look * np.array([np.cos(head), np.sin(head)]); a, b = cell(q)
                if lakeM[a, b] or (s > 60 and dout[a, b] < 50):
                    # turn toward the freer side
                    l_ = pos + look * np.array([np.cos(head + 0.5), np.sin(head + 0.5)]); r_ = pos + look * np.array([np.cos(head - 0.5), np.sin(head - 0.5)])
                    la, lb = cell(l_); ra, rb = cell(r_)
                    head += 0.08 if (lakeD[la, lb] + dout[la, lb] * 0.2) > (lakeD[ra, rb] + dout[ra, rb] * 0.2) else -0.08
                    break
            pts.append(pos + 8 * np.array([np.cos(head), np.sin(head)])); s += 8
            a, b = cell(pts[-1])
            if s > 60 and dout[a, b] < 45: pts.pop(); break
            if a in (0, nz - 1) or b in (0, nx - 1): break
        return np.array(pts)
    ROADS = []
    for e in ENDS:
        tgt = V[np.argmin(np.linalg.norm(V - e['p'], axis=1))] if len(V) else None
        if tgt is not None and np.linalg.norm(tgt - e['p']) > 3200: tgt = None
        ROADS.append(dict(pts=route(e['p'], e['d'], tgt, maxlen=3500 if tgt is None else 7000), w=e['w'], h0=e['h'], kind='G', end=e))
    if len(V) > 1:
        D = np.linalg.norm(V[:, None] - V[None], axis=2); T = minimum_spanning_tree(D).tocoo()
        for a, b in zip(T.row, T.col):
            if D[a, b] > 4200: continue
            lin = V[a][None] + (V[b] - V[a])[None] * np.linspace(0, 1, 200)[:, None]; la, lb = cell(lin)
            if (dout[la, lb] < 150).any(): continue
            dd = (V[b] - V[a]) / D[a, b]
            ROADS.append(dict(pts=route(V[a], dd, V[b], straight=0), w=12.0, h0=None, kind='A', end=None))
    # ---------- heights along roads + flatten land under them, village pads
    corridor = np.zeros_like(cov); Hroad = np.full_like(Hfar, np.nan)
    for r in ROADS:
        p = r['pts']; h = bil(Hfar, p[:, 0], p[:, 1]); h = gaussian_filter1d(h, 6, mode='nearest')
        if r['h0'] is not None:
            bl = sst(0, 80, np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); h = r['h0'] * (1 - bl) + h * bl
        r['hc'] = h
        a, b = cell(p)
        m = np.zeros_like(cov); m[a, b] = True
        rad = int((r['w'] / 2 + 14) / CS) + 1
        mm = ndimage.binary_dilation(m, iterations=rad) & ~cov
        # nearest centreline height for corridor cells
        za, xa = np.nonzero(mm); kd = cKDTree(np.stack([b, a], 1)); _, j = kd.query(np.stack([xa, za], 1))
        Hroad[za, xa] = h[j]; corridor |= mm
    pad = np.zeros_like(Hfar); padH = np.zeros_like(Hfar)
    for v in V:
        a, b = cell(v); hv = Hfar[a, b]
        ZZ, XX = np.ogrid[0:nz, 0:nx]; dist = np.hypot((XX - b) * CS, (ZZ - a) * CS)
        w_ = 1 - sst(200, 420, dist); upd = w_ > pad; padH = np.where(upd, hv, padH); pad = np.maximum(pad, w_)
    Hfar = Hfar * (1 - pad * 0.85) + padH * pad * 0.85
    cw = ndimage.gaussian_filter(corridor.astype(float), 1.0)
    Hfar = np.where(corridor, np.nan_to_num(Hroad - 0.3, nan=0) * cw + Hfar * (1 - cw), Hfar)
    # re-sample road heights from the flattened land so strips sit on it
    for r in ROADS:
        p = r['pts']; h = bil(Hfar, p[:, 0], p[:, 1]) + 0.3
        if r['h0'] is not None:
            bl = sst(0, 40, np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); h = r['h0'] * (1 - bl) + h * bl
        r['hc'] = h
    # extra TIN points along roads so the land follows them exactly
    EP = []; EY = []
    for r in ROADS:
        p = r['pts']; t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; n = np.stack([-t[:, 1], t[:, 0]], 1)
        for k in range(0, len(p), 2):
            for o in (-(r['w'] / 2 + 12), -(r['w'] / 2 + 3), 0, r['w'] / 2 + 3, r['w'] / 2 + 12):
                q = p[k] + n[k] * o; a, b = cell(q)
                if cov[a, b] or dout[a, b] < 10: continue
                EP.append(q); EY.append(bil(Hfar, q[0:1], q[1:2])[0] if abs(o) > r['w'] else r['hc'][k] - 0.3)
    # ---------- houses / barns / churches
    HOUSES = []; occ = []; TREES = []
    allp = [(r, k) for r in ROADS for k in range(0, len(r['pts']))]
    for vi, v in enumerate(V):
        churchDone = vi % 3 != 0
        for r in ROADS:
            p = r['pts']; dv = np.linalg.norm(p - v, axis=1); idx = np.where(dv < 300)[0]
            if len(idx) == 0: continue
            t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; n = np.stack([-t[:, 1], t[:, 0]], 1)
            k = idx[0]
            while k <= idx[-1]:
                for side in (-1, 1):
                    if rng.uniform() < 0.2: continue
                    sb = r['w'] / 2 + rng.uniform(24, 34)
                    c = p[k] + n[k] * side * sb
                    if any(np.linalg.norm(c - o) < 46 for o in occ): continue
                    a, b = cell(c)
                    if lakeD[a, b] < 60 or dout[a, b] < 120: continue
                    yaw = np.arctan2(-n[k][0] * side, -n[k][1] * side)    # front (+Z local) faces the road
                    kind = 'church' if not churchDone else ('kostka' if rng.uniform() < 0.45 else 'old')
                    if kind == 'church': churchDone = True; c = p[k] + n[k] * side * (r['w'] / 2 + 46)
                    HOUSES.append([float(c[0]), float(bil(Hfar, c[0:1], c[1:2])[0]), float(c[1]), float(yaw), kind]); occ.append(c)
                    if kind != 'church' and rng.uniform() < 0.55:
                        cb = c + n[k] * side * rng.uniform(52, 64) + t[k] * rng.uniform(-20, 20)
                        if all(np.linalg.norm(cb - o) > 40 for o in occ):
                            HOUSES.append([float(cb[0]), float(bil(Hfar, cb[0:1], cb[1:2])[0]), float(cb[1]), float(yaw + np.pi / 2), 'barn']); occ.append(cb)
                    # garden trees
                    for _ in range(rng.integers(0, 3)):
                        ct = c + n[k] * side * rng.uniform(-10, 30) + t[k] * rng.uniform(-30, 30)
                        if all(np.linalg.norm(ct - o) > 22 for o in occ): TREES.append([ct[0], ct[1], 3])
                k += int(rng.uniform(70, 100) / 8)
    # avenue trees (Masurian alleys) along roads near villages and on the A-roads
    for r in ROADS:
        p = r['pts']; t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; n = np.stack([-t[:, 1], t[:, 0]], 1)
        dv = np.min(np.linalg.norm(p[:, None] - V[None], axis=2), 1) if len(V) else np.full(len(p), 1e9)
        for k in range(0, len(p), 3):
            if not ((r['kind'] == 'A' and dv[k] > 320) or (300 < dv[k] < 900)): continue
            for side in (-1, 1):
                c = p[k] + n[k] * side * (r['w'] / 2 + 6)
                a, b = cell(c)
                if cov[a, b] or dout[a, b] < 60 or lakeM[a, b]: continue
                if all(np.linalg.norm(c - o) > 30 for o in occ[-60:]): TREES.append([c[0], c[1], 4])
    # keep-out mask for forests / copses / fields
    keep = corridor.copy()
    for v in V:
        a, b = cell(v); ZZ, XX = np.ogrid[0:nz, 0:nx]; keep |= np.hypot((XX - b) * CS, (ZZ - a) * CS) < 380
    print('far roads', len(ROADS), 'houses', len(HOUSES), 'avenue/garden trees', len(TREES))
    return Hfar, np.array(EP).reshape(-1, 2), np.array(EY), ROADS, V, HOUSES, TREES, keep, corridor
