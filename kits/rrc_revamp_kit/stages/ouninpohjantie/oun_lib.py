
import numpy as np, os, math, json
K = r"C:\Users\cc\OneDrive\Documents\ROBLOXDEV\rrc_revamp_kit\stages\ouninpohjantie"
SPM = 3.0
def gauss1(a, sig):
    sig = max(sig, 0.5); r = int(sig*3)+1; k = np.exp(-0.5*(np.arange(-r, r+1)/sig)**2); k /= k.sum()
    pad = np.concatenate([np.full(r, a[0]), a, np.full(r, a[-1])]); return np.convolve(pad, k, mode="valid")
def sstep(x):
    x = np.clip(x, 0, 1); return x*x*(3-2*x)
def wrap(d): return (d+np.pi) % (2*np.pi) - np.pi
def stats(P, H, label=""):
    """P (n,2) plan joints in studs, H heights. Returns dict of Kaskisentie-style stats."""
    d = np.diff(P, axis=0); L = np.hypot(d[:,0], d[:,1]); pitch = np.degrees(np.arctan2(np.diff(H), L)); hd = np.arctan2(d[:,1], d[:,0])
    yaw = np.degrees(wrap(np.diff(hd))); dp = np.diff(pitch); tot = L.sum()
    ok = (L[:-1] < 200) & (L[1:] < 200); yaw_o = yaw[ok]; dp_o = dp[ok]
    q = lambda a, ps: [round(float(np.percentile(a, p)), 1) for p in ps]
    out = {"label": label, "len": round(float(tot)), "quads": len(L), "L p5,25,50,75,90,95": q(L, (5,25,50,75,90,95)),
           "|yaw| p25,50,75,90,95,99,max": q(np.abs(yaw_o), (25,50,75,90,95,99,100)), "|dpitch| p25,50,75,90,95,99,max": q(np.abs(dp_o), (25,50,75,90,95,99,100)),
           "|pitch| p50,75,90,95,max": q(np.abs(pitch), (50,75,90,95,100))}
    t = np.abs(yaw_o) > 3; v = np.abs(dp_o) > 1.5
    out["joint types turn,vert,both,none %"] = [round(float(x.mean()*100)) for x in (t & ~v, ~t & v, t & v, ~t & ~v)]
    edges = [1.5, 3, 4.5, 6, 8, 10, 13, 16]
    def hist(vals): 
        h = np.histogram(vals, bins=edges+[99])[0]; return {str(e): round(float(c/tot*10000), 2) for e, c in zip(edges, h)}
    out["crests per 10k studs by size"] = hist(-dp_o[dp_o < -1.5]); out["dips per 10k studs"] = hist(dp_o[dp_o > 1.5])
    big = np.where(ok & (dp <= -6))[0]
    if len(big):
        out["crest>=6: n/10k, ramp pitch p25,50,75, landing pitch p25,50,75, ramp len p50, landing len p50, land downhill %"] = [round(len(big)/tot*10000, 2), q(pitch[big], (25,50,75)), q(pitch[big+1], (25,50,75)), q(L[big], (50,)), q(L[big+1], (50,)), round(float((pitch[big+1] < -2).mean()*100))]
    # corner chains
    ch = []; cur = None
    for k in range(len(yaw)):
        if abs(yaw[k]) > 3:
            sg = np.sign(yaw[k])
            if cur and cur[0] == sg and cur[3] == k-1: cur[1] += 1; cur[2] += abs(yaw[k]); cur[3] = k
            else:
                if cur: ch.append(cur)
                cur = [sg, 1, abs(yaw[k]), k]
        
    if cur: ch.append(cur)
    n = np.array([c[1] for c in ch]); a = np.array([c[2] for c in ch]); sg = np.array([c[0] for c in ch])
    out["corners per 10k"] = round(len(ch)/tot*10000, 2); out["kinks/corner p25,50,75,90,max"] = q(n, (25,50,75,90,100)); out["corner angle p10,25,50,75,90,95,max"] = q(a, (10,25,50,75,90,95,100))
    out["alternation %"] = round(float((sg[1:] != sg[:-1]).mean()*100))
    out["corners>=100deg per 10k"] = round(float((a >= 100).sum()/tot*10000), 2)
    fl = (np.sign(pitch[1:]) != np.sign(pitch[:-1])).sum(); out["pitch flip every"] = round(float(tot/max(fl, 1)))
    out["elev range"] = [round(float(H.min())), round(float(H.max()))]
    return out
def kask():
    A = np.loadtxt(os.path.join(K, "kask_xsec.txt"), delimiter=",")
    P = np.stack([A[:,1], -A[:,3]], 1); H = A[:,2]; W = A[:,4]
    return P, H, W

def dense(KEX=1.5, PRE=150.0, POST=260.0, zones=()):
    G = np.load(os.path.join(K, "geo.npz")); xy = G["xy"]; xs = G["xs"]; ys = G["ys"]; Z = G["Z"]
    def dem(x, y):
        fx = np.clip((np.asarray(x)-xs[0])/30.0, 0, len(xs)-1.001); fy = np.clip((np.asarray(y)-ys[0])/30.0, 0, len(ys)-1.001)
        ix = fx.astype(int); iy = fy.astype(int); tx = fx-ix; ty = fy-iy
        return (Z[iy,ix]*(1-tx)+Z[iy,ix+1]*tx)*(1-ty)+(Z[iy+1,ix]*(1-tx)+Z[iy+1,ix+1]*tx)*ty
    u0 = xy[0]-xy[1]; u0 /= np.hypot(*u0); u1 = xy[-1]-xy[-2]; u1 /= np.hypot(*u1)
    xy2 = np.vstack([xy[0]+u0*PRE, xy, xy[-1]+u1*POST])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy2, axis=0).T))]); su = np.arange(0, s[-1], 4.0)
    Q = np.stack([np.interp(su, s, xy2[:,0]), np.interp(su, s, xy2[:,1])], 1)
    Q = np.stack([gauss1(Q[:,0], 1.6), gauss1(Q[:,1], 1.6)], 1); chm = su - PRE
    B = np.stack([gauss1(Q[:,0], 90/4), gauss1(Q[:,1], 90/4)], 1)
    kv = 1.0 + (KEX-1.0)*sstep((chm+40)/60.0)*sstep((chm[-1]-POST+60-chm)/80.0)
    for za, zb, zk in zones:
        zm = sstep((chm-za)/80.0)*sstep((zb-chm)/80.0); kv = kv*(1-zm) + zk*zm
    X = (B + kv[:,None]*(Q-B))*SPM
    X = np.stack([gauss1(X[:,0], 1.2), gauss1(X[:,1], 1.2)], 1)
    ds = np.hypot(*np.diff(X, axis=0).T); ss = np.concatenate([[0], np.cumsum(ds)])
    t = np.gradient(X, ss, axis=0); hd = np.unwrap(np.arctan2(t[:,1], t[:,0]))
    e = dem(Q[:,0], Q[:,1])
    return dict(X=X, ss=ss, hd=hd, chm=chm, Q=Q, e=e)
def design(KEX=1.5, seed=7, KMAX=24.0, VS=1.0, GMAX=0.07, zones=(), ramp=1.0, LSC=1.0, block=(6, 16)):
    rng = np.random.default_rng(seed)
    D = dense(KEX, zones=zones); X = D["X"]; ss = D["ss"]; hd = D["hd"]; chm = D["chm"]; e = D["e"]
    KP, KH, KW = kask(); kd = np.diff(KP, axis=0); KL = np.hypot(kd[:,0], kd[:,1]); kp = np.degrees(np.arctan2(np.diff(KH), KL))
    ks = np.concatenate([[0], np.cumsum(KL)]); ug = np.arange(0, ks[-1], 10.0); kt = gauss1(np.interp(ug, ks, KH), 30.0); ktj = np.interp(ks, ug, kt)
    kres = kp - np.degrees(np.arctan2(np.diff(ktj), KL))
    good = KL < 200
    # cumulative |turn| along dense line
    cum = np.concatenate([[0], np.cumsum(np.abs(np.diff(hd)))])
    js = [0.0]; res = []; src = []
    j = int(rng.integers(0, len(KL))); left = 0
    while js[-1] < ss[-1]-20:
        if left <= 0:
            j = int(rng.integers(0, len(KL)-block[1])); left = int(rng.integers(block[0], block[1]+1))
        while not good[j]: j = (j+1) % len(KL)
        L = float(KL[j])*LSC; r = float(kres[j]); src.append(j); j = (j+1) % len(KL); left -= 1
        s0 = js[-1]
        while L > 34:
            turn = np.degrees(np.interp(s0+L, ss, cum) - np.interp(s0, ss, cum))
            if turn <= KMAX: break
            L *= 0.86
        s1 = min(s0+L, ss[-1])
        if ss[-1]-s1 < 30: s1 = ss[-1]
        js.append(s1); res.append(r)
    js = np.array(js); res = np.array(res)*ramp
    P = np.stack([np.interp(js, ss, X[:,0]), np.interp(js, ss, X[:,1])], 1)
    L = np.hypot(*np.diff(P, axis=0).T); cs = np.concatenate([[0], np.cumsum(L)])
    # trend heights
    step = float(np.mean(np.diff(ss))); h = (gauss1(e, 150/4.0) - 90.0)*SPM*VS
    dsd = np.diff(ss)
    for _ in range(8):
        g = np.clip(np.gradient(h, ss), -GMAX, GMAX); h2 = h[0] + np.concatenate([[0], np.cumsum((g[:-1]+g[1:])*0.5*dsd)]); h = h2 + gauss1(h-h2, 1200/step)
    ht = np.interp(js, ss, h)
    R = np.concatenate([[0], np.cumsum(np.tan(np.radians(res))*L)])
    ug = np.arange(0, cs[-1]+10, 10.0); Rs = np.interp(cs, ug, gauss1(np.interp(ug, cs, R), 30.0))
    H = ht + R - Rs
    chj = np.interp(js, ss, chm)
    base = np.where(chj < 12650, 32.0, np.where(chj < 20200, 38.0, 33.0))
    nz = gauss1(rng.normal(0, 1, len(js)), 3.0)*6.0
    W = np.clip(gauss1(base, 2.0) + nz, 28.0, 44.0)
    return dict(P=P, H=H, W=W, js=js, chj=chj, D=D, src=np.array(src))
