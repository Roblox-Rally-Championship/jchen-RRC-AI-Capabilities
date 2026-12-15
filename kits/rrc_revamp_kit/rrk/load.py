"""Stage dump -> welded triangle mesh (base.npz with V, F, K = key per face, M = New England class per face).

Reads either dump format:
  tris.txt   one wedge per line: "<Material>_<hex>_<top folder> x1 y1 z1 x2 y2 z2 x3 y3 z3"   (RRC_Revamp.lua dump)
  *.json / base85 text   the older New England dump (37 characters per wedge, first character = class G/W/A/P)
overlay mode keeps every wedge as its own triangle (they stay the hitboxes, so the overlay must match them exactly);
convert mode merges wedge pairs back into the source triangles (fewer, bigger road collision triangles)."""
import json
from collections import defaultdict
import numpy as np
from scipy.spatial import cKDTree
from .maps import ne_class

NE_KEY = {"G": "Grass_000000_NE", "W": "Slate_000000_NE", "A": "Asphalt_000000_NE", "P": "Pebble_000000_NE"}


def read_dump(path):
    """-> keys (n,), tris (n, 3, 3)"""
    txt = open(path).read()
    if txt.lstrip().startswith("["): txt = json.loads(txt)[0]["text"]
    keys, tris = [], []
    if " " in txt[:200]:
        for line in txt.split("\n"):
            p = line.split()
            if len(p) != 10: continue
            keys.append(p[0]); tris.append([float(x) for x in p[1:]])
    else:
        txt = txt.strip(); assert len(txt) % 37 == 0, len(txt)
        for i in range(0, len(txt), 37):
            rec = txt[i:i + 37]; keys.append(NE_KEY.get(rec[0], rec[0])); vals = []
            for j in range(9):
                n = 0
                for ch in rec[1 + j * 4:5 + j * 4]:
                    c = ord(ch)
                    if c > 92: c -= 1
                    n = n * 85 + (c - 40)
                vals.append(n / 20.0 - 30000)
            tris.append(vals)
    return np.array(keys), np.array(tris, float).reshape(-1, 3, 3)


def _weld(pts, tol, keep_min_root):
    tree = cKDTree(pts); pairs = tree.query_pairs(tol, output_type="ndarray"); parent = np.arange(len(pts))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for a, b in pairs:
        ra, rb = find(a), find(b)
        if ra != rb:
            if keep_min_root: parent[max(ra, rb)] = min(ra, rb)
            else: parent[rb] = ra
    root = np.array([find(i) for i in range(len(pts))])
    uniq, inv = np.unique(root, return_inverse=True)
    V = np.zeros((len(uniq), 3)); cnt = np.zeros(len(uniq))
    np.add.at(V, inv, pts); np.add.at(cnt, inv, 1)
    return inv, V / cnt[:, None]


def weld_tris(keys, T, tol=0.15):
    """overlay: every wedge is a triangle. Returns V, F, K, area (same as rrc_stages/pipeline/load.py)."""
    inv, V = _weld(T.reshape(-1, 3), tol, True); F = inv.reshape(-1, 3)
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); flip = n[:, 1] < 0; F[flip] = F[flip][:, [0, 2, 1]]
    area = np.linalg.norm(n, axis=1) / 2
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2]) & (area > 1e-3)
    return V, F[ok], keys[ok], area[ok]


def recover(keys, T, tol=0.12):
    """convert: each wedge is a right triangle a,b,c (right angle at b); pairs sharing b and one leg, with the
    other legs collinear, are merged back into the source triangle (same as rally_new_england/pipeline/load.py)."""
    n = len(T); inv, V = _weld(T.reshape(-1, 3), tol, False); F = inv.reshape(n, 3)
    used = np.zeros(n, bool); out_f, out_k = [], []; by_b = defaultdict(list)
    for i, (a, b, c) in enumerate(F): by_b[b].append(i)
    for b, lst in by_b.items():
        for ii in range(len(lst)):
            i = lst[ii]
            if used[i]: continue
            ai, _, ci = F[i]
            for jj in range(ii + 1, len(lst)):
                j = lst[jj]
                if used[j] or keys[i] != keys[j]: continue
                aj, _, cj = F[j]; shared = None
                for s_i, o_i in ((ai, ci), (ci, ai)):
                    for s_j, o_j in ((aj, cj), (cj, aj)):
                        if s_i == s_j: shared = (s_i, o_i, o_j)
                if shared is None: continue
                s, o1, o2 = shared; d1 = V[o1] - V[b]; d2 = V[o2] - V[b]; l1, l2 = np.linalg.norm(d1), np.linalg.norm(d2)
                if l1 < 1e-6 or l2 < 1e-6: continue
                if np.dot(d1, d2) / (l1 * l2) < -0.995:
                    out_f.append([s, o1, o2]); out_k.append(keys[i]); used[i] = used[j] = True; break
    for i in range(n):
        if not used[i]: out_f.append(list(F[i])); out_k.append(keys[i])
    F2 = np.array(out_f); K2 = np.array(out_k)
    a, b, c = V[F2[:, 0]], V[F2[:, 1]], V[F2[:, 2]]; nrm = np.cross(b - a, c - a); area = np.linalg.norm(nrm, axis=1) / 2
    keep = area > 0.02; F2, K2, nrm = F2[keep], K2[keep], nrm[keep]
    flip = nrm[:, 1] < 0; F2[flip] = F2[flip][:, [0, 2, 1]]
    _, idx = np.unique(np.sort(F2, axis=1), axis=0, return_index=True); idx.sort(); F2, K2 = F2[idx], K2[idx]
    usedv = np.unique(F2); remap = -np.ones(len(V), int); remap[usedv] = np.arange(len(usedv))
    return V[usedv], remap[F2], K2, int((~used).sum())


def load(path, mode):
    keys, T = read_dump(path)
    if mode == "overlay":
        V, F, K, _ = weld_tris(keys, T)
    else:
        V, F, K, _ = recover(keys, T)
    M = np.array([ne_class(k) for k in K])
    return V, F, K, M
