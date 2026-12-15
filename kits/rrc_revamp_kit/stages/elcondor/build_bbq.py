# Argentine parrilla for RRC El Condor spectators. Run inside Blender. Units = studs. Roblox frame: X = Blender X,
# Roblox Y = Blender Z, Roblox Z = -Blender Y (glTF export does this). Origin = ground under the grill centre.
import bpy, bmesh, math, random
from mathutils import Vector, Matrix
random.seed(4)
OUT = r"C:\Users\cc\OneDrive\Documents\ROBLOXDEV\rrc_revamp_kit\stages\elcondor\bbq_parrilla_t1.glb"
sc = bpy.data.scenes.get("BBQ") or bpy.data.scenes.new("BBQ")
bpy.context.window.scene = sc
for o in list(sc.objects): bpy.data.objects.remove(o, do_unlink=True)
col = sc.collection
def R(x, y, z): return Vector((x, -z, y))          # Roblox -> Blender
def link(o): col.objects.link(o); return o
def mesh_from_bm(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    return link(bpy.data.objects.new(name, me))
def box(name, c, s, rot=0.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((s[0], s[2], s[1])), verts=bm.verts)
    bmesh.ops.rotate(bm, cent=Vector(), matrix=Matrix.Rotation(rot, 3, 'Z'), verts=bm.verts)
    bmesh.ops.translate(bm, vec=R(*c), verts=bm.verts); return mesh_from_bm(name, bm)
def cyl(name, c, r, h, axis='Y', seg=12, r2=None):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    if axis == 'X': bmesh.ops.rotate(bm, cent=Vector(), matrix=Matrix.Rotation(math.pi / 2, 3, 'Y'), verts=bm.verts)
    if axis == 'Z': bmesh.ops.rotate(bm, cent=Vector(), matrix=Matrix.Rotation(math.pi / 2, 3, 'X'), verts=bm.verts)
    bmesh.ops.translate(bm, vec=R(*c), verts=bm.verts); return mesh_from_bm(name, bm)
def blob(name, c, s, rough=0.25, sub=2, seed=0):
    rnd = random.Random(seed); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    for v in bm.verts:
        d = v.co.normalized(); k = 1 + rough * (math.sin(d.x * 5 + seed) * math.sin(d.y * 4 + seed * 2) * math.sin(d.z * 6) + rnd.uniform(-0.3, 0.3))
        v.co = Vector((d.x * s[0], d.z * s[2] * -1, d.y * s[1])) * k
    bmesh.ops.translate(bm, vec=R(*c), verts=bm.verts); return mesh_from_bm(name, bm)
def tube(name, pts, r, seg=10, closed_ends=True):
    """sweep a circle along roblox-space points"""
    bm = bmesh.new(); P = [R(*p) for p in pts]; rings = []
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        a = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0)); u = t.cross(a).normalized(); w = t.cross(u)
        rr = r * (0.75 if i in (0, len(P) - 1) else 1.0)
        rings.append([bm.verts.new(p + (u * math.cos(k * 2 * math.pi / seg) + w * math.sin(k * 2 * math.pi / seg)) * rr) for k in range(seg)])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(seg): bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    if closed_ends:
        for ring, cap in ((rings[0], P[0]), (rings[-1], P[-1])):
            cv = bm.verts.new(cap)
            for k in range(seg): bm.faces.new((ring[k], ring[(k + 1) % seg], cv))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return mesh_from_bm(name, bm)

GT = 2.80   # grate top (roblox Y)
# ---------------- parrilla (steel firebox on legs) ----------------
box("Steel_Floor", (0, 2.0, 0), (2.6, 0.08, 4.4))
box("Steel_WallL", (-1.3, 2.5, 0), (0.08, 1.0, 4.4)); box("Steel_WallR", (1.3, 2.5, 0), (0.08, 1.0, 4.4))
box("Steel_WallF", (0, 2.5, -2.2), (2.68, 1.0, 0.08)); box("Steel_WallB", (0, 2.5, 2.2), (2.68, 1.0, 0.08))
box("Steel_Lip", (-1.38, 3.02, 0), (0.16, 0.05, 4.6)); box("Steel_Lip", (1.38, 3.02, 0), (0.16, 0.05, 4.6))
box("Steel_Lip", (0, 3.02, -2.26), (2.9, 0.05, 0.14)); box("Steel_Lip", (0, 3.02, 2.26), (2.9, 0.05, 0.14))
for sx in (-1.18, 1.18):
    for sz in (-2.08, 2.08): box("Steel_Leg", (sx, 1.0, sz), (0.12, 2.0, 0.12))
box("Steel_Shelf", (0, 0.55, 0), (2.4, 0.05, 4.2))
box("Steel_Tray", (0, 2.62, 0), (2.3, 0.04, 0.1))           # grease channel across the front of the grate
# grate: V-channel bars across the box (along X), two side rails along Z
for i in range(18):
    z = -1.9 + i * 0.2235
    tube("Iron_Bar", [(-1.15, GT - 0.03, z), (1.15, GT - 0.03, z)], 0.035, 6)
