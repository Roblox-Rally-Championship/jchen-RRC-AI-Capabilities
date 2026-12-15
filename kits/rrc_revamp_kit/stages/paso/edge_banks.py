"""Find old-map 'edge banks': steep ground triangles that rise from the road to the outer edge of the old map (the map ends at
the top of a cut, so the bank stands as a thin wall over the fill). Returns the triangle indices to drop (owner 2026-12-06:
'just remove the wall and make it a downhill terrain slope')."""
import numpy as np
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
from scipy.spatial import cKDTree
def find(V, F, K, near=3.0, rise=5.0):
    T = V[F]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
    road = np.array(['Pebble' in str(k) for k in K])
    U = unary_union([Polygon(t[:, [0, 2]]) for t in T]).buffer(0.3).buffer(-0.3)
    rings = [np.array(g.exterior.coords) for g in getattr(U, 'geoms', [U])]
    pts = np.vstack([np.vstack([np.linspace(r[i], r[i + 1], max(2, int(np.linalg.norm(r[i + 1] - r[i]) / 1.0))) for i in range(len(r) - 1)]) for r in rings])
    bt = cKDTree(pts)
    drop = np.zeros(len(F), bool)
    for _ in range(6):   # grow: a bank is often 2-3 triangles deep; keep taking steep/sliver ground next to the edge or to a dropped one
        dropped_pts = T[drop].reshape(-1, 3)[:, [0, 2]] if drop.any() else np.zeros((0, 2))
        dt = cKDTree(np.vstack([pts, dropped_pts]))
        for i in np.where(~drop & ~road)[0]:
            t = T[i]; hi = t[:, 1].argmax(); y = t[:, 1]
            if y.max() - y.min() < rise or n[i, 1] > 0.75: continue
            dhi = dt.query(t[hi, [0, 2]])[0]
            if dhi < near: drop[i] = True
    return drop
