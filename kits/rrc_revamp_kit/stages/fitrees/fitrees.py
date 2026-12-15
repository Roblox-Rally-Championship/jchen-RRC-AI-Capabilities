# Finnish tree cards for RRC (2026-12-10). Runs inside Blender (MCP execute). Builds procedural Scots pine, Norway spruce,
# silver birch and roadside brush from the reference traits (Street View Ouninpohjantie, Rally Finland photos, Finnish
# forest statistics), renders each orthographically with a transparent background, and writes PNG cards.
#   Scots pine: tall straight trunk, grey-brown fissured lower bark turning orange-red higher up, bare for 55-65 % of its
#               height, irregular flat-topped crown of blue-green needle clumps, a few dead stubs lower down.
#   Norway spruce: dark green, dense, narrow cone, branches down most of the trunk drooping in curtains, tips turned up.
#   Silver birch: white bark with black horizontal marks and a dark rough base, light-green loose crown with hanging twigs.
#   Brush: clumps of birch/alder/willow saplings, 2.5-5 m (dense at the road edge in Street View).
import bpy, bmesh, math, random, os
from mathutils import Vector, noise

OUT = r"C:\Users\cc\OneDrive\Documents\ROBLOXDEV\rrc_revamp_kit\stages\fitrees"
os.makedirs(OUT, exist_ok=True)


def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials): bpy.data.materials.remove(m)