for x in (-1.15, 1.15): box("Iron_Rail", (x, GT - 0.06, 0), (0.06, 0.08, 4.0))
# crank wheel to raise the grate (front)
wheel = []
for k in range(16):
    a0, a1 = k / 16 * 2 * math.pi, (k + 1) / 16 * 2 * math.pi
for k in range(12):
    a = k / 12 * 2 * math.pi
tube("Iron_Wheel", [(-1.55, 2.6 + 0.32 * math.sin(a), -2.0 + 0.32 * math.cos(a)) for a in [k / 20 * 2 * math.pi for k in range(21)]], 0.03, 6, False)
for a in (0, math.pi / 2): tube("Iron_Spoke", [(-1.55, 2.6 + 0.32 * math.sin(a), -2.0 + 0.32 * math.cos(a)), (-1.55, 2.6 - 0.32 * math.sin(a), -2.0 - 0.32 * math.cos(a))], 0.025, 6)
tube("Iron_Axle", [(-1.34, 2.6, -2.0), (-1.6, 2.6, -2.0)], 0.04, 8)
box("Logo_Plate", (-1.36, 2.45, 0.4), (0.03, 0.42, 1.5))
# coals in the firebox and logs on the shelf
for i in range(70):
    x, z = random.uniform(-1.1, 1.1), random.uniform(-1.9, 1.9)
    s = random.uniform(0.07, 0.15)
    blob("Coal" if random.random() > 0.3 else "Ember", (x, 2.07 + s * 0.6, z), (s, s * 0.7, s * 1.1), 0.3, 1, i)
for i, (x, y) in enumerate([(-0.6, 0.72), (0, 0.72), (0.6, 0.72), (-0.3, 1.0), (0.3, 1.0)]):
    cyl("Bark_Log", (x, y, random.uniform(-0.3, 0.3)), 0.14 + random.uniform(-0.02, 0.03), random.uniform(2.6, 3.4), 'Z', 9)
# ---------------- brasero (coal basket) at +Z ----------------
BZ = 3.15
for k in range(12):
    a = k / 12 * 2 * math.pi
    tube("Iron_Bar", [(0.5 * math.cos(a), 1.9, BZ + 0.5 * math.sin(a)), (0.5 * math.cos(a), 2.9, BZ + 0.5 * math.sin(a))], 0.025, 5)
for y in (1.9, 2.4, 2.9):
    tube("Iron_Ring", [(0.5 * math.cos(a), y, BZ + 0.5 * math.sin(a)) for a in [k / 20 * 2 * math.pi for k in range(21)]], 0.03, 6, False)
for k in range(3):
    a = k / 3 * 2 * math.pi + 0.3
    tube("Iron_Leg", [(0.45 * math.cos(a), 1.9, BZ + 0.45 * math.sin(a)), (0.6 * math.cos(a), 0, BZ + 0.6 * math.sin(a))], 0.04, 6)
box("Iron_BrazierFloor", (0, 1.9, BZ), (0.9, 0.04, 0.9))
for i in range(5):
    a = i / 5 * math.pi
    ob = cyl("Bark_Log", (0.05 * math.cos(a), 2.15 + i * 0.12, BZ), 0.11, 0.95, 'X', 8)

for i in range(18):
    s = random.uniform(0.06, 0.12)
    blob("Ember", (random.uniform(-0.35, 0.35), 1.96 + s * 0.5, BZ + random.uniform(-0.35, 0.35)), (s, s * 0.7, s), 0.3, 1, 100 + i)
tube("Iron_Shovel", [(0.55, 2.9, BZ - 0.55), (0.9, 1.2, BZ - 0.9)], 0.03, 6)
# ---------------- side board at -Z ----------------
SZ = -3.1
box("Steel_SideShelf", (0, 2.95, SZ), (2.2, 0.05, 1.7))
for sx in (-1.0, 1.0): box("Steel_Leg", (sx, 1.47, SZ - 0.75), (0.1, 2.95, 0.1))
box("Board_Tabla", (0.1, 3.02, SZ), (1.2, 0.09, 1.0), 0.2)
blob("Bread_Loaf", (0.15, 3.15, SZ - 0.15), (0.16, 0.12, 0.55), 0.06, 2, 7)
cyl("Glass_Jar", (-0.7, 3.17, SZ + 0.45), 0.16, 0.38, 'Y', 14)
cyl("Chimi_Fill", (-0.7, 3.12, SZ + 0.45), 0.145, 0.26, 'Y', 14)
cyl("Iron_Lid", (-0.7, 3.38, SZ + 0.45), 0.165, 0.05, 'Y', 14)
box("Steel_Knife", (0.45, 3.08, SZ + 0.35), (0.06, 0.02, 0.7), 0.4)
box("Board_KnifeHandle", (0.32, 3.09, SZ - 0.05), (0.08, 0.05, 0.28), 0.4)
# ---------------- the asado on the grate ----------------
F = GT + 0.0
def tira(z0, x0):
    box("Beef_Tira", (x0, F + 0.08, z0), (1.7, 0.15, 0.42))
    box("Fat_Tira", (x0, F + 0.08, z0 + 0.22), (1.7, 0.14, 0.06))
    for k in range(4): cyl("Bone_Tira", (x0 - 0.62 + k * 0.42, F + 0.085, z0 - 0.02), 0.07, 0.17, 'Y', 10)