def selfclear(P, gap=6):
    gr = {}; mc = 1e9; where = None
    for i, p in enumerate(P): gr.setdefault((int(p[0]//150), int(p[1]//150)), []).append(i)
    for i, p in enumerate(P):
        cx, cy = int(p[0]//150), int(p[1]//150)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for jj in gr.get((cx+dx, cy+dy), ()):
                    if abs(i-jj) > gap:
                        d = math.hypot(p[0]-P[jj,0], p[1]-P[jj,1])
                        if d < mc: mc = d; where = (i, jj)
    return mc, where

def dense(KEX=1.5, PRE=150.0, POST=260.0, zones=(), sigB=90.0, sigS=0.0, kS=1.0):
    G = np.load(os.path.join(K, "geo.npz")); xy = G["xy"]; xs = G["xs"]; ys = G["ys"]; Z = G["Z"]
    def dem(x, y):
        fx = np.clip((np.asarray(x)-xs[0])/30.0, 0, len(xs)-1.001); fy = np.clip((np.asarray(y)-ys[0])/30.0, 0, len(ys)-1.001)
        ix = fx.astype(int); iy = fy.astype(int); tx = fx-ix; ty = fy-iy
        return (Z[iy,ix]*(1-tx)+Z[iy,ix+1]*tx)*(1-ty)+(Z[iy+1,ix]*(1-tx)+Z[iy+1,ix+1]*tx)*ty
    u0 = xy[0]-xy[1]; u0 /= np.hypot(*u0); u1 = xy[-1]-xy[-2]; u1 /= np.hypot(*u1)
    xy2 = np.vstack([xy[0]+u0*PRE, xy, xy[-1]+u1*POST])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy2, axis=0).T))]); su = np.arange(0, s[-1], 4.0)
    Q = np.stack([np.interp(su, s, xy2[:,0]), np.interp(su, s, xy2[:,1])], 1)
    Q = np.stack([gauss1(Q[:,0], 1.6), gauss1(Q[:,1], 1.6)], 1); chm = su - PRE
    B = np.stack([gauss1(Q[:,0], sigB/4), gauss1(Q[:,1], sigB/4)], 1)
    Qs = np.stack([gauss1(Q[:,0], sigS/4), gauss1(Q[:,1], sigS/4)], 1) if sigS > 0 else Q
    env = sstep((chm+40)/60.0)*sstep((chm[-1]-POST+60-chm)/80.0)
    kv = 1.0 + (KEX-1.0)*env; ks = 1.0 + (kS-1.0)*env
    for za, zb, zk in zones:
        zm = sstep((chm-za)/80.0)*sstep((zb-chm)/80.0); kv = kv*(1-zm) + zk*zm; ks = ks*(1-zm) + 1.0*zm
    X = (B + kv[:,None]*(Qs-B) + ks[:,None]*(Q-Qs))*SPM
    X = np.stack([gauss1(X[:,0], 1.2), gauss1(X[:,1], 1.2)], 1)
    ds = np.hypot(*np.diff(X, axis=0).T); ss = np.concatenate([[0], np.cumsum(ds)])
    t = np.gradient(X, ss, axis=0); hd = np.unwrap(np.arctan2(t[:,1], t[:,0]))
    e = dem(Q[:,0], Q[:,1])
    disp = np.hypot(*(X/SPM - Q).T)
    return dict(X=X, ss=ss, hd=hd, chm=chm, Q=Q, e=e, disp=disp)
def design(KEX=1.5, seed=7, KMAX=24.0, VS=1.0, GMAX=0.07, zones=(), ramp=1.0, LSC=1.0, block=(6, 16), KMIN=3.0, LMAX=200.0, **kw):
    rng = np.random.default_rng(seed)
    D = dense(KEX, zones=zones, **kw); X = D["X"]; ss = D["ss"]; hd = D["hd"]; chm = D["chm"]; e = D["e"]
    KP, KH, KW = kask(); kd = np.diff(KP, axis=0); KL = np.hypot(kd[:,0], kd[:,1]); kp = np.degrees(np.arctan2(np.diff(KH), KL))
    ks = np.concatenate([[0], np.cumsum(KL)]); ug = np.arange(0, ks[-1], 10.0); kt = gauss1(np.interp(ug, ks, KH), 30.0); ktj = np.interp(ks, ug, kt)
    kres = kp - np.degrees(np.arctan2(np.diff(ktj), KL))
    good = KL < 200
    cum = np.concatenate([[0], np.cumsum(np.abs(np.diff(hd)))])
    turn = lambda a, b: np.degrees(np.interp(b, ss, cum) - np.interp(a, ss, cum))
    js = [0.0]; res = []; src = []
    j = int(rng.integers(0, len(KL))); left = 0
    while js[-1] < ss[-1]-20:
        if left <= 0:
            j = int(rng.integers(0, len(KL)-block[1])); left = int(rng.integers(block[0], block[1]+1))
        while not good[j]: j = (j+1) % len(KL)
        L = float(KL[j])*LSC; r = float(kres[j]); src.append(j); j = (j+1) % len(KL); left -= 1
        s0 = js[-1]
        while L > 34 and turn(s0, s0+L) > KMAX: L *= 0.86
        L0 = L
        while L < min(LMAX, L0*1.7) and turn(s0, s0+L) < KMIN: L *= 1.1
        s1 = min(s0+L, ss[-1])
        if ss[-1]-s1 < 30: s1 = ss[-1]
        js.append(s1); res.append(r)
    js = np.array(js); res = np.array(res)*ramp
    P = np.stack([np.interp(js, ss, X[:,0]), np.interp(js, ss, X[:,1])], 1)
    L = np.hypot(*np.diff(P, axis=0).T); cs = np.concatenate([[0], np.cumsum(L)])
    step = float(np.mean(np.diff(ss))); h = (gauss1(e, 150/4.0) - 90.0)*SPM*VS
    dsd = np.diff(ss)
    for _ in range(8):
        g = np.clip(np.gradient(h, ss), -GMAX, GMAX); h2 = h[0] + np.concatenate([[0], np.cumsum((g[:-1]+g[1:])*0.5*dsd)]); h = h2 + gauss1(h-h2, 1200/step)
    ht = np.interp(js, ss, h)
    R = np.concatenate([[0], np.cumsum(np.tan(np.radians(res))*L)])
    ug = np.arange(0, cs[-1]+10, 10.0); Rs = np.interp(cs, ug, gauss1(np.interp(ug, cs, R), 30.0))
    H = ht + R - Rs
    chj = np.interp(js, ss, chm)
    base = np.where(chj < 12650, 32.0, np.where(chj < 20200, 38.0, 33.0))
    nz = gauss1(rng.normal(0, 1, len(js)), 3.0)*6.0
    W = np.clip(gauss1(base, 2.0) + nz, 28.0, 44.0)
    return dict(P=P, H=H, W=W, js=js, chj=chj, D=D, src=np.array(src), ht=ht)

ZONES = [(12877-220, 12877+220, 1.0), (23324-260, 23324+260, 1.0), (24388-220, 24388+220, 1.0), (32085-170, 32085+170, 1.0), (5820, 6260, 1.0)]
FILLET = [(12877, 9.0), (23324, 10.0), (24388, 9.0)]
FORCED = [(6045.0, 2, [(90, 2.0), (80, 6.5), (95, -7.5), (105, -4.5), (90, -0.5)]),            # yellow house jump: crest after 2 quads
          (12300.0, 1, [(70, 1.5), (80, -7.0), (70, 1.0), (85, -7.5), (70, 0.5), (85, -7.0), (90, -1.0)])]   # the steps before Mutanen
