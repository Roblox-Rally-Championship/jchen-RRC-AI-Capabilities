# RRC El Condor parrilla, food v3: materials, items (high + low), layout. exec() after asado_lib.py in the same namespace.
MATS = {}
PI = math.pi


def L_beef(n):
    n1 = n.noise(7, 4, 0.6); n2 = n.noise(55, 3, 0.6); n3 = n.noise(18, 3, 0.5)
    col = n.ramp(n1, [(0.3, '#3a1e12'), (0.5, '#6a3820'), (0.72, '#8c4c2a')])
    col = n.mix(n.mul(n.mr(n2, 0.5, 0.75), 0.7), col, '#2a160e')
    return dict(c=col, r=n.mr(n3, 0.35, 0.7, 0.42, 0.8, False), h=n.add(n.mul(n2, 0.004), n.mul(n.vor(45), -0.003)))


def L_fat(n):
    n1 = n.noise(6, 3, 0.6); n2 = n.noise(24, 2, 0.5)
    col = n.ramp(n1, [(0.28, '#8a5524'), (0.48, '#c98f3f'), (0.72, '#e6c890')])
    col = n.mix(n.mul(n.mr(n2, 0.58, 0.78), 0.8), col, '#57300f')
    return dict(c=col, r=n.mr(n1, 0.3, 0.7, 0.26, 0.5, False), h=n.add(n.mul(n.mr(n.vor(30), 0.0, 0.5, 1.0, 0.0), 0.005), n.mul(n2, 0.002)))


def L_crust(n):
    _, _, nz = n.sep(n.nrm); n1 = n.noise(6, 3, 0.6)
    col = n.ramp(n1, [(0.3, '#a0622a'), (0.5, '#c8893c'), (0.72, '#dca858')])
    fl = n.mul(n.mul(n.mr(n.noise(25, 3), 0.55, 0.75), n.mr(nz, 0.2, 0.7)), 0.55)
    col = n.mix(fl, col, '#efe6cf')
    h = n.add(n.mr(n.vor(30, 'DISTANCE_TO_EDGE'), 0.0, 0.06, -0.0005, 0.0), n.mul(n.noise(60, 2), 0.0015))
    return dict(c=col, r=n.mr(n1, 0.3, 0.7, 0.6, 0.8, False), h=h)


