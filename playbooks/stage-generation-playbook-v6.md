# RRC stage generation playbook v6: real stages

Written 2026-11-29 after the overnight build of five stages (Likenäs, Röjden, Svullrya, Apricale, Lake Mikawako) and the owner's playtests of them. **This replaces v5 and the v6 addendum**, which are folded in here. Sections marked **NEW** or **CHANGED** differ from v5. Everything else holds as in v5; the exact numbers it quotes are kept here where they still apply.

Companion doc: `stage-refinement-and-fix-playbook.md` covers fixing a stage after a playtest.

References:
- Sweden (Vargåsen, Likenäs): land cover, crests and dips, jumps, hitbox reach.
- Japan Shakedown: road collision smoothness (the gold standard).
- Apricale pass 6: the SmoothRoad method.
- Sanremo SS2 and Apricale: walls, rails and villages.
- Mikawako pass 5–9: junctions, bridges, poles and wires, buildings.

---

## 0. The prompt (CHANGED)

> Generate [event, year, stage name] as an RRC stage. Create the place in the RRC experience if it doesn't exist. Onboard: [URL or "find one"]. Follow `stage-generation-playbook-v6.md` phase by phase and meet each gate before the next. Compare with the onboard, Street View and satellite at every stretch, before and after building. Publish when every gate passes. Open each report with what was not done, not compared and not looked at again.

Ask once at the start:
- the onboard;
- the surface look;
- a rough Google Maps route, noting whether it runs in stage direction or reversed;
- whether to create the place;
- permissions for the night: computer use for Studio, Blender and File Explorer; publish; uploads; Discord.

After that, do not stop to ask about style.

## 1. What the owner wants (CHANGED: items 23–31 are new)

1–22 hold as in v5. In short: the real stage, recognisable stretch by stretch; exaggerate the corner angle, never the long steepness; an open map turned into a point-to-point stage, with people living and working there; real sources only; no odd triangles; nothing in the way, broken, floating, overlapping or on the road; super-smooth straights; no cartoon; road at least 19 studs wide; walls only where seen; honesty about what was checked; rolling crests and dips; famous jumps built as kickers; fewer, bigger road collision pieces; no falling through the ground; houses visible from the road; surface physics per rally; crests, dips and jumps called early in the notes; comparisons always; Beta Init on Auto Update.

New:

23. **Famous turns stay true to life.** No corner exaggeration on named or famous corners (the Bajardo hairpins, the Apricale junction, shrine junctions). Blend the exaggeration in and out over 150–300 studs either side.
24. **Chicanes go on the road.** Bales or blocks force the car to slow down and turn. The racing line threads them, there is a manual note and a slow zone, and there are bypass penalty bricks on both sides.
25. **Gravity is 175.** Beta Init v50+ forces it. Never set gravity per place.
26. **Blocky fan cards are fine** (the R6 thumbnails).
27. **Buildings make immersion.** Every building visible from the road matches the real one: type, storeys, roof shape and colour, walls, base and yard.
28. **Fences, rails and walls are collidable,** with proper hitboxes.
29. **Bridges are real.** Clearance, water flowing under, a closed solid deck, and abutments that meet the banks.
30. **No "minecraft" look from above.** Land-cover and paddy outlines are smooth and rounded, traced from the satellite.
31. **Publish everything** that passes. Put new stages in the beta main menu and tell playtesters.

## 2. The build style (CHANGED)

As v5, plus:

- **Seat everything on `Hitboxes.Ground` and `Hitboxes.Road`, never on MapMeshes.** A ray against a MeshPart hits its rough collision hull, which sits above hollows. Signs and cards floated 1–24 studs this way.
- **Road collision is built with SmoothRoad** (section 4, phase 3). No box roads; no wedge strips patched by later passes.
- **Every mesh is a closed solid with normals facing out.** Bridge decks, abutments, buildings, walls: no open sheets and no inside-out faces. DoubleSided is a safety net only.
- **Fences, rails, walls and bridge rails** get a thin, collidable box hitbox per segment.
- **Buildings** come from a kit of Japanese, Ligurian or Swedish rural templates, not blocks. Kit `MKW_Kit.MK_Blds7` (Mikawako) has gable, hip, irimoya and lean-to roofs, kura, sheds, barns and greenhouses.
- **Main folders:** `RRC_Polish` with `Hitboxes` (`Road`, `Ground`, `Trees`), `MapMeshes`, `VegCards`, `VegFar`, `StageHardware`, `EdgePosts`, `Buildings_*`, `SideClosures`, `Wires`, `River` (`BridgeConcrete`, `BridgeHardware`, `Abutments`), `Paddies`.
- Scale stays at 3 studs per metre.
- The road hitbox folder `Road` holds only the drivable stage road. AutoCornerCut treats it as road, so side roads go in `Ground`.