def dense(KEX=2.0, PRE=150.0, POST=260.0, zones=ZONES, sigB=200.0, sigS=25.0, kS=0.7, fillet=FILLET):
    G = np.load(os.path.join(K, "geo.npz")); xy = G["xy"]; xs = G["xs"]; ys = G["ys"]; Z = G["Z"]
    def dem(x, y):
        fx = np.clip((np.asarray(x)-xs[0])/30.0, 0, len(xs)-1.001); fy = np.clip((np.asarray(y)-ys[0])/30.0, 0, len(ys)-1.001)
        ix = fx.astype(int); iy = fy.astype(int); tx = fx-ix; ty = fy-iy
        return (Z[iy,ix]*(1-tx)+Z[iy,ix+1]*tx)*(1-ty)+(Z[iy+1,ix]*(1-tx)+Z[iy+1,ix+1]*tx)*ty
    u0 = xy[0]-xy[1]; u0 /= np.hypot(*u0); u1 = xy[-1]-xy[-2]; u1 /= np.hypot(*u1)
    xy2 = np.vstack([xy[0]+u0*PRE, xy, xy[-1]+u1*POST])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy2, axis=0).T))]); su = np.arange(0, s[-1], 4.0)
    Q = np.stack([np.interp(su, s, xy2[:,0]), np.interp(su, s, xy2[:,1])], 1)
    Q = np.stack([gauss1(Q[:,0], 1.6), gauss1(Q[:,1], 1.6)], 1); chm = su - PRE
    B = np.stack([gauss1(Q[:,0], sigB/4), gauss1(Q[:,1], sigB/4)], 1)
    Qs = np.stack([gauss1(Q[:,0], sigS/4), gauss1(Q[:,1], sigS/4)], 1) if sigS > 0 else Q
    env = sstep((chm+40)/60.0)*sstep((chm[-1]-POST+60-chm)/80.0)
    kv = 1.0 + (KEX-1.0)*env; ks = 1.0 + (kS-1.0)*env
    for za, zb, zk in zones:
        zm = sstep((chm-za)/80.0)*sstep((zb-chm)/80.0); kv = kv*(1-zm) + zk*zm; ks = ks*(1-zm) + 1.0*zm
    Xm = B + kv[:,None]*(Qs-B) + ks[:,None]*(Q-Qs)
    for fc, sg in fillet:
        w = np.exp(-0.5*((chm-fc)/30.0)**2)[:,None]
        Xf = np.stack([gauss1(Xm[:,0], sg/4), gauss1(Xm[:,1], sg/4)], 1); Xm = Xm*(1-w) + Xf*w
    X = Xm*SPM
    X = np.stack([gauss1(X[:,0], 1.2), gauss1(X[:,1], 1.2)], 1)
    ds = np.hypot(*np.diff(X, axis=0).T); ss = np.concatenate([[0], np.cumsum(ds)])
    t = np.gradient(X, ss, axis=0); hd = np.unwrap(np.arctan2(t[:,1], t[:,0]))
    e = dem(Q[:,0], Q[:,1])
    disp = np.hypot(*(X/SPM - Q).T)
    return dict(X=X, ss=ss, hd=hd, chm=chm, Q=Q, e=e, disp=disp, end_ch=float(s[-1]-PRE-POST))
def design(seed=7, KMAX=24.0, VS=1.0, GMAX=0.07, block=(6, 16), KMIN=3.0, LMAX=200.0, forced=FORCED, **kw):
    rng = np.random.default_rng(seed)
    D = dense(**kw); X = D["X"]; ss = D["ss"]; hd = D["hd"]; chm = D["chm"]; e = D["e"]
    KP, KH, KW = kask(); kd = np.diff(KP, axis=0); KL = np.hypot(kd[:,0], kd[:,1]); kp = np.degrees(np.arctan2(np.diff(KH), KL))
    ks = np.concatenate([[0], np.cumsum(KL)]); ug = np.arange(0, ks[-1], 10.0); kt = gauss1(np.interp(ug, ks, KH), 30.0); ktj = np.interp(ks, ug, kt)
    kres = kp - np.degrees(np.arctan2(np.diff(ktj), KL))
    good = KL < 200
    cum = np.concatenate([[0], np.cumsum(np.abs(np.diff(hd)))])
    turn = lambda a, b: np.degrees(np.interp(b, ss, cum) - np.interp(a, ss, cum))
    s_of = lambda c: float(np.interp(c, chm, ss))
    fq = sorted([(s_of(c) - sum(q[0] for q in seq[:n]), seq) for c, n, seq in forced]); fi = 0
    js = [0.0]; res = []; lock = []
    j = int(rng.integers(0, len(KL))); left = 0
    while js[-1] < ss[-1]-20:
        s0 = js[-1]
        if fi < len(fq) and s0 >= fq[fi][0]-40:
            if abs(s0-fq[fi][0]) > 1.0 and len(js) > 1: js[-1] = fq[fi][0]; s0 = js[-1]
            for Lq, rq in fq[fi][1]: js.append(js[-1]+Lq); res.append(rq); lock.append(True)
            fi += 1; continue
        if left <= 0:
            j = int(rng.integers(0, len(KL)-block[1])); left = int(rng.integers(block[0], block[1]+1))
        while not good[j]: j = (j+1) % len(KL)
        L = float(KL[j]); r = float(kres[j]); j = (j+1) % len(KL); left -= 1
        while L > 27 and turn(s0, s0+L) > KMAX: L *= 0.86
        L0 = L
        while L < min(LMAX, L0*1.7) and turn(s0, s0+L) < KMIN: L *= 1.1
        s1 = min(s0+L, ss[-1])
        if fi < len(fq) and s1 > fq[fi][0]-40: s1 = fq[fi][0]
        if ss[-1]-s1 < 30: s1 = ss[-1]
        js.append(s1); res.append(r); lock.append(False)
    js = np.array(js); res = np.array(res); lock = np.array(lock)
    P = np.stack([np.interp(js, ss, X[:,0]), np.interp(js, ss, X[:,1])], 1)
    d = np.diff(P, axis=0); L = np.hypot(d[:,0], d[:,1]); cs = np.concatenate([[0], np.cumsum(L)])
    yaw = np.abs(np.degrees(wrap(np.diff(np.arctan2(d[:,1], d[:,0])))))
    ymax = np.maximum(np.concatenate([[0], yaw]), np.concatenate([yaw, [0]]))
    chj = np.interp(js, ss, chm); chq = 0.5*(chj[:-1]+chj[1:])
    damp = np.clip(1.0 - (ymax-20.0)/20.0, 0.25, 1.0)
    damp *= np.where((chq < 60) | (chq > D["end_ch"]-40), 0.2, 1.0)
    res = np.where(lock, res, res*damp)
    # no big crest on a turning joint: soften
    for it in range(3):
        dp = np.diff(res)
        for k in np.where((dp < -8.0) & (yaw > 15.0))[0]:
            if not lock[k]: res[k] *= 0.6
            if not lock[k+1]: res[k+1] *= 0.6
    # landing safety: a crest of 9 deg+ needs a near-straight 260 studs after it; nothing over 16 deg unless forced
    for it in range(4):
        dp = np.diff(res)
        for k in np.where(dp < -9.0)[0]:
            m = (cs[1:-1] > cs[k+1]+1) & (cs[1:-1] <= cs[k+1]+260); tn = float(yaw[m].sum()) if m.any() else 0.0
            f = 1.0
            if tn > 40.0: f = min(f, 6.0/abs(dp[k]))
            if dp[k] < -16.0: f = min(f, 16.0/abs(dp[k]))
            if f < 1.0 and not (lock[k] or lock[k+1]):
                mid = 0.5*(res[k]+res[k+1]); res[k] = mid+(res[k]-mid)*f; res[k+1] = mid+(res[k+1]-mid)*f
    step = float(np.mean(np.diff(ss))); h = (gauss1(e, 150/4.0) - 90.0)*SPM*VS
    dsd = np.diff(ss)
    for _ in range(8):
        g = np.clip(np.gradient(h, ss), -GMAX, GMAX); h2 = h[0] + np.concatenate([[0], np.cumsum((g[:-1]+g[1:])*0.5*dsd)]); h = h2 + gauss1(h-h2, 1200/step)
    ht = np.interp(js, ss, h)
    R = np.concatenate([[0], np.cumsum(np.tan(np.radians(res))*L)])
    ug = np.arange(0, cs[-1]+10, 10.0); Rs = np.interp(cs, ug, gauss1(np.interp(ug, cs, R), 30.0))
    H = ht + R - Rs
    base = np.where(chj < 12650, 32.0, np.where(chj < 22600, 38.0, 33.0))
    nz = gauss1(rng.normal(0, 1, len(js)), 3.0)*6.0
    W = np.clip(gauss1(base, 2.0) + nz, 28.0, 44.0)
    return dict(P=P, H=H, W=W, js=js, chj=chj, D=D, ht=ht, lock=lock)

