"""Photo tree -> silhouette-fitted 3-card impostor (the New England "better mesh", new-england-autumn-tree-replacement-2026-12-02.md).

Why: on a full-square card the empty area still writes depth and hides what is behind it, so overlapping trees get grey
"ghost" halos. Hard alpha and Transparency 0.01 do not fix that; trimming each card to the tree's silhouette does.

Mesh: 3 vertical cards at 0 / 60 / 120 degrees, each a stack of BANDS bands whose left and right edges hug the alpha
silhouette of that band, double-sided, normals mostly up (foliage lighting). 3 x 12 x 2 x 2 = 144 triangles.
Image: trimmed to the tree, trunk bottom-centred, colour bled under the transparent pixels (no dark fringe), SIZE x SIZE.

usage: python run.py - trees <in.png|folder> <out folder>
writes <name>.png (upload as an Image; SurfaceAppearance ColorMap, AlphaMode Transparency) and <name>.glb (upload as a Model)
plus trees.json with each mesh's unit bounding-box centre (cx, cy, cz) for placement:
   S = height / MeshSize.Y ; part.Size = MeshSize * S ; part.CFrame = base * CFrame.new(c * S)"""
import json, math, os
import numpy as np
from PIL import Image, ImageFilter
from .common import write_glb

BANDS, SIZE, ALPHA_CUT, PAD = 12, 1024, 0.08, 0.012


def prepare(path):
    im = Image.open(path).convert("RGBA"); a = np.asarray(im)[:, :, 3] / 255.0
    ys, xs = np.where(a > ALPHA_CUT)
    if not len(xs): raise ValueError(f"{path}: no opaque pixels")
    im = im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)); a = np.asarray(im)[:, :, 3] / 255.0
    h, w = a.shape
    # trunk centre: alpha-weighted x over the bottom 6% of the tree
    bot = a[int(h * 0.94):]; cols = bot.sum(0); tx = float((cols * np.arange(w)).sum() / max(cols.sum(), 1e-6))
    half = max(tx, w - tx); side = int(math.ceil(max(h, 2 * half)))
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(im, (int(round(side / 2 - tx)), side - h))
    # bleed colour under alpha so mip-maps and filtering never pull in black
    rgb = canvas.convert("RGB"); alpha = canvas.getchannel("A")
    mask = alpha.point(lambda v: 255 if v > 20 else 0)
    filled = Image.new("RGB", canvas.size, (0, 0, 0)); filled.paste(rgb, mask=mask)
    acc = filled; m = mask
    for _ in range(24):
        grown = acc.filter(ImageFilter.MaxFilter(3)); mg = m.filter(ImageFilter.MaxFilter(3))
        acc = Image.composite(acc, grown, m); m = mg
    out = acc.convert("RGBA"); out.putalpha(alpha)
    return out.resize((SIZE, SIZE), Image.LANCZOS)


def silhouette(img):
    """per band (top to bottom) the [left, right] extent of the opaque pixels, as fractions 0..1"""
    a = np.asarray(img)[:, :, 3] / 255.0; H, Wd = a.shape; ext = []
    for b in range(BANDS):
        rows = a[int(b * H / BANDS):int((b + 1) * H / BANDS)]; cols = np.where((rows > ALPHA_CUT).any(0))[0]
        ext.append((cols.min() / Wd - PAD, (cols.max() + 1) / Wd + PAD) if len(cols) else (0.49, 0.51))
    return [(max(0.0, l), min(1.0, r)) for l, r in ext]


def mesh(ext):
    """unit-height impostor (height 1, width 1 at full card) from band extents; returns V, N, UV, F"""
    V, N, UV, F = [], [], [], []
    # a boundary between two bands takes the wider of the two, so no band is clipped
    bounds = []
    for k in range(BANDS + 1):
        a_ = ext[min(k, BANDS - 1)]; b_ = ext[max(k - 1, 0)]
        bounds.append((min(a_[0], b_[0]), max(a_[1], b_[1])))
    for c in range(3):
        ang = math.radians(60 * c); ax = np.array([math.cos(ang), 0.0, math.sin(ang)]); nrm = np.array([-math.sin(ang), 0.0, math.cos(ang)])
        for sgn in (1, -1):
            n_ = nrm * sgn * 0.35 + np.array([0, 1.0, 0]); n_ /= np.linalg.norm(n_)
            base = len(V)
            for k in range(BANDS + 1):
                v = k / BANDS; y = 1.0 - v                      # image row 0 is the top of the tree
                for u in bounds[k]:
                    V.append(ax * (u - 0.5) + np.array([0, y, 0])); N.append(n_); UV.append((u, v))
            for k in range(BANDS):
                i0 = base + 2 * k; i1 = i0 + 1; j0 = i0 + 2; j1 = i0 + 3
                F += [[i0, j0, i1], [i1, j0, j1]] if sgn > 0 else [[i0, i1, j0], [i1, j1, j0]]
    return np.array(V), np.array(N), np.array(UV, float), np.array(F)


def make(src, outdir):
    os.makedirs(outdir, exist_ok=True)
    files = [os.path.join(src, f) for f in sorted(os.listdir(src)) if f.lower().endswith(".png")] if os.path.isdir(src) else [src]
    info = {}
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        img = prepare(f); img.save(os.path.join(outdir, name + ".png"))
        V, N, UV, F = mesh(silhouette(img))
        write_glb(os.path.join(outdir, name + ".glb"), [(name, V, N, UV, np.ones((len(V), 3)), F)], "rrc-trees")
        lo, hi = V.min(0), V.max(0)
        info[name] = dict(tris=int(len(F)), cx=float((lo[0] + hi[0]) / 2), cy=float((lo[1] + hi[1]) / 2), cz=float((lo[2] + hi[2]) / 2),
                          size=[float(x) for x in hi - lo])
        print(name, len(F), "tris")
    json.dump(info, open(os.path.join(outdir, "trees.json"), "w"), indent=1)
    return info