## 3. Sources (CHANGED)

As v5, plus:

- **Route registration first (NEW).** Overlay the route on the satellite at every village and junction before building anything. Mikawako's pass-1 route ran 15–25 m west of the real road through the Hanbu farmstead. That was never fixed, and it pushed real buildings off their spots.
- **Buildings:**
  - **Japan:** GSI (国土地理院) building footprints. OSM has almost none in rural Japan.
  - **Sweden and Italy:** OSM plus the satellite.
  - Fit each footprint's size and angle. Split merged clusters into the real separate buildings. Then check type, roof and colour in Street View.
- **Street View** in the built-in browser:
  - use the `map_action=pano` URL;
  - the full-resolution image loads after one scroll;
  - the owner's link may be reversed against the stage direction.
- **Coordinates from other AIs** (Gemini etc.): verify them against the route. The 貴元土手 coordinates were 1.7 km off, but the description matched.
- **Onboards:** YouTube can't be downloaded from the container. Read frames through a canvas in the built-in browser. A civilian drive with a GPS overlay can fix the route and its direction.
- **WRC route files:** `webappsdata.wrc.com/web/obc/kml/sweden_YYYY.xml`. Download the full resolution in Blender.

## 4. Order of work and gates

### Phase 1: watch, look, measure (as v5)
Add: route registration against the satellite (section 3), building footprints with a type/roof/colour inventory as a CSV, side-road list (`side.json` with mouth polygons), pole lines from Street View, rivers and bridges.

### Phase 2: road line and profile (CHANGED)
- As v5: `route`, `profile_v6`, designed jumps, rolling features.
- No exaggeration on famous turns (item 23).
- Grade cap 10% on tarmac stages (Apricale was 9.5%).
- Check that no legs overlap after exaggeration. The Mikawako 363 loop overlapped at 1.7×.

**Gate 2** as v5, plus a route-registration overlay at every village and junction.

### Phase 3: mesh and hitboxes (CHANGED)
- Ground mesh as v5, plus:
  - **Side-road mouths:** side-road faces end at least 0.05 below the stage road edge, with no coplanar faces and no long sliver triangles.
  - **River channels** continue under bridges. Banks are natural grass, with no sawtooth slabs.
  - **Land cover:** smooth contour cuts, not raster cells.
