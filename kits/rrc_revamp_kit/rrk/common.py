"""Shared pieces of the RRC revamp kit: noise, normals, marker meshes, chunking and the GLB writer."""
import json, struct
import numpy as np


def fbm(xz, seed, base_wl, octaves=4):
    r = np.random.default_rng(seed); out = np.zeros(len(xz)); amp, wl, tot = 1.0, base_wl, 0
    for o in range(octaves):
        for _ in range(3):
            ang, ph = r.uniform(0, np.pi * 2), r.uniform(0, np.pi * 2)
            out += amp * np.sin(xz @ np.array([np.cos(ang), np.sin(ang)]) * (2 * np.pi / wl) + ph) / 3
        tot += amp; amp *= 0.5; wl *= 0.5
    return out / tot


def normals(Vx, Fx):
    """area-weighted vertex normals"""
    n = np.zeros_like(Vx); f = np.cross(Vx[Fx[:, 1]] - Vx[Fx[:, 0]], Vx[Fx[:, 2]] - Vx[Fx[:, 0]])
    for k in range(3): np.add.at(n, Fx[:, k], f)
    l = np.linalg.norm(n, axis=1)[:, None]
    return np.where(l > 1e-9, n / np.maximum(l, 1e-9), np.array([0, 1.0, 0]))


def add_chunks(meshes, prefix, Vx, Nx, UVx, Cx, Fx, tile=1000.0):
    """split a layer into square tiles so no mesh is over the importer's size limit"""
    if len(Fx) == 0: return
    cen = Vx[Fx].mean(1); key = np.floor(cen[:, [0, 2]] / tile).astype(int)
    for kx, kz in np.unique(key, axis=0):
        f = Fx[(key[:, 0] == kx) & (key[:, 1] == kz)]; used = np.unique(f)
        remap = -np.ones(len(Vx), int); remap[used] = np.arange(len(used))
        meshes.append((f"{prefix}_{kx}_{kz}".replace("-", "m"), Vx[used], Nx[used], UVx[used], Cx[used], remap[f]))


def markers(meshes):
    """three tiny quads at (0,0,0), (500,0,0), (0,0,500): Studio solves the import's position, rotation and scale from them"""
    for mname, mp in (("MarkerA", (0, 0, 0)), ("MarkerB", (500, 0, 0)), ("MarkerC", (0, 0, 500))):
        mv = np.array([[-1, 0, -1], [1, 0, -1], [1, 0, 1], [-1, 0, 1]], float) + np.array(mp, float)
        meshes.append((mname, mv, np.tile([0.0, 1.0, 0.0], (4, 1)), np.zeros((4, 2)), np.ones((4, 3)), np.array([[0, 2, 1], [0, 3, 2]])))


def write_glb(path, meshes, generator, materials=None, material_of=None):
    """meshes: (name, V, N, UV, COL, F). Returns {name: {center, size, tris}}.
    materials: list of material names (default one material "M"); material_of(name) -> index."""
    bin_chunks, views, accs, gl_meshes, nodes = [], [], [], [], []
    off = [0]

    def push(arr, target=None):
        b = arr.tobytes(); pad = (4 - len(b) % 4) % 4; bin_chunks.append(b + b"\x00" * pad)
        v = {"buffer": 0, "byteOffset": off[0], "byteLength": len(b)}
        if target: v["target"] = target
        views.append(v); off[0] += len(b) + pad; return len(views) - 1
    meta = {}
    for name, Vx, Nx, UVx, Cx, Fx in meshes:
        c = (Vx.min(0) + Vx.max(0)) / 2; loc = (Vx - c).astype(np.float32)
        meta[name] = {"center": [round(float(x), 3) for x in c], "size": [round(float(x), 3) for x in (Vx.max(0) - Vx.min(0))], "tris": int(len(Fx))}
        a0 = len(accs)
        accs.append({"bufferView": push(loc, 34962), "componentType": 5126, "count": len(loc), "type": "VEC3", "min": loc.min(0).tolist(), "max": loc.max(0).tolist()})
        accs.append({"bufferView": push(Nx.astype(np.float32), 34962), "componentType": 5126, "count": len(loc), "type": "VEC3"})
        accs.append({"bufferView": push(UVx.astype(np.float32).copy(), 34962), "componentType": 5126, "count": len(loc), "type": "VEC2"})
        accs.append({"bufferView": push(np.concatenate([Cx, np.ones((len(Cx), 1))], 1).astype(np.float32), 34962), "componentType": 5126, "count": len(loc), "type": "VEC4"})
        ind = Fx.astype(np.uint32).ravel()
        accs.append({"bufferView": push(ind, 34963), "componentType": 5125, "count": len(ind), "type": "SCALAR"})
        mat = material_of(name) if material_of else 0
        gl_meshes.append({"name": name, "primitives": [{"attributes": {"POSITION": a0, "NORMAL": a0 + 1, "TEXCOORD_0": a0 + 2, "COLOR_0": a0 + 3}, "indices": a0 + 4, "material": mat}]})
        nodes.append({"name": name, "mesh": len(gl_meshes) - 1, "translation": [float(x) for x in c]})
    mats = [{"name": n, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 1}} for n in (materials or ["M"])]
    gltf = {"asset": {"version": "2.0", "generator": generator}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": gl_meshes,
            "materials": mats, "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": off[0]}]}
    js = json.dumps(gltf, separators=(",", ":")).encode(); js += b" " * ((4 - len(js) % 4) % 4); binb = b"".join(bin_chunks)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binb)))
        fh.write(struct.pack("<II", len(js), 0x4E4F534A) + js); fh.write(struct.pack("<II", len(binb), 0x004E4942) + binb)
    return meta, 20 + len(js) + 8 + len(binb)


def tri_height(V, F, tree, P2, k=24, keep="max"):
    """surface height of the triangles (V, F) under each xz point; tree = cKDTree of triangle centroids (xz). nan where none."""
    out = np.full(len(P2), np.nan); k = min(k, len(F))
    _, cand = tree.query(P2, k=k)
    cand = cand.reshape(len(P2), -1)
    for q in range(cand.shape[1]):
        tri = V[F[cand[:, q]]]; a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
        v0, v1, v2 = (b - a)[:, [0, 2]], (c - a)[:, [0, 2]], P2 - a[:, [0, 2]]
        den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        den = np.where(np.abs(den) < 1e-9, 1e-9, den)
        u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den; v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
        ins = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1 + 1e-4)
        y = a[:, 1] + u * (b[:, 1] - a[:, 1]) + v * (c[:, 1] - a[:, 1])
        out = np.where(ins & (np.isnan(out) | (y > out)), y, out)
    return out