def make_materials():
    # tira: beef + fat edge / membrane (attr k), grill bars across the strip
    n = NT("tira"); x, y, z = n.sep(n.obj); k, m = n.attr()
    f = n.mr(n.add(k, n.mul(n.sub(n.noise(28, 2), 0.5), 0.35)), 0.38, 0.62)
    MATS['tira'] = n.finish(grill(n, blend(n, f, L_beef(n), L_fat(n)), x, 0.11, 0.6))

    # bone cross-section: ivory rim, porous marrow, scorched edge. Object origin = bone centre.
    n = NT("bone")
    d = n.node("ShaderNodeVectorMath", {0: n.vec((1 / 0.075, 1 / 0.04, 0.0))}, operation='LENGTH').outputs[1]
    d = n.add(d, n.mul(n.sub(n.noise(40, 2), 0.5), 0.25))
    mar = n.mr(d, 0.5, 0.66, 1.0, 0.0); edge = n.mul(n.mr(d, 0.86, 1.0), 0.5); pores = n.vor(120)
    col = n.mix(mar, n.ramp(n.noise(20, 2), [(0.3, '#d6c8a2'), (0.7, '#f0e7cd')]), n.ramp(pores, [(0.1, '#4a2c20'), (0.6, '#80543c')]))
    col = n.mix(edge, col, '#4a3320')
    MATS['bone'] = n.finish(dict(c=col, r=n.mixf(mar, 0.42, 0.8), h=n.mul(mar, n.sub(n.mul(pores, 0.006), 0.004))))

    # vacio: fat cap on top (blistered gold), meat on the sides, bar marks on the fat
    n = NT("vacio"); x, y, z = n.sep(n.obj); _, _, nz = n.sep(n.nrm); k, m = n.attr()
    f = n.mul(n.mr(nz, 0.2, 0.55), n.mr(n.noise(2.2, 2, 0.5), 0.2, 0.34))
    F = L_fat(n); F['c'] = n.mix(n.mr(n.noise(3.5, 3, 0.6), 0.3, 0.7, 0.55, 0.9, False), F['c'], '#5e3112')
    L = blend(n, f, L_beef(n), F)
    L['c'] = n.mix(n.mul(n.mr(k, 0.5, 0.85), 0.7), L['c'], '#5a2f12')
    MATS['vacio'] = n.finish(grill(n, L, x, 0.11, 0.6, '#24130a'))

    # chorizo parrillero
    n = NT("chorizo"); x, y, z = n.sep(n.obj); _, _, nz = n.sep(n.nrm)
    n1 = n.noise(9, 3, 0.6)
    col = n.ramp(n1, [(0.3, '#5e2414'), (0.5, '#9a3f1f'), (0.72, '#b9602a')])
    col = n.mix(n.mul(n.mul(n.mr(n.vor(60), 0.0, 0.22, 1, 0), n.mr(n.noise(12), 0.45, 0.6)), 0.45), col, '#d6a468')
    col = n.mix(n.mul(n.mr(n.vor(38, vec=n.vec(loc=(3, 1, 2))), 0, 0.2, 1, 0), 0.5), col, '#3d150d')
    top = n.mul(n.mr(nz, 0.35, 0.95), n.mr(n.noise(5, 3), 0.4, 0.62))
    g = n.mul(n.mul(n.bands(x, 0.11, 0.05, 0.09, warp=n.mul(n.sub(n1, 0.5), 0.06)), n.mr(nz, 0.1, 0.7)), n.mr(n.noise(13, 2), 0.36, 0.6))
    ch = n.math('MAXIMUM', n.mul(top, 0.8), n.mul(g, 0.85))
    wr = n.noise(1, 2, 0.5, vec=n.vec((5, 80, 1), src=n.uv))
    MATS['chorizo'] = n.finish(dict(c=n.mix(ch, col, '#1c0e09'), r=n.mixf(ch, n.mr(n1, 0.3, 0.7, 0.2, 0.4, False), 0.65),
                                    h=n.add(n.mul(n.mr(n.vor(34), 0, 0.5, 1, 0), 0.003), n.mul(wr, 0.003))))

    # morcilla
    n = NT("morcilla"); n1 = n.noise(8, 3, 0.6)
    col = n.ramp(n1, [(0.3, '#0f0908'), (0.55, '#1e1110'), (0.8, '#3a1b17')])
    col = n.mix(n.mul(n.mr(n.noise(45, 2), 0.62, 0.8), 0.25), col, '#5a4a44')
    wr = n.noise(1, 2, 0.5, vec=n.vec((4, 70, 1), src=n.uv))
    MATS['morcilla'] = n.finish(dict(c=col, r=n.mr(n1, 0.3, 0.7, 0.22, 0.48, False),
                                     h=n.add(n.mul(n.mr(n.vor(30), 0, 0.5, 1, 0), 0.002), n.mul(wr, 0.004))))

    # chinchulin (attr k = ridge height)
    n = NT("chinch"); k, m = n.attr(); n1 = n.noise(6, 3, 0.6)
    t = n.add(n.mul(k, 0.35), n.mul(n.noise(9, 3, 0.6), 0.75))
    col = n.ramp(t, [(0.2, '#f0dcaa'), (0.45, '#dcae5e'), (0.68, '#9c5f22'), (0.9, '#4a280f')])
    MATS['chinch'] = n.finish(dict(c=col, r=n.mr(n1, 0.3, 0.7, 0.35, 0.6, False), h=n.mul(n.noise(70, 2), 0.002)))
    n = NT("dark"); MATS['dark'] = n.finish(dict(c='#2a160b', r=0.8, h=None))

    # kidney (core = pale centre of a cut half)
    for name, core in (("kidney_cut", True), ("kidney_lobe", False)):
        n = NT(name); x, y, z = n.sep(n.obj); k, m = n.attr(); n1 = n.noise(10, 3, 0.6)
        col = n.ramp(n1, [(0.3, '#28110c'), (0.5, '#4f2217'), (0.72, '#6e3420')]); rough = n.mr(n1, 0.3, 0.7, 0.2, 0.45, False)
        if core:
            c = n.mr(n.add(k, n.mul(n.sub(n.noise(35, 2), 0.5), 0.5)), 0.35, 0.6)
            col = n.mix(c, col, n.ramp(n.noise(40, 2), [(0.3, '#cdb080'), (0.7, '#eedfb8')])); rough = n.mixf(c, rough, 0.5)
        MATS[name] = n.finish(grill(n, dict(c=col, r=rough, h=n.mul(n.noise(50, 2), 0.002)), x, 0.11, 0.6))

    # molleja (attr k = lobe height)
    n = NT("molleja"); x, y, z = n.sep(n.obj); k, m = n.attr(); n1 = n.noise(7, 3, 0.6)
    t = n.add(n.mul(k, 0.6), n.mul(n1, 0.5))
    col = n.ramp(t, [(0.1, '#dcb878'), (0.3, '#c4862f'), (0.55, '#96571a'), (0.85, '#55300f')])
    MATS['molleja'] = n.finish(grill(n, dict(c=col, r=n.mr(n1, 0.3, 0.7, 0.25, 0.5, False), h=n.mul(n.noise(60, 2), 0.002)), x, 0.11, 0.4, '#3a200e'))

    # provoleta (k = bubble, m = rho)
    n = NT("provoleta"); k, m = n.attr(); n1 = n.noise(4.5, 3, 0.6, dist=0.6)
    t = n.add(n.add(n.mul(n1, 0.8), n.mul(k, 0.4)), n.mul(n.mr(m, 0.65, 1.0), 0.35))
    col = n.ramp(t, [(0.35, '#f2d98a'), (0.55, '#e4ab45'), (0.72, '#b06c1f'), (0.9, '#55300f')])
    og = n.flecks(170, 0.72, 0.3); chi = n.flecks(140, 0.88, 0.28, loc=(5, 3, 1))
    col = n.mix(chi, n.mix(og, col, '#3d4a1c'), '#9a2414')
    MATS['provoleta'] = n.finish(dict(c=col, r=n.mixf(n.mr(t, 0.5, 0.75), 0.22, 0.55),
                                      h=n.add(n.mul(n.math('MAXIMUM', og, chi), 0.002), n.mul(n.noise(70, 2), 0.0015))))

    # chimichurri
    n = NT("chimi"); col = n.ramp(n.noise(8, 2), [(0.3, '#4f4a10'), (0.7, '#77641a')])
    f1 = n.flecks(170, 0.25, 0.45); f2 = n.flecks(140, 0.4, 0.45, loc=(2, 7, 4)); f3 = n.flecks(120, 0.82, 0.4, loc=(9, 1, 5)); f4 = n.flecks(100, 0.9, 0.4, loc=(4, 8, 2))
    col = n.mix(f4, n.mix(f3, n.mix(f2, n.mix(f1, col, '#2c4713'), '#52701f'), '#a8281a'), '#e6d9a4')
    MATS['chimi'] = n.finish(dict(c=col, r=n.mixf(n.math('MAXIMUM', f1, f2), 0.18, 0.45), h=n.mul(n.math('MAXIMUM', n.math('MAXIMUM', f1, f2), f3), 0.002)))

    # bread crust (k = slash) and cut crumb
    n = NT("bread"); k, m = n.attr(); L = L_crust(n)
    L['c'] = n.mix(n.mr(k, 0.3, 0.7), L['c'], n.ramp(n.noise(40, 2), [(0.3, '#d9c08a'), (0.7, '#f0e2b8')]))
    MATS['bread'] = n.finish(L)
    n = NT("crumb"); x, y, z = n.sep(n.obj); _, _, nz = n.sep(n.nrm); top = n.mr(nz, 0.55, 0.8)
    p = n.mul(n.mr(n.vor(48), 0, 0.22, 1, 0), n.mr(n.noise(14), 0.4, 0.6))
    col = n.mix(n.mul(p, 0.8), n.ramp(n.noise(30, 3), [(0.3, '#e9d9ae'), (0.7, '#f6ecc9')]), '#c7a56e')
    col = n.mix(n.mul(n.mul(n.bands(x, 0.11, 0.05, 0.08), n.mr(n.noise(13, 2), 0.36, 0.6)), 0.5), col, '#8a5a26')
    MATS['crumb'] = n.finish(blend(n, top, L_crust(n), dict(c=col, r=0.8, h=n.mul(p, -0.006))))

    # lemon half, cut face up (m = rho)
    n = NT("lemon"); x, y, z = n.sep(n.obj); _, _, nz = n.sep(n.nrm); k, m = n.attr()
    ang = n.math('ARCTAN2', y, x)
    a = n.math('ABSOLUTE', n.sub(n.math('FRACT', n.math('DIVIDE', n.add(ang, 10.0), 2 * PI / 9)), 0.5))
    mem = n.mr(a, 0.43, 0.49)
    col = n.mix(mem, n.ramp(n.noise(60, 2), [(0.3, '#e9cd4a'), (0.7, '#f6e68a')]), '#f5efc4')
    col = n.mix(n.math('MAXIMUM', n.mr(m, 0.74, 0.78), n.mr(m, 0.02, 0.09, 1.0, 0.0)), col, '#f4eec8')
    rind = n.math('MAXIMUM', n.mr(m, 0.88, 0.91), n.mr(nz, 0.5, 0.8, 1.0, 0.0))
    col = n.mix(rind, col, n.ramp(n.noise(50, 2), [(0.3, '#d9b21a'), (0.7, '#f0d030')]))
    MATS['lemon'] = n.finish(dict(c=col, r=n.mixf(rind, 0.2, 0.45), h=n.sub(n.mul(n.noise(90, 2), 0.003), n.mul(mem, 0.002))))

    n = NT("twine"); MATS['twine'] = n.finish(dict(c='#b9a67c', r=0.9, h=n.mul(n.noise(1, 2, vec=n.vec((300, 20, 20), src=n.uv)), 0.002)))