- **SmoothRoad road collision (NEW, replaces v5's box road):**
  - Build it in one generation from the final visual road surface. Read the surface exactly in Studio with `AssetService:CreateEditableMeshAsync`.
  - Full-width triangle pairs with vertices shared exactly, thickness built downward, and no boxes.
  - Pieces are adaptive, up to 120 studs long, with chord tolerance 0.045 and a crease of at most 1° per cell.
  - Hairpins get 2–12 lanes spaced toward the inner edge; hairpin pivots get a cone fan.
  - Grow each triangle by 0.015 and overlap the wedge halves by 0.02.
  - Tool: `ServerStorage.SRA_Kit.SmoothRoad` (Apricale place), and `kits/sanremo_kit/SmoothRoad.lua/.py` in this repo.
  - **Never patch road collision in later passes.** If the road changes, rebuild it.
- **Ground hitbox reach:**
  - 130–140 studs everywhere, 300–335 studs in open land.
  - Also fill the gutter strip between the road and ground hitboxes. Mikawako had 0.5–1.25-stud gaps that the old rays never sampled (they start at edge + 2).

**Gate 3:**
- **SmoothRoad scan** on the centre and the ±3 wheel tracks, at 0.5-stud samples, offset with a tangent averaged over ±10 studs:
  - 0 misses;
  - 0 side-face hits (normal.Y < 0.7);
  - 0 normal kinks over 2°;
  - max second difference under 0.05.
  - Japan Shakedown, Apricale and Mikawako score max 0.011–0.024.
- **Edge scan:** rays from edge −1 to +6 studs find 0 gaps.
- **Reach:** 0 misses at 2–130 studs, and at 180/250/300 in open land (lake water excepted).

### Phase 4: dressing (CHANGED)
- Forest from the land-cover raster as v5, but drawn with smooth outlines.
- **Buildings:** from footprints plus the inventory, using templates matched to Street View.
  - Concrete or stone bases only where real.
  - At least 5 studs from the road edge; nothing over the road or in a side-road mouth; no overlaps with poles, fences or walls.
  - Annexes and L-wings get trimmed eaves, not dropped.
  - Yards (walls, hedges, carports, kei trucks, laundry poles) where Street View shows them.
- **Junctions:**
  - Walls and rails stop at every side-road mouth.
  - Closure barriers and tape stand 2–10 studs inside the side road, facing the stage, with No Entry signs behind them.
- **Poles and wires:**
  - Poles at least 5 studs off the edge, crossarm tips at least 2.5 studs off the asphalt.
  - Pole lines from Street View.
  - Wire each pole only to its neighbours, with catenaries between crossarm tips. Run `rebuildWires()` after moving any pole.
- **Bridges:**
  - The deck is a closed solid with normals out and capped ends.
  - Abutments meet the banks and the road ends.
  - Water at least 6 studs below the deck.
  - Name plates on the end posts.
- **Fences:** posts and panels seated on the hitboxes, panels following the slope, a collidable box per panel.
- **Paddies:** terraces with curved outlines that follow the contours, traced from the satellite, with their own collision.
- **Kerbs, gutters and edge lines:** generated from the final road edge in pieces of 3.9 studs or less, stopping at every mouth. Never moved slabs.
- **Signs:** direction arrows checked against OSM and Street View.

### Phase 5: stage hardware (CHANGED)
As v5, plus:
- **Beta Init v50+.** Tick AutoUpdate in the Properties panel. Scripts can't set it, and modified package copies lock it; live servers load the latest version anyway.
- **Pace notes:** `RRC_AutoNotes` with the one-turn-ahead rule (`kits/sanremo_kit/RRC_AutoNotes.lua`).
  - Settings: `LEAD` 10, `MIN_LEAD` 3.5, `ONE_AHEAD` true, `CREST_MIN`/`DIP_MIN` 0.08, `JUMP_MIN` 0.26.
  - The report must show "fast notes turns early" = 0 at 2+.
  - Manual bricks (Auto=false) survive re-runs; delete their auto twins.
- **Chicanes:** rethread the PaceNote Path, add a manual note, a speed zone and bypass penalties.
- **SpawnLocation:** top at the road hitbox minus 0.05, tilted to the road.

### Phase 6: checks and comparison (CHANGED)
Automatic, after every rebuild. All must pass before publishing:

1. Gate 3 scans (SmoothRoad, edge, reach).
2. **RoadsideAudit** (`SRA_Kit.RoadsideAudit`, `kits/sanremo_kit/RoadsideAudit.lua`):
   - (a) 0 visible objects with their footprint on the asphalt;
   - (b) kerb continuity: no gaps, no height off the edge over 0.2, nothing inside the road, no yaw over 5°;
   - (c) 0 coplanar surfaces within 0.05 over the road;
   - (d) direction arrows correct.
3. **Junction gates** (`MK_Pass5.gates()`): 0 walls or rails crossing a mouth; all barriers inside the rule; poles and crossarms clear; fences collidable; 0 building corners in mouths.
4. **Float check** (`MK_Float`): every fence, post, panel, pole, sign, barrier, prop, wall and building is rayed down to the hitboxes. 0 more than 0.3 studs above, 0 more than 1.5 buried.
5. **Bridge rays:** water at least 6 below the deck; 0 see-through rays at the deck ends.
6. **Mesh check:** 0 open edges and 0 inside-out faces on solids (in Blender).
7. Tree hitboxes over the road: 0. Log piles and signs as v5.
8. **Play test:**
   - SpawnCar true, car at rest on `Hitboxes.Road`;
   - start box and marshals present;
   - ForceSurface and the TimingSystem tag set;
   - gravity 175.

**Comparisons, always:**
- **Use the Blender rig, not Studio `screen_capture`** (it hangs after hours).
  - Export every Studio object (CFrame, size, class, colour) to JSON.
  - Load it on the map GLBs in Blender.
  - Render with **backface culling ON**, so inside-out faces show.
  - Renders: a chase camera every 100 studs or less (contact sheets); views matched to each Street View spot; top-downs against the satellite at each village.
  - Rig: `ROBLOXDEV\rally_japan\mikawako\p6\JPV_*.py`.
- Desktop screenshots of Studio (computer use) for the final look at key spots.
- Side by side, real left and game right. Say plainly where it still doesn't match.

### Phase 7: hand over and publish (CHANGED)
- Publish: Alt+P in each Studio window. Check the output shows "Place published". A window titled "Place1" can be a real stage (check `game.Name`).
- New stages go into the beta main menu: `ReplicatedStorage.LocationModules` as local edits (never publish that package from the beta menu), with a route-line stage card image.
- Discord:
  - chilays-bot-updates: player-facing summary first, then the details.
  - Playtester channel (1267399075142176819): customer language. Ask for screenshots with the stage progress bar visible.
- Project doc. The report opens with what was not done.

---

## 5. Mistakes from the overnight build and playtests (NEW)

| Mistake | What happened | Rule |
|---|---|---|
| Signs and cards seated on MapMeshes | Floated 1–24 studs | Seat on hitboxes |
| Later passes moved objects instead of regenerating them | Signs on the road, broken kerbs, shading | Regenerate road-edge items after any road change, then audit |
| Box road plus wedge strips patched over 4 passes | Micro bumps, 90° lips | SmoothRoad in one generation, scan gate |
| Walls laid without side-road knowledge | Side roads blocked | Walls and rails stop at mouths; mouth gate |
| Barriers dropped at the mouth centre point | Barriers on the stage road | Barriers 2–10 studs inside the side road |
| Object checks from the centre only; crossarms ignored | Poles and arms over the road | Footprint audit at every height |
| River line and bridge placed separately | Bridge over dry ground, no clearance | Place the bridge on the river; bridge rays |
| Bridge deck as open sheets, two inside-out | See-through bridge | Closed solids, normals out; cull ON in renders |
| Side-road faces coplanar with the road | Flicker and spikes | Side faces at least 0.05 below the edge |
| Wires not rebuilt after moving poles | Wires in mid-air | `rebuildWires()` after any pole move |
| Deer fences with no collision | Car drove through fences | Collidable box per panel |
| 12-stud land-cover raster, 3-stud paddy grid | "Minecraft" look from above | Smooth contour outlines from the satellite |
| Gutter strip between road and ground hitbox | Holes a car could fall into | Edge scan from −1 to +6 studs |
| Fixed 12 s note lead on fast roads | Notes 1–3 turns early | One-turn-ahead rule |
| Corner exaggeration on famous hairpins | Bajardo squashed | Famous turns true to life |
| Chicane built beside the road | No reason to slow down | Bales on the road, racing line through |
| Filler houses, blocky buildings | Village didn't look real | Footprints, templates, Street View inventory |
| Route not registered to the satellite | Road 15–25 m off at the Hanbu farm | Registration overlay before building |
| Studio `screen_capture` relied on | Hung for hours, no visuals | Blender rig plus desktop screenshots |

## 6. Tool lessons (CHANGED)

v5 section 6 holds, plus:

- Studio reaches `127.0.0.1:8765`, not `localhost`.
- The PC file server (in `ROBLOXDEV\rally_sanremo`) accepts uploads since Mikawako pass 5B. Python libraries are in `ROBLOXDEV\pylib`.
- Roblox mesh uploads fail with more than ~40 meshes per file or one mesh ~9,800 studs long; batches of 15 or fewer work.
- **Never `os.walk` OneDrive from Blender** (it hangs the MCP). Use background Blender processes.
- `read_factory_settings` is blocked in the Blender MCP; `read_homefile(use_empty=True, use_factory_startup=True)` works.
- Studio `EncodingService` supports zstd + base64 for compact data transfer.
- Run up to 3 builder agents in parallel, each on its own Studio window and with its own Blender prefix. Fixes on one place run in sequence (part A, B, C…).
- Agents can't use computer use. The parent publishes, ticks AutoUpdate and takes desktop screenshots.

## 7. Files

- Generators (on the owner's PC, not in this repo yet):
  - `ROBLOXDEV\rally_sweden\pipeline\gen_*.py`
  - `rally_sanremo\apricale\gen_ap*.py`
  - `rally_japan\mikawako\pipeline\`
- Kits:
  - `rally_sanremo\kit\` (RoadsideAudit, SmoothRoad) → `kits/sanremo_kit/` in this repo
  - `rally_sweden\kit\SW_Pass2.lua`
  - in Studio: `SRA_Kit`, `MKW_Kit` (MK_Pass5, MK_Float, MK_Blds7)
