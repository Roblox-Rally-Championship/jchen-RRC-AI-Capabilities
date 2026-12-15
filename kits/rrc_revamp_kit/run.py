"""RRC revamp kit: one command line for every map.

  python run.py <map> load                  stages/<map>/tris.txt -> base.npz (mode from maps.py)
  python run.py <map> line [--second]       route + optimised racing line + corners -> line.json
  python run.py <map> notes [--second]      speed zones (+ pace notes only if maps.py says "generate") -> sys.json
  python run.py <map> build --tag t1        terrain GLB (overlay or convert, from maps.py) -> <map>_t1.glb + meta_t1.json
  python run.py <map> uvpreview X Z HALF    top-down road-UV test render (overlay maps), look at it before uploading
  python run.py <map> all --tag t1          load, line, notes, build (and the second stage, if the map has one)
  python run.py - trees <in.png|dir> <out>  photo trees -> silhouette impostor meshes + processed images

Stage files live in stages/<map>/ next to this file (the Studio module writes tris.txt and extra.txt there through the
file server). Use a new --tag every build: a file re-sent under the same name has arrived stale before."""
import argparse, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from rrk.maps import MAPS

ap = argparse.ArgumentParser()
ap.add_argument("map"); ap.add_argument("step"); ap.add_argument("args", nargs="*")
ap.add_argument("--second", action="store_true"); ap.add_argument("--tag", default="t1"); ap.add_argument("--seed", type=int, default=None)
ap.add_argument("--dir", default=None, help="stage folder (default stages/<map>)")
A = ap.parse_args()
if A.step == "trees":
    from rrk.trees import make; make(A.args[0], A.args[1]); sys.exit()
cfg = MAPS[A.map]; W = A.dir or os.path.join(HERE, "stages", A.map); os.makedirs(W, exist_ok=True)
steps = ["load", "line", "notes", "build"] if A.step == "all" else [A.step]
for st in steps:
    if st == "load":
        from rrk.load import load
        V, F, K, M = load(os.path.join(W, cfg.get("tris", "tris.txt")), cfg["mode"]); np.savez(os.path.join(W, "base.npz"), V=V, F=F, K=K, M=M)
        print(A.map, cfg["mode"], "verts", len(V), "tris", len(F))
    elif st == "line":
        from rrk.line import build as line_build
        if cfg.get("path") == "keep" and not A.second: print(A.map, ": PaceNote Path is the owner's own (path = keep); line.json is still written for zones/notes")
        line_build(W, A.map, A.second)
        if A.step == "all" and "second" in cfg: line_build(W, A.map, True)
    elif st == "notes":
        from rrk.notes import run as notes_run
        notes_run(W, A.map, A.second)
        if A.step == "all" and "second" in cfg: notes_run(W, A.map, True)
    elif st == "build":
        if cfg["mode"] == "overlay":
            from rrk.build_overlay import build
            build(W, A.map, cfg, A.seed if A.seed is not None else 7, A.tag)
        else:
            from rrk.build_convert import build
            s, f = cfg.get("start"), cfg.get("finish")
            build(W, f"{A.map}_{A.tag}", A.seed if A.seed is not None else cfg.get("seed", 3), road=cfg.get("road", 15), near=cfg.get("near", 30),
                  far=cfg.get("far", 80), start=f"{s[0]},{s[1]}" if s else "", finish=f"{f[0]},{f[1]}" if f else "")
            os.replace(os.path.join(W, f"meta_{A.map}_{A.tag}.json"), os.path.join(W, f"meta_{A.tag}.json"))
    elif st == "uvpreview":
        from rrk.uvpreview import render
        cx, cz, hs = (float(x) for x in A.args[:3]); render(W, cx, cz, hs, os.path.join(W, f"uv_{int(cx)}_{int(cz)}.png"))
    else:
        sys.exit("unknown step " + st)