FILLET2 = [(12877, 14.0), (23324, 16.0), (24388, 13.0), (32071, 8.0), (32096, 8.0)]
def final_route(seed=7):
    d = design(seed=seed, fillet=FILLET2, forced=FORCED2); P = d["P"]; H = d["H"]; W = d["W"]; D = d["D"]; js = d["js"]; chj = d["chj"]
    _v1 = os.path.join(K, "route_v1.npz")
    if os.path.exists(_v1):   # keep the v1 widths (the width noise is drawn per joint, so adding joints would reshuffle it)
        _o = np.load(_v1); W = np.interp(chj, _o["chj"], _o["W"])
    n = len(P); dv = np.diff(P, axis=0); L = np.hypot(dv[:,0], dv[:,1]); t = dv/L[:,None]
    tj = np.vstack([t[0], t[:-1]+t[1:], t[-1]]); tj /= np.hypot(tj[:,0], tj[:,1])[:,None]
    rj = np.stack([tj[:,1], -tj[:,0]], 1)                         # right of travel
    cosh = np.concatenate([[1.0], np.einsum("ij,ij->i", t[:-1], tj[1:-1]), [1.0]]); mit = 1.0/np.maximum(cosh, 0.5)
    EL = P - rj*(W*0.5*mit)[:,None]; ER = P + rj*(W*0.5*mit)[:,None]
    # stations: subdivide each quad ~30 studs
    SC = []; SH = []; SW = []; SL = []; SR = []; Ss = []; Sq = []; Sj = []; acc = 0.0
    for k in range(n-1):
        m = max(1, int(round(L[k]/30.0)))
        for a in range(m):
            u = a/m
            SC.append(P[k]*(1-u)+P[k+1]*u); SH.append(H[k]*(1-u)+H[k+1]*u); SW.append(W[k]*(1-u)+W[k+1]*u)
            SL.append(EL[k]*(1-u)+EL[k+1]*u); SR.append(ER[k]*(1-u)+ER[k+1]*u); Ss.append(acc+L[k]*u); Sq.append(js[k]*(1-u)+js[k+1]*u); Sj.append(a == 0)
        acc += L[k]
    SC.append(P[-1]); SH.append(H[-1]); SW.append(W[-1]); SL.append(EL[-1]); SR.append(ER[-1]); Ss.append(acc); Sq.append(js[-1]); Sj.append(True)
    SC = np.array(SC); SH = np.array(SH); SW = np.array(SW); SL = np.array(SL); SR = np.array(SR); Ss = np.array(Ss); Sq = np.array(Sq); Sj = np.array(Sj)
    Sch = np.interp(Sq, D["ss"], D["chm"]); SQ = np.stack([np.interp(Sq, D["ss"], D["Q"][:,0]), np.interp(Sq, D["ss"], D["Q"][:,1])], 1)
    Se = np.interp(Sq, D["ss"], gauss1(D["e"], 150/4.0))
    # dense 4-stud rows
    sd = np.arange(0, Ss[-1], 4.0); ip = lambda A: np.interp(sd, Ss, A)
    Xd = np.stack([ip(SC[:,0]), ip(SC[:,1])], 1); hd_ = ip(SH); wd = ip(SW); Ld = np.stack([ip(SL[:,0]), ip(SL[:,1])], 1); Rd = np.stack([ip(SR[:,0]), ip(SR[:,1])], 1)
    rd = Rd-Ld; wtrue = np.hypot(rd[:,0], rd[:,1]); rd /= wtrue[:,None]; chd = ip(Sch); Qd = np.stack([ip(SQ[:,0]), ip(SQ[:,1])], 1); ed = ip(Se)
    td = ip(np.interp(Sq, js, d["ht"]))
    start_s = float(np.interp(12.0, Sch, Ss)); fin_s = float(np.interp(D["end_ch"]-25.0, Sch, Ss))
    np.savez(os.path.join(K, "route.npz"), P=P, H=H, W=W, EL=EL, ER=ER, chj=chj, SC=SC, SH=SH, SW=SW, SL=SL, SR=SR, Ss=Ss, Sj=Sj, Sch=Sch, SQ=SQ, Se=Se, Xd=Xd, hd=hd_, wd=wtrue, Ld=Ld, Rd=Rd, rd=rd, chd=chd, Qd=Qd, ed=ed, td=td, sd=sd, start_s=start_s, fin_s=fin_s, end_ch=D["end_ch"])
    open(os.path.join(K, "ex_route.txt"), "w").write("\n".join("%.2f,%.3f,%.2f,%.2f,%.4f,%.4f,%.1f" % (Xd[i,0], hd_[i], -Xd[i,1], wtrue[i], rd[i,0], -rd[i,1], chd[i]) for i in range(len(sd))))
    open(os.path.join(K, "joints.txt"), "w").write("\n".join("%.2f,%.3f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.1f" % (P[i,0], H[i], -P[i,1], W[i], EL[i,0], -EL[i,1], ER[i,0], -ER[i,1], chj[i]) for i in range(n)))
    st = stats(P, H, "ouninpohjantie")
    # inner-edge fold check
    fold = int((np.einsum("ij,ij->i", np.diff(EL, axis=0), dv) <= 0).sum() + (np.einsum("ij,ij->i", np.diff(ER, axis=0), dv) <= 0).sum())
    return dict(joints=n, stations=len(SC), dense=len(sd), length=round(float(Ss[-1])), start_s=round(start_s), fin_s=round(fin_s), stage_studs=round(fin_s-start_s), folds=fold, extent=[float(P[:,0].min()), float(P[:,0].max()), float(P[:,1].min()), float(P[:,1].max())], H=[float(H.min()), float(H.max())], selfclear=round(selfclear(P)[0]), stats=st)

import pickle, sys
def _kd(Xd):
    from mathutils import kdtree
    kd = kdtree.KDTree(len(Xd))
    for i in range(len(Xd)): kd.insert((float(Xd[i,0]), float(Xd[i,1]), 0.0), i)
    kd.balance(); return kd
def sides(reach_m=150.0):
    R = np.load(os.path.join(K, "route.npz")); Xd = R["Xd"]; Qd = R["Qd"]; wd = R["wd"]; chd = R["chd"]; hd_ = R["hd"]; end_ch = float(R["end_ch"])
    OS = pickle.load(open(os.path.join(K, "osm.pkl"), "rb")); HW = OS["HW"]
    qk = _kd(Qd)
    WID = {"track": 14.0, "service": 13.0, "unclassified": 24.0, "tertiary": 26.0, "secondary": 30.0, "residential": 20.0, "trunk": 34.0}
    out = []
    for g, kind, name, surf in HW:
        if kind not in WID or len(g) < 2: continue
        # densify way to 5 m
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(g, axis=0).T))])
        if s[-1] < 12: continue
        su = np.arange(0, s[-1]+0.01, 5.0); w = np.stack([np.interp(su, s, g[:,0]), np.interp(su, s, g[:,1])], 1)
        dd = np.empty(len(w)); ii = np.empty(len(w), int)
        for k, p in enumerate(w): _, i, d = qk.find((p[0], p[1], 0.0)); dd[k] = d; ii[k] = i
        on = dd < 7.0
        if not on.any() or on.all(): continue
        k = 0
        while k < len(w):
            if not on[k]:
                a = k
                while k < len(w) and not on[k]: k += 1
                b = k  # run [a,b) off-route
                for (anchor, rng) in ((a-1, range(a, b)), (b, range(b-1, a-1, -1))):
                    if 0 <= anchor < len(w) and on[anchor]:
                        idx = [anchor] + list(rng); pts = w[idx]
                        ds = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]); pts = pts[ds <= reach_m]
                        if len(pts) < 4: continue
                        # must actually leave the road: last point at least 25 m from route
                        if dd[idx[len(pts)-1]] < 25.0: continue
                        iq = int(ii[anchor]); c = float(chd[iq])
                        if c < 5 or c > end_ch-5: continue
                        t = Qd[min(iq+2, len(Qd)-1)]-Qd[max(iq-2, 0)]; v = pts[min(4, len(pts)-1)]-pts[0]
                        side = "L" if t[0]*v[1]-t[1]*v[0] > 0 else "R"
                        ang = math.degrees(math.atan2(t[0]*v[1]-t[1]*v[0], t[0]*v[0]+t[1]*v[1]))
                        gxy = Xd[iq] + (pts - Qd[iq])*SPM
                        out.append(dict(iq=iq, ch=round(c, 1), side=side, ang=round(ang), kind=kind, name=name, w=WID[kind], xy=[[round(float(x), 2), round(float(y), 2)] for x, y in gxy], real=[[round(float(x), 2), round(float(y), 2)] for x, y in pts]))
            else: k += 1
    # dedupe: same side within 12 m chain keep the wider/longer
    out.sort(key=lambda d: d["ch"]); keep = []
    for sd in out:
        if keep and abs(keep[-1]["ch"]-sd["ch"]) < 12 and keep[-1]["side"] == sd["side"]:
            if sd["w"] > keep[-1]["w"] or len(sd["xy"]) > len(keep[-1]["xy"]): keep[-1] = sd
        else: keep.append(sd)
    json.dump(keep, open(os.path.join(K, "side.json"), "w"))
    return keep

