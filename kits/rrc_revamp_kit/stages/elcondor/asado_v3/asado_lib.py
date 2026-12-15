# RRC El Condor parrilla, food v3: helpers (mesh generators + shader node builder).
# Run inside Blender. Units = studs. Roblox (x, y, z) -> Blender (x, -z, y).
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, noise as mnoise

DIR = r"C:\Users\cc\OneDrive\Documents\ROBLOXDEV\rrc_revamp_kit\stages\elcondor\asado_v3"


def R(x, y, z): return Vector((x, -z, y))


def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def fbm(x, y, z=0.0, octv=3): return mnoise.fractal(Vector((x, y, z)), 1.0, 2.0, octv)


def vor(x, y, z=0.0):
    d, _ = mnoise.voronoi(Vector((x, y, z)))
    return d[0], d[1]


def smooth(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


def prof(d, rr, p=2.4):
    if d >= rr: return 1.0
    u = 1.0 - max(d, 0.0) / rr
    return (1.0 - u ** p) ** (1.0 / p)


def wall_ds(rr, n): return [rr * (1 - math.cos(i / n * math.pi / 2)) for i in range(n + 1)]


def get_scene():
    sc = bpy.data.scenes.get("ASADO3") or bpy.data.scenes.new("ASADO3")
    bpy.context.window.scene = sc
    return sc


def coll(name):
    sc = get_scene()
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
    if c.name not in sc.collection.children: sc.collection.children.link(c)
    return c


def make_obj(name, V, faces, col, uv_vert=None, uv_corner=None, attrs=None, mat=None, recalc=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], faces); me.update()
    if recalc:
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    layer = me.uv_layers.new(name="UVMap")
    if uv_vert:
        for li, loop in enumerate(me.loops): layer.data[li].uv = uv_vert[loop.vertex_index]
    elif uv_corner:
        # uv_corner: dict face index -> list of uvs in the face's original vertex order
        for p in me.polygons:
            src = faces[p.index]; uvs = uv_corner[p.index]
            for li in p.loop_indices:
                layer.data[li].uv = uvs[src.index(me.loops[li].vertex_index)]
    if attrs:
        ca = me.color_attributes.new("ka", 'FLOAT_COLOR', 'POINT')
        for i, (k, m) in enumerate(attrs): ca.data[i].color = (k, m, 0.0, 1.0)
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); coll(col).objects.link(ob)
    if mat: me.materials.append(mat)
    return ob


def axis_samples(Ltot, rr, nwall, ninner):
    w = wall_ds(rr, nwall)
    inner = [rr + (Ltot - 2 * rr) * i / ninner for i in range(1, ninner)]
    xs = w + inner + [Ltot - d for d in reversed(w)]
    return [x - Ltot / 2 for x in xs]