# ------------------------------------------------------------------ items
def sausage_r(t, r0):
    e = min(t, 1 - t)
    if e < 0.035: return r0 * (0.14 + 0.08 * e / 0.035 + 0.12 * math.sin(e / 0.035 * PI))
    x = (e - 0.035) / 0.10
    if x < 1: return r0 * (0.22 + 0.78 * math.sin(x * PI / 2) ** 0.7)
    return r0


def twines(name, path, r0, sq, ties=(0.035, 0.965)):
    out = []
    for i, tt in enumerate(ties):
        P = path(tt); T = (path(min(tt + 0.01, 1)) - path(max(tt - 0.01, 0))).normalized()
        u = T.cross(Vector((0, 0, 1))).normalized(); w = u.cross(T).normalized(); rt = sausage_r(tt, r0) + 0.002
        pf = lambda t, P=P, u=u, w=w, rt=rt: P + (u * math.cos(t * 2 * PI) + w * math.sin(t * 2 * PI) * sq) * rt
        out.append(tube(f"{name}_tw{i}", pf, lambda t, a: (0.0045, 0, 0), [j / 28 for j in range(28)], 8, 'HIGH', closed=True, up=T, mat=MATS['twine']))
    return out


def it_tira(name, seed, hi):
    L, W, H, rr = 1.75, 0.30, 0.125, 0.05; rnd = random.Random(seed); sgn = 1 if seed % 2 else -1
    warp = lambda x, y: y * (1 + 0.10 * fbm(x * 1.7 + seed, 0.3)) + sgn * 0.03 * math.sin((x / L + 0.5) * PI)
    def fn(x, y, dx, dy):
        e = prof(dx, 0.03) * prof(dy, rr)
        fat = smooth((y - 0.075 + 0.02 * fbm(x * 6, seed)) / 0.02)
        mem = math.exp(-((y + 0.018 - 0.008 * fbm(x * 8, seed + 5)) / 0.006) ** 2)
        z = H * e + e * (0.010 * fbm(x * 5 + seed * 3, y * 5) + 0.006 * fat + 0.012 * (2 * x / L) ** 4)
        if hi: z += e * 0.003 * fbm(x * 40, y * 40)
        return Vector((x, warp(x, y), z)), max(fat, mem * 0.6), 0.0
    if not hi: return [grid(name, L, W, rr, 10, 2, 2, fn, 'LOW', rrx=0.03)]
    out = [grid(name + "_hi", L, W, rr, 260, 40, 10, fn, 'HIGH', MATS['tira'], rrx=0.03)]
    for i in range(7):
        bx = -L / 2 + 0.15 + i * (L - 0.30) / 6 + rnd.uniform(-.02, .02); by = -0.078 + rnd.uniform(-.006, .006)
        ax = rnd.uniform(.066, .08); ay = rnd.uniform(.034, .04); zt = H + 0.013 + 0.012 * (2 * bx / L) ** 4
        Rf = lambda th, ax=ax, ay=ay: ax * ay / math.hypot(ay * math.cos(th), ax * math.sin(th))
        fb = lambda x, y, d, rho, th, zt=zt: (zt * prof(d, 0.02) - 0.004 * (1 - rho) ** 2, 0.0, 0.0)
        ob = polar(f"{name}_bone{i}", Rf, fb, 40, [0, .25, .5, .75], [1, .8, .6, .4, .2], 0.02, 'HIGH', MATS['bone'])
        ob.location = (bx, warp(bx, by), 0); ob.rotation_euler = (0, 0, rnd.uniform(-0.12, 0.12)); out.append(ob)
    return out


