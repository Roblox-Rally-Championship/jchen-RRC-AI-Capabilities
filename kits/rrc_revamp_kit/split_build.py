"""Build an overlay map and write it as several GLBs (each with the three markers) under a size cap.
usage: python split_build.py <map> <tag> [MB]"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import rrk.build_overlay as bo
from rrk import common
from rrk.maps import MAPS
key, tag = sys.argv[1], sys.argv[2]; cap = float(sys.argv[3]) if len(sys.argv) > 3 else 13.0
orig = common.write_glb
def split_write(path, meshes, gen, **kw):
    markers = [m for m in meshes if m[0].startswith("Marker")]
    rest = [m for m in meshes if not m[0].startswith("Marker")]
    def sz(m): return sum(a.nbytes for a in m[1:4]) + m[4].shape[0] * 16 + m[5].size * 4 + 200
    parts, cur, cb = [], [], 0
    for m in rest:
        s = sz(m)
        if cur and cb + s > cap * 1e6: parts.append(cur); cur, cb = [], 0
        cur.append(m); cb += s
    if cur: parts.append(cur)
    meta, tot = {}, 0
    base = path[:-4]
    for i, p in enumerate(parts, 1):
        m_, n_ = orig(f"{base}_p{i}.glb", p + markers, gen, **kw); meta.update(m_); tot += n_
        print(f"  part {i}: meshes {len(p)} MB {n_/1e6:.2f}")
    json.dump({"parts": len(parts)}, open(f"{os.path.dirname(path)}/parts_{tag}.json", "w"))
    return meta, tot
bo.write_glb = split_write
W = os.path.join(HERE, "stages", key)
bo.build(W, key, MAPS[key], 7, tag)
