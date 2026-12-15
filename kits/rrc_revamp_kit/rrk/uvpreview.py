"""Top-down render of the road UVs with a test texture (two ruts, a centre crown, cross marks every tile) to see stretching.
Overlay maps only (convert maps have no roaduv.npz). usage: python run.py <map> uvpreview <cx> <cz> <half-size studs>"""
import numpy as np
from PIL import Image


def render(W, cx, cz, hs, out):
    z = np.load(f"{W}/roaduv.npz"); Vs, F, uv, bad = z["Vs"], z["Frd"], z["uv"], z["bad"]
    N = 900; img = np.zeros((N, N, 3), np.uint8) + 30
    def tex(u, v):
        c = np.stack([150 + 0 * u, 130 + 0 * u, 100 + 0 * u], -1).astype(float)
        for ru in (0.3, 0.7): c -= (np.abs(u - ru) < 0.04)[..., None] * 70          # ruts
        c += (np.abs(u - 0.5) < 0.02)[..., None] * 60                               # crown
        c[..., 0] += (u < 0.06) * 80; c[..., 2] += (u > 0.94) * 80                   # red = one edge, blue = the other
        c -= ((v % 1.0) < 0.06)[..., None] * 50                                      # mark every tile along the road
        return np.clip(c, 0, 255)
    def raster(P2, UV, plain):
        mn = np.floor(P2.min(0)).astype(int); mx = np.ceil(P2.max(0)).astype(int)
        mn = np.maximum(mn, 0); mx = np.minimum(mx, N - 1)
        if (mx < mn).any(): return
        xs, ys = np.meshgrid(np.arange(mn[0], mx[0] + 1), np.arange(mn[1], mx[1] + 1))
        a, b, c = P2; v0, v1 = b - a, c - a; den = v0[0] * v1[1] - v1[0] * v0[1]
        if abs(den) < 1e-9: return
        px, py = xs - a[0], ys - a[1]
        u = (px * v1[1] - v1[0] * py) / den; v = (v0[0] * py - px * v0[1]) / den; m = (u >= 0) & (v >= 0) & (u + v <= 1)
        if not m.any(): return
        if plain: col = np.array([90, 150, 90.0])[None, None].repeat(xs.shape[0], 0).repeat(xs.shape[1], 1)
        else:
            tu = UV[0, 0] + u * (UV[1, 0] - UV[0, 0]) + v * (UV[2, 0] - UV[0, 0]); tv = UV[0, 1] + u * (UV[1, 1] - UV[0, 1]) + v * (UV[2, 1] - UV[0, 1])
            col = tex(tu, tv)
        img[ys[m], xs[m]] = col[m]
    cen = Vs[F].mean(1); sel = np.where((np.abs(cen[:, 0] - cx) < hs + 40) & (np.abs(cen[:, 2] - cz) < hs + 40))[0]
    for i in sel:
        P2 = (Vs[F[i]][:, [0, 2]] - [cx - hs, cz - hs]) / (2 * hs) * N
        raster(P2, uv[F[i]], bad[i])
    if len(z["EF"]):
        EV, EF, EUV = z["EV"], z["EF"], z["EUV"]; cen = EV[EF].mean(1)
        for i in np.where((np.abs(cen[:, 0] - cx) < hs + 40) & (np.abs(cen[:, 2] - cz) < hs + 40))[0]:
            raster((EV[EF[i]][:, [0, 2]] - [cx - hs, cz - hs]) / (2 * hs) * N, EUV[EF[i]], False)
    Image.fromarray(img).save(out); print(out, len(sel), "faces")
    return out
