# RRC El Condor parrilla, food v3: UV atlas packing, baking, final assembly, export, previews.
# exec() after asado_lib.py and asado_items.py in the same namespace.
import os
import numpy as np
PAD = 0.03


def setup_cycles(samples=16):
    sc = get_scene(); sc.render.engine = 'CYCLES'; sc.cycles.samples = samples
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
            try:
                pr.compute_device_type = t; pr.get_devices()
                if any(d.type == t for d in pr.devices):
                    for d in pr.devices: d.use = True
                    sc.cycles.device = 'GPU'; return t
            except Exception: pass
    except Exception: pass
    sc.cycles.device = 'CPU'; return 'CPU'


def pack(atlas):
    """Shelf-pack one island per low item into 0..1, same texel density for all. Returns studs per atlas side."""
    lows = [o for o in coll('LOW').objects if o.get("atlas") == atlas]
    rects = []
    for o in lows:
        uv = o.data.uv_layers.active.data; us = [d.uv[0] for d in uv]; vs = [d.uv[1] for d in uv]
        w, h = max(us) - min(us), max(vs) - min(vs); rot = h > w
        for d in uv:
            u, v = d.uv[0] - min(us), d.uv[1] - min(vs)
            d.uv = (v, w - u) if rot else (u, v)
        if rot: w, h = h, w
        rects.append([o, w + 2 * PAD, h + 2 * PAD])
    rects.sort(key=lambda r: -r[2])
    def layout(S):
        x = y = rowh = 0.0; pos = []
        for o, w, h in rects:
            if w > S: return None
            if x + w > S: x = 0.0; y += rowh; rowh = 0.0
            pos.append((x, y)); x += w; rowh = max(rowh, h)
        return pos if y + rowh <= S else None
    lo, hi = 0.1, 20.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if layout(mid): hi = mid
        else: lo = mid
    pos = layout(hi)
    for (o, w, h), (x, y) in zip(rects, pos):
        for d in o.data.uv_layers.active.data: d.uv = ((d.uv[0] + x + PAD) / hi, (d.uv[1] + y + PAD) / hi)
    return hi


def bake_target(atlas, deflate=0.0):
    sc = get_scene(); name = "BAKE_" + atlas
    old = bpy.data.objects.get(name)
    if old: bpy.data.objects.remove(old, do_unlink=True)
    bpy.ops.object.select_all(action='DESELECT'); dups = []
    for o in coll('LOW').objects:
        if o.get("atlas") != atlas: continue
        d = o.copy(); d.data = o.data.copy(); coll('BAKE').objects.link(d); dups.append(d)
    for d in dups: d.select_set(True)
    bpy.context.view_layer.objects.active = dups[0]; bpy.ops.object.join()
    tgt = dups[0]; tgt.name = name
    for v in tgt.data.vertices: v.co = v.co - v.normal * deflate
    mat = bpy.data.materials.get("bakemat_" + atlas) or bpy.data.materials.new("bakemat_" + atlas)
    mat.use_nodes = True; nt = mat.node_tree
    node = nt.nodes.get("BAKEIMG") or nt.nodes.new("ShaderNodeTexImage"); node.name = "BAKEIMG"
    nt.nodes.active = node; tgt.data.materials.clear(); tgt.data.materials.append(mat)
    return tgt, node


def bake(atlas, kinds=('color', 'normal', 'rough', 'ao'), res=2048, ext=0.05, ray=0.3):
    sc = get_scene(); tgt, node = bake_target(atlas); out = {}
    highs = [o for o in coll('HIGH').objects if o.get("atlas") == atlas]
    if sc.world is None: sc.world = bpy.data.worlds.new("W")
    sc.world.light_settings.distance = 0.12
    # the LOW originals sit on top of the sculpts: left renderable they black out the AO bake
    for c in sc.collection.children: c.hide_render = c.name not in ('HIGH', 'BAKE')
    for kind in kinds:
        nm = f"asado_{atlas}_{kind}"; img = bpy.data.images.get(nm)
        if img: bpy.data.images.remove(img)
        img = bpy.data.images.new(nm, res, res, alpha=False)
        img.colorspace_settings.name = 'sRGB' if kind == 'color' else 'Non-Color'
        node.image = img
        bpy.ops.object.select_all(action='DESELECT')
        for h in highs: h.select_set(True)
        tgt.select_set(True); bpy.context.view_layer.objects.active = tgt
        sc.cycles.samples = 96 if kind == 'ao' else 12
        kw = dict(use_selected_to_active=True, cage_extrusion=ext, max_ray_distance=ray, margin=24, use_clear=True)
        if kind == 'color': bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, **kw)
        elif kind == 'normal': bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', **kw)
        elif kind == 'rough': bpy.ops.object.bake(type='ROUGHNESS', **kw)
        else: bpy.ops.object.bake(type='AO', **kw)
        out[kind] = nm
    return out