def it_vacio(name, hi):
    a, b, rr = 0.64, 0.43, 0.075
    def Rf(th):
        c, s = math.cos(th), math.sin(th); bb = b * (1 - 0.22 * c)
        return (abs(c / a) ** 2.6 + abs(s / bb) ** 2.6) ** (-1 / 2.6) * (1 + 0.05 * fbm(c * 1.5 + 3, s * 1.5))
    def fn(x, y, d, rho, th):
        e = prof(d, rr); lump = fbm(x * 7, y * 7)
        z = 0.15 * (0.85 + 0.15 * fbm(x * 2, y * 2)) * e + e * 0.012 * lump
        if hi: z += e * 0.004 * fbm(x * 30, y * 30)
        return z, smooth(lump * 0.8 + 0.5), rho
    if hi: return [polar(name + "_hi", Rf, fn, 220, [i / 12 for i in range(12)], [1 - i / 70 for i in range(70)], rr, 'HIGH', MATS['vacio'])]
    return [polar(name, Rf, fn, 20, [0, 0.5], [1.0, 0.55], rr, 'LOW')]


def it_chorizo(name, seed, hi):
    Lc, r0, sq = 0.52, 0.078, 0.93; c1 = 0.05 if seed % 2 else -0.03; c2 = 0.0 if seed % 2 else 0.012
    path = lambda t: Vector(((t - .5) * Lc, c1 * (4 * t * (1 - t) - 0.5) + c2 * math.sin(2 * PI * t), r0 * sq))
    def rad(t, a):
        r = sausage_r(t, r0)
        if hi:
            e = min(t, 1 - t); r *= 1 + 0.035 * fbm(t * 9 + seed, a * 1.2)
            if e < 0.16: r *= 1 + 0.035 * math.sin(a * 11 + seed) * (1 - e / 0.16)
        return r, 0.0, 0.0
    if hi: return [tube(name + "_hi", path, rad, [i / 240 for i in range(241)], 40, 'HIGH', squash=sq, mat=MATS['chorizo'])] + twines(name, path, r0, sq)
    return [tube(name, path, rad, [0, .035, .075, .135, .38, .62, .865, .925, .965, 1], 7, 'LOW', squash=sq)]


