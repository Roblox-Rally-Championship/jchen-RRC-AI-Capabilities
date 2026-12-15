"""One table per map. Everything map-specific lives here; the code reads nothing else.

mode      "overlay": the original triangles stay as the hitboxes (test stages, production maps)
          "convert": the map becomes a mesh map with hitboxes regenerated from it (New England)
publish   "save" (production: Harju, test stages) or "publish" (test places such as New England)
notes     "keep": never touch the pace notes (the stage already has hand-made notes)
          "generate": the stage has none, so generate them (generated bricks carry Auto=<tag>)
path      "generate": build the PaceNote Path from the racing line; "keep": the owner made it, leave it
start/finish/via   x, z in studs. via = points the route must pass, in order of need, not driving order
hill/rough         height of the new backdrop hills and their roughness (overlay)
m_per_stud         real metres per stud for distance calls, already halved (owner's rule)
signs              always "keep": every location has its own sign types, and the old map already has them
"""
ROADKEYS = ("Pebble", "Concrete", "Brick", "Ice", "Asphalt", "Marble", "Cobblestone")

MAPS = {
    # ---------------- test stages (production: save only, never publish) ----------------
    "argentina":  dict(mode="overlay", publish="save", notes="keep", path="generate", studio="Argentina Test Stage",
                       start=(-244, -368), finish=(-3419, 267), via=[(-1639, -1200), (-2793, -1248)], system="Argentina Test Stage", look="argentina",
                       # 2026-12-05: El Condor treatment (same ground keys as El Condor): ruts on the racing line, texture patches, back faces, plain side roads
                       key_smooth=3, ruts_on_line=True, road_tri_len=11.0, rut_half=16.0, route_uv_min=0.02, variant_wl=520.0, fill_variant_key="G_Slate_69665c",
                       ground_variants={"G_Slate_69665c": [("a", 90.0, 0.0, 3), ("b", 140.0, 37.0, 3), ("c", 70.0, 113.0, 2), ("d", 110.0, 71.0, 2)],
                                        "G_Grass_7f8e64": [("a", 80.0, 0.0, 3), ("b", 120.0, 51.0, 2)]}, steep_backfaces=True, side_plain=True,
                       # owner 2026-12-05: ruts also before START (to the junction, the spawn lot entrance, the road on) and after FINISH
                       rut_branches=[[(-243, -368), (-120, -170), (-5, 50), (85, 115)], [(-5, 50), (-60, 62), (-105, 72)],
                                     [(-3412, 242), (-3460, 300), (-3560, 410), (-3690, 500), (-3700, 540), (-3640, 610)]]),
    # 2026-12-10: Ouninpohja brought up to the current playbook (ruts on the racing line, ruts past start/finish, texture patches, back faces)
    "finland":    dict(mode="overlay", publish="save", notes="keep", path="generate", studio="Finland Test Stage Ouninpohja",
                       start=(-410, -1081), finish=(4993, 7771), via=[(-1786, 3367), (880, 6010)], system="Ouninpohja", look="finland",
                       key_smooth=3, ruts_on_line=True, road_tri_len=11.0, rut_half=16.0, route_uv_min=0.02, variant_wl=520.0, steep_backfaces=True, side_plain=True,
                       route_lat=2.6, route_lat_add=12.0, edge_hold=True, fill_variant_key="G_Grass_7f8e64",
                       ground_variants={"G_Grass_7f8e64": [("a", 90.0, 0.0, 3), ("b", 140.0, 37.0, 3), ("c", 70.0, 113.0, 2), ("d", 110.0, 71.0, 2)]}),
    "kenya":      dict(mode="overlay", publish="save", notes="keep", path="generate", studio="Kenya Test Stage",
                       start=(5248, 570), finish=(-2444, 39), via=[(3716, 240), (1870, 307)], system="Kenya Test Stage", look="kenya"),
    "turkey":     dict(mode="overlay", publish="save", notes="keep", path="generate", studio="Turkey Test Stage",
                       start=(-21, 319), finish=(168, 214), via=[(-860, -736), (-17, -957)], system="Turkey Test Stage", look="turkey"),
    # Deutschland is a lap. The direction comes from Wesley's S1 before S2, not from the nearest waypoint (deutschland-direction-fix.md).
    "deutschland":dict(mode="overlay", publish="save", notes="keep", path="generate", studio="Deutschland Test Stage",
                       start=(-384, -169), finish=(-384, -169), via=[(-1431, -1328), (-1597, 559)], loop=True,
                       system="Deutschland Test Stage", look="deutschland", road_extra=("Slate_949083", "Slate_9fa1ac")),
    "montecarlo": dict(mode="overlay", publish="save", notes="generate", path="generate", studio="Monte Carlo Test Stage",
                       start=(-14, -17), finish=(-8200, -6937), via=[(-1525, -3443), (-4784, -7106)],
                       system="Monte Carlo Test Stage", look="montecarlo", ground_force=("Brick_a3a2a5_Wall",), dump_extra=("Roads",)),
    "poland":     dict(mode="overlay", publish="save", notes="keep", path="generate", studio="Poland Test Stage",
                       start=(-32, -148), finish=(-7945, 1856), via=[(-3008, -1570), (-5909, 614)], system="Poland Test Stage", look="poland"),
    "wales":      dict(mode="overlay", publish="save", notes="keep", path="generate", studio="Wales GB Test Stage",
                       start=(1056, -1346), finish=(-1640, -1069), via=[(-421, -3976), (-1195, -2881)], system="Wales GB Test Stage", look="wales",
                       second=dict(start=(-28, 176), finish=(-2418, 2424), via=[(-1090, 1010), (-2298, 1689)], system="Wales GB Test Stage B", notes="generate")),
    # ---------------- production stages (hand made; scenery-only revamp, save only) ----------------
    "panzerplatte": dict(mode="overlay", publish="save", notes="generate", path="generate", studio="Deutschland SS5 Panzerplatte", place=18463993027,
                         start=(2, -56), finish=(-16243, -13889), via=[(-1750, -2084), (-5097, -8605)], system="SS5 Panzerplatte", look="deutschland"),
    "elcondor": dict(mode="overlay", publish="save", notes="generate", path="generate", studio="Argentina SS4 El Condor", place=13446072185,
                     start=(24, 7), finish=(-400, -7285), via=[(-2589, -9443), (-3651, -6832)], system="SS4 El Condor", look="elcondor", bridges=[(-4668, -7629), (-3596, -6822), (-4113, -6967), (-2385, -6176), (-2283, -5733)],
                     decks=[(-4667.6, 266.6, -7629.1, -0.292, 0.956, 65.6, 13.3), (-3596.2, 315.1, -6822.4, 0.978, 0.210, 62.6, 12.7),
                            (-2279.5, 456.3, -5731.8, 0.447, -0.895, 41.4, 8.4), (-4116.1, 313.2, -6969.6, -0.655, 0.755, 42.1, 8.6),
                            (-2385.0, 428.9, -6175.9, 0.989, 0.149, 74.8, 15.2)], ignore_obst=("Traffic_Cone",), key_smooth=3, ruts_on_line=True, road_tri_len=11.0, rut_half=16.0, route_uv_min=0.02, variant_wl=520.0, fill_variant_key="G_Slate_69665c",
                     ground_variants={"G_Slate_69665c": [("a", 90.0, 0.0, 3), ("b", 140.0, 37.0, 3), ("c", 70.0, 113.0, 2), ("d", 110.0, 71.0, 2)],
                                      "G_Grass_7f8e64": [("a", 80.0, 0.0, 3), ("b", 120.0, 51.0, 2)]}, steep_backfaces=True, side_plain=True, route_lat=2.6, route_lat_add=12.0, join_k=900, join_max=110),
    # Paso de los Andes (Argentina SS3, fictional; look = Cordoba rally hills, owner 2026-12-06). Production: save only. All 4 bridges are on the route.
    "paso": dict(mode="overlay", publish="save", notes="generate", path="generate", studio="Argentina SS3 Paso de los Andes", place=5940027179,
                 start=(4647, 471), finish=(-5428, -5552), via=[], system="SS3 Paso de los Andes", look="paso",
                 bridges=[(-2573.9, -1985.3), (-60.8, -73.4), (-1700.9, 779.8), (-2046.5, -2212.5)],
                 decks=[(-2573.9, 125.3, -1985.3, 0.118, -0.993, 60.7, 12.3), (-60.8, 21.7, -73.4, 0.0, -1.0, 61.4, 12.5),
                        (-1700.9, 79.7, 779.8, -0.628, -0.778, 60.7, 12.3), (-2046.5, 126.5, -2212.5, 0.139, -0.990, 60.7, 12.3)],
                 key_smooth=3, ruts_on_line=True, road_tri_len=11.0, rut_half=16.0, route_uv_min=0.02, variant_wl=520.0, fill_variant_key="G_Slate_69665c",
                 ground_variants={"G_Slate_69665c": [("a", 90.0, 0.0, 3), ("b", 140.0, 37.0, 3), ("c", 70.0, 113.0, 2), ("d", 110.0, 71.0, 2)],
                                  "G_Grass_7f8e64": [("a", 80.0, 0.0, 3), ("b", 120.0, 51.0, 2)]}, steep_backfaces=True, side_plain=True, route_lat=2.6, route_lat_add=12.0, join_k=900, join_max=110,
                 edge_hold=True, notch_max=140.0, crest_min=0.15, hard_lead_t=1.6, hard_lead_s=40.0, edge_slope=0.6, tris='tris_nobank3.txt', bank_pts='bank_pts3.txt', bank_down=0.3, hole_interp=True, notch_interp=True, ext_corridor=True, ext_grade=0.14, ext_dev=1e9, ext_flare=(14.0, 24.0), ext_back=8.0),
    "mosel": dict(mode="overlay", publish="save", notes="generate", path="generate", studio="Deutschland SS3 Mosel Mütze", place=5940100083,
                  start=(1722, -19704), finish=(5803, 8528), via=[(-3250, -17134), (2477, -16023), (1824, -5704), (681, -3068), (-1554, 5433), (827, 8379), (2733, 13282)], tris='tris_full.txt', system="SS3 Mosel Mütze", look="mosel"),
    # Rally Poland SS2 Baranowo / SS3 Lejno (production, save only). Own TIN terrain already placed by stages/poland/terrain2;
    # the kit only adds the road mesh (ruts on the racing line) + line/zones/notes/timing. road_only: GLB keeps Road/RoadPlain only.
    "baranowo": dict(mode="overlay", publish="save", notes="generate", path="generate", studio="Rally Poland SS2 Baranowo", place=6060989986,
                     start=(-33, -56), finish=(-8592, -23627), via=[(212, -9124), (-1270, -20648)], system="SS2 Baranowo", look="poland",
                     road_extra=("Slate",), road_only=True, village_clean=True, gravel_zones=[(668, -2544, 110)], tarmac_tile={"Cobblestone": 8.0, "Slate": 14.0, "Concrete": 26.0}, ruts_on_line=True, road_tri_len=11.0, rut_half=16.0, route_uv_min=0.02, side_plain=True,
                     route_lat=2.6, route_lat_add=12.0),
    "lejno": dict(mode="overlay", publish="save", notes="generate", path="generate", studio="Rally Poland SS3 Lejno", place=6060991131,
                  start=(7, 143), finish=(15458, 11828), via=[(4432, 4750), (8480, 12798)], system="SS3 Lejno", look="poland",
                  road_only=True, village_clean=True, ruts_on_line=True, road_tri_len=11.0, rut_half=16.0, route_uv_min=0.02, side_plain=True,
                  route_lat=2.6, route_lat_add=12.0),
    # Kenya SS1 Simba's Trail (production, save only; fictional, look = Naivasha / Rift Valley savannah, Safari Rally). No pace notes in the place.
    "simba": dict(mode="overlay", publish="save", notes="generate", path="generate", studio="Kenya SS1 Simba's Trail", place=15441645855,
                  start=(-51, 113), finish=(25267, 64146), via=[(-19055, 15029), (-9709, 31063)], system="SS1 Simba's Trail", look="simba",
                  key_smooth=3, ruts_on_line=True, road_tri_len=11.0, rut_half=16.0, route_uv_min=0.02, variant_wl=520.0, steep_backfaces=True, side_plain=True,
                  route_lat=2.6, route_lat_add=12.0, edge_hold=True, road_extra=("Wood",), join_k=900, join_max=200, bridges=[(88, 13643)], fill_variant_key="G_Grass_7a725a", ground_variants={"G_Grass_7a725a": [("a", 90.0, 0.0, 3), ("b", 140.0, 37.0, 3), ("c", 70.0, 113.0, 2), ("d", 110.0, 71.0, 2)]}),
    # Finland SS5 Kaskisentie (production, save only; fictional, look = Central Finland lake country around Jyvaskyla, summer).
    # Old Wes timing: Start (439,-441), finish line (-5683,-2234), splits S1 (545,669) and S2 (-584,-4840). No pace notes in the place.
    "kaskisentie": dict(mode="overlay", publish="save", notes="generate", path="generate", studio="Finland SS5 Kaskisentie", place=5941832539,
                  start=(439, -441), finish=(-5683, -2234), via=[(545, 669), (-584, -4840)], system="SS5 Kaskisentie", look="kaskisentie",
                  key_smooth=3, ruts_on_line=True, road_tri_len=11.0, rut_half=16.0, route_uv_min=0.02, variant_wl=520.0, steep_backfaces=True, side_plain=True,
                  route_lat=2.6, route_lat_add=12.0, edge_hold=True, join_k=900, join_max=110, fill_variant_key="G_Grass_7f8e64", crest_min=0.16, hard_lead_t=1.6, hard_lead_s=40.0,
                  ground_variants={"G_Grass_7f8e64": [("a", 90.0, 0.0, 3), ("b", 140.0, 37.0, 3), ("c", 70.0, 113.0, 2), ("d", 110.0, 71.0, 2)]}),
    # ---------------- Rally New England (test places: keep published) ----------------
    # build args are the ones in new-england-revamp.md. Start/finish: fill in from the stage's Wes_Timing_System_3 Start bricks
    # (the dump writes them to extra.txt as "T Start ..."); line.py falls back to those when start/finish are None.
    "ne_shakedown": dict(mode="convert", publish="publish", notes="keep", path="keep", studio="New England Shakedown", place=18835610756,
                         look="autumn", light="sunny", seed=3, road=27, near=58, far=150, start=None, finish=None, system="New England Shakedown"),
    "ne_ss1": dict(mode="convert", publish="publish", notes="keep", path="generate", studio="New England SS1 Hamilton Hill Sprint", place=18835631725,
                   look="autumn", light="hancock", seed=3, road=27, near=58, far=150, start=None, finish=None, system="Hamilton Hill Sprint"),
    "ne_ss2": dict(mode="convert", publish="publish", notes="keep", path="generate", studio="New England SS2 Tolt Valley Sprint", place=18835636797,
                   look="autumn", light="overcast", seed=3, road=27, near=58, far=150, start=None, finish=None, system="Tolt Valley Sprint",
                   old_scenery=["Grass", "Tree", "Flower Bush Grass", "Pine1", "Pine2", "Pine3", "Pine4", "Pine5"]),
    "ne_ss3": dict(mode="convert", publish="publish", notes="keep", path="generate", studio="New England SS3 Beaver Creek Trail", place=18835641127,
                   look="autumn", light="golden", seed=3, road=27, near=58, far=150, start=None, finish=None, system="Beaver Creek Trail",
                   old_scenery=["Vegetation", "Flower Bush Grass", "Tree", "Grass", "Decid Tree 6", "Noob", "Pine1", "Pine2", "Pine5"]),
    "ne_ss5": dict(mode="convert", publish="publish", notes="keep", path="generate", studio="New England SS5 South Arm", place=18840614985,
                   look="summer", light="summer", seed=3, road=27, near=58, far=150, start=None, finish=None, system="South Arm",
                   old_scenery=["Vegetation", "Trees", "Bushes"], water_style="yard"),
    "ne_ss6": dict(mode="convert", publish="publish", notes="keep", path="generate", studio="New England SS6 Concord Pond", place=18840629356,
                   look="summer", light="summer", seed=3, road=27, near=70, far=280, start=None, finish=None, system="Concord Pond",
                   old_scenery=["Tree", "Oak Tree", "Mall Bush", "Flower Bush Grass", "Grass", "Realistic Tree", "DecalForest", "Noob"]),
}
# backdrop hill height and roughness per test stage
TERRAIN = {"elcondor": (420, 34), "paso": (380, 30), "argentina": (340, 30), "finland": (60, 8), "kaskisentie": (90, 10), "kenya": (120, 10), "simba": (260, 18), "turkey": (240, 16), "deutschland": (70, 6), "mosel": (90, 8), "montecarlo": (420, 24), "poland": (35, 5), "wales": (150, 10)}
for _k, (_h, _r) in TERRAIN.items(): MAPS[_k]["hill"] = float(_h); MAPS[_k]["rough"] = float(_r)
for _c in MAPS.values():
    _c.setdefault("signs", "keep"); _c.setdefault("m_per_stud", 0.14)


def cfg_for(key, second=False):
    c0 = MAPS[key]
    return dict(c0, **c0["second"]) if second else c0


def is_road(key, cfg):
    """key = '<Material>_<hex>_<top folder>' from the dump"""
    if key in cfg.get("ground_force", ()): return False
    if any(key.startswith(x) for x in cfg.get("road_extra", ())): return True
    return key.split("_")[0] in ROADKEYS


def ne_class(key):
    """New England classes: G grass, W slate (lake / yard), A asphalt road, P gravel road"""
    m = key.split("_")[0]
    if m in ("Grass", "LeafyGrass"): return "G"
    if m == "Slate": return "W"
    if m == "Asphalt": return "A"
    return "P"
