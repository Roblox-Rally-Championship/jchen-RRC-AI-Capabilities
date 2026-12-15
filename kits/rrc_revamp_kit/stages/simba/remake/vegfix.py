"""Re-seat the vegetation plan on the ground mesh (ground_<tag>.npz) and drop cards on or too close to the new road strip / side roads."""
import numpy as np, glob, os, sys
sys.path.insert(0, '.')
from scipy.spatial import cKDTree
from rrk.common import tri_height
TAG = sys.argv[1] if len(sys.argv) > 1 else 'g1'
OUT = 'stages/simba/remake'
G = np.load(f'{OUT}/ground_{TAG}.npz'); V, F = G['V'], G['F']; tt = cKDTree(V[F].mean(1)[:, [0, 2]])
Z = np.load(f'{OUT}/strip.npz'); P = Z['P']; HW = float(Z['HW']); ct = cKDTree(P)
MIND = {'trees': 13.0, 'shrubs': 6.0, 'grass': 3.0}
os.makedirs(f'{OUT}/veg2', exist_ok=True); tot = {}
for f in sorted(glob.glob(f'{OUT}/veg/*.txt')):
    g = os.path.basename(f).split('_')[0]
    L = [l.split() for l in open(f) if l.strip()]
    xz = np.array([[float(p[1]), float(p[3])] for p in L])
    h = tri_height(V, F, tt, xz, k=16)
    d = ct.query(xz)[0] - HW
    ok = ~np.isnan(h) & (d >= MIND[g])
    out = []
    for p, hh, k in zip(L, h, ok):
        if k: p[2] = f'{hh:.2f}'; out.append(' '.join(p))
    open(f'{OUT}/veg2/' + os.path.basename(f), 'w').write('\n'.join(out) + '\n')
    tot[g] = tot.get(g, 0) + len(out); print(os.path.basename(f), len(L), '->', len(out), 'no ground', int(np.isnan(h).sum()), 'near road', int((d < MIND[g]).sum()))
print(tot)