def it_morcilla(name, hi):
    r0, sq, Ra, span = 0.072, 0.9, 0.165, math.radians(225)
    def path(t):
        th = (t - .5) * span; return Vector((Ra * math.cos(th) - Ra * 0.4, Ra * math.sin(th), r0 * sq))
    def rad(t, a):
        r = sausage_r(t, r0)
        if hi:
            e = min(t, 1 - t); r *= 1 + 0.03 * fbm(t * 8, a * 1.1)
            if e < 0.16: r *= 1 + 0.04 * math.sin(a * 10) * (1 - e / 0.16)
        return r, 0.0, 0.0
    if hi: return [tube(name + "_hi", path, rad, [i / 260 for i in range(261)], 40, 'HIGH', squash=sq, mat=MATS['morcilla'])] + twines(name, path, r0, sq)
    return [tube(name, path, rad, [0, .035, .075, .135, .25, .375, .5, .625, .75, .865, .925, .965, 1], 8, 'LOW', squash=sq)]


CH_K = 2 * PI / 0.024
def chinch_rad(r0, length, hi, seed=0):
    def rad(t, a):
        s = t * length; ridge = math.sin(CH_K * s + 1.5 * fbm(s * 9, seed))
        k = 0.5 + 0.5 * ridge
        return (r0 * (1 + 0.12 * ridge + 0.08 * fbm(s * 30, a, seed)) if hi else r0 * 1.08), k, 0.0
    return rad


BR = dict(L=0.85, A=0.055, B=0.022, r=0.03, n=3.5)
def braid_strand(i):
    L, A, B, r, n = BR['L'], BR['A'], BR['B'], BR['r'], BR['n']
    def path(t):
        env = math.sin(PI * min(max(t, 0), 1)) ** 0.35 if 0 < t < 1 else 0.0
        ph = 2 * PI * n * t + i * 2 * PI / 3
        return Vector(((t - .5) * L, A * env * math.sin(ph), r + B + 0.004 + B * env * math.sin(2 * ph)))
    return path