def finish_maps(atlas, size=1024, ao_strength=0.75, jpg=True):
    """Multiply AO into colour, downsample, save JPG (PNG made SurfaceAppearances render white before)."""
    os.makedirs(DIR, exist_ok=True); paths = {}
    def px(nm):
        img = bpy.data.images[nm]; a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32); img.pixels.foreach_get(a); return img, a.reshape(-1, 4)
    ci, c = px(f"asado_{atlas}_color"); _, ao = px(f"asado_{atlas}_ao")
    aof = 1.0 - ao_strength * (1.0 - np.clip(ao[:, :1], 0, 1) ** 1.2)
    c2 = c.copy(); c2[:, :3] = c[:, :3] * aof
    fin = bpy.data.images.get(f"asado_{atlas}_final") or bpy.data.images.new(f"asado_{atlas}_final", ci.size[0], ci.size[1], alpha=False)
    fin.pixels.foreach_set(c2.ravel()); fin.update()
    for kind, nm in (('color', f"asado_{atlas}_final"), ('normal', f"asado_{atlas}_normal"), ('rough', f"asado_{atlas}_rough")):
        src, a = px(nm); n0 = src.size[0]; f = n0 // size
        a = a.reshape(size, f, size, f, 4).mean(axis=(1, 3)); a[..., 3] = 1.0
        tmp = bpy.data.images.new("_save_tmp", size, size, alpha=False); tmp.colorspace_settings.name = src.colorspace_settings.name
        tmp.pixels.foreach_set(a.astype(np.float32).ravel()); tmp.update()
        p = os.path.join(DIR, f"asado_{atlas}_{kind}.{'jpg' if jpg else 'png'}")
        tmp.filepath_raw = p; tmp.file_format = 'JPEG' if jpg else 'PNG'; tmp.save(quality=95); paths[kind] = p
        bpy.data.images.remove(tmp)
    return paths


def final_material(atlas):
    nm = "final_" + atlas; mat = bpy.data.materials.get(nm)
    if mat: bpy.data.materials.remove(mat)
    mat = bpy.data.materials.new(nm); mat.use_nodes = True; nt = mat.node_tree; b = nt.nodes["Principled BSDF"]
    def tex(kind, cs):
        n = nt.nodes.new("ShaderNodeTexImage"); p = os.path.join(DIR, f"asado_{atlas}_{kind}.jpg")
        old = bpy.data.images.get(os.path.basename(p))
        if old: bpy.data.images.remove(old)
        n.image = bpy.data.images.load(p); n.image.colorspace_settings.name = cs; return n
    nt.links.new(tex('color', 'sRGB').outputs[0], b.inputs["Base Color"]); nt.links.new(tex('rough', 'Non-Color').outputs[0], b.inputs["Roughness"])
    nm_ = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tex('normal', 'Non-Color').outputs[0], nm_.inputs["Color"]); nt.links.new(nm_.outputs[0], b.inputs["Normal"])
    return mat


PART = {'A': 'Carne', 'B': 'Achuras'}
def assemble(with_mat=True):
    clear('FINAL'); out = {}
    for atlas in ('A', 'B'):
        bpy.ops.object.select_all(action='DESELECT'); obs = []
        for item, x, z, yaw, by in INST:
            src = bpy.data.objects[item]
            if src.get("atlas") != atlas: continue
            o = src.copy(); o.data = src.data.copy(); coll('FINAL').objects.link(o)
            o.matrix_world = Matrix.Translation(R(x, by, z)) @ Matrix.Rotation(math.radians(yaw), 4, 'Z'); obs.append(o)
        for o in obs: o.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]; bpy.ops.object.join()
        o = obs[0]; o.name = PART[atlas]; o.data.name = PART[atlas]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        o.data.materials.clear()
        if with_mat: o.data.materials.append(final_material(atlas))
        o.data.calc_loop_triangles(); out[PART[atlas]] = len(o.data.loop_triangles)
    return out


