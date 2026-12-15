"""Fill real holes in the old ground (Paso 2026-12-06: sky showing through holes up to ~3,000 sq studs).
Holes = interiors of the union of old triangles + gaps the closing (+6/-6) adds, kept only if wider than 1.5 studs.
Edges take the old surface height exactly at each boundary point; the inside is linear between them (no averaging of
far vertices, which lifted the earlier crack patches into slivers)."""
import numpy as np
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
from scipy.spatial import cKDTree
from scipy.interpolate import LinearNDInterpolator
import triangle as tr
def surf(TT, cen, P2, tol=0.8, keep=np.nanmin):
    out = np.full((len(P2), 9), np.nan)
    offs = [(0, 0)] + [(tol * np.cos(a), tol * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
    for o_, (ox, oz) in enumerate(offs):
        Q = P2 + np.array([ox, oz]); _, cand = cen.query(Q, k=16); best = np.full(len(Q), np.nan)
        for q in range(16):
            t = TT[cand[:, q]]; a, b, c = t[:, 0], t[:, 1], t[:, 2]
            v0, v1, v2 = (b - a)[:, [0, 2]], (c - a)[:, [0, 2]], Q - a[:, [0, 2]]
            den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; den = np.where(np.abs(den) < 1e-9, 1e-9, den)
            u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den; v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
            ins = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1 + 1e-4); y = a[:, 1] + u * (b[:, 1] - a[:, 1]) + v * (c[:, 1] - a[:, 1])
            best = np.where(ins & (np.isnan(best) | (y < best)), y, best)
        out[:, o_] = best
    return keep(out, axis=1)
def build(V, F, K, min_w=1.5):
    TT = V[F]; cen = cKDTree(TT.mean(1)[:, [0, 2]])
    U = unary_union([Polygon(t[:, [0, 2]]) for t in TT]).buffer(0)
    gap = U.buffer(6.0, join_style=2).buffer(-6.0, join_style=2).difference(U)
    polys = [g for g in getattr(gap, 'geoms', [gap]) if g.geom_type == 'Polygon' and not g.buffer(-min_w / 2).is_empty]
    road = np.array(['Pebble' in str(k) for k in K])
    Vs, Fs, C = [], [], []; o = 0; n_ok = 0
    for g in polys:
        g = g.buffer(0.5, join_style=2).simplify(0.2)          # overlap the rim a little
        if g.geom_type != 'Polygon': continue
        ring = np.array(g.exterior.coords)[:-1]
        seg = [[i, (i + 1) % len(ring)] for i in range(len(ring))]
        try: t = tr.triangulate(dict(vertices=ring, segments=np.array(seg)), 'pq25a%.1f' % max(20.0, g.area / 60))
        except Exception: continue
        P = t['vertices']; T = t['triangles']
        cc = P[T].mean(1); T = T[[g.contains(Point(x)) for x in cc]]
        if not len(T): continue
        yb = surf(TT, cen, ring)
        okb = ~np.isnan(yb)
        if okb.sum() < 3: continue
        f = LinearNDInterpolator(ring[okb], yb[okb]); y = f(P)
        miss = np.isnan(y)
        if miss.any(): y[miss] = yb[okb][cKDTree(ring[okb]).query(P[miss])[1]]
        y = y - 0.12
        V3 = np.c_[P[:, 0], y, P[:, 1]]
        nr = np.cross(V3[T[:, 1]] - V3[T[:, 0]], V3[T[:, 2]] - V3[T[:, 0]]); fl = nr[:, 1] < 0; T[fl] = T[fl][:, [0, 2, 1]]
        k = K[cen.query(g.representative_point().coords[0])[1]]
        Vs.append(V3); Fs.append(T + o); o += len(P); C.append(np.full(len(T), 'P' if 'Pebble' in str(k) else 'G' if 'Grass' in str(k) else 'R')); n_ok += 1
    print('holes filled', n_ok, 'of', len(polys))
    return np.vstack(Vs), np.vstack(Fs), np.concatenate(C)