def it_braid(name, hi):
    L, A, B, r = BR['L'], BR['A'], BR['B'], BR['r']; paths = [braid_strand(i) for i in range(3)]
    if hi:
        out = [tube(f"{name}_s{i}", paths[i], chinch_rad(r, L * 1.25, True, i), [j / 420 for j in range(421)], 18, 'HIGH', mat=MATS['chinch']) for i in range(3)]
        fn = lambda x, y, dx, dy: (Vector((x, y, (r + B) * 0.9 * prof(dx, 0.03) * prof(dy, 0.03))), 0.0, 0.0)
        out.append(grid(name + "_fill", L - 0.12, 2 * A * 0.9, 0.03, 40, 8, 4, fn, 'HIGH', MATS['dark']))
        return out
    nx = 20; rows = [[] for _ in range(7)]
    for i in range(nx + 1):
        t = i / nx; pts = [p(min(max(t, 0.001), 0.999)) for p in paths]; x = (t - .5) * (L + 1.2 * r)
        ys = [p.y for p in pts]; lo = min(range(3), key=lambda j: ys[j]); hi_ = max(range(3), key=lambda j: ys[j])
        ymin, ymax = ys[lo] - r * 0.97, ys[hi_] + r * 0.97; sc = 0.35 if i in (0, nx) else 1.0
        top = lambda y: max([p.z + math.sqrt(max(r * r - (y - p.y) ** 2, 0.0)) for p in pts if abs(y - p.y) < r] or [r + B])
        prof_ = [(ymin + 0.35 * r, 0.004), (ymin, pts[lo].z)] + [(ymin + (ymax - ymin) * f, top(ymin + (ymax - ymin) * f)) for f in (0.27, 0.5, 0.73)] + [(ymax, pts[hi_].z), (ymax - 0.35 * r, 0.004)]
        zc = r + B + 0.004
        for j, (y, z) in enumerate(prof_): rows[j].append(Vector((x, y * sc, zc + (z - zc) * sc) if sc < 1 else (x, y, z)))
    return [grid_from_points(name, rows, None, 'LOW')]


def it_ring(name, hi):
    """Rueda: chinchulin wound in a flat spiral. Low poly is a disc; the coils are baked."""
    r, turns = 0.022, 2.4; path = lambda t: Vector(((0.03 + 0.135 * t) * math.cos(2 * PI * turns * t), (0.03 + 0.135 * t) * math.sin(2 * PI * turns * t), r))
    if hi:
        fn = lambda x, y, d, rho, th: (0.018 * prof(d, 0.02), 0.0, 0.0)
        return [tube(name + "_hi", path, chinch_rad(r, 1.5, True, 7), [j / 520 for j in range(521)], 18, 'HIGH', mat=MATS['chinch']),
                polar(name + "_fill", lambda th: 0.16, fn, 48, [0, .5], [1, .5], 0.02, 'HIGH', MATS['dark'])]
    return [polar(name, lambda th: 0.19, lambda x, y, d, rho, th: (0.044 * prof(d, 0.022, 2.0), 0.0, rho), 14, [0, 0.5], [1.0, 0.5], 0.022, 'LOW')]


def bean(a, b, notch=0.32):
    def Rf(th):
        e = a * b / math.hypot(b * math.cos(th), a * math.sin(th)); dth = math.atan2(math.sin(th - PI / 2), math.cos(th - PI / 2))
        return e * (1 - notch * math.exp(-(dth / 0.55) ** 2))
    return Rf


def it_kidney(name, cut, hi):
    Rf = bean(0.17, 0.105)
    if cut:
        rr = 0.035
        def fn(x, y, d, rho, th):
            e = prof(d, rr); c = math.exp(-((x / 0.09) ** 2 + ((y - 0.012 - 0.6 * max(abs(x) - 0.04, 0.0)) / 0.016) ** 2))
            z = 0.065 * e + e * (0.004 * fbm(x * 12, y * 12) - 0.004 * c) + (e * 0.002 * fbm(x * 45, y * 45) if hi else 0)
            return z, c, rho
    else:
        rr = 0.06
        def fn(x, y, d, rho, th):
            e = prof(d, rr, 2.0); d1, _ = vor(x * 13, y * 13, 2.0); lobe = (1 - min(d1 / 0.6, 1.0)) ** 0.7
            return 0.07 * e + e * 0.016 * lobe, lobe, rho
    mat = MATS['kidney_cut' if cut else 'kidney_lobe']
    if hi: return [polar(name + "_hi", Rf, fn, 120, [i / 10 for i in range(10)], [1 - i / 40 for i in range(40)], rr, 'HIGH', mat)]
    return [polar(name, Rf, fn, 12, [0, 0.5], [1.0, 0.5], rr, 'LOW')]


