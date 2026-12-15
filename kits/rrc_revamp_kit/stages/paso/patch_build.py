"""Paso hole patches: the old wedges are not edge-matched, so the overlay shows cracks and holes between them (solid
wedges used to hide them). Closing (buffer +6 / -6) of the old ground minus the old ground = every hole and every gap
under 12 studs wide. Triangulated, heights from the nearest old vertices, 0.15 under so old ground always wins."""
import sys, os, numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Polygon
from shapely.ops import unary_union
import triangle as tr
def build(V, F, K):
    U = unary_union([Polygon(V[f][:, [0, 2]]) for f in F]).buffer(0)
    gap = U.buffer(6.0, join_style=2).buffer(-6.0, join_style=2).difference(U)
    gap = gap.buffer(0.6, join_style=2)          # overlap the old ground a little so no hairline is left at the rim
    polys = [g for g in getattr(gap, 'geoms', [gap]) if g.area > 0.05]
    vt = cKDTree(V[:, [0, 2]]); cen = cKDTree(V[F].mean(1)[:, [0, 2]])
    Vs, Fs, cls = [], [], []; o = 0
    for g in polys:
        g = g.simplify(0.05)
        if g.is_empty or g.geom_type != 'Polygon': continue
        rings = [np.array(g.exterior.coords)[:-1]] + [np.array(r.coords)[:-1] for r in g.interiors]
        pts, seg = [], []; n0 = 0
        for r in rings:
            if len(r) < 3: continue
            m = len(r); pts.append(r); seg += [[n0 + i, n0 + (i + 1) % m] for i in range(m)]; n0 += m
        if not pts: continue
        A = dict(vertices=np.vstack(pts), segments=np.array(seg))
        hp = [np.array(r.representative_point().coords[0]) for r in []]
        try: t = tr.triangulate(A, 'pq20a400') if g.area > 400 else tr.triangulate(A, 'p')
        except Exception: continue
        if 'triangles' not in t: continue
        P = t['vertices']; T = t['triangles']
        c = P[T].mean(1); keep = np.array([g.buffer(1e-6).contains(__import__('shapely').geometry.Point(x)) for x in c])
        T = T[keep]
        if not len(T): continue
        d, i = vt.query(P, k=4); w = 1 / (d + 0.3) ** 2; y = (V[i, 1] * w).sum(1) / w.sum(1) - 0.15
        V3 = np.c_[P[:, 0], y, P[:, 1]]
        nr = np.cross(V3[T[:, 1]] - V3[T[:, 0]], V3[T[:, 2]] - V3[T[:, 0]]); fl = nr[:, 1] < 0; T[fl] = T[fl][:, [0, 2, 1]]   # face up
        Vs.append(V3); Fs.append(T + o); o += len(P)
        kk = K[cen.query(c[keep])[1]]; cls.append(np.array([('P' if 'Pebble' in str(k) else 'G' if 'Grass' in str(k) else 'R') for k in kk]))
    return np.vstack(Vs), np.vstack(Fs), np.concatenate(cls)
