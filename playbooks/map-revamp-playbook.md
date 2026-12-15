# RRC map revamp playbook: remesh, retexture, vegetation, buildings, hitboxes, racing line, pace notes, performance

Written 2026-12-05 by merging what worked on Harju (new look), Rally New England (7 stages), the 8 test stages, the New England tree replacement and the Lake Mikawako FPS fix. Owner rules added the same day: one trunk cylinder, location-specific signs, real photos as reference, optimised racing line, pace notes for revamped maps. **Updated 2026-12-05 (late) with the Deutschland SS5 Panzerplatte revamp, passes 1–5**: real-shaped fill terrain, canopy shell instead of decal walls, Cut aprons, chicane calls, seam holes, shadow and trees-on-road fixes. **Updated 2026-12-05 (night) with the Argentina SS4 El Condor revamp, passes 1–4**: bridges in the route, narrow-bridge calls, back faces on cliffs, texture patches, arid look, ruts on the racing line, 3D road-side rocks, parrilla model, flags, split markers. **Updated 2026-12-06 with Deutschland SS3 Mosel Mütze, pass 1**: a longer stage by generating new road sections before the start and after the finish (method E), OSM routing, side-road junctions, field parcels, plan-file vegetation. **Updated 2026-12-06 with the El Condor texture blend strips (first try, section 5b)**: overlay strips with their own blended texture where two textures meet and along the road edge. **Updated 2026-12-06 with Paso de los Andes pass 1**: edge-hold fill, hole patches, boulder UVs, 8 splits, fill matching the old ground. **Updated 2026-12-10 with Rally Poland SS2 Baranowo / SS3 Lejno**: road-only overlay on production stages, clean village paving, gravel laybys, surface transitions, road-outline gap scan and skirts, jumps as one terrain + road mesh, wall/fence/tape remakes, silage bales, Polish house kit, and the **far landscape (section 4.10)**: rolling hills, fields, lakes, forest, side roads continued from every road end into villages. **The tooling is one kit: `kits/rrc_revamp_kit/` in this repo (`ROBLOXDEV\rrc_revamp_kit\` on the owner's PC; section 15).** Use this playbook when an **existing** map needs a new look. For a new stage use `stage-generation-playbook-v6.md`. For fixing playtest reports on a map that is already revamped, use `stage-refinement-and-fix-playbook.md`.

## Not done / weak
- **The kit has run in Studio on two maps.** Panzerplatte (line, notes, `M.systems`) and El Condor (`M.go` end-to-end in overlay mode: place, hide, hitboxes, backup, scatter, systems). Convert mode has still not run on a place through the kit.
- `fileserver.py` has only been started inside Blender (`exec` with `__file__` in globals), not as standalone Python on the PC. If Blender is closed, open it with computer use (Blender is full tier; terminals are click-only, so a terminal can't start it).
- New England `start` / `finish` in `rrk/maps.py` are empty. `line.py` falls back to the Wesley Start bricks in `extra.txt`, so check the route on the first run.
- **New England vegetation:**
  - The autumn / summer card looks in the module are the old NE odds turned into weights.
  - The photo-tree impostors (2026-12-02) are placed by their own script, not by `M.scatter`.
  - Don't re-scatter an NE stage that already has photo trees. Use `M.trunks` to bring its trunks to the one-cylinder rule.
- Existing maps still carry the older trunk sizes (NE 16 tall, Japan about 34 tall). They change when they are next revamped, or with `M.trunks`.
- **Generated notes:**
  - Linked slow corners leave many calls under 3 s ahead (Panzerplatte: 77 of 184). The report lists them for review.
  - Nobody has driven generated notes yet (Panzerplatte included).
- Kit card images that render as opaque grey/black squares (`pine_a`, `hbush`, `oak`, `grass_tall`, `grass_dry`) and the orange `bush_dry` are still in the kit table. Kit cards are painted, not photo scans.
- Building kits: New England (`M.buildings("newengland")`) and the Polish kit (`stages/poland/terrain2/pl_houses.lua`, `far_villages.lua`, not in the module yet). Other regions need their own, built from real photos.
- No conifer or ground-cover photo set yet.
- **El Condor hand-run pieces are not in the module yet:** road-side rocks (`RockOutcrops`), boulder mesh swap, stone-wall variant, bridge materials, spectator-car decals, parrilla, flags, split markers. A re-run of `M.go` would not bring them back. Their scripts are in the El Condor pass docs.
- The kit's `rocky` texture renders white (broken asset); `aerialrock` reads as mossy/green. For arid maps use `dryrocks`.
- Fill terrain, canopy shell, seam patch and skirt are Panzerplatte scripts (`rrk/fill_geo.py`, `rrk/canopy_geo.py`, `stages/panzerplatte/skirt_build.py`), not module functions yet. Seam patch and skirt have no collision.
- **Texture blend strips (section 5b) are a first try, on El Condor only:**
  - Not driven, and the owner has not said keep or drop. Treat section 5b as a method under test, not a rule.
  - The road edge came out clearly softer. Grass | rock only partly: some straight patch edges still show.
  - FPS cost not measured (132,023 extra transparent triangles). Flicker at distance and sorting against grass cards only checked in stills.
  - About 8 % of road-edge strip triangles and 4 % of grass | rock ones are dropped, each leaving a small hole with a hard edge.
  - Scripts are in `stages/elcondor/blend/`, not in `build_overlay.py` or the module. A re-run of `M.place` / `M.go` clears `MapMeshes` and does not rebuild the strips.
  - The texture bake ran inline inside Blender and is not saved as a file.
- **Poland far landscape (section 4.10), first run 2026-12-10:**
  - Not driven. FPS not measured with the extra card trees (Baranowo +9,659, Lejno +5,840).
  - The forest canopy mesh reads as a dark green slab up close; it only works seen from more than about 700 studs through haze.
  - Generator scripts are in `stages/poland/far/gen/` with sandbox paths inside; not in `rrk/` or the module yet.
  - Road-end detection depends on the road raster; a road end narrower than 6 or wider than 40 studs is skipped (check the printed count against what you see).
  - Ditch slivers near both Poland finishes not confirmed fixed.

## 0. The prompt
> Revamp [map] following `map-revamp-playbook.md` with the kit in `ROBLOXDEV\rrc_revamp_kit`. Pick the method in section 1, back up first, keep the road hitboxes as the rules say, compare against real photos and [references], run the gates, extend the map into a big scenic landscape (section 4.10), then save/publish per section 13 and post.

## 1. Pick the method

| Method | Use when | Road and road-side collision | Example |
|---|---|---|---|
| **A. Overlay** (`mode = "overlay"`) | The owner says "don't touch the road hitboxes" (test stages), or the map is in production | Original triangle parts stay, unmoved, made invisible (`RRC_T` attribute keeps old transparency). A ray down still hits them at path height | 8 test stages, Poland SS2/SS3 (`road_only`, section 4.9) |
| **B. Mesh conversion** (`mode = "convert"`) | Test places the owner wants turned into mesh maps | Hitboxes regenerated from the new mesh as triangle-part wedges; road collision = the original unsubdivided road triangles (`RoadCol`) | Rally New England |
| **C. Scenery only** | Layout and terrain are fine, only the look is dated | Nothing touched; track folders (`Roads*`, `TriangleTerrain`) left alone. Fill terrain beyond the edge may be added (section 4.4) | Harju, Panzerplatte |
| **E. Extend** (overlay + generated sections) | The owner wants more road but the old layout kept | Old road and hitboxes kept (overlay); new sections and their ground get their own collision (`ExtTarmac`, `ExtRoad`, `FillNear`, `FillReach`) | Mosel Mütze, scripts in `stages/mosel/gen/` |
| **D. Remake** | Old map is too poor to keep; the owner wants it rebuilt in its spirit | New road and hitbox mesh in one generation | Nostalgia Rallye Sanremo; follow the generation playbook |

In every method, existing hand-made pace notes are never changed. `M.systems` fingerprints them (name + position) before and after (`RRC_NotesFingerprint` workspace attribute) and prints a WARNING if anything moved. Generated bricks carry `Auto = "A"` and are the only ones replaced.

## 2. Intake and reference
1. Read the map's area notes and its last doc's "Not done" list.
2. **Decide what the map is.** The name decides the look:
   - a DiRT Rally 2.0 or EA WRC stage → match the game;
   - a real stage → match reality, including the season (South Arm and Concord Pond are July → summer green, not autumn);
   - a fictional stage → the nearest real rally area.
3. **Find out how much of the real stage the map covers** before mapping a video onto it. Panzerplatte only runs from the start to just past the Gina jump (about 0:00–14:25 of a 24-minute onboard); spreading the whole video over the map put the wrong scenery everywhere. Anchor the video on landmarks you can find in both (bale chicanes, jumps, junctions, the balloon), then interpolate by route share.
4. Gather references: real onboard / Street View, DiRT Rally 2.0, EA WRC, RBR mods and community maps. Write a one-row look line: reference, road, ground, vegetation, buildings, signs, people's clothing, light. The test-stage table is the model.
5. **Owner rule (2026-12-05): if you don't know what something looks like, search up real photos** (web image search, Street View, rally photo galleries, official aerials such as DOP20) before building it. That covers signs, buildings, fences, vegetation, road furniture and people's clothing. Note in the pass doc which photos were used.
6. **Onboards:** YouTube can't be downloaded from the sandbox (proxy refuses it). Use the built-in browser and seek the `<video>` element with JavaScript; skip adverts by seeking to the end of the ad's duration. Expect many frames to land on the in-car camera.
7. Owner rule: **"do comparisons, always."** Same spot, real left, game right; say which parts were actually compared. If videos can't be watched (YouTube mid-roll adverts broke several scans), find another way or drop videos, don't ask.
8. **Map links from the owner** (Google Maps routes or pins) give the real extent and landmarks: georeference the map from two known pins (scale, rotation, offset; Panzerplatte `geo/georef.json`) and use it for terrain, landcover and building positions. Even without georeferencing, the satellite view tells the landscape mix (Baranowo, Mazury: big woods with clearings, small irregular fields, lakes, villages along roads); use it for the far landscape (4.10).
9. **Street View for buildings and villages (owner: "take a look at google street view and look around").** The built-in browser opens Street View when you click the preview thumbnail on a place page (`google.com/maps/search/<place>` → place card → thumbnail bottom right). `map_action=pano&viewpoint=` URLs often answer "No Street View imagery" on rural roads; search a named place on the main road (church, shop) instead. Drag to rotate. Baranowo DK16: plaster churches with red clay roofs and a stone wall, red-brick barns, cream/white plaster houses, old trees along the roads.

## 3. Back up before touching anything
- Everything removed goes to `ServerStorage.RRC_Revamp_Backup` with an `OrigParent` attribute: `OldTriangles`, `OldScenery`, `OldBuildings`, `OldFences`, `OldBales`, `OldMachines`, `OldHouses`. Older places use `NE_Original_Backup`.
- Old scenery folder names differ per place. List them in the map's `old` entry first (NE examples: `Tree`, `Pine1`–`Pine5`, `Flower Bush Grass`, `Noob`, `DecalForest`, `Realistic Tree`).
- Back up generated data files before replacing them on the PC (`sys_pre_<change>_backup.json`).
- Keep backups until the owner has driven the map. Place version history is the fallback (NE trees were not backed up in-place).
- **Fences and other parts that a script moved can be restored from older place versions** (Baranowo fences broken by an "unfloat" pass were restored that way). Before a script moves existing parts, store their old CFrame in an attribute.
- A backup script must skip its own earlier output on a re-run (Poland split markers got backed up a second time and doubled).

## 4. Remesh
1. **Dump** the triangle wedges from Studio: `M.dump("<map>")` writes `stages/<map>/tris.txt` and `extra.txt` through the file server.
   - The dump skips wedges inside Models and children whose parent Model has the same name. Panzerplatte needed a one-off dump. **After dumping, scan the workspace for bale / cone / tape names and compare with `extra.txt`.**
2. **Rebuild** in the sandbox (numpy, scipy, shapely, pillow): `python run.py <map> all --tag tN`. The mode (overlay / convert) comes from `rrk/maps.py`.
3. **Road vertices stay exactly on the original flat triangles** (printed deviation must be 0.000).
   - Smoothing the road (Phong) caused micro bumps every 30–40 studs that A-Chassis feels.
   - Only the ground beside the road is smoothed. Subdividing is fine; changing the profile is not.
4. **Fill the empty space.**
   - Fill terrain joins the old terrain edge (Delaunay outward from edge samples), continues the edge slope, then adds hills. Backdrop hills are capped below the drivable corridor (QA count must be 0). Terrain never overlaps the road.
   - **Real-shaped fill (Panzerplatte, `rrk/fill_geo.py`):** edge height tucked 0.4 studs under the old ground, blending over 900 studs into the real DEM (EU-DEM via AWS terrarium tiles, y = 0.78·m − 443 there), out to 5,000 studs. Use a blurred edge-height field away from the edge, or nearest-edge heights make radial ridges.
   - **Seam between fill and old ground (owner report: "strange triangular holes"):**
     - Dropping every fill triangle whose edge midpoint falls over the old map leaves triangular holes along concave edges. Keep triangles with a corner on the edge unless the centroid is more than 6 studs inside the old map or over a road; lower their edge corners until nothing pokes above the old ground (Panzerplatte `FillSeam`, holes 5,256 → 329 raster cells).
     - Close hairline cracks with a **skirt** along the old-ground contour: 4 studs inside at −0.35, 7 studs outside at −2, outer edge kept under the fill (`FillSkirt`, `skirt_build.py`).
     - **Paper-thin walls (Paso):** a fill edge averaged from the 6 nearest edge heights sinks below the top of a cut bank, which then stands up as a thin wall. `edge_hold=True` (maps.py) holds the highest edge height within 24 studs and blends back over 90.
     - **Holes inside the old map (Paso):** wedges aren't edge-matched, and solid wedges used to hide the cracks; overlay triangles don't. Patch them: closing (+6/−6) of the old ground minus the old ground, triangulated 0.15 under it, painted by class (`stages/paso/patch_build.py`, run by `skirt_build.py`). Paso: 2,206 holes.
     - **Fill texture must match the old ground it joins** (rock fill next to rocky ground). Gold grass fill beside a rocky strip showed the whole old edge as a hard line.
     - A 4-stud raster hole check misses slivers under 4 studs wide. Also look top-down at driver height at a few edge spots.
   - **Never let fill or canopy shells cast shadows** (`CastShadow = false`): a big flat mesh casting shadow gave a giant dark shadow over the woods near the camera.
5. **Extend cut-short junctions.** Every road that runs off the old terrain edge is continued, not just stubbed: section 4.10 routes it on to a village. The old method (continue 260–420 studs with a gentle curve, level the fill to it) is only for maps that get no far landscape. Owner (Poland, with a screenshot of a Y junction whose two arms ended at the edge): both arms must carry on. Find the ends from the map edge (4.10), not from "road triangles far from the race line": that missed most of them because the old road triangles are huge.
6. **Export:**
   - Chunks stay under 1,700 studs; if any is over 2,048, the importer scales the whole model down. GLB under about 13–17 MB (7 MB per file worked well for many small meshes).
   - Three marker meshes at (0,0,0), (500,0,0) and (0,0,500) let placement be solved, because the importer moves and rotates the model arbitrarily. In Studio: `ex = (B−A).Unit`, `ez = (C−A).Unit`, `ey = ez:Cross(ex)`, `F = CFrame.fromMatrix(A, ex, ey, ez)`, each part `F:Inverse() * CFrame` and size ÷ scale. Check one part's centre against the `meta_*.json` centre.
   - Upload as a Model to group 5642821 (`open_cloud_invoke` POST `/assets/v1/assets`, poll the operation), then `game:GetObjects`.
   - Small additions (a seam patch) go up as their own asset; don't re-upload the whole fill.
   - **Every exported face must have normal.y > 0** (cross(v1−v0, v2−v0)). Triangle/CDT output came out all facing down on Mosel: the ground was invisible from above (sky-box ocean showed through) until it was re-exported.
   - A big generated terrain is several uploads: `M.place` for the first (it clears MapMeshes), `M.placeExtra(map, assetId, metaFile)` for the rest.
   - **MeshParts from `GetObjects` keep the GLB's `TextureID`, which overrides `Color`.** Set `TextureID = ""` on every imported part you colour by material (Poland forest canopy and plowed fields stayed grey until this was done).
7. Overlay meshes (Road, Ground, Hills, FarHills, Fill, Canopy) are non-colliding and don't answer rays (CanQuery off).
8. **Cliffs need back faces** (owner report "missing triangles"): steep faces seen from behind are culled and show the sky. `steep_backfaces` adds a reversed copy **with its own flat face normals**; a copy with the smooth normal turned round renders almost black and reads as a "random flat triangle".
9. **No lone triangles of another texture** (owner: players want 4+ sided patches): steep faces use the same scan as the ground next to them, and `key_smooth` relabels ground faces whose edge neighbours have another key.

### 4.9 Poland lessons: road-only overlay, gaps, jumps, transitions (2026-12-09)
- **`road_only` (maps.py):** a production stage whose old ground is replaced by a new ground overlay built separately exports only Road / Tarmac / Marker from `build_overlay.py`. The old ground triangles stay as hidden collision.
- **Village paving must look clean (owner: "dirt swept onto the cobble ended up looking like triangles").** `village_clean` gives each village stretch its majority paving class instead of per-triangle classes. Per-material tarmac tile sizes: `tarmac_tile = {Cobblestone = 8, Slate = 14, Concrete = 26}` (Slate = cracked asphalt, Concrete = asphalt).
- **Exceptions the owner points out are explicit zones:** `gravel_zones = [(x, z, r)]` turns paving inside the circle into rutted gravel (Baranowo layby at 668, −2544 is gravel, not cracked asphalt). Laybys get ruts too ("dont forget groove marks at the layby").
- **Gap scan along the road outline (owner: "scan maps for gaps like these", "more gaps", "still see it"):** sample points just outside the road outline and check that some ground or skirt face lies under them within a short drop (`stages/poland/seam/scan.py`, classes holes / slots / spots). Before: Lejno 393 holes, Baranowo 1,058. A **road-edge skirt** fixed most of it (`skirt.py` / `skirt_c.py`): a band of faces hugging the outline, slightly below the road edge, with **concave corners collapsed** and **faces that would rise above the road dropped**. After: Baranowo 0, Lejno 8. Then check skirt and ground never poke over paving (0) and only marginally over gravel (≤ 0.06).
- **Interior holes in the new ground** are a separate scan (open edges of the ground mesh away from the outline); Baranowo had 77 edges at two spots.
- **Jumps as one mesh (owner: "remake that area so we have a single piece of terrain mesh and road mesh instead of having these parts clipping").** `stages/poland/jump/jumpmesh2.py`: take the jump blocks' own footprint (not their bounding boxes, which notched the road), build one terrain patch and one road patch over the ramps, sink the patch under the old road outside the ramp plates, and give the road **rut UVs from `line.json`** so the grooves run over the jump. Hide the old jump parts; keep their collision.
- **Surface transitions (owner: "proper transitions between surface changes").** `stages/poland/trans/trans.py`: a strip across the road where gravel meets paving, alpha-faded gravel spill onto the paving. Not at a layby that is gravel itself (delete it there).
- **Strange grass parts:** thick grass wedges from the old map that stick up through the new ground are hidden (backup), and far ones lose collision (`RRC_Coll` attribute keeps the old value).

### 4.10 Far landscape: hills, fields, lakes, forest, side roads, villages (Poland, 2026-12-10)
Owner: "extend the terrain and the alternative roads at junctions according to map revamp guide. make the map feel big and scenic", then "making things in the distance such as villages and rolling hills. really create that polish environment." This is now part of every revamp. Scripts: `stages/poland/far/gen/` (`far.py`, `network.py`, `thin.py`, `clear.py`; README there), Studio `stages/poland/terrain2/place_far.lua` and `far_villages.lua`.
1. **Footprint.** Rasterise everything that already exists (new ground GLBs, road triangles, seam skirt, jump and transition patches) at 8 studs, keeping the highest height per cell. The far land goes everywhere else, out to `EXT` = 5,000 studs past the footprint (domain is the footprint's bounding box + 5,000). Gaps between stage sections (inside loops) get far land too.
2. **Heights.** Near the edge: nearest edge height − 0.5 (within 16 studs). Further out: blend nearest-edge height → a 320-stud blur (0–400 studs) → a very wide blur (400–3,000). Add fBm noise (scales 1,600 / 700 / 320 / 120) with amplitude growing with distance (4 + 42·s(150..1,800) + 55·s(1,800..EXT)) and a rim rising up to 160 studs toward the horizon so the edge is never seen.
3. **Tuck under the old ground.** Inside the footprint, keep points only within 40 studs of its edge at the 7×7 minimum ground height − 2.2. Drop triangles whose centroid is deep inside, or long ones inside. Then a **poke-through check**: sample the far TIN against the ground at every inside point; lower any far vertex within 26 studs of a poke until 0 remain.
4. **TIN, not a grid.** Point spacing 8 studs to 64 out, 32 to 400, 96 to 1,600, 240 beyond, plus extra points along roads; Delaunay. About 0.5 M triangles for Baranowo. Chunk by 1,500-stud tiles and land type, split until each mesh is under 18k triangles. UVs world / 90 (same as the stage ground).
5. **Lakes (Mazury).** Elongated noise blobs more than 900 studs from the stage, at least 1,500 cells; water level = 15th percentile of the ring around them − 1.5, beds dug 2–12 below, banks pulled down over 240 studs. Water mesh `Lake_*`: Glass, colour (96, 140, 160), Transparency 0.15, Reflectance 0.1 (SmoothPlastic + reflectance read black).
6. **Fields.** Irregular parcels (rotated strips about 380 studs wide, lengths 600–1,200, wobbled by noise) of Grass, Meadow, Wheat, Stubble, Plowed, by triangle centroid (no overlay, no z-fighting). Grass types reuse the stage ground SurfaceAppearance with `SurfaceAppearance.Color` tints; Plowed is Ground material brown with no SA (the soil ribbon texture has alpha stripes and showed white bars).
7. **Forest.** Woods from noise. Past `NEAR` (700) studs from the stage: a canopy mesh (64-stud grid, crown height ground + 40 with lumps, steep rise at the edge, ground SA tinted dark green). **Inside 700 studs: no canopy** (up close it is a flat green hill); woods there are copses of the map's own card trees. Ring of card trees along the canopy foot to 1,400 studs. Woods are kept off roads and villages.
8. **Road network (`network.py`).**
   - **Road ends:** road raster cells within 24 studs of the footprint edge that touch uncovered cells; cluster; outward direction = mean direction to the nearest uncovered cell; cross-section across the road 6–24 studs back gives the centre and width (6–40 studs); walk forward to the exact end. Baranowo 20, Lejno 10.
   - **Villages:** one about 900–1,900 studs out from each road end where valid (700–4,600 from the stage, 260 from lakes, 1,500 apart), topped up with random sites.
   - **Routing:** 8-stud steps, straight for 120 studs, then steer toward the village (max 0.05 rad per step) with a slow wiggle; look ahead 60/120 studs and turn away from lakes; **stop if the road comes within 45 studs of the stage**. Village–village links from a minimum spanning tree, skipped when the straight line passes within 150 studs of the stage (early runs crossed the rally route).
   - **Land under roads:** corridor = road ± (w/2 + 14), set to the smoothed centreline height − 0.3 and blended; TIN points along both sides make the land follow exactly; village pads flattened toward the centre height inside 200–420 studs.
   - **Road strips** `FRoadG_*` (gravel, from road ends; width = the old road end) and `FRoadA_*` (asphalt village links, 12 studs): 7 vertices across (crown and dropped skirts), first row exactly on the old road end edge, height eased from the old end over 40 studs, UVs across 0–1 and along / 40. Gravel look copied from `RoadPlain*`, asphalt from Tarmac / Concrete meshes. Visual only; the far land under them collides near the stage.
9. **Villages (`far_villages.lua`, list from `houses.json`).** Along every road within 300 studs of a village centre, a house every 70–100 studs each side (setback w/2 + 24–34, front facing the road), barn behind half of them, one church in every third village, a few garden trees. Building types from Street View (section 2.9): cube house (`kostka`, two storeys, grey or clay roof), cottage (`old`, one storey, clay roof), red-brick barn (clay or eternit roof), white church (nave, tower, red pyramid spire, stone wall). Models of Parts; Foundation / Body / Nave / Tower collide.
10. **Trees list (`fringe.json`: x, y, z, row).** Rows: 0 copse edge (spacing 26), 1 copse inside (52), 2 canopy foot (38, within 1,400), 3 garden, 4 avenue (both sides of roads between 300 and 900 studs from a village and along village links, w/2 + 6 out, every 24 studs: the Masurian tree alleys). `thin.py` applies the spacings; `clear.py` removes trees on far roads (keeps rows 3/4 unless under 3.5 studs) and within 24 studs of a building. Card trees cloned from the map's own `Vegetation.Trees` (pine-heavy mix), scale 0.85–1.3, CastShadow off, **one trunk cylinder each** (`TreeTrunks.FringeTrunks`).
11. **Collision.** `FarN_*` tiles (any triangle within 700 studs of the stage) collide with `PreciseConvexDecomposition`, so a car leaving the old edge lands on ground. `FarF_*`, forest, lakes and road strips are visual.
12. **Check:** top-down preview of land types with villages and roads drawn on (`prev_net_<stage>.jpg`); poke-through 0; no road crosses the stage; driver-height captures at a couple of road ends (the owner's junction) and in a village; part and tree counts.

## 5. Retexture
- **Photo scans only** (Poly Haven CC0 etc.), never drawn or AI-made (`generate_material` gave cartoon leaves). Foliage and ground are matte: scans without a roughness map use matte map 85902672635125.
- **Normal and roughness maps** can be generated from a colour map (high-passed luminance → normals, roughness 0.78–0.92). **Upload them as JPG: PNG uploads made the whole SurfaceAppearance render white.** Clone the SurfaceAppearance to pick new maps up.
- **Road UVs from a smooth centreline:** across = signed offset ÷ local half-width, along = distance along the line. Mirroring about the centre, or mapping by distance from the edge, smears. Side roads use a direction field.
- Split the road into `Road` (rut texture, centreline-mapped) and `RoadPlain` (rut-free gravel, world-mapped) for junction aprons, stubs and hairpin pads. Corners of rutted faces are not shared.
- **Ground uses SurfaceAppearance, not MaterialVariant.**
  - A MaterialVariant on a MeshPart ignores the UVs and smears down slopes.
  - Box mapping: faces flatter than about 35° are mapped from above, steeper ones from the side, each with its own vertices.
  - MaterialVariant is fine on Parts (cut aprons used Pebble + `PZ_CutDirt`, 14 studs per tile).
- **Ground tiling:** box mapping at 30 studs repeated "like a kids blanket". Use `ground_variants` (maps.py): equal-area noise patches about 520 studs across, each with its own tile size (70–140 studs) and UV rotation, **same scan** in every patch (other scans in patches read as triangle blotches). Far fill 2×, far hills 4× tile.
- **Ruts (`ruts_on_line`):** map the rut texture from the racing line, not the road centre: line offset smoothed twice (61-point window), **constant rut spacing** (`rut_half`, 16 studs) so the grooves never zigzag with the road width, road refined to 11-stud triangles. Faces beyond the rut band go plain (world-mapped gravel) instead of being clamped, which stretched. Side roads and junction aprons plain (`side_plain`).
- Road-edge grass must match the terrain grass. Watch for road textures with grass baked into the edges (Estonia's).
- **Match the game the stage is from.** Poland SS2/SS3 are DiRT Rally 2.0 stages: sandy gravel road (DR2 look), cracked asphalt / asphalt / cobble village sections. The owner asked "why havent you changed the road textures" when only the ground was done: the road is part of every revamp.
- **Blending is part of every revamp (owner: "dont forget blending textures once road textures done", "make sure we have proper texture blending all around").** Poland used a soil ribbon along the road edge and a blend strip at ground-class borders (section 5b method); paving edges use the gravel–dirt blend.
- Run `python run.py <map> uvpreview X Z HALF` (top-down test pattern) before every upload.
- The look for each stage is a table at the top of `RRC_Revamp.lua`. After editing it, `M.repaint(map)` + `M.scatter(map)` are enough.

## 5b. Texture borders: blend strips (El Condor, first try 2026-12-06)
Asked for by the owner's friend: an imported mesh takes one texture, so two textures meet in a hard line. Make a separate blended texture and put it on a separate mesh along the border. **Under test: read the "Not done / weak" entry first.** Also used on Poland SS2/SS3 (soil ribbon 76043851835588, blend 103855827704116).

- **What a strip is.** An overlay, not a cut-in replacement: a copy of the ground (and road) triangles inside the band, subdivided only where the mapping needs it, lifted along the normal, with the ground's own normals carried over. Ground meshes stay untouched. Non-colliding, CanQuery / CanTouch / CastShadow off.
- **UV.** u = distance along the border ÷ 112 studs. v = 0.5 ± distance across ÷ band width. The sign comes from the class of the source face (exact side). Distances are 3D, so steep banks map properly.
- **Texture.** Alpha is 0 at v = 0 and v = 1, so the strip fades into the real ground on both sides and has no hard edge of its own; the opaque middle hides the border. `SurfaceAppearance.AlphaMode = Transparency`. Bake the layer tints into the image and leave `Color` white. Crop the scan so its scale matches the ground (ground tile 70–140 studs → full scan width = 112 studs along).
- **Two strips on El Condor** (`workspace.RRC_Polish.MapMeshes.Blend`):

| Strip | Border | Width | Lift | Texture |
|---|---|---|---|---|
| `BlendGR` | grass \| rock, within 450 studs of the route (55.5 km) | 28 studs | 0.12 | grass → rock through a noise mask, 1024×256 |
| `Verge` | road outline (89.4 km) | 14 studs | 0.20 | dry earth with ragged alpha on both sides, 1024×128 |

- **Finding borders:**
  - **Ground parts are not edge-matched**, so a shared-edge search misses most of them (21 km found of 55 km). Road-side banks are steep, so a top-down class raster misses those too. What works: sample the edges of the faces of one class and keep the parts within 0.5 studs of an edge of the other class, in 3D.
  - **Road outline:** open edges of the road meshes include the seams between road parts (183 km). Keep an edge only when a point 1.6 studs outside it is off every road triangle (89 km).
- **One verge texture for the whole road edge.** Two road-edge strips (a grass spill and a rock spill) switched with a hard polygon edge wherever the ground class changed.
- **Mapping along a border collapses outside corners** (every point in the fan maps to one border point) and shows as stripes. Needed, in this order:
  1. u = distance-weighted mean of the linear extrapolations of the nearby border samples, not the nearest sample's value;
  2. a UV Jacobian check per triangle; triangles where u and v change in the same direction get u rebuilt at right angles to the v gradient in the triangle's plane;
  3. faces where v is flat but visible are dropped. They are ledges that are near the border in 3D but that the border does not run along.
- **Preview offline before uploading** (`blend_preview.py`: top-down render of the strips with their textures over the class map). It catches mapping faults on flat ground, not on steep faces; those need a Studio look.
- **Before reuse on another map:** measure FPS first, and get the owner's verdict on El Condor.
- **Strip images render white if applied before Studio has fetched them, and stay white for the whole session.** Preload first (`ContentProvider:PreloadAsync` on a Decal with the image), upload with the right size and alpha, and if it is already white, save and reopen the place.

## 6. Hitboxes
- Method A/C: no new road or near-road collision. New collision only for new things: fill near the edge (Panzerplatte `FillHitboxes`: 30-stud collision TIN within 130 studs of the edge and 260 of a road; Poland `FarN_*` tiles within 700 studs), `ExtRoad` / `ExtTarmac`, tree trunks, boulders, building foundations.
- Method B:
  - Road hitboxes come from `RoadCol`, the same count as the original map (e.g. NE Shakedown 1,122 wedges).
  - Ground hitboxes come from the ground mesh.
  - Regenerate, never hand-patch. Run `M.compare()` against the original before the backup.
- Wedge pairs: build the frame with `x = up:Cross(z)` (right-handed). A handedness slip put every wedge upside down; verify with rays (0 misses, worst dy under 0.5).
- Ground hitbox reach must cover a crash off the road (refinement playbook: extend reach to 130/300; fill gutters).
- **Drivable inside-corner dirt (Cut aprons):** where the real stage has a cut, add a dirt apron as collision + visual (`cuts.txt`), let the racing line use it, and call `Cut` (section 11).
- Fences are solid (box per panel). Bushes and grass are drive-through.
- **Maps without a `Hitboxes` folder** (Poland): raycasts for ground height fall back to `TriangleTerrain`, `Section 2` and `Terrain.Collision` (`hbParams` in the module).
- **Generated boulders need per-face planar UVs** (fixed in `build_overlay.py` 2026-12-06); one skewed projection made them look like hay bales.
- **Old rock unions:** give them a granite MaterialVariant (`PA_Granite`, rock-face scan); keep the original colour in an attribute.
- **Road-side rocks on rocky stages (El Condor):** low-poly weathered rocks (lumpy ellipsoid hull, worn top, 50–80 tris, **per-face planar UVs**: spherical or box UVs stretched), 2–9 studs outside the road edge (walk out from the line until the ray leaves the road), 35–75 % above ground, with leaning companions. Ring-ray check so none touches the road or hangs over a drop. They collide (hull). Owner rejected flat slabs and square blocks.

## 7. Vegetation replacement
- **Owner: "full vegetation replacement because current vegetation is laggy".** Replacing vegetation is also a performance job: count before and after.
- **Cards:** MeshPart + SurfaceAppearance, `AlphaMode = Transparency`, `CanCollide = false`, `CollisionFidelity = Box`. Scale about 3.3 studs per metre.
- **Best tree mesh so far: the silhouette-fitted 3-card impostor**, made by `python run.py - trees <in> <out>`.
  - Cards at 0/60/120°, 12 bands each hugging the alpha silhouette, double-sided, normals mostly up, 144 tris.
  - Full-square cards write depth in their empty area, which causes grey ghost halos where trees overlap.
  - Volumetric leaf-cluster trees looked worse without proper cluster textures.
- **Owner stand-ins:** the owner sometimes uses a placeholder model for a plant he couldn't name (El Condor "sausage plant" = cattails for the paja tussocks of the Pampa de Achala). Research the real plant and replace each one 1:1 at the same X/Z (`M.cattails`).
- **Source images:** the owner's photo renders (e.g. `rally_new_england\Autumn Vegetation`). Trim, bottom-centre the trunk, bleed colour under alpha, 1024 squares. Drop any that look wrong up close. Check species against real photos of the location.
- **Owner dislikes decal treeline / bushline walls.** Remove them (to backup; keep their wedge hitboxes) and show real terrain behind: fill terrain plus a **canopy shell** over real woods (`rrk/canopy_geo.py`: crowns about 56 studs high with a ragged rise, orthophoto canopy texture, only past 170 studs from any road, from OSM forest + satellite tree cover), with card trees in front of it. On Poland the canopy is only used past 700 studs (section 4.10.7).
- **Tree density true to life:** zone the route from the reference (Panzerplatte: forest 4.5–58 %, heath 58–80 %, broadleaf rows 80–84.5 %, open after). Forest = trees to the road edge, every 12 studs of route both sides; open = thin hard (keep 1 in 6). Real clearings inside forests stay open.
- **Placement when replacing:**
  - Same X/Z. Find the ground by raycast against hitboxes, not visual meshes (their collision fidelity gives wrong heights).
  - Scatter keys drop the `#a` / `#b` patch suffix (fixed 2026-12-06), so `underMul` / `treeMul` / `crop` apply on patch-variant ground.
  - Height = old × 0.92–1.1 (deterministic per position), random yaw, sunk 0.9 (trees) / 0.6 (bushes), with an attribute marking the variant.
- **Plan-file vegetation (Mosel):** decide every card in Python from the land cover (OSM woods near the road, staggered edge rows to hide the canopy ramp, hedges on some field edges and along side tracks, lone field trees, verge grass, crop cards next to the road), write `kind x y z hscale yaw shadow [r,g,b]` lines, place them with `M.plant` (one trunk per tree within 110 studs). Aim for about 100–120k cards on a 14 km stage.
- **Nothing on any road surface (owner report: "why are there trees on the road?").** Test every tree, trunk and card against **all** road meshes and hitboxes (main route, side roads, road extensions, far roads, concrete plates, cut aprons), with a ray at the pivot and a ring at the trunk radius (2.5 studs). Testing distance to the race route only left about 800 trees on side roads and the late-stage concrete at Panzerplatte; on Poland copse and forest-foot trees landed on the new far roads until `clear.py` removed them (2,366 in Baranowo). Also remove grass/bush cards whose edge reaches the road.
- Low plants lean with the slope and sit into it (no flat bottom edge on a bank).
- After scattering on a stage with Terrain water, remove any card whose base is below the water surface.
- Trees at least 11–14 studs from the road edge and 16 from props and bales; none within about 24 studs of a building or in a junction mouth.
- **Trunk hitbox: exactly one cylinder per tree (owner rule 2026-12-05).**
  - No crown parts, no compound shapes.
  - One invisible Part, Shape Cylinder, upright from 2 studs below the ground to 16 studs above it.
  - Diameter = tree height × 0.025, clamped to 1.2–3.2 studs.
  - Anchored, CanCollide on, CanQuery / CanTouch / CastShadow off, Massless, Locked, Transparency 1.
  - Named `TrunkHitbox`, in `RRC_Polish.Vegetation.TreeHitboxes` (Poland: `RRC_Polish.TreeTrunks`, fringe trees in `TreeTrunks.FringeTrunks`).
  - De-duplicated by X/Z; none on the road. Bushes, grass and ground cover get none. Delete the trunk with its tree.
  - `M.scatter` makes them; `M.trunks(map)` rebuilds them for trees already in a map.

## 8. Buildings, props, people, signs
- **Replace the classic Roblox houses** ("Kohl's admin house", "House (Lighting)") with buildings that fit the region, using real photos of the area. Not another region's style.
  - NE: clapboard farmhouse, red barn, woods camp. Harju: mixed Finnish wooden houses in gardens. Panzerplatte range site: plaster house, garage, shed, container, range shelter from DOP20 aerials at the owner's pin, MaterialVariants from Poly Haven scans.
  - **Poland (`stages/poland/terrain2/pl_houses.lua`):** two types alternating, cube house (`kostka`: 34 × 30, 21 high, low roof, two window rows, balcony) and old cottage (46 × 26, 11.5 high, steep clay roof). Each old house goes to `ServerStorage.RRC_Revamp_Backup.OldHouses`; the new one faces the nearest path node, sits on a raycast to the collision ground, and clears trees and trunks inside its footprint + 3. Far villages: section 4.10.9.
  - `M.buildings(kit)`: only `newengland` exists so far.
- **How a building is built:** a Model of plain Parts.
  - `Foundation` + `Body` collide; the rest doesn't.
  - One `Texture` per wall (`StudsPerTile` = wall size), gable wedges, roof slabs + ridge.
  - **Gable WedgeParts: the tall side is +Z,** so the gable on the +Z roof half needs a 180° turn, the other none. Getting it backwards gave triangles pointing out of the roof (Lejno first try).
  - Tint variants via `Texture.Color3` or part colour. Varied sizes and colours, not repeated rows. A clay-roof MaterialVariant needs a near-white part colour (240, 226, 218); a reddish tint on top of the red scan came out pink.
  - **Plain Plaster material for walls.** The `PL_Plaster` MaterialVariant scan read as green moss on Poland and was dropped.
  - `Color3 * number` errors in Luau; use `col:Lerp(Color3.new(0, 0, 0), 0.08)` to darken.
  - Move trees and cards off the footprints.
- Custom meshes must be closed with outward normals (signed volume > 0) and checked close-up in Roblox for facing.
- Replace brick-plugin fences (`M.fences`), primitive bales (`M.bales`: tape wraps the whole bale and droops) and blocky machines (`M.machines`). Props are smooth meshes, never brick blocks.
- **Walls, fences and tape: remake all of them** (owner: "completely remake all the walls, fences, and tape if you havent already"). Poland `remake_fences.lua`: Baranowo 21 fences + 11 tapes, Lejno 6 fences; guard rail and walls retextured. Look at what each wall is in the reference before texturing it (tarp, concrete, plaster).
- **Bales follow the region (owner: "Polish hay bales … wrapped in this white thing with a red thing").** Poland uses round silage bales: smooth cylinder (R 3.55, H 4.73), white wrap with two red bands (`stages/poland/bale/silage_bale.glb`, textures 134028631893057 / 121344794689575), one per old "Polish Hay Bale", `keepHitbox` so the old collision stays. Count the replaced bales against every bale model in the workspace, including those outside the bales folder (first pass missed some).
- **Spectator cars:** plain part cars get decals (wheel with alloy rim, front grille/lights/plate, rear lights/plate, side door seams) and glass windows.
- **Food props:** rebuild in Blender (El Condor parrilla: `stages/elcondor/build_bbq.py`), one MeshPart per material, each cut textured from photos of that cut. Food must look like what it is named. **UVs in world units** (box projection, one tile = a set number of studs per material): Blender's `smart_project` packs a whole joined part into one 0–1 square, so the textures showed as flat colours.
- **Flags:** match the location's crowds (El Condor: Argentine flags on poles at spectator spots and draped over road-side rocks).
- **Bridges:** retexture (planks, stone pillars, rusty metal). Walls: check every part named wall / Cobblestone, not only the `Wall` folder.
- **Spectators (`M.spectators`):** the Wales method, one near-zero-thickness transparent Part with the same Decal front and back, a rendered R6 avatar. Clothing fits the conditions (no coats in summer). Crowd audio within 300 studs.
- **Signs (owner rule 2026-12-05): different locations use different signs, and the old map usually already has the right type.**
  - Keep the map's existing signs and their style; the kit has no sign function.
  - If a sign is dated or ugly, rebuild it as the same type for that country, from real photos of signs at that rally.
  - Don't impose one style across maps. The yellow-triangle junction arrow on a striped post is the Japan/Mikawako style, not a universal one.
  - Only add signs where the real stage has them. Signs stay off the road, clear of rails and trees, and point the way the stage actually goes.
  - Remove foreign flags and other leftovers that don't belong to the location.
- Nothing floats, nothing clips, nothing blocks the stage road unless the real stage has it (bale chicanes do).

## 9. Lighting
One preset per stage from the look line: sierra, nordic, savannah, aegean, saar, alpine, mazury, wales, sunny, overcast, hancock, golden, summer. Tune against the reference footage. Big flat meshes (fill, canopy, far hills) don't cast shadows. Atmosphere haze (Poland density 0.2) greys out distant land; that is what hides the far canopy, so don't lower it after adding a far landscape without checking the forests.

## 10. Performance
- Count parts before and after; report the numbers.
- Trunk cylinders (one per tree) only within about 110 studs of the road (NE: about 101k parts removed across 7 stages).
- CastShadow off on vegetation more than 220 studs from the road; the `TreeShadows` setting (Beta Init) lets players turn tree shadows off.
- Far woods as a canopy shell instead of thousands of cards; cards hidden inside the canopy removed.
- Dense collision away from the road kills FPS even when rendering is fine (Mikawako paddies). Replace it with flat boxes beyond 15–30 studs of the road, keep detail near it, then run a hole scan.
- Thin far hill trees first if card counts are high (NE SS1 about 34k, test-stage Finland about 42k).
- **Far landscape tree budget (section 4.10):** the first Poland copse pass planned 53,664 trees and the second 39,400; shrinking copses to small groves (noise > 0.55, inside 700 studs) and thinning by row brought it to about 10k for Baranowo. Plan the count before placing; if FPS drops, thin rows 1 and 2 of `fringe.json` first and re-run `M.fringe`.
- **Blend strips (section 5b) are transparent triangles on top of the ground.** El Condor: 132,023 in 67 meshes, next to 106,059 opaque ground and road faces. Cost not measured yet. Keep the count down: subdivide only where the mapping error calls for it (a fixed 5-stud grid gave 195k for the grass | rock strip alone; error-driven gave about 40k), and keep grass | rock strips to within 450 studs of the route.

## 11. Racing line, speed zones, pace notes, timing
- **Racing line (`rrk/line.py`):** this is the Racing Line Calculator method (the owner's artifact, `artifacts/racing-line-calculator/` in this repo).
  - The route follows the road. Bales block a road, CC bricks and cone/tape chicanes are obstacles, and hand-made note bricks and `via` points are waypoints.
  - Each centre-line point may slide sideways up to the free width minus 5.5 studs; cut aprons widen the free width (local least-squares re-solve with a soft pull, `CUTPULL` 0.06).
  - The line minimises total bending (curvature squared, weights 1/h³), solved coarse to fine.
  - **Straights built from a few long triangles** jog the centre line sideways and make false slow corners: windows whose ends agree in heading within 9° are replaced by their chord when it stays inside the road.
  - Path nodes are 0.35 × the local radius apart, between 9 and 32 studs. Extra nodes go wherever the road leaves the chord by more than 0.3 studs.
  - Frame: `N = (−tz, tx)`, so +N is the driver's **right**; a left turn's inside is −N (the don't-cut probe had this backwards).
  - If the owner made a map's path by hand (NE Shakedown), set `path = "keep"`.
  - **Bridges are props, not road triangles:** the route went round them. Add each deck as two road triangles (`decks` in maps.py: centre, deck top, long axis, length, width). Ask which bridges are on the stage (El Condor: the footbridge near S1 is not crossed). Gaps of 45–90 studs at bridges split the road graph: `join_k` / `join_max`.
  - `ignore_obst` for cones/props that are not a chicane (El Condor: cones by the cattle grid).
- **Corners** are graded on the road centre with the owner's reference-turn scale: average radius over the corner's core, <60 → 1, <140 → 2, <220 → 3, <320 → 4, <590 → 5, <1500 → 6. Hp = grade ≤2 and 135° or more. Sq = grade ≤2, 75–112°, short. Under 12° → one easier.
- **Chicanes (owner report 2026-12-05: "account for these chicanes that you didn't notice"):** a weave through bales never shows as a corner on the road centre, so chicanes are found from obstacles. Bales/cones whose inner edge (|offset| − half footprint) reaches within half-width + 2 of the centre, grouped when under 130 studs apart, with obstacles on both sides = one chicane (`kind = "Ch"`, grade 2, slow, caution, 85 km/h zone). First obstacle on the right → `ChicaneLeft`, on the left → `ChicaneRight`. Decor bales on a wide apron or the verge are not chicanes. Panzerplatte: 3 chicanes called ("Brake 6L For ChicaneLeft", "Brake ChicaneRight", "60 ChicaneRight").
- **Speed zones** are made on every map.
- **Pace notes (`rrk/notes.py`)** are made **only where a map has none** (`notes = "generate"`; Poland SS2/SS3 had none and got generated notes). Hand-made notes are fingerprinted before and after, and are never changed. The generator follows the approved rules (newer-stage timing, 2026-12-05):
  - slow corners (3 or tighter, Hp, Sq, chicanes) always get their own note, at most 6 s ahead and never before the car reaches the previous call's corner (entry if linked, exit if not), 3 s kept where possible;
  - fast notes are 4.5–7 s ahead but at most one turn ahead (the one-turn-ahead rule);
  - a note is never given before the previous one has been read (0.9 s per word + 0.8 s); Finish 300 studs before the end;
  - Brake and Brake…For calls, Cr / Jp / Dp, Long, `Cut` on corners with an inside apron, don't cut (DCVal), caution (CVal), halved distances.
  - **Narrow bridges** (`bridges` in maps.py): `NarrowBridge` as its own call with slow-corner timing and extra read time (it takes a while to say); crests/jumps from the bridge gap are dropped.
  - Every word must exist as a voice key in `CallOut GUI.Languages` (ChicaneLeft/Right, Cut, etc. do).
  - Check the report: "fast notes turns early 2+" must be 0, and every note under 3 s ahead must be reviewed.
- **Applying:** `M.systems(map, {init = false, timing = false})` replaces only generated bricks, Path and zones; Init and timing untouched.
- **Splits:** more and even. Set `splits = 8` in the module's MAPS entry (passed to `B.build{Splits}`); without it the builder picks about 4. El Condor: 8 splits every 1.04 km (`Splits = 8` in the builder). Poland: Baranowo 10, Lejno 8. **Move the stopwatch split markers** to the new split bricks (a pair 2.5 studs outside the road edge, decal both faces, **decal facing the approaching car**: `CFrame.lookAt(pos, pos − forward)`) and back up the old ones.
- **Init and timing:** overlay and scenery-only maps get Preprod Init and the RRC Timing System (about one split per 1.5 km, minimum 8; split markers per sector). Convert maps keep their Beta Init and timing. Re-run notes after any profile or path change. Re-apply the callout brick hiding fix after installing Preprod Init from the kit payload.

## 11b. Longer stages (method E, Mosel)
- Length the owner names is the **shown** length (halved): studs × 0.14 m. El Condor: 33,485 studs = 4.69 km shown, 9.38 measured.
- Pick a real area near the fictional stage's rally region, georeference the old map onto it, route new sections along real lanes from OSM (tracks preferred, villages penalised), remove dead-end spurs and loops, exaggerate corners 1.5× on a 420-stud base, minimum radius about 34 studs, then join onto the old road's **open end edge** (exact vertices, Hermite tangent, approach from at least 700 studs out).
- Profile: 2 studs per real metre plus an offset field fitted to the old map's heights, grade cap 10%, pinned at both joins. Check the second difference across each join (Mosel: 0.16 at the south join).
- Junctions from OSM side ways (Panzerplatte style): mouth points inserted into the main road edge so the side road shares vertices; crossroads where both sides have a way; gravel for tracks, tarmac for lanes.
- Terrain: constrained Delaunay with road edges, land-cover outlines and field strips as constraints (`triangle`, flags `pcQ`; without `c` it eats the outside), road interior removed by centroid, ground 0.05 under the road edge. Collision: faces within 90 studs of a road or the old edge, plus a reach layer to 160 studs (`FillReach`).
- Move the start gantry, countdown, SpawnLocation and finish signs to the new ends; old Wes timing to `OldTiming`; rebuild timing with an explicit split count.

## 12. Gates before saving or publishing
- Road deviation from original = 0.000 (methods A/B); micro-bump scan clean.
- Hill-over-corridor QA = 0; no terrain over the road.
- UV preview checked; no stretching at junctions.
- Ray hole scan and drop tests on new collision; edge scan off the road.
- **Seam check:** raster hole count along the fill edge, plus top-down looks at several edge spots for slivers. **Road-outline gap scan (4.9) holes = 0** or each remaining one looked at.
- **Far landscape (4.10):** poke-through 0; no far road within 45 studs of the stage; every road end continued (count matches what is seen); trees on far roads 0.
- **Trees, trunks and cards on any road surface = 0** (ray + 2.5-stud ring against every road mesh).
- **No dark shadow patches:** fill / canopy / far meshes CastShadow off; look from driver height near woods.
- Trunk count = tree count within 110 studs of the road; every trunk is one cylinder.
- Float check (fences, signs, trees, buildings) = 0; nothing on the road.
- Racing line inside the road, 0 CC crossed; pace-note fingerprint unchanged; fast notes 2+ turns early = 0; **every bale / tape / cone chicane has a Chicane call**.
- UV previews with the racing line drawn on them at hairpins and junctions: ruts under the line, no plain triangles inside the road, no clamped (stretched) edge bands.
- No overlay gaps: every original triangle is covered by an overlay face (3D sample check), including cliffs seen from behind.
- **Blend strips, when a map has them (section 5b):**
  - every strip image shows "Approved" before judging the look;
  - no striped or smeared patches at driver height on banks and at corners of the border;
  - no opaque hard-edged rectangles (a sign of a missing texture or of two strips switching);
  - same-spot before/after captures with the `Blend` folder moved out and back, camera nudged between them;
  - strip triangle count reported, and FPS compared with the folder out and in.
- Part counts reported.
- Comparisons: real photos vs game at the same spots, best 6 to the owner.

## 13. Save / publish
- **Harju, Panzerplatte, El Condor, Mosel Mütze, Paso de los Andes, Rally Poland SS2 Baranowo (6060989986), SS3 Lejno (6060991131) and the test stages: save only, never publish** (production; players mustn't see the update).
- New England and other test places: publish. Press Alt+P in the right window after checking `game.Name`. Never press Alt+P with Blender focused.
- Post to chilays-bot-updates (player-facing first, caveman style), and to the playtester channel when there's something to test.
- Write a doc per pass, opening with "Not done / weak", and add new lessons here.
- **Teaser shots (owner: "take some road side pics for teaser"):** driver-eye captures (camera 5–7 studs above a path node, looking at the node about 200 studs ahead). Hide the translucent pace-note trigger bricks first with `LocalTransparencyModifier = 1` (not saved, comes back on reopen); otherwise they show as glass boxes in the road. Mix avenues, villages, bales, woods; skip spots where the camera ends up inside a tinted zone or a garden.

## 14. Tooling gotchas
- **File server:** use the kit's `fileserver.py` (127.0.0.1:8765, `/kit/` and `/rrc/`). Inside Blender: `g = {"__name__": "rrcfs", "__file__": p}; exec(open(p).read(), g)`. Check it answers before `M.systems`. 127.0.0.1:8765 is on the Studio MCP HTTP allowlist. Studio `PostAsync` is limited to 1 MB.
- Open Cloud rejects `.rbxmx` but accepts binary `.rbxm` (how `NE_Revamp` was shipped: asset 129384865002010). GLB Models upload fine.
- **Images upload through Open Cloud too:** `assetType = "Image"` on POST `/assets/v1/assets`, PNG alpha kept. The file must be in a folder approved for the Studio MCP (the kit folder is).
- **An image still in moderation ("Reviewing") renders its SurfaceAppearance opaque and pale**, which looks like a broken strip. Poll GET `/assets/v1/assets/<id>` until "Approved", then replace the SurfaceAppearance with a new one.
- **Images applied before Studio fetched them stay white for the session** (Poland soil, blend, village MaterialVariants). Preload with `ContentProvider:PreloadAsync` on Decals first; if white already, save, close and reopen the place (`close_place` / `open_place`; the studio id changes).
- **MaterialVariants live in each place's MaterialService.** A script that relies on `PL_*` variants made in another place gets plain materials; create them in every place that uses them.
- **`SurfaceAppearance.Color` tints the colour map** (used for wheat / meadow / stubble fields and the dark forest canopy from one grass scan).
- Files sent to the PC can arrive stale: use a new file name or tag every build (`sys_ch1.json`, `--tag t2`), then copy over the real name on the PC.
- `device_commit_files` only takes files from `/mnt/user-data/outputs/` (copy sandbox files there first).
- Run long Studio jobs with `M.go` (task.spawn) and poll `M.status()` (or set a workspace attribute such as `RRC_Job` from the spawned job and read it). Start several places a few seconds apart, because the file server answers one at a time.
- **Studio queries:** `Raycast` and `GetPartBoundsIn*` skip `CanQuery = false` parts (visual meshes), so a "nothing found" can be a mesh. Luau from the MCP can't read `Lighting.Technology`. Keep outputs small (counts, not lists); huge results get cut. A per-part name list of `MapMeshes` (over 1,200 parts) overflows: derive classes from names and positions instead. `ReadVoxels` on a whole map errors ("Region is too large").
- **`screen_capture` returns a cached image when the camera position is identical.** Nudge the camera a stud between before/after captures, or a fix looks like it did nothing. After heavy loads it can time out; use a computer-use screenshot instead.
- **Studio ids change when Studio restarts or a place is reopened.** Call `list_roblox_studios` again and check `game.Name` / `PlaceId` before writing.
- **Blender's MCP namespace does not persist between calls.** Send helper functions again with every script.
- **Ground photo scans live in `ROBLOXDEV\rrc_stages\tex`** (`dry_ground_rocks`, `withered_grass`, `aerial_rocks_02`, `rock_face`, `rocky_terrain_02`, `red_laterite_soil_stones`, `snow_02`; 1024 px, `_diff` and `_nor`). When that folder is not connected to the session, bake textures inside Blender on the PC (numpy on `image.pixels`) and write the result into the kit folder.
- Don't name files `aux.*` on Windows.
- `ROBLOXDEV` is on the owner's PC at `C:\Users\cc\OneDrive\Documents\ROBLOXDEV` (OneDrive). Ask for folder access to that path. Never `os.walk` OneDrive from Blender.
- Fast XZ height queries over millions of triangles: the `Grid` class (`stages/poland/far/gen/gapscan_grid.py`, from the seam scan) buckets triangles by cell and returns the highest hit per point.

## 15. The kit: `kits/rrc_revamp_kit/` (merged 2026-12-05)
One kit for every map. The old `rrc_stages\pipeline` and `rally_new_england\pipeline` were left as they were. Read the kit's `README.md` first.
- **`RRC_Revamp.lua`:** one Studio module.
  - Functions: dump, place, hide / hitboxes, check / compare, backup, lighting, scatter, trunks, spectators, bales (with `keepHitbox`), fences, machines, buildings, systems, rebuild.
  - `M.go(map, assetId, tag)` runs everything in the background; poll it with `M.status()`.
  - No sign function: signs stay as the map has them.
  - `MAPS` must have the map (Panzerplatte: `mode = "overlay", look = "deutschland", publish = "save"`; Poland `baranowo` splits 10, `lejno` splits 8), or `M.systems` says "unknown map".
- **`run.py` with `rrk/`:** `load`, `line`, `notes`, `build` (overlay = `build2_v3` and convert = NE `build.py`, both byte-identical), `uvpreview`, `trees` (silhouette impostors), `all`.
- **Panzerplatte additions in `rrk/`:** `fill_geo.py` (real-shaped fill + seam keep), `canopy_geo.py` (woods shell), `landcover.py` (OSM + satellite forest), `pz_trees.py` (density plan); `extra.py` reads bales/cones; `line.py` cut aprons, straights, chicanes; `notes.py` Cut / Chicane words and newer timing.
- **Poland additions:** `build_overlay.py` options `road_only`, `village_clean`, `tarmac_tile`, `gravel_zones`; `stages/poland/terrain2/` (ground replacement, soil and blend placement, `split_markers.lua`, `place_seam.lua`, `place_jump.lua`, `place_trans.lua`, `remake_fences.lua`, `silage_bales.lua`, `pl_houses.lua`, `place_far.lua`, `far_villages.lua`); `stages/poland/seam/` (gap scan, skirts); `stages/poland/jump/jumpmesh2.py`; `stages/poland/trans/trans.py`; `stages/poland/far/gen/` (far landscape generator, section 4.10).
- **Blend strips, `stages/elcondor/blend/` (not in `rrk/` yet):** `blend_ribbons.py` (borders and strips from the terrain GLB and `line.json`), `blend_export.py` (GLB with markers), `blend_preview.py`, `loadglb.py`. Paths inside the scripts point at the session sandbox and need changing before a run on the PC. Placement in Studio was an inline script (marker solve as in section 4.6, then one SurfaceAppearance per part).
- **`rrk/maps.py` and the `MAPS` table in the module:** one entry per map, holding mode, look, light, publish policy, notes keep/generate, path keep/generate, start/finish/via and old-scenery names.
- **`fileserver.py`:** serves the kit at `/kit/` and `rrc_stages` at `/rrc/` on 127.0.0.1:8765, using only standard Python.
- **Proof done:**
  - The overlay and convert builders and the loader gave the same files as the old scripts (Kenya, NE SS2).
  - Line, notes and `M.systems` run in Studio on Panzerplatte (2,474 path nodes, 185 zones, 460 note bricks).
  - Far landscape generated and placed on Poland SS2/SS3 (Baranowo: 1,527 far meshes, 56 road strips, 278 buildings; Lejno: 1,056, 24, 125).