def it_molleja(name, seed, hi):
    rr = 0.055
    Rf = lambda th: 0.115 * (1 + 0.22 * fbm(math.cos(th) * 1.3 + seed, math.sin(th) * 1.3)) * (0.09 / math.hypot(0.09 * math.cos(th), 0.115 * math.sin(th)) * 1.15)
    def fn(x, y, d, rho, th):
        e = prof(d, rr, 2.0); d1, _ = vor(x * 24 + seed, y * 24, 1.0); lobe = (1 - min(d1 / 0.6, 1.0)) ** 0.7
        return 0.058 * e * (1 + 0.25 * fbm(x * 9 + seed, y * 9)) + e * 0.012 * lobe, lobe, rho
    if hi: return [polar(name + "_hi", Rf, fn, 110, [i / 10 for i in range(10)], [1 - i / 36 for i in range(36)], rr, 'HIGH', MATS['molleja'])]
    return [polar(name, Rf, fn, 12, [0, 0.5], [1.0, 0.5], rr, 'LOW')]


def it_lemon(name, hi):
    rr = 0.03; Rf = lambda th: 0.085
    fn = lambda x, y, d, rho, th: (0.042 * prof(d, rr, 2.0) + 0.004 * (1 - rho * rho), 0.0, rho)
    if hi: return [polar(name + "_hi", Rf, fn, 96, [i / 8 for i in range(8)], [1 - i / 30 for i in range(30)], rr, 'HIGH', MATS['lemon'])]
    return [polar(name, Rf, fn, 10, [0, 0.5], [1.0], rr, 'LOW')]


def it_provoleta(name, hi):
    rr = 0.03; Rf = lambda th: 0.235 * (1 + 0.02 * fbm(math.cos(th) * 2, math.sin(th) * 2))
    def fn(x, y, d, rho, th):
        e = prof(d, rr); d1, _ = vor(x * 14, y * 14, 5.0); bub = (1 - min(d1 / 0.55, 1.0)) ** 0.8
        ring = math.exp(-((rho - 0.9) / 0.06) ** 2)
        return 0.05 * e + e * (0.008 * bub + 0.006 * ring), bub, rho
    if hi: return [polar(name + "_hi", Rf, fn, 200, [i / 10 for i in range(10)], [1 - i / 70 for i in range(70)], rr, 'HIGH', MATS['provoleta'])]
    return [polar(name, Rf, fn, 16, [0, 0.5], [1.0, 0.5], rr, 'LOW')]


def it_bread(name, hi):
    Lb, r0, sq = 0.62, 0.11, 0.8; path = lambda t: Vector(((t - .5) * Lb, 0, r0 * sq))
    def rad(t, a):
        r = r0 * max(math.sin(PI * min(max(t, 0.02), 0.98)), 0.0) ** 0.45; k = 0.0
        if hi:
            da = a - PI / 2
            if abs(da) < 1.2:
                for tc in (0.27, 0.5, 0.73):
                    u = (t - tc - 0.07 * da) / 0.022; w = (1 - (da / 1.2) ** 2)
                    k = max(k, math.exp(-u * u) * w); r += r0 * w * (0.10 * math.exp(-(u - 1.2) ** 2) - 0.05 * math.exp(-u * u))
            r *= 1 + 0.02 * fbm(t * 6, a)
        return r, k, 0.0
    if hi: return [tube(name + "_hi", path, rad, [i / 260 for i in range(261)], 48, 'HIGH', squash=sq, mat=MATS['bread'])]
    return [tube(name, path, rad, [0.02, .1, .22, .36, .5, .64, .78, .9, .98], 8, 'LOW', squash=sq)]


def it_half(name, hi):
    a, b, rr = 0.30, 0.115, 0.05
    Rf = lambda th: (abs(math.cos(th) / a) ** 2.3 + abs(math.sin(th) / b) ** 2.3) ** (-1 / 2.3)
    fn = lambda x, y, d, rho, th: (0.07 * prof(d, rr) + (0.002 * fbm(x * 30, y * 30) if hi else 0), 0.0, rho)
    if hi: return [polar(name + "_hi", Rf, fn, 140, [i / 10 for i in range(10)], [1 - i / 40 for i in range(40)], rr, 'HIGH', MATS['crumb'])]
    return [polar(name, Rf, fn, 12, [0, 0.5], [1.0, 0.5], rr, 'LOW')]


