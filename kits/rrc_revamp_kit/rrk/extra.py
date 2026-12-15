"""extra.txt from the dump: timing bricks (T), note bricks (N), bales (B), cones/tape/chicanes (O), arrows/signs (A),
split/finish dressing (S), spawn (P)."""
import numpy as np


def read(d):
    out = {"T": [], "N": [], "B": [], "O": [], "A": [], "S": [], "P": []}
    try: lines = open(d + "/extra.txt").read().split("\n")
    except FileNotFoundError: return out
    for line in lines:
        line = line.strip()
        if not line: continue
        kind = line[0]; segs = [s.strip() for s in line[2:].split("|")]
        h = segs[0].split()
        rec = {"name": h[0], "pos": np.array([float(x) for x in h[1:4]])}
        if kind == "T":
            rec["rect"] = np.array([[float(v) for v in q.split(",")] for q in segs[1].split()])
            rec["size"] = [float(v) for v in segs[2].split(",")]
        elif kind != "N":
            rec["size"] = [float(v) for v in segs[1].split(",")]
            rec["look"] = [float(v) for v in segs[2].split(",")]
        if kind in out: out[kind].append(rec)
    return out