def mat_bark(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.95
    att = N.new("ShaderNodeAttribute"); att.attribute_name = "Col"
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 18.0; nz.inputs["Detail"].default_value = 8.0
    mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 0.55
    L.new(att.outputs["Color"], mul.inputs[6]); L.new(nz.outputs["Color"], mul.inputs[7]); L.new(mul.outputs[2], b.inputs["Base Color"])
    return m


def mat_leaf(name, scale=26.0, cut=0.47):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.85
    try: b.inputs["Subsurface Weight"].default_value = 0.15
    except Exception: pass
    att = N.new("ShaderNodeAttribute"); att.attribute_name = "Col"
    # noise in object space, `scale` features per metre: small ragged holes like real needles / leaves (not tree-sized blobs)
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 10.0; nz.inputs["Roughness"].default_value = 0.7
    nz2 = N.new("ShaderNodeTexNoise"); nz2.inputs["Scale"].default_value = scale * 0.18; nz2.inputs["Detail"].default_value = 3.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"]); L.new(tc.outputs["Object"], nz2.inputs["Vector"])
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs["Factor"].default_value = 0.75
    L.new(att.outputs["Color"], mix.inputs[6]); L.new(nz.outputs["Color"], mix.inputs[7]); L.new(mix.outputs[2], b.inputs["Base Color"])
    add = N.new("ShaderNodeMath"); add.operation = "MULTIPLY_ADD"; add.inputs[1].default_value = 0.6
    L.new(nz2.outputs["Fac"], add.inputs[0]); L.new(nz.outputs["Fac"], add.inputs[2])
    gt = N.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = cut * 0.35
    L.new(add.outputs[0], gt.inputs[0]); L.new(gt.outputs[0], b.inputs["Alpha"])
    try: m.surface_render_method = "DITHERED"
    except Exception: m.blend_method = "CLIP"
    return m


class Builder:
    def __init__(self): self.bm = bmesh.new(); self.col = self.bm.loops.layers.color.new("Col"); self.mat = self.bm.faces.layers.int.new("mi")

    def tube(self, pts, radii, colf, sides=7, mi=0):
        rings = []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = t.orthogonal().normalized(); b = t.cross(a)
            ring = []
            for s in range(sides):
                ang = 2 * math.pi * s / sides
                ring.append(self.bm.verts.new(p + (a * math.cos(ang) + b * math.sin(ang)) * radii[i]))
            rings.append((ring, p))
        for i in range(len(rings) - 1):
            r0, p0 = rings[i]; r1, p1 = rings[i + 1]
            for s in range(sides):
                f = self.bm.faces.new((r0[s], r0[(s + 1) % sides], r1[(s + 1) % sides], r1[s]))
                f[self.mat] = mi
                for lp in f.loops: c = colf(lp.vert.co); lp[self.col] = (c[0], c[1], c[2], 1.0)

    def blob(self, c, r, col, mi=1, squash=(1, 1, 1), jit=0.25, sprig=None):
        """foliage clump as a spray of small sprig quads (not a solid sphere): denser at the outer shell, lighter on top,
        darker inside, random facing. sprig = (length, width) in metres; default leafy rhombi."""
        L_, W_ = sprig or (0.32, 0.2)
        n = int(max(18, 70 * (r ** 2) / max(L_ * W_ * 4, 0.02)))
        n = min(n, 420)
        for _ in range(n):
            d = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized()
            rr = r * (0.55 + 0.45 * random.random() ** 0.5)
            p = c + Vector((d.x * rr * squash[0], d.y * rr * squash[1], d.z * rr * squash[2]))
            t = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.6, 0.6))).normalized()
            u = t.cross(d).normalized() if t.cross(d).length > 1e-3 else Vector((1, 0, 0))
            l = L_ * random.uniform(0.7, 1.3); w = W_ * random.uniform(0.7, 1.3)
            vs = [self.bm.verts.new(p - t * l / 2), self.bm.verts.new(p + u * w / 2), self.bm.verts.new(p + t * l / 2), self.bm.verts.new(p - u * w / 2)]
            f = self.bm.faces.new(vs); f[self.mat] = mi
            outer = (rr / r - 0.55) / 0.45                         # 0 inside .. 1 shell
            up = max(-1.0, min(1.0, d.z))
            shade = (0.45 + 0.4 * outer) * (0.85 + 0.25 * up) * random.uniform(0.85, 1.15)
            for lp in f.loops: lp[self.col] = (col[0] * shade, col[1] * shade, col[2] * shade, 1.0)

    def finish(self, name, mats):
        me = bpy.data.meshes.new(name); self.bm.to_mesh(me); self.bm.free()
        for m in mats: me.materials.append(m)
        mi = me.attributes.get("mi")
        if mi:
            for i, p in enumerate(me.polygons): p.material_index = mi.data[i].value
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def curve(p0, d, length, n, bend, droop):
    pts = [p0]; dirv = d.normalized()
    for i in range(1, n + 1):
        dirv = (dirv + Vector((random.uniform(-bend, bend), random.uniform(-bend, bend), -droop))).normalized()
        pts.append(pts[-1] + dirv * (length / n))
    return pts


