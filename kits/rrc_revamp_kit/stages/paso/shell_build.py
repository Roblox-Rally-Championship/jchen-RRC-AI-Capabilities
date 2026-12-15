"""Paso shell: the overlay is zero-thickness, the old wedges were solid. Give every old triangle a back face THICK studs behind
it plus side walls along its three edges, so cracks between non-matching pieces show ground (as the solid wedges did) and
cliff walls are not paper thin. Visual only, painted by class (G grass / R rock / P road plain)."""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.abspath(os.path.join(HERE, '..', '..', '..')); sys.path.insert(0, KIT)
from rrk.common import add_chunks, markers, write_glb
W = os.path.join(KIT, 'stages', 'paso'); tag = sys.argv[1] if len(sys.argv) > 1 else 'h1'; TH = float(sys.argv[2]) if len(sys.argv) > 2 else 0.8
b = np.load(os.path.join(W, 'base.npz'), allow_pickle=True); V, F, K = b['V'], b['F'], b['K']
cls = np.array([('P' if 'Pebble' in str(k) else 'G' if 'Grass' in str(k) else 'R') for k in K])
T = V[F]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); A = np.linalg.norm(n, axis=1); ok = A > 1e-6
T, cls, n = T[ok], cls[ok], n[ok] / A[ok][:, None]
# the loader orients faces up; keep that: front normal n (y >= 0)
meshes = []
for c in 'GRP':
    m = cls == c; t = T[m]; nn = n[m]; back = t - nn[:, None, :] * TH
    P, N, UV = [], [], []
    # back face (reversed winding, faces away from the front)
    P.append(back[:, [0, 2, 1]]); N.append(np.repeat(-nn[:, None, :], 3, 1))
    # side walls: for edge (a,b): quad a, b, b', a' facing outward
    for i in range(3):
        a, bb = t[:, i], t[:, (i + 1) % 3]; ab, bbb = back[:, i], back[:, (i + 1) % 3]
        opp = t[:, (i + 2) % 3]; e = bb - a; out = np.cross(e, nn); mid = (a + bb) / 2
        flip = ((out * (mid - opp)).sum(1) < 0); out[flip] *= -1
        out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-9
        q1 = np.stack([a, ab, bbb], 1); q2 = np.stack([a, bbb, bb], 1)
        for q in (q1, q2):
            nq = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); fl = (nq * out).sum(1) < 0
            q = q.copy(); q[fl] = q[fl][:, [0, 2, 1]]; P.append(q); N.append(np.repeat(out[:, None, :], 3, 1))
    P = np.concatenate(P); N = np.concatenate(N)
    # box-mapped UVs in world units, each face from its dominant axis
    fn = np.abs(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])); ax = fn.argmax(1)
    flat = P.reshape(-1, 3); axr = np.repeat(ax, 3); tile = 100.0 if c == 'G' else 90.0 if c == 'R' else 40.0
    uv = np.where((axr == 0)[:, None], flat[:, [2, 1]], np.where((axr == 1)[:, None], flat[:, [0, 2]], flat[:, [0, 1]])) / tile
    Fx = np.arange(len(flat)).reshape(-1, 3)
    add_chunks(meshes, 'Shell' + c, flat, N.reshape(-1, 3), uv, np.ones((len(flat), 3)), Fx, tile=1500.0)
    print('Shell' + c, len(Fx))
markers(meshes)
meta, size = write_glb(os.path.join(W, f'shell_{tag}.glb'), meshes, 'rrc paso shell')
json.dump(meta, open(os.path.join(W, f'meta_shell_{tag}.json'), 'w'))
print('meshes', len(meshes), 'MB', round(size / 1e6, 2), 'max size', max(max(v['size'][0], v['size'][2]) for v in meta.values()))