def export(fname="asado_food_v3.glb"):
    sc = get_scene(); clear('MARK')
    for nm, p in (("MarkerA", (0, 0, 0)), ("MarkerB", (20, 0, 0)), ("MarkerC", (0, 0, 20))):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.2); bmesh.ops.translate(bm, vec=R(*p), verts=bm.verts)
        me = bpy.data.meshes.new(nm); bm.to_mesh(me); bm.free(); me.uv_layers.new()
        coll('MARK').objects.link(bpy.data.objects.new(nm, me))
    bpy.ops.object.select_all(action='DESELECT')
    for o in list(coll('FINAL').objects) + list(coll('MARK').objects): o.select_set(True)
    p = os.path.join(DIR, fname)
    bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', use_selection=True, export_apply=True, export_materials='NONE', export_yup=True, export_normals=True, export_texcoords=True)
    return p


def show_only(names):
    for c in get_scene().collection.children: c.hide_render = c.name not in names


def preview(fname, cam_loc, target, res=(1280, 720), lens=50, samples=48, only=None):
    """Cycles still. cam_loc / target in Blender coordinates."""
    sc = get_scene(); setup_cycles(samples); sc.cycles.use_denoising = True
    if only: show_only(only)
    cam = bpy.data.objects.get("PV_CAM")
    if not cam:
        cam = bpy.data.objects.new("PV_CAM", bpy.data.cameras.new("PV_CAM")); sc.collection.objects.link(cam)
        sun = bpy.data.objects.new("PV_SUN", bpy.data.lights.new("PV_SUN", 'SUN')); sc.collection.objects.link(sun)
        sun.data.energy = 4.0; sun.data.angle = 0.05; sun.rotation_euler = (math.radians(50), 0, math.radians(35))
    sc.camera = cam; cam.data.lens = lens; cam.data.clip_start = 0.01
    cam.location = Vector(cam_loc); d = Vector(target) - Vector(cam_loc); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if sc.world is None: sc.world = bpy.data.worlds.new("W")
    sc.world.use_nodes = True; bg = sc.world.node_tree.nodes.get("Background")
    if bg: bg.inputs[0].default_value = (0.55, 0.65, 0.8, 1); bg.inputs[1].default_value = 0.9
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 88
    p = os.path.join(DIR, fname); sc.render.filepath = p; bpy.ops.render.render(write_still=True)
    return p


def hardware():
    """Link the grill hardware built by build_bbq.py into this scene with plain materials, for preview renders only."""
    hw = coll('HW')
    cols = {"Steel": (0.05, 0.055, 0.06, 0.5, 1.0), "Iron": (0.02, 0.02, 0.02, 0.6, 1.0), "Coal": (0.02, 0.018, 0.016, 0.9, 0), "Ember": (1.0, 0.25, 0.03, 0.5, 0),
            "Bark": (0.12, 0.07, 0.04, 0.9, 0), "Board": (0.45, 0.28, 0.13, 0.7, 0), "Logo": (0.8, 0.8, 0.8, 0.5, 0)}
    for nm, (r, g, b, ro, me) in cols.items():
        o = bpy.data.objects.get(nm)
        if not o: continue
        if o.name not in hw.objects: hw.objects.link(o)
        m = bpy.data.materials.get("hw_" + nm) or bpy.data.materials.new("hw_" + nm); m.use_nodes = True
        bs = m.node_tree.nodes["Principled BSDF"]; bs.inputs["Base Color"].default_value = (r, g, b, 1); bs.inputs["Roughness"].default_value = ro; bs.inputs["Metallic"].default_value = me
        if nm == "Ember": bs.inputs["Emission Color"].default_value = (1, 0.25, 0.03, 1); bs.inputs["Emission Strength"].default_value = 3
        o.data.materials.clear(); o.data.materials.append(m)


def shots(tag=""):
    preview(f"pv_top{tag}.jpg", R(0.0, 10.6, 0.0), R(0, 2.8, 0.01), res=(1000, 1600), lens=58, samples=64, only=['FINAL', 'HW'])
    preview(f"pv_34{tag}.jpg", R(2.9, 5.2, 2.6), R(0, 2.8, 0.0), res=(1500, 950), lens=42, samples=64, only=['FINAL', 'HW'])
    preview(f"pv_board{tag}.jpg", R(1.6, 4.3, -4.6), R(-0.1, 3.05, -3.0), res=(1100, 750), lens=55, samples=64, only=['FINAL', 'HW'])