def scots_pine(seed, H=22.0):
    random.seed(seed); B = Builder()
    clear_h = random.uniform(0.56, 0.66) * H
    # trunk: slight lean and kinks, orange-red above ~40 %, grey-brown fissured below
    pts, x, y = [], 0.0, 0.0
    for i in range(23):
        z = H * i / 22; x += random.uniform(-0.05, 0.05); y += random.uniform(-0.05, 0.05); pts.append(Vector((x, y, z)))
    radii = [0.26 * (1 - 0.82 * (i / 22)) + 0.03 for i in range(23)]
    def tcol(p):
        t = max(0.0, min(1.0, (p.z / H - 0.28) / 0.22))
        lo = (0.27, 0.22, 0.19); hi = (0.78, 0.43, 0.24)
        return tuple(lo[k] * (1 - t) + hi[k] * t for k in range(3))
    B.tube(pts, radii, tcol, sides=8)
    # dead stubs on the bare trunk
    for _ in range(random.randint(4, 8)):
        z = random.uniform(0.25, 0.9) * clear_h; a = random.uniform(0, 6.28)
        p0 = Vector((x * z / H, y * z / H, z)); d = Vector((math.cos(a), math.sin(a), random.uniform(-0.3, 0.1)))
        B.tube([p0, p0 + d * random.uniform(0.3, 0.9)], [0.035, 0.012], lambda p: (0.3, 0.27, 0.24), sides=4)
    # crown: branches from clear_h to the top, ascending low, horizontal high; flat irregular top
    nb = random.randint(11, 15)
    zs = sorted(random.uniform(0, 1) ** 0.8 for _ in range(nb))
    for i in range(nb):
        f = zs[i]; z = clear_h + f * (H - clear_h) * 0.95; a = random.uniform(0, 6.28)
        L = (1.0 - 0.45 * f) * random.uniform(2.8, 5.4) * (H / 22)
        up = random.uniform(0.15, 0.55) if f < 0.6 else random.uniform(0.0, 0.3)
        p0 = Vector((x * z / H, y * z / H, z)); d = Vector((math.cos(a), math.sin(a), up))
        bp = curve(p0, d, L, 4, 0.35, -0.05)
        B.tube(bp, [0.08 * (1 - 0.6 * f), 0.06, 0.045, 0.03, 0.02], tcol, sides=5)
        # needle clumps sit on the outer two thirds of each branch, flattened (pine "clouds")
        for k in range(random.randint(7, 11)):
            t = random.uniform(0.3, 1.0); idx = t * (len(bp) - 1); i0 = int(idx); i1 = min(i0 + 1, len(bp) - 1)
            c = bp[i0].lerp(bp[i1], idx - i0) + Vector((random.uniform(-.5, .5), random.uniform(-.5, .5), random.uniform(0.0, 0.4)))
            r = random.uniform(0.55, 0.95) * (H / 22)
            g = random.uniform(0.85, 1.1)
            B.blob(c, r, (0.2 * g, 0.29 * g, 0.18 * g), squash=(1.25, 1.25, 0.6), sprig=(0.34, 0.12))
    # top cluster
    for k in range(4):
        B.blob(Vector((x + random.uniform(-.6, .6), y + random.uniform(-.6, .6), H * random.uniform(0.93, 1.0))), random.uniform(0.6, 0.9), (0.2, 0.29, 0.18), squash=(1.2, 1.2, 0.7), sprig=(0.34, 0.12))
    return B.finish("ScotsPine", [mat_bark("bark_pine"), mat_leaf("needle_pine", 9.0, 0.47)])


def norway_spruce(seed, H=20.0):
    random.seed(seed); B = Builder()
    pts = [Vector((random.uniform(-.03, .03), random.uniform(-.03, .03), H * i / 20)) for i in range(21)]
    B.tube(pts, [(0.24 * (1 - 0.92 * i / 20) + 0.015) * min(1.0, (H / 20) ** 0.8) for i in range(21)], lambda p: (0.26, 0.22, 0.2), sides=7)
    base = random.uniform(0.8, 1.6); z = base; first = True
    while z < H - 0.3:
        f = (z - base) / (H - base); R = (1 - f) ** 0.95 * random.uniform(2.6, 3.2) * (H / 20) + 0.25
        nwh = random.randint(5, 7); a0 = random.uniform(0, 6.28)
        for j in range(nwh):
            if random.random() < 0.12: continue                     # a missing branch now and then (ragged outline)
            R_ = R * random.uniform(0.72, 1.28)
            a = a0 + 2 * math.pi * j / nwh + random.uniform(-.25, .25); p0 = Vector((0, 0, z))
            d = Vector((math.cos(a), math.sin(a), -0.15 if f < 0.7 else 0.1))
            bp = curve(p0, d, R_, 4, 0.12, 0.06 if f < 0.7 else 0.0)
            bp[-1] = bp[-1] + Vector((0, 0, 0.25 * R_ / 3))          # tips turn up
            B.tube(bp, [0.06, 0.045, 0.03, 0.02, 0.012], lambda p: (0.24, 0.2, 0.17), sides=4)
            # hanging curtains of shoots along the branch: tall, narrow, dark clumps
            nk = max(3, int(R_ / 0.35))
            for k in range(nk):
                t = 0.15 + 0.85 * k / max(nk - 1, 1); idx = t * (len(bp) - 1); i0 = int(idx); i1 = min(i0 + 1, len(bp) - 1)
                c = bp[i0].lerp(bp[i1], idx - i0) + Vector((random.uniform(-.12, .12), random.uniform(-.12, .12), -0.3 * (1 - f)))
                r = (0.26 + 0.2 * (1 - f)) * random.uniform(0.8, 1.2) * (H / 20)
                g = random.uniform(0.8, 1.2)
                B.blob(c, max(r, 0.22), (0.11 * g, 0.2 * g, 0.11 * g), squash=(1.0, 1.0, 1.6), sprig=(0.3 * min(1.0, H / 20 + 0.25), 0.08 * min(1.0, H / 20 + 0.25)))
        z += random.uniform(0.5, 0.75)
    B.blob(Vector((0, 0, H - 0.2)), 0.35, (0.11, 0.2, 0.11), squash=(0.7, 0.7, 1.6), sprig=(0.3, 0.08))
    return B.finish("NorwaySpruce", [mat_bark("bark_spruce"), mat_leaf("needle_spruce", 11.0, 0.44)])


