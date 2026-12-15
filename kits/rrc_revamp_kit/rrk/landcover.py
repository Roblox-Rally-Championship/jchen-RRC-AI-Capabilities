"""Forest / scrub / open landcover in MAP coordinates from OSM polygons and the satellite mosaic, through geo/georef.json.
-> geo/landcover.npz: F (forest 0..1), S (scrub 0..1), cell, x0, z0 (map x, z grid)."""
import json, math
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates
from .fill_geo import LAT0, LON0

def build(W, cell=16.0, pad=6000.0):
    G = json.load(open(f"{W}/geo/georef.json")); s, th, tx, ty = G["p"]
    R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    def en_to_map(E, N):                       # inverse of map -> real
        Q = (np.stack([E - tx, N - ty], -1) / s) @ R      # R^T^-1 = R for rotation; row-vector form
        return Q[..., 0], -Q[..., 1]
    def map_to_en(x, z):
        P = np.stack([x, -z], -1) @ R.T * s + [tx, ty]; return P[..., 0], P[..., 1]
    V = np.load(f"{W}/fill_f1.npz")["V"]
    x0, x1 = V[:, 0].min() - 200, V[:, 0].max() + 200; z0, z1 = V[:, 2].min() - 200, V[:, 2].max() + 200
    nx, nz = int((x1 - x0) / cell) + 1, int((z1 - z0) / cell) + 1
    def en(lat, lon): return (lon - LON0) * 111320 * math.cos(math.radians(LAT0)), (lat - LAT0) * 110540
    fimg = Image.new("L", (nx, nz), 0); simg = Image.new("L", (nx, nz), 0); fd = ImageDraw.Draw(fimg); sd = ImageDraw.Draw(simg)
    osm = json.load(open(f"{W}/geo/osm_lc.json"))["elements"]
    def ring_px(geom):
        E = np.array([en(p["lat"], p["lon"]) for p in geom]); mx, mz = en_to_map(E[:, 0], E[:, 1])
        return list(zip((mx - x0) / cell, (mz - z0) / cell))
    nf = ns = 0
    for e in osm:
        t = e.get("tags", {}); forest = t.get("landuse") == "forest" or t.get("natural") == "wood"; scrub = t.get("natural") in ("scrub", "heath")
        if not (forest or scrub): continue
        rings = []
        if e["type"] == "way" and e.get("geometry"): rings = [("outer", e["geometry"])]
        elif e["type"] == "relation": rings = [(m.get("role"), m["geometry"]) for m in e.get("members", []) if m.get("geometry")]
        for role, g in rings:
            if len(g) < 3: continue
            pts = ring_px(g)
            (fd if forest else sd).polygon(pts, fill=0 if role == "inner" else 255); nf += forest; ns += scrub
    Fm = np.asarray(fimg) / 255.0; Sm = np.asarray(simg) / 255.0
    # satellite: dark, green, low-texture pixels are tree cover (catches tree groups OSM does not map)
    T = G["tiles"]; sat = np.asarray(Image.open(f"{W}/geo/sat15.png").convert("RGB")).astype(float) / 255
    GX, GZ = np.meshgrid(x0 + np.arange(nx) * cell, z0 + np.arange(nz) * cell)
    E, N = map_to_en(GX, GZ); lat = LAT0 + N / 110540; lon = LON0 + E / (111320 * math.cos(math.radians(LAT0)))
    n15 = 2 ** 15; X = (lon + 180) / 360 * n15; la = np.radians(lat); Y = (1 - np.log(np.tan(la) + 1 / np.cos(la)) / np.pi) / 2 * n15
    pxx, pyy = (X - T["sx"]) * 256, (Y - T["sy"]) * 256
    rgb = np.stack([map_coordinates(sat[..., c], [pyy, pxx], order=1, mode="nearest") for c in range(3)], -1)
    lum = rgb @ [0.3, 0.59, 0.11]
    treesat = np.clip((0.30 - lum) / 0.12, 0, 1) * (rgb[..., 1] >= rgb[..., 0] * 0.95)
    treesat = gaussian_filter(treesat, 1.0)
    F = np.clip(np.maximum(Fm * 0.85 + treesat * 0.3, treesat * 0.9), 0, 1)
    np.savez(f"{W}/geo/landcover.npz", F=F.astype(np.float32), S=Sm.astype(np.float32), cell=cell, x0=x0, z0=z0)
    print(f"landcover {nx}x{nz} cells of {cell}: forest polys {nf}, scrub polys {ns}, forest share {float((F > 0.5).mean()):.2f}")
    return F, Sm, x0, z0, cell