def it_chimi(name, hi):
    path = lambda t: Vector((0, 0, t * 0.26)); rad = lambda t, a: (0.145, 0.0, 0.0)
    if hi: return [tube(name + "_hi", path, rad, [i / 20 for i in range(21)], 48, 'HIGH', cap_start=False, flatcap=True, up=Vector((1, 0, 0)), mat=MATS['chimi'])]
    return [tube(name, path, rad, [0, 1], 10, 'LOW', cap_start=False, flatcap=True, up=Vector((1, 0, 0)))]


ITEMS = [  # name, atlas, builder
    ("tiraA", 'A', lambda n, hi: it_tira(n, 3, hi)), ("tiraB", 'A', lambda n, hi: it_tira(n, 8, hi)), ("vacio", 'A', it_vacio),
    ("chorA", 'A', lambda n, hi: it_chorizo(n, 1, hi)), ("chorB", 'A', lambda n, hi: it_chorizo(n, 2, hi)), ("morc", 'A', it_morcilla),
    ("braid", 'B', it_braid), ("ring", 'B', it_ring), ("kidA", 'B', lambda n, hi: it_kidney(n, True, hi)), ("kidB", 'B', lambda n, hi: it_kidney(n, False, hi)),
    ("molA", 'B', lambda n, hi: it_molleja(n, 1, hi)), ("molB", 'B', lambda n, hi: it_molleja(n, 6, hi)), ("lemon", 'B', it_lemon),
    ("prov", 'B', it_provoleta), ("bread", 'B', it_bread), ("half", 'B', it_half), ("chimi", 'B', it_chimi),
]
G = 2.805   # bar tops (roblox y)
INST = [  # item, roblox x, z, yaw deg (0 = item long axis along roblox +X; -90 = along roblox +Z), base y
    ("tiraA", -0.90, -0.95, -88, G), ("tiraB", -0.55, -0.97, -91.5, G), ("tiraA", -0.20, -0.93, 91, G),
    ("vacio", 0.55, -1.15, -86, G),
    ("chorA", -0.98, 0.30, -84, G), ("chorB", -0.80, 0.26, 93, G), ("chorA", -0.615, 0.31, 97, G), ("chorB", -0.43, 0.27, -92, G),
    ("chorA", -0.245, 0.29, -95, G), ("chorB", -0.06, 0.32, 86, G),
    ("morc", 0.36, 0.25, 80, G), ("morc", 0.82, 0.30, -100, G),
    ("braid", -0.93, 1.30, -87, G), ("braid", -0.68, 1.33, 86, G), ("ring", -0.38, 1.62, 20, G),
    ("kidA", -0.33, 0.85, 30, G), ("kidB", 0.02, 0.95, -40, G), ("kidA", -0.10, 1.30, 160, G),
    ("molA", 0.38, 0.95, 10, G), ("molB", 0.62, 0.85, 70, G), ("molA", 0.50, 1.15, 200, G), ("molB", 0.80, 1.08, -30, G), ("molB", 0.30, 1.32, 120, G),
    ("lemon", 0.52, 1.45, 15, G), ("prov", 0.95, 1.60, 0, 2.87),
    ("bread", -0.10, -3.32, 12, 3.065), ("half", -0.22, -2.98, 8, 3.065), ("half", -0.14, -2.76, -172, 3.065),
    ("chimi", -0.70, -2.65, 0, 2.99),
]


def clear(colname):
    c = coll(colname)
    for o in list(c.objects):
        me = o.data; bpy.data.objects.remove(o, do_unlink=True)
        if me and me.users == 0: bpy.data.meshes.remove(me)


def build(only=None, hi=True, lo=True):
    """Build unique items on the bake stage (spaced along Y). Returns tri counts."""
    if not MATS: make_materials()
    if only is None:
        if hi: clear('HIGH')
        if lo: clear('LOW')
    info = {}
    for idx, (name, atlas, fn) in enumerate(ITEMS):
        if only and name not in only: continue
        off = Vector((0, idx * 1.5, 0))
        for want, flag in ((hi, True), (lo, False)):
            if not want: continue
            for nm in [o.name for o in list(coll('HIGH' if flag else 'LOW').objects) if o.name == name or o.name.startswith(name + "_")]:
                o = bpy.data.objects[nm]; bpy.data.objects.remove(o, do_unlink=True)
            obs = fn(name, flag)
            for o in obs: o.location = Vector(o.location) + off; o["item"] = name; o["atlas"] = atlas
            if not flag: info[name] = sum(len(p.vertices) - 2 for p in obs[0].data.polygons)
    return info