def silver_birch(seed, H=16.0):
    random.seed(seed); B = Builder()
    pts, x = [], 0.0
    lean = Vector((random.uniform(-.25, .25), random.uniform(-.25, .25), 0))
    for i in range(19):
        t = i / 18; pts.append(Vector((0, 0, H * t)) + lean * t * t * 3 + Vector((random.uniform(-.04, .04), random.uniform(-.04, .04), 0)))
    def bcol(p):
        if p.z < 1.2 + random.uniform(0, 0.6): return (0.16, 0.14, 0.13)            # dark, rough base
        dark = noise.noise(Vector((p.x * 3, p.y * 3, p.z * 9))) > 0.42                # black lenticel bands
        return (0.08, 0.08, 0.08) if dark else (0.86, 0.85, 0.8)
    B.tube(pts, [0.17 * (1 - 0.85 * i / 18) + 0.02 for i in range(19)], bcol, sides=8)
    nb = random.randint(18, 26); start = random.uniform(0.35, 0.45) * H
    for i in range(nb):
        f = i / (nb - 1); z = start + f * (H - start) * 0.95; a = random.uniform(0, 6.28)
        p0 = pts[int(z / H * 18)]; L = (1 - 0.6 * abs(f - 0.35)) * random.uniform(2.6, 4.4) * (H / 16)
        d = Vector((math.cos(a), math.sin(a), random.uniform(0.25, 0.7)))
        bp = curve(p0, d, L, 4, 0.3, 0.12)                                         # ascending, then arching over
        B.tube(bp, [0.05, 0.035, 0.025, 0.015, 0.01], lambda p: (0.35, 0.3, 0.28), sides=4)
        for k in range(random.randint(8, 12)):
            t = random.uniform(0.3, 1.0); idx = t * (len(bp) - 1); i0 = int(idx); i1 = min(i0 + 1, len(bp) - 1)
            c = bp[i0].lerp(bp[i1], idx - i0) + Vector((random.uniform(-.6, .6), random.uniform(-.6, .6), random.uniform(-1.1, 0.0)))
            g = random.uniform(0.85, 1.15)
            B.blob(c, random.uniform(0.45, 0.7) * (H / 16), (0.42 * g, 0.58 * g, 0.2 * g), squash=(0.9, 0.9, 1.5), sprig=(0.12, 0.09))
    return B.finish("SilverBirch", [mat_bark("bark_birch"), mat_leaf("leaf_birch", 8.0, 0.5)])