PYLIB = r"C:\Users\cc\OneDrive\Documents\ROBLOXDEV\pylib"
def _demf():
    G = np.load(os.path.join(K, "geo.npz")); xs = G["xs"]; ys = G["ys"]; Z = G["Z"]
    Z = np.apply_along_axis(gauss1, 0, np.apply_along_axis(gauss1, 1, Z, 1.6), 1.6)
    def dem(x, y):
        fx = np.clip((np.asarray(x)-xs[0])/30.0, 0, len(xs)-1.001); fy = np.clip((np.asarray(y)-ys[0])/30.0, 0, len(ys)-1.001)
        ix = fx.astype(int); iy = fy.astype(int); tx = fx-ix; ty = fy-iy
        return (Z[iy,ix]*(1-tx)+Z[iy,ix+1]*tx)*(1-ty)+(Z[iy+1,ix]*(1-tx)+Z[iy+1,ix+1]*tx)*ty
    return dem
def mesh(band=420.0, G=40.0, VS=1.0, log=None, col=False):
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    if PYLIB not in sys.path: sys.path.append(PYLIB)
    import shapely
    from shapely.geometry import Polygon, Point
    from shapely.strtree import STRtree
    log = log if log is not None else []
    R = np.load(os.path.join(K, "route.npz")); Xd = R["Xd"]; hd_ = R["hd"]; wd = R["wd"]; rd = R["rd"]; chd = R["chd"]; Qd = R["Qd"]; ed = R["ed"]
    SC = R["SC"]; SH = R["SH"]; SL = R["SL"]; SR = R["SR"]; SW = R["SW"]; Ss = R["Ss"]; end_ch = float(R["end_ch"])
    if col:
        Sj = R["Sj"]; keep = Sj.copy(); last = 0
        for k in range(len(SC)):
            if keep[k]: last = k
            elif Ss[k]-Ss[last] > 95: keep[k] = True; last = k
        SC = SC[keep]; SH = SH[keep]; SL = SL[keep]; SR = SR[keep]; SW = SW[keep]; Ss = Ss[keep]; band = 150.0
    dem = _demf(); kd = _kd(Xd); N = len(Xd); ns_ = len(SC)
    verts = []; faces = []; vh = []
    for k in range(ns_): verts.append(tuple(SL[k])); verts.append(tuple(SR[k])); vh += [SH[k], SH[k]]
    for k in range(ns_-1): faces.append([2*k, 2*k+2, 2*k+3, 2*k+1])
    nroad = len(verts)
    road_polys = [Polygon([SL[k], SL[k+1], SR[k+1], SR[k]]) for k in range(ns_-1)]; rtree = STRtree(road_polys)
    sides_ = json.load(open(os.path.join(K, "side.json"))); SP = []; SPh = []; SPw = []; side_polys = []
    for sd in sides_:
        Sx = np.array(sd["xy"], float); iq = int(sd["iq"]); w2 = sd["w"]
        dS = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(Sx, axis=0).T))])
        nn = np.array([kd.find((p[0], p[1], 0.0))[1] for p in Sx]); realS = Qd[nn] + (Sx - Xd[nn])/SPM
        baseS = R["td"][nn] + (dem(realS[:,0], realS[:,1]) - ed[nn])*SPM*VS
        hs = np.empty(len(Sx)); hs[0] = hd_[iq]
        for k in range(1, len(Sx)):
            st = dS[k]-dS[k-1]; tgt = baseS[k] if dS[k] > 40 else hd_[iq] + (baseS[k]-hd_[iq])*dS[k]/40.0
            hs[k] = hs[k-1] + np.clip(tgt-hs[k-1], -0.07*st, 0.07*st)
        hs = gauss1(hs, 2.0); hs[0] = hd_[iq]; sd["h"] = [round(float(v), 3) for v in hs]
        tS = np.gradient(Sx, axis=0); tS /= np.maximum(np.hypot(*tS.T), 1e-9)[:,None]; nS = np.stack([-tS[:,1], tS[:,0]], 1)
        b = len(verts)
        for k in range(len(Sx)): verts.append(tuple(Sx[k]-nS[k]*w2/2)); verts.append(tuple(Sx[k]+nS[k]*w2/2)); vh += [None, None]
        for k in range(len(Sx)-1):
            faces.append([b+2*k, b+2*k+1, b+2*k+3, b+2*k+2]); side_polys.append(Polygon([Sx[k]-nS[k]*w2/2, Sx[k]+nS[k]*w2/2, Sx[k+1]+nS[k+1]*w2/2, Sx[k+1]-nS[k+1]*w2/2]))
        for t in np.arange(0, dS[-1], 2.0): SP.append((np.interp(t, dS, Sx[:,0]), np.interp(t, dS, Sx[:,1]))); SPh.append(np.interp(t, dS, hs)); SPw.append(w2)
        for off in (3.0, 9.0, 22.0):
            for k in range(0, len(Sx), 2):
                for sg in (-1, 1):
                    p = Sx[k] + sg*nS[k]*(w2/2+off); co, j, dist = kd.find((p[0], p[1], 0.0))
                    if dist > wd[j]/2 + 6: verts.append((p[0], p[1])); vh.append(None)
    if not col: json.dump(sides_, open(os.path.join(K, "side.json"), "w"))
    stree = STRtree(side_polys) if side_polys else None
    # rings from stations
    tS_ = SR - SL; tS_ /= np.hypot(tS_[:,0], tS_[:,1])[:,None]
    kmap = np.arange(ns_)   # ring parity follows the v1 station numbering, so an edit in one place does not reshuffle the rings everywhere
    _v1 = os.path.join(K, "route_v1.npz")
    if os.path.exists(_v1) and not col:
        _o = np.load(_v1)["SC"]; _d = {(round(float(x), 1), round(float(y), 1)): i for i, (x, y) in enumerate(_o)}
        kmap = np.array([_d.get((round(float(x), 1), round(float(y), 1)), k) for k, (x, y) in enumerate(SC)])
    for off, stepi in (((1.5, 1), (4.5, 1), (8.0, 1), (14.0, 1), (26.0, 2), (50.0, 2), (90.0, 2), (140.0, 2)) if col else ((1.5, 1), (4.5, 1), (8.0, 1), (13.0, 2), (22.0, 2), (40.0, 4), (70.0, 4), (110.0, 4))):
        for k in range(0, ns_):
            if kmap[k] % stepi: continue
            for sgn, E in ((-1, SL), (1, SR)):
                p = E[k] + sgn*tS_[k]*off; co, j, dist = kd.find((p[0], p[1], 0.0))
                if dist >= wd[j]/2 + off*0.8: verts.append((p[0], p[1])); vh.append(None)
    x0, x1 = Xd[:,0].min()-band-20, Xd[:,0].max()+band+20; y0, y1 = Xd[:,1].min()-band-20, Xd[:,1].max()+band+20
    for gxx in (np.arange(x0, x1, G) if not col else []):
        for gyy in np.arange(y0, y1, G):
            co, j, dist = kd.find((gxx, gyy, 0.0))
            if wd[j]/2 + 125 < dist < band: verts.append((gxx + ((gyy//G) % 2)*G/2, gyy)); vh.append(None)
    log.append("verts in %d (road %d)" % (len(verts), nroad))
    res = delaunay_2d_cdt([Vector(v) for v in verts], [], faces, 0, 0.01, True)
    V = np.array([tuple(v) for v in res[0]]); T = np.array([list(f) for f in res[2] if len(f) == 3], int); orig = res[3]
    log.append("cdt out verts %d tris %d" % (len(V), len(T)))
    _e = np.stack([np.hypot(*(V[T[:,a]]-V[T[:,b]]).T) for a, b in ((0,1),(1,2),(2,0))], 1).max(axis=1)
    C = V[T].mean(axis=1)
    # triangle class by centroid
    cp = shapely.points(C)
    inroad = np.zeros(len(T), bool); q = rtree.query(cp, predicate="intersects"); inroad[q[0]] = True
    inside = np.zeros(len(T), bool)
    if stree is not None: q = stree.query(cp, predicate="intersects"); inside[q[0]] = True
    T = T[(_e <= (700.0 if col else max(180.0, G*2.6))) | inroad]; keepm = None
    C = V[T].mean(axis=1); cp = shapely.points(C)
    inroad = np.zeros(len(T), bool); q = rtree.query(cp, predicate="intersects"); inroad[q[0]] = True
    inside = np.zeros(len(T), bool)
    if stree is not None: q = stree.query(cp, predicate="intersects"); inside[q[0]] = True
    inside &= ~inroad
    nearest = np.zeros(len(V), int); dc = np.zeros(len(V))
    for vi in range(len(V)): co, j, dist = kd.find((V[vi,0], V[vi,1], 0.0)); nearest[vi] = j; dc[vi] = dist
    vm = dc - wd[nearest]/2; de = np.maximum(vm, 0); fade = 1.0 - sstep((de-60.0)/250.0)
    disp = Xd[nearest]/SPM - Qd[nearest]; real = V/SPM - disp*fade[:,None]
    td = R["td"]; corr = td[nearest] - (ed[nearest]-90.0)*SPM*VS
    base = (dem(real[:,0], real[:,1]) - 90.0)*SPM*VS + corr*fade
    hr = hd_[nearest] - 0.3
    base = np.where(de < 90, np.clip(base, hr - 0.45*de - 2.0, hr + 0.45*de + 2.0), base)
    up = base >= hr
    t = np.where(up, sstep((de-6)/34.0), sstep((de-10)/48.0)); g = hr + (base-hr)*t
    chv = chd[nearest]
    vside = np.full(len(V), 1e9); Hh = g.copy()
    if SP:
        SPa = np.array(SP); SPh = np.array(SPh); SPw = np.array(SPw); skd = _kd(SPa)
        for vi in range(len(V)):
            co, j2, d2 = skd.find((V[vi,0], V[vi,1], 0.0)); e2 = d2 - SPw[j2]/2; vside[vi] = e2
            if e2 <= 0.05: Hh[vi] = SPh[j2] - 0.06
            elif e2 < 40: wgt = 1 - sstep((e2-2)/30.0); Hh[vi] = Hh[vi]*(1-wgt) + (SPh[j2]-0.3)*wgt
    dd = 0.6 + 0.8*(0.5 + 0.5*np.sin(chv/97.0)*np.cos(chv/41.0))
    ditch = dd*np.exp(-((vm-4.5)/2.2)**2)*sstep(vm/1.2)*sstep((vside-3.0)/10.0)*sstep((chv-40)/30.0)*sstep((end_ch-40-chv)/30.0)
    Hh = Hh - np.where(vm > 0.05, ditch, 0.0)
    # exact heights for road verts (by origin id) and for verts inside the road strip
    onroad = np.zeros(len(V), bool)
    for vi, o in enumerate(orig):
        for a in o:
            if a < nroad: Hh[vi] = vh[a]; onroad[vi] = True; break
    # other verts on/inside the road (side road crossing points): project on the station strip
    vp = shapely.points(V[~onroad]); q = rtree.query(vp, predicate="intersects"); idxs = np.flatnonzero(~onroad)
    for a, k in zip(q[0], q[1]):
        vi = idxs[a]; c0 = SC[k]; c1 = SC[k+1]; dvv = c1-c0; u = float(np.clip(((V[vi]-c0) @ dvv)/max(dvv @ dvv, 1e-9), 0, 1)); Hh[vi] = SH[k]*(1-u)+SH[k+1]*u; onroad[vi] = True
    # water
    OS = pickle.load(open(os.path.join(K, "osm.pkl"), "rb")); wpol = []
    for gq in OS["WAT"]:
        if len(gq) >= 4:
            try:
                p = Polygon(gq)
                if p.is_valid and p.area > 400: wpol.append(p)
            except Exception: pass
    inwater = np.zeros(len(V), bool); wl = np.zeros(len(V))
    if wpol:
        wt = STRtree(wpol); rp = shapely.points(real); q = wt.query(rp, predicate="intersects")
        lev = {}
        for a, k in zip(q[0], q[1]):
            if vm[a] < 60 or vside[a] < 12: continue
            if k not in lev:
                xs_, ys_ = wpol[k].exterior.xy; lev[k] = float(np.percentile(dem(np.array(xs_), np.array(ys_)), 20)) - 0.4
            inwater[a] = True; wl[a] = td[nearest[a]] + (lev[k] - ed[nearest[a]])*SPM*VS
        Hh[inwater] = wl[inwater]
    # fields / yards from OSM landuse (real coords)
    fpol = []
    for gq, lu in OS["LU"]:
        if lu in ("farmland", "meadow", "grass", "farmyard", "residential") and len(gq) >= 4:
            try:
                p = Polygon(gq)
                if p.is_valid: fpol.append(p)
            except Exception: pass
    cls = np.ones(len(T), np.int8)
    rc = Qd[np.array([kd.find((c[0], c[1], 0.0))[1] for c in C])]; cn = np.array([kd.find((c[0], c[1], 0.0))[1] for c in C]); creal = Qd[cn] + (C - Xd[cn])/SPM
    cdist = np.hypot(*(C - Xd[cn]).T) - wd[cn]/2
    if fpol:
        ft = STRtree(fpol); q = ft.query(shapely.points(creal), predicate="intersects"); cls[q[0]] = 3
    cls[(cdist < 9.0)] = 2
    cls[inwater[T].all(axis=1)] = 5
    cls[inside] = 4; cls[inroad] = 0
    if col:
        selc = (cls >= 1) & (cdist < 150.0)
        Hh = np.where(inwater, Hh - 2.5, Hh)
        with open(os.path.join(K, "tri_col.txt"), "w") as f:
            for tri in T[selc]: f.write(",".join("%.2f,%.2f,%.2f" % (V[i,0], Hh[i], -V[i,1]) for i in tri) + "\n")
        out = {"col_tris": int(selc.sum()), "stations": int(ns_)}; log.append("DONE " + json.dumps(out)); return out
    np.savez(os.path.join(K, "mesh.npz"), V=V, H=Hh, T=T, cls=cls, cd=cdist, vm=vm, onroad=onroad)
    with open(os.path.join(K, "tri_road.txt"), "w") as f:
        for tri in T[cls == 0]: f.write(",".join("%.3f,%.3f,%.3f" % (V[i,0], Hh[i], -V[i,1]) for i in tri) + "\n")
    with open(os.path.join(K, "tri_ground.txt"), "w") as f:
        for tri in T[((cls >= 1) & (cls != 5) & (cdist < 60.0)) | (cls == 4)]: f.write(",".join("%.2f,%.2f,%.2f" % (V[i,0], Hh[i], -V[i,1]) for i in tri) + "\n")
    out = {"verts": len(V), "tris": len(T), "by_class(road,forest,verge,field,side,water)": [int((cls == k).sum()) for k in range(6)], "ground_hit_tris": int((((cls >= 1) & (cls != 5) & (cdist < 60.0)) | (cls == 4)).sum()), "H": [float(Hh.min()), float(Hh.max())], "water_polys": len(wpol), "field_polys": len(fpol)}
    log.append("DONE " + json.dumps(out)); return out

def render(pos, look, name, res=(960, 600), lens=24, ortho=None, engine="BLENDER_WORKBENCH", prefix="OUN_"):
    import bpy
    from mathutils import Vector
    sc = bpy.context.scene
    cam = bpy.data.objects.get("OUN_cam")
    if not cam:
        cam = bpy.data.objects.new("OUN_cam", bpy.data.cameras.new("OUN_cam")); sc.collection.objects.link(cam)
    cam.location = Vector(pos); d = Vector(look) - Vector(pos); cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start = 1.0; cam.data.clip_end = 200000.0
    if ortho: cam.data.type = "ORTHO"; cam.data.ortho_scale = ortho
    else: cam.data.type = "PERSP"; cam.data.lens = lens
    sc.camera = cam; sc.render.engine = engine; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 82
    if engine == "BLENDER_WORKBENCH":
        sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"; sc.display.shading.show_backface_culling = True; sc.display.shading.show_cavity = True
    hid = []
    for o in bpy.data.objects:
        if not o.name.startswith(prefix) and not o.hide_render: o.hide_render = True; hid.append(o)
    os.makedirs(os.path.join(K, "cmp"), exist_ok=True)
    fp = os.path.join(K, "cmp", name + ".jpg"); sc.render.filepath = fp
    bpy.ops.render.render(write_still=True)
    for o in hid: o.hide_render = False
    return fp
def preview():
    import bpy
    M = np.load(os.path.join(K, "mesh.npz")); V = M["V"]; H = M["H"]; T = M["T"]; cls = M["cls"]
    col = bpy.data.collections.get("OUN_preview") or bpy.data.collections.new("OUN_preview")
    if col.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(col)
    for o in list(col.objects): bpy.data.objects.remove(o, do_unlink=True)
    cols = {0: (0.78, 0.72, 0.62, 1), 1: (0.16, 0.24, 0.12, 1), 2: (0.30, 0.42, 0.18, 1), 3: (0.55, 0.60, 0.30, 1), 4: (0.70, 0.64, 0.55, 1), 5: (0.15, 0.25, 0.40, 1)}
    names = {0: "Road", 1: "Forest", 2: "Verge", 3: "Field", 4: "Side", 5: "Water"}
    for c in range(6):
        sel = cls == c
        if not sel.any(): continue
        tt = T[sel]; used, inv = np.unique(tt, return_inverse=True); tt2 = inv.reshape(-1, 3)
        me = bpy.data.meshes.new("OUN_pv_" + names[c]); me.from_pydata(np.column_stack([V[used], H[used]]).tolist(), [], tt2.tolist()); me.update()
        mat = bpy.data.materials.get("OUN_m_" + names[c]) or bpy.data.materials.new("OUN_m_" + names[c]); mat.diffuse_color = cols[c]
        me.materials.append(mat); ob = bpy.data.objects.new(me.name, me); col.objects.link(ob)
def chase(chm, name, back=0, up=9, ahead=3, **kw):
    R = np.load(os.path.join(K, "route.npz")); P = R["P"]; H = R["H"]; ch = R["chj"]
    k = int(np.argmin(np.abs(ch-chm))); k2 = min(k+ahead, len(P)-1); p = P[k]; q = P[k2]; d = (q-p)/np.hypot(*(q-p))
    return render((p[0]-d[0]*back, p[1]-d[1]*back, H[k]+up), (q[0], q[1], H[k2]+3), name, **kw)

CLSN = ((0, "Road"), (1, "Forest"), (2, "Verge"), (3, "Field"), (4, "Side"), (5, "Water"))
def export_prep(cellsz=1200.0, per=6):
    M = np.load(os.path.join(K, "mesh.npz")); V = M["V"]; T = M["T"]
    C = V[T].mean(axis=1); cell = np.floor((C[:,1]-V[:,1].min())/cellsz).astype(int)*1000 + np.floor((C[:,0]-V[:,0].min())/cellsz).astype(int)
    uc = np.unique(cell); return cell, uc, [uc[i:i+per] for i in range(0, len(uc), per)]
def export(ver, parts=None, cellsz=1200.0, per=6):
    import bpy
    M = np.load(os.path.join(K, "mesh.npz")); V = M["V"]; H = M["H"]; T = M["T"]; cls = M["cls"]
    R = np.load(os.path.join(K, "route.npz")); Xd = R["Xd"]; rd = R["rd"]; wd = R["wd"]; sd = R["sd"]
    rkd = _kd(Xd); cell, uc, groups = export_prep(cellsz, per); files = []
    os.makedirs(os.path.join(K, "glb"), exist_ok=True)
    for gi, grp in enumerate(groups):
        if parts is not None and gi not in parts: continue
        col = bpy.data.collections.get("OUN_export") or bpy.data.collections.new("OUN_export")
        if col.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(col)
        for o in list(col.objects): bpy.data.objects.remove(o, do_unlink=True)
        made = []
        for cc, nm in CLSN:
            for ce in grp:
                sel = (cls == cc) & (cell == ce)
                if not sel.any(): continue
                tt = T[sel]; used, inv = np.unique(tt, return_inverse=True); tt2 = inv.reshape(-1, 3)
                me = bpy.data.meshes.new("OUN_%s_%06d_x" % (nm, ce)); me.from_pydata(np.column_stack([V[used], H[used]]).tolist(), [], tt2.tolist())
                uv = me.uv_layers.new(name="UVMap"); co = V[used]; li = np.array([l.vertex_index for l in me.loops])
                if nm == "Road":
                    jj = np.array([rkd.find((float(p[0]), float(p[1]), 0.0))[1] for p in co]); off = np.einsum("ij,ij->i", co-Xd[jj], rd[jj])
                    along = np.einsum("ij,ij->i", co-Xd[jj], np.stack([-rd[jj][:,1], rd[jj][:,0]], 1))
                    uvs = np.stack([0.5+off/wd[jj], (sd[jj]+along)/60.0], 1)
                else: uvs = co/40.0
                uv.data.foreach_set("uv", uvs[li].ravel())
                for p in me.polygons: p.use_smooth = (nm != "Road")
                me.update(); ob = bpy.data.objects.new(me.name, me); col.objects.link(ob); made.append(ob)
        for nm, p in {"Marker_O": (0, 0, 0), "Marker_X": (500, 0, 0), "Marker_N": (0, 500, 0), "Marker_U": (0, 0, 500)}.items():
            me = bpy.data.meshes.new("OUN_" + nm + "_x"); s = 2.0
            me.from_pydata([(p[0]+a*s, p[1]+b*s, p[2]+c2*s) for a in (-1, 1) for b in (-1, 1) for c2 in (-1, 1)], [], [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]); ob = bpy.data.objects.new(me.name, me); col.objects.link(ob); made.append(ob)
        for o in bpy.context.selected_objects: o.select_set(False)
        for o in made: o.select_set(True)
        fp = os.path.join(K, "glb", "OUN_%s_%02d.glb" % (ver, gi))
        import logging; logging.disable(logging.CRITICAL)
        bpy.ops.export_scene.gltf(filepath=fp, export_format="GLB", use_selection=True, export_yup=True, export_apply=True, export_materials="NONE")
        files.append((os.path.basename(fp), round(os.path.getsize(fp)/1e6, 2), len(made)-4))
        for o in list(col.objects): bpy.data.objects.remove(o, do_unlink=True)
    return files

def buildings_plan():
    R = np.load(os.path.join(K, "route.npz")); Xd = R["Xd"]; Qd = R["Qd"]; wd = R["wd"]; chd = R["chd"]; hd_ = R["hd"]; rd = R["rd"]
    OS = pickle.load(open(os.path.join(K, "osm.pkl"), "rb")); qk = _kd(Qd); out = []
    for g, bt in OS["B"]:
        c = g[:-1].mean(0) if len(g) > 3 else g.mean(0); _, i, d = qk.find((float(c[0]), float(c[1]), 0.0))
        if d > 170: continue
        # footprint size and angle (min-area rectangle by PCA)
        q = g - c; cov = q.T @ q; ev, evec = np.linalg.eigh(cov); ax = evec[:, 1]; a = q @ ax; b = q @ evec[:, 0]
        Lm = float(a.max()-a.min()); Wm = float(b.max()-b.min()); ang = math.atan2(ax[1], ax[0])
        p = Xd[i] + (c - Qd[i])*SPM; off = float((p - Xd[i]) @ rd[i])
        out.append(dict(x=float(p[0]), y=float(p[1]), i=int(i), ch=float(chd[i]), off=off, d=float(d)*SPM, L=Lm*SPM, W=Wm*SPM, ang=ang, kind=bt, area=Lm*Wm))
    out.sort(key=lambda b: b["ch"]); json.dump(out, open(os.path.join(K, "buildings.json"), "w")); return out
def veg_plan(DENS=0.5, near=170.0, seed=20261211):
    M = np.load(os.path.join(K, "mesh.npz")); V = M["V"]; H = M["H"]; T = M["T"]; cls = M["cls"]; vm = M["vm"]
    rng = np.random.default_rng(seed)
    P3 = np.stack([V[:,0], H, -V[:,1]], 1); A, B, C = P3[T[:,0]], P3[T[:,1]], P3[T[:,2]]
    cr = np.cross(B-A, C-A); area = np.linalg.norm(cr, axis=1)/2; ny = np.abs(cr[:,1])/(2*area+1e-9); dt = vm[T]
    grid = rng.random((257, 257, 8))
    def noise2(x, z, s, k):
        g = grid[:, :, k]; u, v = x/s, z/s; i, j = np.floor(u).astype(int), np.floor(v).astype(int); fu, fv = u-i, v-j
        fu = fu*fu*(3-2*fu); fv = fv*fv*(3-2*fv); Gf = lambda a, b: g[a % 257, b % 257]
        return (Gf(i, j)*(1-fu)+Gf(i+1, j)*fu)*(1-fv) + (Gf(i, j+1)*(1-fu)+Gf(i+1, j+1)*fu)*fv
    def sample(mask, per):
        idx = np.where(mask)[0]; n = rng.poisson(area[idx]/per); ti = np.repeat(idx, n)
        a, b = rng.random(len(ti)), rng.random(len(ti)); f = a+b > 1; a[f], b[f] = 1-a[f], 1-b[f]
        p = A[ti]*(1-a-b)[:,None] + B[ti]*a[:,None] + C[ti]*b[:,None]; dd = dt[ti,0]*(1-a-b) + dt[ti,1]*a + dt[ti,2]*b
        return p, dd
    def pick(list_, n):
        k = np.array([w for _, w in list_], float); k /= k.sum(); return np.array([nm for nm, _ in list_], dtype=object)[rng.choice(len(list_), n, p=k)]
    BL = json.load(open(os.path.join(K, "buildings.json"))) if os.path.exists(os.path.join(K, "buildings.json")) else []
    bxy = np.array([[b["x"], -b["y"], max(b["L"], b["W"])*0.5+26.0] for b in BL]) if BL else np.zeros((0, 3))
    def clear_b(p):
        ok = np.ones(len(p), bool)
        for x, z, r in bxy: ok &= ((p[:,0]-x)**2 + (p[:,2]-z)**2) > r*r
        return ok
    lines = []; cnt = {}
    def emit(kinds, p, dd, tag):
        hs = rng.random(len(p)); yaw = rng.random(len(p))*2*math.pi
        for k, q, h, w, d_ in zip(kinds, p, hs, yaw, dd): lines.append("%s %.1f %.2f %.1f %.2f %.2f %s" % (k, q[0], q[1], q[2], h, w, "s" if d_ < 110 else "n"))
        cnt[tag] = len(p)
    forest = (cls == 1)
    main = [("fi_pine_a", 15), ("fi_pine_b", 15), ("fi_pine_c", 15), ("fi_spruce_a", 20), ("fi_spruce_b", 20), ("fi_birch_a", 9), ("fi_birch_b", 6)]
    spr = [("fi_spruce_a", 5), ("fi_spruce_b", 5), ("fi_birch_a", 1), ("fi_pine_b", 1)]
    # near trees
    p, dd = sample(forest & (ny > 0.72) & (dt.min(1) > 6) & (dt.min(1) < near), 520/DENS)
    wood = (noise2(p[:,0], p[:,2], 520, 0)*0.65 + noise2(p[:,0], p[:,2], 170, 1)*0.35) > 0.30
    keep = (dd > 10) & (dd < near) & wood & clear_b(p); p, dd = p[keep], dd[keep]
    patch = noise2(p[:,0], p[:,2], 420, 2) > 0.62; k = np.where(patch, pick(spr, len(p)), pick(main, len(p)))
    edge = dd < 40; k[edge & (rng.random(len(p)) < 0.3)] = "fi_birch_a"; emit(k, p, dd, "trees_near")
    # far trees (sparse, no shadow, no trunk since >110 from road)
    p, dd = sample(forest & (ny > 0.6) & (dt.max(1) >= near), 2600/DENS)
    keep = (dd >= near) & ((noise2(p[:,0], p[:,2], 520, 0)*0.65 + noise2(p[:,0], p[:,2], 170, 1)*0.35) > 0.30); p, dd = p[keep], dd[keep]
    emit(pick(main, len(p)), p, dd, "trees_far")
    # undergrowth
    p, dd = sample(forest & (ny > 0.72) & (dt.max(1) > 6) & (dt.min(1) < 80), 700/DENS)
    keep = (dd > 6) & (dd < 80) & clear_b(p); p, dd = p[keep], dd[keep]
    emit(pick([("fi_spruce_young", 3), ("fi_brush_a", 3), ("fi_brush_b", 2), ("fern", 2), ("grass_tall", 1)], len(p)), p, dd, "under")
    # verge
    p, dd = sample((cls == 2) & (dt.max(1) > 1.5), 95)
    keep = (dd > 1.8) & (dd < 9); p, dd = p[keep], dd[keep]
    k = pick([("grass_strip", 5), ("grass_tall", 3), ("fi_brush_a", 1.2), ("fi_brush_b", 1), ("fern", 1)], len(p))
    k[(dd < 3.2) & np.isin(k.astype(str), ["fi_brush_a", "fi_brush_b"])] = "grass_strip"; emit(k, p, dd, "verge")
    # field edges: tall grass sparse
    p, dd = sample((cls == 3) & (dt.min(1) < 120), 900); emit(pick([("grass_tall", 3), ("grass_strip", 2)], len(p)), p, dd, "field")
    open(os.path.join(K, "veg_plan.txt"), "w").write("\n".join(lines)); cnt["total"] = len(lines); return cnt

# 2026-12-11 owner: yellow house jump "more exponential ... more like a ramp": kicker that steepens to the lip (same total length and crest position as v1)
FORCED2 = [(6045.0, 4, [(50, 1.0), (45, 3.5), (40, 7.0), (35, 11.5), (100, -8.0), (100, -5.0), (90, -1.0)]), FORCED[1]]

def far(inner=330.0, outer=950.0, G=200.0, cG=110.0, log=None):
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils.bvhtree import BVHTree
    if PYLIB not in sys.path: sys.path.append(PYLIB)
    import shapely
    from shapely.geometry import Polygon
    from shapely.strtree import STRtree
    log = log if log is not None else []
    R = np.load(os.path.join(K, "route.npz")); Xd = R["Xd"]; wd = R["wd"]; Qd = R["Qd"]; ed = R["ed"]; td = R["td"]
    M = np.load(os.path.join(K, "mesh.npz")); bvh = BVHTree.FromPolygons(np.column_stack([M["V"], M["H"]]).tolist(), M["T"].tolist())
    dem = _demf(); kd = _kd(Xd)
    OS = pickle.load(open(os.path.join(K, "osm.pkl"), "rb")); wpol = []
    for gq in OS["WAT"]:
        if len(gq) >= 4:
            try:
                p = Polygon(gq)
                if p.is_valid and p.area > 400: wpol.append(p)
            except Exception: pass
    wt = STRtree(wpol)
    x0, x1 = Xd[:,0].min()-outer-G, Xd[:,0].max()+outer+G; y0, y1 = Xd[:,1].min()-outer-G, Xd[:,1].max()+outer+G
    def build(step, dmin, dmax, extra=None):
        pts = []
        for gx in np.arange(x0, x1, step):
            for gy in np.arange(y0, y1, step):
                px = gx + ((gy//step) % 2)*step/2; co, j, dist = kd.find((px, gy, 0.0)); de = dist - wd[j]/2
                if dmin <= de < dmax: pts.append((px, gy))
        if extra: pts += extra
        res = delaunay_2d_cdt([Vector(p) for p in pts], [], [], 0, 0.01, True)
        V = np.array([tuple(v) for v in res[0]]); T = np.array([list(f) for f in res[2] if len(f) == 3], int)
        e = np.stack([np.hypot(*(V[T[:,a]]-V[T[:,b]]).T) for a, b in ((0,1),(1,2),(2,0))], 1).max(axis=1)
        nn = np.zeros(len(V), int); dc = np.zeros(len(V))
        for vi in range(len(V)): co, j, dist = kd.find((V[vi,0], V[vi,1], 0.0)); nn[vi] = j; dc[vi] = dist
        de = np.maximum(dc - wd[nn]/2, 0); fade = 1.0 - sstep((de-60.0)/250.0)
        disp = Xd[nn]/SPM - Qd[nn]; real = V/SPM - disp*fade[:,None]
        Hh = (dem(real[:,0], real[:,1]) - 90.0)*SPM + (td[nn] - (ed[nn]-90.0)*SPM)*fade
        for vi in range(len(V)):
            if de[vi] < 425:
                hit = bvh.ray_cast(Vector((V[vi,0], V[vi,1], 9000.0)), Vector((0, 0, -1)))
                if hit[0] is not None: Hh[vi] = hit[0].z
        inw = np.zeros(len(V), bool); q = wt.query(shapely.points(real), predicate="intersects"); lev = {}
        for a, k in zip(q[0], q[1]):
            if de[a] < 425: continue
            if k not in lev:
                xs_, ys_ = wpol[k].exterior.xy; lev[k] = float(np.percentile(dem(np.array(xs_), np.array(ys_)), 20)) - 0.4
            inw[a] = True; Hh[a] = (lev[k] - 90.0)*SPM
        return V, T, Hh, de, inw, e
    # visual far
    V, T, Hh, de, inw, e = build(G, inner, outer)
    keep = e <= G*2.3; T = T[keep]
    Hv = Hh - 1.5*(1.0 - sstep((de-400.0)/80.0))
    cls = np.where(inw[T].all(axis=1), 5, 1).astype(np.int8)
    np.savez(os.path.join(K, "far.npz"), V=V, H=Hv, T=T, cls=cls)
    # collision far: 110-stud grid to 430, then 220 grid
    V2, T2, H2, de2, inw2, e2 = build(cG, 40.0, 450.0)
    V3, T3, H3, de3, inw3, e3 = build(cG*2, 180.0, outer)
    n = 0
    with open(os.path.join(K, "tri_far.txt"), "w") as f:
        for Vc, Tc, Hc, dec, inwc, ec, lim in ((V2, T2, H2, de2, inw2, e2, cG*2.3), (V3, T3, H3, de3, inw3, e3, cG*4.6)):
            Hc = Hc - 0.5 - 13.5*(1.0 - sstep((dec-125.0)/25.0))   # under the near collision band the far net sits well below it; exact from 150 out - np.where(inwc, 2.5, 0.0)
            for tri in Tc[ec <= lim]:
                # never bridge the road corridor: sample the triangle and drop it if any sample is within 38 studs of the road edge
                pa, pb, pc = Vc[tri[0]], Vc[tri[1]], Vc[tri[2]]; bridge = False
                for wa, wb, wc in ((1/3, 1/3, 1/3), (.5, .5, 0), (0, .5, .5), (.5, 0, .5), (.6, .2, .2), (.2, .6, .2), (.2, .2, .6), (.75, .25, 0), (.25, .75, 0), (0, .75, .25), (0, .25, .75), (.75, 0, .25), (.25, 0, .75)):
                    q = pa*wa + pb*wb + pc*wc; co, j, dist = kd.find((float(q[0]), float(q[1]), 0.0))
                    if dist - wd[j]/2 < 38.0: bridge = True; break
                if bridge: continue
                f.write(",".join("%.1f,%.2f,%.1f" % (Vc[i,0], Hc[i], -Vc[i,1]) for i in tri) + "\n"); n += 1
    out = {"far_verts": len(V), "far_tris": len(T), "far_water_tris": int((cls == 5).sum()), "far_col_tris": n}
    log.append("DONE " + json.dumps(out)); return out