def grid_from_points(name, rows, attrs, col, mat=None):
    """rows[j][i] = Vector; x grows with i, y grows with j (so faces point +z)."""
    nyv = len(rows); nxv = len(rows[0]); idx = lambda i, j: j * nxv + i
    V = [p for row in rows for p in row]
    U = []
    for j in range(nyv):
        acc = [0.0]
        for i in range(1, nxv): acc.append(acc[-1] + (rows[j][i] - rows[j][i - 1]).length)
        mid = acc[nxv // 2]; U.append([a - mid for a in acc])
    W = [[0.0] * nxv for _ in range(nyv)]
    for i in range(nxv):
        acc = [0.0]
        for j in range(1, nyv): acc.append(acc[-1] + (rows[j][i] - rows[j - 1][i]).length)
        mid = acc[nyv // 2]
        for j in range(nyv): W[j][i] = acc[j] - mid
    uv = [(U[j][i], W[j][i]) for j in range(nyv) for i in range(nxv)]
    faces = [(idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)) for j in range(nyv - 1) for i in range(nxv - 1)]
    return make_obj(name, V, faces, col, uv_vert=uv, attrs=attrs, mat=mat)


def grid(name, L, W, rr, nx, ny, nwall, fn, col, mat=None, rrx=None):
    xs = axis_samples(L, rrx or rr, nwall, nx); ys = axis_samples(W, rr, nwall, ny)
    rows = []; A = []
    for y in ys:
        row = []
        for x in xs:
            p, k, m = fn(x, y, L / 2 - abs(x), W / 2 - abs(y)); row.append(p); A.append((k, m))
        rows.append(row)
    return grid_from_points(name, rows, A, col, mat)


def polar(name, Rf, fn, nth, wall_q, inner_fr, rr, col, mat=None):
    """Rf(theta) outline radius. fn(x, y, d, rho, theta) -> (z, k, m). Rings go edge -> centre."""
    spec = [('w', rr * (1 - math.cos(q * math.pi / 2))) for q in wall_q] + [('i', f) for f in inner_fr]
    V = []; A = []; rings = []
    for kind, val in spec:
        ring = []
        for k in range(nth):
            th = 2 * math.pi * k / nth; Rr = Rf(th)
            d = val if kind == 'w' else rr + (Rr - rr) * (1 - val)
            rho = 1 - d / Rr
            x, y = rho * Rr * math.cos(th), rho * Rr * math.sin(th)
            z, kk, m = fn(x, y, d, rho, th)
            ring.append(len(V)); V.append(Vector((x, y, z))); A.append((kk, m))
        rings.append(ring)
    z, kk, m = fn(0.0, 0.0, Rf(0.0), 0.0, 0.0)
    c = len(V); V.append(Vector((0, 0, z))); A.append((kk, m))
    arc = [0.0] * len(V)
    for k in range(nth):
        prev = c
        for ring in reversed(rings):
            arc[ring[k]] = arc[prev] + (V[ring[k]] - V[prev]).length; prev = ring[k]
    uv = [None] * len(V)
    for ring in rings:
        for k in range(nth):
            th = 2 * math.pi * k / nth; uv[ring[k]] = (arc[ring[k]] * math.cos(th), arc[ring[k]] * math.sin(th))
    uv[c] = (0.0, 0.0)
    faces = []
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(nth): faces.append((a[k], a[(k + 1) % nth], b[(k + 1) % nth], b[k]))
    b = rings[-1]
    for k in range(nth): faces.append((b[k], b[(k + 1) % nth], c))
    return make_obj(name, V, faces, col, uv_vert=uv, attrs=A, mat=mat)


def tube(name, path, rad, ts, nside, col, closed=False, cap_start=True, cap_end=True, squash=1.0,
         up=Vector((0, 0, 1)), flatcap=False, mat=None):
    """path(t) -> Vector, rad(t, a) -> (r, k, m). a = -pi/2 is the underside (UV seam there)."""
    P = [path(t) for t in ts]; n = len(ts); V = []; A = []; S = [0.0]; rmax = 0.0
    for i in range(1, n): S.append(S[-1] + (P[i] - P[i - 1]).length)
    Tn = []
    for i in range(n):
        if closed: T = (P[(i + 1) % n] - P[i - 1]).normalized()
        else: T = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        Tn.append(T)
        u = T.cross(up)
        if u.length < 1e-4: u = Vector((1, 0, 0))
        u.normalize(); w = u.cross(T).normalized()
        for k in range(nside):
            a = -math.pi / 2 + 2 * math.pi * k / nside
            r, kk, m = rad(ts[i], a); rmax = max(rmax, r)
            V.append(P[i] + (u * math.cos(a) + w * math.sin(a) * squash) * r); A.append((kk, m))
    circ = 2 * math.pi * rmax * (1 + squash) / 2
    vk = lambda k: (k / nside - 0.5) * circ
    faces = []; uvc = {}
    segs = n if closed else n - 1
    for i in range(segs):
        j = (i + 1) % n
        s0 = S[i]; s1 = S[j] if j > i else S[-1] + (P[0] - P[-1]).length
        for k in range(nside):
            k1 = (k + 1) % nside
            uvc[len(faces)] = [(s0, vk(k)), (s0, vk(k + 1)), (s1, vk(k + 1)), (s1, vk(k))]
            faces.append((i * nside + k, i * nside + k1, j * nside + k1, j * nside + k))
    if not closed:
        for end, do in ((0, cap_start), (n - 1, cap_end)):
            if not do: continue
            r_end = rad(ts[end], math.pi / 2)[0]; sgn = -1 if end == 0 else 1
            tip = len(V); V.append(P[end] + (Tn[end] * sgn * r_end * (0.0 if flatcap else 0.6))); A.append(rad(ts[end], math.pi / 2)[1:])
            for k in range(nside):
                k1 = (k + 1) % nside
                uvc[len(faces)] = [(S[end], vk(k)), (S[end], vk(k + 1)), (S[end] + sgn * r_end, (vk(k) + vk(k + 1)) / 2)]
                faces.append((end * nside + k, end * nside + k1, tip))
    return make_obj(name, V, faces, col, uv_corner=uvc, attrs=A, mat=mat, recalc=True)


# ------------------------------------------------------------------ shader node builder
class NT:
    def __init__(s, name):
        old = bpy.data.materials.get(name)
        if old: bpy.data.materials.remove(old)
        s.mat = bpy.data.materials.new(name); s.mat.use_nodes = True
        s.t = s.mat.node_tree; s.t.nodes.clear()
        s.out = s.t.nodes.new("ShaderNodeOutputMaterial"); s.bsdf = s.t.nodes.new("ShaderNodeBsdfPrincipled")
        s.t.links.new(s.bsdf.outputs[0], s.out.inputs[0])
        tc = s.t.nodes.new("ShaderNodeTexCoord"); s.obj = tc.outputs["Object"]; s.uv = tc.outputs["UV"]
        geo = s.t.nodes.new("ShaderNodeNewGeometry"); s.nrm = geo.outputs["Normal"]

    def _set(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, sock); return
        if v is None: return
        if isinstance(v, str): v = (*srgb(v), 1.0)
        elif isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == 'RGBA': v = (*v, 1.0)
        sock.default_value = v

    def node(s, typ, ins=None, **props):
        n = s.t.nodes.new(typ)
        for k, v in props.items(): setattr(n, k, v)
        for k, v in (ins or {}).items(): s._set(n.inputs[k], v)
        return n

    def vec(s, scale=(1, 1, 1), src=None, loc=(0, 0, 0)):
        return s.node("ShaderNodeMapping", {"Vector": src or s.obj, "Location": loc, "Scale": scale}).outputs[0]

    def noise(s, scale, detail=2.0, rough=0.5, vec=None, dist=0.0):
        return s.node("ShaderNodeTexNoise", {"Vector": vec or s.obj, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist}).outputs[0]

    def vor(s, scale, feature='F1', vec=None):
        return s.node("ShaderNodeTexVoronoi", {"Vector": vec or s.obj, "Scale": scale}, feature=feature).outputs[0]

    def flecks(s, scale, thresh, size=0.3, loc=(0, 0, 0)):
        v = s.node("ShaderNodeTexVoronoi", {"Vector": s.vec(loc=loc), "Scale": scale})
        rc = s.sep(v.outputs[1])[0]
        return s.mul(s.mr(v.outputs[0], size * 0.7, size, 1.0, 0.0), s.mr(rc, thresh, thresh + 0.03))

    def math(s, op, a, b=None, clamp=False):
        n = s.node("ShaderNodeMath", {0: a}, operation=op, use_clamp=clamp)
        if b is not None: s._set(n.inputs[1], b)
        return n.outputs[0]

    def add(s, a, b): return s.math('ADD', a, b)
    def sub(s, a, b): return s.math('SUBTRACT', a, b)
    def mul(s, a, b): return s.math('MULTIPLY', a, b)

    def mr(s, v, a, b, c=0.0, d=1.0, smooth=True):
        return s.node("ShaderNodeMapRange", {"Value": v, "From Min": a, "From Max": b, "To Min": c, "To Max": d},
                      interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR').outputs[0]

    def mix(s, f, a, b): return s.node("ShaderNodeMix", {0: f, 6: a, 7: b}, data_type='RGBA').outputs[2]
    def mixf(s, f, a, b): return s.node("ShaderNodeMix", {0: f, 2: a, 3: b}, data_type='FLOAT').outputs[0]

    def ramp(s, f, stops):
        n = s.node("ShaderNodeValToRGB", {0: f}); cr = n.color_ramp
        while len(cr.elements) > 1: cr.elements.remove(cr.elements[-1])
        cr.elements[0].position = stops[0][0]; cr.elements[0].color = (*srgb(stops[0][1]), 1.0)
        for p, c in stops[1:]:
            e = cr.elements.new(p); e.color = (*srgb(c), 1.0)
        return n.outputs[0]

    def sep(s, v): return s.node("ShaderNodeSeparateXYZ", {0: v}).outputs

    def attr(s, name="ka"):
        n = s.node("ShaderNodeAttribute", attribute_name=name); o = s.sep(n.outputs["Color"]); return o[0], o[1]

    def bands(s, coord, spacing, width=0.1, soft=0.12, warp=None):
        x = coord if warp is None else s.add(coord, warp)
        a = s.math('ABSOLUTE', s.sub(s.math('FRACT', s.math('DIVIDE', x, spacing)), 0.5))
        return s.mr(a, width, width + soft, 1.0, 0.0)

    def finish(s, L):
        s._set(s.bsdf.inputs["Base Color"], L['c']); s._set(s.bsdf.inputs["Roughness"], L['r'])
        if L.get('h') is not None:
            b = s.node("ShaderNodeBump", {"Height": L['h'], "Distance": 1.0, "Strength": 1.0})
            s.t.links.new(b.outputs[0], s.bsdf.inputs["Normal"])
        return s.mat


def blend(n, f, A, B): return dict(c=n.mix(f, A['c'], B['c']), r=n.mixf(f, A['r'], B['r']), h=n.mixf(f, A['h'], B['h']))


def grill(n, L, coord, spacing=0.11, strength=0.7, char='#140d09'):
    g = n.mul(n.mul(n.bands(coord, spacing, 0.05, 0.08, warp=n.mul(n.sub(n.noise(6, 2), 0.5), 0.07)), n.mr(n.noise(13, 2), 0.36, 0.6)), strength)
    return dict(c=n.mix(g, L['c'], char), r=n.mixf(g, L['r'], 0.85), h=n.sub(L['h'], n.mul(g, 0.003)))