def brush(seed, H=4.0):
    random.seed(seed); B = Builder()
    for s in range(random.randint(5, 8)):
        a = random.uniform(0, 6.28); h = H * random.uniform(0.6, 1.0); p0 = Vector((math.cos(a), math.sin(a), 0)) * random.uniform(0, 0.6)
        d = Vector((math.cos(a) * 0.3, math.sin(a) * 0.3, 1)); bp = curve(p0, d, h, 4, 0.15, 0.0)
        birch = random.random() < 0.5
        B.tube(bp, [0.05, 0.04, 0.03, 0.02, 0.012], (lambda p: (0.8, 0.78, 0.74)) if birch else (lambda p: (0.3, 0.27, 0.24)), sides=4)
        for k in range(9):
            t = 0.25 + 0.75 * k / 8; idx = t * (len(bp) - 1); i0 = int(idx); i1 = min(i0 + 1, len(bp) - 1)
            c = bp[i0].lerp(bp[i1], idx - i0) + Vector((random.uniform(-.35, .35), random.uniform(-.35, .35), 0))
            g = random.uniform(0.8, 1.1); col = (0.36 * g, 0.52 * g, 0.17 * g) if birch else (0.22 * g, 0.38 * g, 0.13 * g)
            B.blob(c, random.uniform(0.28, 0.45) * (H / 4), col, squash=(1, 1, 1.1), sprig=(0.075, 0.055))
    return B.finish("RoadsideBrush", [mat_bark("bark_brush"), mat_leaf("leaf_brush", 8.0, 0.5)])


def render(obj, name, px_h=1024):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
    sc.render.film_transparent = True; sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xmin = min(v.x for v in bb); xmax = max(v.x for v in bb); zmin = min(v.z for v in bb); zmax = max(v.z for v in bb)
    w = max(abs(xmin), abs(xmax)) * 2 * 1.02; h = (zmax - min(0.0, zmin)) * 1.01
    cam_d = bpy.data.cameras.new("cam"); cam_d.type = "ORTHO"; cam_d.ortho_scale = max(w, h)
    cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (0, -60, h / 2); cam.rotation_euler = (math.radians(90), 0, 0)
    cam_d.shift_y = 0.0
    sc.render.resolution_y = px_h; sc.render.resolution_x = max(64, int(round(px_h * w / h))) if w < h else px_h
    if w >= h: sc.render.resolution_y = max(64, int(round(px_h * h / w)))
    # light: soft sky + a sun from the front-top-left (cards are seen from both sides, so keep it frontal)
    if not sc.world: sc.world = bpy.data.worlds.new("W")
    sc.world.use_nodes = True; bg = sc.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.62, 0.7, 0.8, 1); bg.inputs[1].default_value = 1.1
    sd = bpy.data.lights.new("sun", "SUN"); sd.energy = 3.2; sd.angle = math.radians(8)
    sun = bpy.data.objects.new("sun", sd); sc.collection.objects.link(sun); sun.rotation_euler = (math.radians(50), 0, math.radians(-25))
    path = os.path.join(OUT, name + ".png"); sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in (cam, sun): bpy.data.objects.remove(o, do_unlink=True)
    return dict(name=name, w=w, h=h, ratio=w / h, file=path, res=(sc.render.resolution_x, sc.render.resolution_y))


def run(which=None):
    jobs = [("fi_pine_a", scots_pine, 11, 22.0), ("fi_pine_b", scots_pine, 23, 24.0), ("fi_pine_c", scots_pine, 37, 19.0),
            ("fi_spruce_a", norway_spruce, 5, 20.0), ("fi_spruce_b", norway_spruce, 17, 23.0), ("fi_spruce_young", norway_spruce, 29, 7.0),
            ("fi_birch_a", silver_birch, 3, 16.0), ("fi_birch_b", silver_birch, 41, 14.0),
            ("fi_brush_a", brush, 7, 4.0), ("fi_brush_b", brush, 13, 3.2)]
    out = []
    for name, fn, seed, H in jobs:
        if which and name not in which: continue
        clear(); o = fn(seed, H); out.append(render(o, name))
    return out
