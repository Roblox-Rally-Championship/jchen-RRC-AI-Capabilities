"""Simba: texture blending ribbons for the full-mesh ground (zone | zone borders) and red dust over the road edges.
Each ribbon is a copy of the ground triangles next to a border (only on the lower-priority side), lifted 0.08,
UV u = distance along the border / T, v = 0.5 - 0.5 * clamp(d / w): v = 0.5 on the border (alpha 1), v = 0 at w (alpha 0).
The feather images have alpha as a ragged bump peaking at v = 0.5, so image orientation does not matter.
Spill order (who spreads over whom): verge/red soil > rock > sand > savannah > forest floor > green.
Road edge: laterite dust over the outer 5 studs of the stage road strip.
Writes simba_<btag>_p*.glb + meta_<btag>.json, and feather PNGs into blendtex/."""
import numpy as np, sys, json, math, time, os
sys.path.insert(0, '.')
from scipy.spatial import cKDTree
from collections import defaultdict, deque
from rrk.common import write_glb
GT = sys.argv[1] if len(sys.argv) > 1 else 'g6'; BT = sys.argv[2] if len(sys.argv) > 2 else 'b1'
OUT = 'stages/simba/remake'; t0 = time.time()
def log(*a): print(round(time.time() - t0, 1), *a, flush=True)
G = np.load(f'{OUT}/ground_{GT}.npz'); V, F = G['V'], G['F']
Zz = np.load(f'{OUT}/ground_{GT}_zones.npz'); zone = Zz['zone']; dn = Zz['dn']
# spill groups: code -> (texture image key, tint, priority)
GROUP = {7: 'LAT', 6: 'LAT', 5: 'RCK', 4: 'SND', 3: 'SAV', 2: 'FOR', 1: 'GRN'}
PRIO = {'LAT': 6, 'RCK': 5, 'SND': 4, 'SAV': 3, 'FOR': 2, 'GRN': 1}
fg = np.array([GROUP[int(c)] for c in zone]); fp = np.array([PRIO[g] for g in fg])
T_U = 30.0
# vertex -> faces
nV = len(V)
E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); fi = np.tile(np.arange(len(F)), 3)
Es = np.sort(E, 1); key = Es[:, 0].astype(np.int64) * nV + Es[:, 1]
order = np.argsort(key); ks = key[order]
same = ks[1:] == ks[:-1]
pa = order[:-1][same]; pb = order[1:][same]           # half-edge pairs sharing an edge
fa, fb = fi[pa], fi[pb]; ea = Es[pa]
# edge length per vertex (local mesh size)
el = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
vsize = np.zeros(nV); vcnt = np.zeros(nV); np.add.at(vsize, E[:, 0], el); np.add.at(vcnt, E[:, 0], 1); vsize /= np.maximum(vcnt, 1)
meshes = []; stats = {}
def chunked(prefix, Vx, Nx, UVx, Fx, tile=1000.0):
    cc = Vx[Fx].mean(1); k = np.floor(cc[:, [0, 2]] / tile).astype(int)
    for kx, kz in np.unique(k, axis=0):
        f = Fx[(k[:, 0] == kx) & (k[:, 1] == kz)]
        for pi, ff in enumerate([f] if len(f) <= 18000 else np.array_split(f, int(math.ceil(len(f) / 18000)))):
            idx = ff.ravel(); kk = np.round(np.hstack([Vx[idx] * 100, UVx[idx] * 4000])).astype(np.int64)
            _, first, inv = np.unique(kk, axis=0, return_index=True, return_inverse=True); src = idx[first]
            meshes.append((f'{prefix}_{kx}_{kz}_{pi}'.replace('-', 'm'), Vx[src], Nx[src], UVx[src], np.ones((len(src), 3)), inv.reshape(-1, 3)))