tira(-1.55, -0.1); tira(-1.0, -0.1)
blob("Beef_Vacio", (-0.45, F + 0.1, -0.15), (0.55, 0.1, 0.48), 0.08, 2, 21)
box("Fat_Vacio", (-0.45, F + 0.11, 0.33), (0.95, 0.12, 0.08))
for k in range(4):   # chorizos, a little curved
    x = 0.35 + k * 0.22
    tube("Chorizo", [(x + 0.03 * math.sin(t * 3), F + 0.12, -0.6 + t * 0.95) for t in [i / 8 for i in range(9)]], 0.1, 10)
for k in range(2):   # morcillas
    x = 0.4 + k * 0.32
    tube("Morcilla", [(x + 0.04 * math.sin(t * 3 + 1), F + 0.14, 0.55 + t * 0.85) for t in [i / 8 for i in range(9)]], 0.12, 10)
for k in range(2):   # chinchulines: braided coil
    cx, cz = -0.7 + k * 0.6, 1.35
    pts = [(cx + (0.12 + 0.03 * t) * math.cos(t), F + 0.07 + 0.012 * math.sin(t * 3), cz + (0.12 + 0.03 * t) * math.sin(t)) for t in [i * 0.3 for i in range(34)]]
    tube("Chinchulin", pts, 0.05, 8)
for k in range(3):   # riñones
    blob("Kidney", (-0.95 + k * 0.33, F + 0.07, 0.7), (0.15, 0.07, 0.1), 0.35, 2, 40 + k)
for k in range(5):   # mollejas
    blob("Molleja", (0.95 + (k % 2) * 0.12, F + 0.08, 0.3 + k * 0.2), (0.1, 0.07, 0.09), 0.45, 2, 60 + k)
cyl("Iron_Pan", (0.95, F + 0.04, 1.6), 0.28, 0.06, 'Y', 16)
blob("Provoleta", (0.95, F + 0.09, 1.6), (0.23, 0.035, 0.23), 0.05, 2, 80)
# ---------------- markers, UVs, export ----------------
for nm, p in (("MarkerA", (0, 0, 0)), ("MarkerB", (20, 0, 0)), ("MarkerC", (0, 0, 20))): box(nm, p, (0.2, 0.2, 0.2))
# join by material group: one MeshPart per texture keeps the part count low (33 grills in the map)
groups = {}
for o in list(sc.objects):
    key = o.name.split(".")[0].split("_")[0]
    if key.startswith("Marker"): continue
    groups.setdefault(key, []).append(o)
for key, obs in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1: bpy.ops.object.join()
    obs[0].name = key; obs[0].data.name = key
# UVs in world units (box projection), so every texture keeps its real size: one tile = TILE studs.
# (smart_project packed each whole part into one 0..1 square, so the textures showed as flat colours)
TILE = {"Steel": 3.0, "Iron": 1.0, "Coal": 0.6, "Ember": 0.6, "Bark": 1.2, "Board": 1.2, "Bread": 0.6, "Glass": 1.0, "Chimi": 0.4,
        "Beef": 0.9, "Fat": 0.5, "Bone": 0.25, "Chorizo": 0.5, "Morcilla": 0.5, "Chinchulin": 0.4, "Kidney": 0.35, "Molleja": 0.35,
        "Provoleta": 0.5, "Logo": 3.0}
for o in sc.objects:
    me = o.data
    if not me.uv_layers: me.uv_layers.new()
    uv = me.uv_layers.active.data; t = TILE.get(o.name, 1.0)
    for p in me.polygons:
        n = p.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            v = o.matrix_world @ me.vertices[me.loops[li].vertex_index].co
            if ax == 2: u_, w_ = v.x, v.y
            elif ax == 0: u_, w_ = v.y, v.z
            else: u_, w_ = v.x, v.z
            uv[li].uv = (u_ / t, w_ / t)
for o in sc.objects:
    for p in o.data.polygons: p.use_smooth = not o.name.startswith(("Steel", "Board", "Logo", "Marker"))
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=False, use_active_scene=True, export_apply=True, export_materials='NONE', export_yup=True)
bpy.context.scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
result = {"names": [o.name for o in sc.objects], "objects": len(sc.objects), "tris": sum(len(o.data.polygons) for o in sc.objects)}