def vnormals(Vx, Fx):
    n = np.cross(Vx[Fx[:, 1]] - Vx[Fx[:, 0]], Vx[Fx[:, 2]] - Vx[Fx[:, 0]]); N = np.zeros_like(Vx)
    for k in range(3): np.add.at(N, Fx[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
for S in ['LAT', 'RCK', 'SND', 'SAV', 'FOR']:
    ps = PRIO[S]
    # border edges: one face in group S, the other lower priority
    m = ((fg[fa] == S) & (fp[fb] < ps)) | ((fg[fb] == S) & (fp[fa] < ps))
    BE = ea[m]
    if len(BE) == 0: continue
    fS = np.where(fg[fa[m]] == S, fa[m], fb[m])
    third = F[fS][(F[fS] != BE[:, :1]) & (F[fS] != BE[:, 1:2])]
    if len(third) == len(BE):
        A_, B_, C_ = V[BE[:, 0]][:, [0, 2]], V[BE[:, 1]][:, [0, 2]], V[third][:, [0, 2]]
        cr = (B_[:, 0] - A_[:, 0]) * (C_[:, 1] - A_[:, 1]) - (B_[:, 1] - A_[:, 1]) * (C_[:, 0] - A_[:, 0])
        BE = np.where((cr < 0)[:, None], BE[:, ::-1], BE)
    # smoothed border direction per 40-stud cell (oriented edges summed)
    dvec = V[BE[:, 1]][:, [0, 2]] - V[BE[:, 0]][:, [0, 2]]
    mid = 0.5 * (V[BE[:, 0]][:, [0, 2]] + V[BE[:, 1]][:, [0, 2]])
    ck = np.floor(mid / 40.0).astype(np.int64); ckey = ck[:, 0] * 1_000_003 + ck[:, 1]
    uk, inv_ = np.unique(ckey, return_inverse=True); acc = np.zeros((len(uk), 2)); np.add.at(acc, inv_, dvec)
    cell_t = acc / np.maximum(np.linalg.norm(acc, axis=1), 1e-9)[:, None]
    cell_of = dict(zip(uk.tolist(), range(len(uk))))
    # arc length along border chains (BFS tree per component)
    adj = defaultdict(list)
    for a, b in BE: L = float(np.linalg.norm(V[a] - V[b])); adj[a].append((b, L)); adj[b].append((a, L))
    s_ = {}
    for st in adj:
        if st in s_: continue
        s_[st] = 0.0; dq = deque([st])
        while dq:
            x = dq.popleft()
            for y, L in adj[x]:
                if y not in s_: s_[y] = s_[x] + L; dq.append(y)
    # dense samples along border edges with s and local width
    smp, ss, ww = [], [], []
    for a, b in BE:
        L = np.linalg.norm(V[a] - V[b]); n = max(1, int(L / 1.5)); t = np.arange(n + 1)[:, None] / n
        smp.append(V[a][[0, 2]] + (V[b][[0, 2]] - V[a][[0, 2]]) * t)
        sa, sb = s_[a], s_[b]
        if abs(sa - sb) > L * 1.5: sb = sa + L       # BFS tree jump: keep local continuity on this edge
        ss.append(sa + (sb - sa) * t[:, 0]); w = np.clip(1.4 * max(vsize[a], vsize[b]), 6.0, 30.0); ww.append(np.full(n + 1, w))
    SM = np.vstack(smp); SS = np.concatenate(ss); WW = np.concatenate(ww); st_ = cKDTree(SM)
    # candidate faces: lower priority, any vertex within the local width
    cand = np.where(fp < ps)[0]
    dv, jv = st_.query(V[:, [0, 2]])
    wv = WW[jv]
    nearv = dv < wv
    # u: arc length of the nearest border sample + projection along the local border direction (no stretch across a triangle)
    tg = np.zeros((len(SM), 2)); tg[1:-1] = SM[2:] - SM[:-2]; tg[0] = SM[1] - SM[0]; tg[-1] = SM[-1] - SM[-2]
    tg /= np.maximum(np.linalg.norm(tg, axis=1), 1e-9)[:, None]
    sel = cand[nearv[F[cand]].any(1)]
    if len(sel) == 0: continue
    Fs = F[sel]
    vv = 0.5 - 0.5 * np.clip(dv / wv, 0, 1)
    uu = (SS[jv] + ((V[:, [0, 2]] - SM[jv]) * tg[jv]).sum(1)) / T_U
    # per-face copy (u needs per-face continuity check)
    Vf = V[Fs].reshape(-1, 3) + np.array([0, 0.04, 0])
    # u per face: world x or z (whichever runs along the local border), so no seams from arc-length jumps; no face dropped
    _, jc = st_.query(V[Fs].mean(1)[:, [0, 2]])
    sk = np.floor(SM[jc] / 40.0).astype(np.int64); skey = sk[:, 0] * 1_000_003 + sk[:, 1]
    ci = np.array([cell_of.get(int(k_), -1) for k_ in skey])
    tf = np.where((ci >= 0)[:, None], cell_t[np.maximum(ci, 0)], tg[jc])
    bad = np.linalg.norm(tf, axis=1) < 0.5; tf[bad] = tg[jc][bad]
    org = sk * 40.0
    uf = (((Vf[:, [0, 2]] - np.repeat(org, 3, 0)) * np.repeat(tf, 3, 0)).sum(1)) / T_U
    Uf = np.stack([uf, vv[Fs].ravel()], 1)
    keep = Uf[:, 1].reshape(-1, 3).max(1) > 0.01      # faces fully beyond the feather are invisible: drop
    Fn = np.arange(len(Vf)).reshape(-1, 3)[keep]
    Nf = vnormals(V, F)[Fs].reshape(-1, 3)
    # streaky faces (all corners on the border -> v flat): re-measure v from the S faces' centres for those faces
    def jratio(Vq, Uq):
        P3 = Vq[:, [0, 2]].reshape(-1, 3, 2); U3 = Uq.reshape(-1, 3, 2)
        dP = np.stack([P3[:, 1] - P3[:, 0], P3[:, 2] - P3[:, 0]], 1); dU = np.stack([U3[:, 1] - U3[:, 0], U3[:, 2] - U3[:, 0]], 1)
        det = dP[:, 0, 0] * dP[:, 1, 1] - dP[:, 0, 1] * dP[:, 1, 0]; ok = np.abs(det) > 1e-6
        J = np.zeros((len(P3), 2, 2)); J[ok] = np.linalg.solve(dP[ok], dU[ok])
        sv = np.linalg.svd(J, compute_uv=False); return sv[:, 0] / np.maximum(sv[:, 1], 1e-9)
    r0 = jratio(Vf, Uf)
    bad = keep & (r0 > 6)
    if bad.any():
        sc = cKDTree(V[F[fg == S]].mean(1)[:, [0, 2]])
        bi = np.repeat(bad, 3)
        dS = sc.query(Vf[bi][:, [0, 2]])[0]
        wS = np.repeat(np.maximum(wv[Fs[bad]].max(1), 8.0), 3)
        Uf[bi, 1] = 0.5 - 0.5 * np.clip(dS / (wS + 4.0), 0, 1)
        r1 = jratio(Vf, Uf)
        dd_ = bad & (r1 > 12); U3 = Uf.reshape(-1, 3, 2); P3 = Vf.reshape(-1, 3, 3)
        ext = np.linalg.norm(P3.max(1) - P3.min(1), axis=1)
        log(S, 'dropped: v range p50', np.median(np.ptp(U3[dd_, :, 1], 1)).round(3), 'u range p50', np.median(np.ptp(U3[dd_, :, 0], 1)).round(3), 'size p50', np.median(ext[dd_]).round(1), 'all-on-border share', np.mean(np.ptp(U3[dd_, :, 1], 1) < 0.01).round(2))
        keep &= ~(r1 > 12)
        log(S, 'streaky faces re-measured', int(bad.sum()), 'still dropped', int((bad & (r1 > 12)).sum()))
    Fn = np.arange(len(Vf)).reshape(-1, 3)[keep]
    # texture stretch check: singular values of d(uv)/d(xz) per face (world studs per texture unit)
    P3 = Vf[:, [0, 2]].reshape(-1, 3, 2); U3 = Uf.reshape(-1, 3, 2)
    dP = np.stack([P3[:, 1] - P3[:, 0], P3[:, 2] - P3[:, 0]], 1); dU = np.stack([U3[:, 1] - U3[:, 0], U3[:, 2] - U3[:, 0]], 1)
    J = np.linalg.solve(dP + np.eye(2) * 1e-9, dU)  # (dxz -> duv)
    sv = np.linalg.svd(J, compute_uv=False); ratio = sv[:, 0] / np.maximum(sv[:, 1], 1e-9)
    log(S, 'stretch ratio p50/p90/p99 (visible)', np.percentile(ratio[keep], [50, 90, 99]).round(1))
    # S side: a 4-stud fade over the S faces too, so the lifted ribbon covers the border itself (no parallax sliver)
    selS = np.where((fg == S) & (dv[F] < 0.05).any(1))[0]
    if len(selS):
        FsS = F[selS]; VfS = V[FsS].reshape(-1, 3) + np.array([0, 0.04, 0])
        vS = (0.5 - 0.5 * np.clip(dv / 4.0, 0, 1))[FsS].ravel()
        _, jcS = st_.query(V[FsS].mean(1)[:, [0, 2]])
        skS = np.floor(SM[jcS] / 40.0).astype(np.int64); keyS = skS[:, 0] * 1_000_003 + skS[:, 1]
        ciS = np.array([cell_of.get(int(k_), -1) for k_ in keyS])
        tS = np.where((ciS >= 0)[:, None], cell_t[np.maximum(ciS, 0)], tg[jcS])
        uS = (((VfS[:, [0, 2]] - np.repeat(skS * 40.0, 3, 0)) * np.repeat(tS, 3, 0)).sum(1)) / T_U
        UfS = np.stack([uS, vS], 1)
        rS = jratio(VfS, UfS); okS = (rS <= 12) & (UfS[:, 1].reshape(-1, 3).max(1) > 0.01)
        base_ = len(Vf)
        Vf = np.vstack([Vf, VfS]); Uf = np.vstack([Uf, UfS]); Nf = np.vstack([Nf, vnormals(V, F)[FsS].reshape(-1, 3)])
        Fn = np.vstack([Fn, base_ + np.arange(len(VfS)).reshape(-1, 3)[okS]])
        log(S, 'S-side faces', int(okS.sum()))
    np.savez(f'{OUT}/dbg_{BT}_{S}.npz', V=Vf, U=Uf, F=Fn)
    chunked(f'Blend{S}', Vf, Nf, Uf, Fn)
    stats[S] = dict(border_km=round(float(sum(np.linalg.norm(V[a] - V[b]) for a, b in BE)) / 1000 / 3.28, 1), tris=int(keep.sum()), dropped=int((~keep).sum()))
    log(S, stats[S])
# road edge dust: outer 5 studs of the strip (both sides), u along the strip
Z = np.load(f'{OUT}/strip.npz'); SV = Z['V']; HW = float(Z['HW']); P = Z['P']; Nn = Z['N']
st = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
SI = list(range(0, len(SV) - 1, 2)) + [len(SV) - 1]
rv, ru, rf = [], [], []
for side, c_out, c_in in ((-1, 0, 1), (1, 8, 7)):
    for i in SI:
        o = SV[i, c_out]; inn = SV[i, c_in]
        x = o + (inn - o) * (5.0 / 3.5)            # 5 studs in from the edge (columns are 3.5 apart)
        out_ = o + np.array([Nn[i, 0], 0, Nn[i, 1]]) * side * 1.5
        rv += [o + [0, 0.04, 0], x + [0, 0.04, 0], out_ + [0, 0.04, 0]]; ru += [[st[i] / T_U, 0.5], [st[i] / T_U, 0.0], [st[i] / T_U, 0.85]]
    n0 = len(rv) - 3 * len(SI)
    for k in range(len(SI) - 1):
        a, b, c, d = n0 + 3 * k, n0 + 3 * k + 1, n0 + 3 * k + 4, n0 + 3 * k + 3
        e_, f_ = n0 + 3 * k + 2, n0 + 3 * k + 5
        rf += [[a, b, c], [a, c, d], [a, d, f_], [a, f_, e_]]
RV_ = np.array(rv); RF_ = np.array(rf); RU_ = np.array(ru)
nrm = np.cross(RV_[RF_[:, 1]] - RV_[RF_[:, 0]], RV_[RF_[:, 2]] - RV_[RF_[:, 0]]); RF_ = np.where((nrm[:, 1] < 0)[:, None], RF_[:, [0, 2, 1]], RF_)
chunked('BlendROAD', RV_, vnormals(RV_, RF_), RU_, RF_)
stats['ROAD'] = dict(tris=len(RF_)); log('road', stats['ROAD'])
for mname, mp in (("MarkerA", (0, 0, 0)), ("MarkerB", (500, 0, 0)), ("MarkerC", (0, 0, 500))):
    mv = np.array([[-1, 0, -1], [1, 0, -1], [1, 0, 1], [-1, 0, 1]], float) + np.array(mp, float)
    meshes.append((mname, mv, np.tile([0.0, 1.0, 0.0], (4, 1)), np.zeros((4, 2)), np.ones((4, 3)), np.array([[0, 2, 1], [0, 3, 2]])))
parts, cur, cb = [], [], 0
for mm in meshes:
    sz = len(mm[1]) * 48 + len(mm[5]) * 12
    if cb + sz > 11e6 and cur: parts.append(cur); cur, cb = [], 0
    cur.append(mm); cb += sz
parts.append(cur)
mk = [mm for mm in meshes if mm[0].startswith('Marker')]; allmeta = {}
for pi, pm in enumerate(parts):
    if not any(mm[0].startswith('Marker') for mm in pm): pm = pm + mk
    meta, nb = write_glb(f'{OUT}/simba_{BT}_p{pi + 1}.glb', pm, 'rrc-simba-blend'); allmeta.update(meta); log('part', pi + 1, len(pm), round(nb / 1e6, 2), 'MB')
json.dump({'meshes': allmeta, 'stats': stats, 'parts': len(parts)}, open(f'{OUT}/meta_{BT}.json', 'w'))
log('meshes', len(meshes), 'tris', sum(len(mm[5]) for mm in meshes))
