# RRC Poland Test Stage revamp: one-prompt playbook

Dec 9, 2026 · @chileil

Poland Test Stage's roadside ground was rebuilt on 2026-12-09 and saved as version 54 (not published). The road, its hitboxes, the outer fill and the far hills are untouched; everything between the road and the fill is new.

## Not done / weak

- Not driven yet. Collision was checked with rays and probes only.
- FPS not measured: 811 ground meshes, 756 overlay meshes (176k transparent triangles) and 33.5k invisible collision parts (32.6k plates) replace 850 old wedges and 28 meshes.
- Beyond 14 studs from the road, collision is convex-decomposed meshes: 5.7 % of random points sit more than 0.5 studs off the visible ground (mean 0.12, max 3.3).
- No vegetation was added on the new banks or in ditches; existing cards, trees and props were only moved by the height change.
- The verge strip (dirt edge) runs along every road edge, including flat verges; it can read as a dark line from above.
- Ground texture is top-down planar (90 studs per tile), so it stretches on the steepest bank faces where the soil overlay is thin.
- Studio closed twice during the work; with all old backups in ServerStorage the place is heavy. Delete the backups once the map is approved.

## The one prompt

Paste this, with Roblox Studio open on Poland Test Stage (place 80066829179454) and Blender open on the PC:

```
Revamp the Poland Test Stage roadside terrain following the doc "RRC Poland Test Stage revamp: one-prompt playbook" and the kit in ROBLOXDEV\rrc_revamp_kit\stages\poland\terrain. Keep the road. Start the file server in Blender, run T.dump(), stage the dumps into the sandbox, run run_poland.py, upload the GLBs and textures, then T.place, T.collision, T.redrop, T.retire, T.gates. Pass every gate in the doc, compare captures at driver height, save only (never publish), and post to chilays-bot-updates.
```

A run produces: new ground in `workspace.RRC_Polish.Terrain` (Ground, Soil, Verge, Collision), the old ground in `ServerStorage.RRC_Revamp_Backup`, and a saved place version. Generation itself takes about 10 seconds; uploads and moderation take a few minutes.

## What is replaced and what is kept

The stage is about 16.8 km of gravel road, 27.6 studs wide on average, in a map about 8,900 × 4,600 studs. Only the ground between the road and the outer fill is rebuilt.

| Thing | Where | Run |
| --- | --- | --- |
| Road collision (682 wedges, Pebble) | `TriangleTerrain["Pebble (107,70,49)"]` | Kept |
| Road visuals | `RRC_Polish.MapMeshes.Road`, `.RoadPlain`, `.ExtRoad` | Kept |
| Junction extensions | `RRC_Polish.Hitboxes.ExtRoad` (4,480 wedges) | Kept, subtracted from nothing |
| Outer fill and far hills | `MapMeshes.FillNear/Mid/Far`, `FarHills`, `Hitboxes.FillNear` | Kept; the new ground keeps the old heights on its outer edge so the seam does not move |
| Old ground collision (850 wedges, 425 big triangles) | `TriangleTerrain["Grass (124,156,107)"]` | Replaced; moved to backup `OldGroundWedges` |
| Old ground visuals (28 meshes) | `MapMeshes.Ground` | Replaced; backup `OldGround` |
| Old grass berms (3 `Props.Fence` models, 558 boxes) and the 2026-12-08 bank meshes | `Props`, `RRC_Polish.Banks` | Removed; backups `OldBankBerms`, `OldBanks` |
| Vegetation, trunks, road-side props | `RRC_Polish.Vegetation`, `Hitboxes.Trees`, `Props` | Kept, moved up or down by the ground change at their X/Z |
| Timing, pace notes, path, spawns | Their own folders | Untouched (props named Split, Finish, Start, Countdown, Spawn are never moved) |

## The roadside look

Each side of the road changes along the route between three profiles, crossfading so no bank ever ends in an open cap. The reference is DiRT Rally 2.0 Poland ([video, 0:48–2:20](https://youtu.be/FL7p6ZkKmhY?t=35)): the road sits in a shallow cutting with bare sandy soil faces and grass on the lip. The owner also asked for flat grass verges and shallow ditches, which is what real Rally Poland (Mikołajki) mostly has.

| Profile | Share | Shape (distance d from the gravel edge, studs) | Size |
| --- | --- | --- | --- |
| Cut bank | 39 % | gutter 0–1.6 at −0.12; soil face rising 1.6–4.6 (smootherstep); plateau to 8; tapers back to the old ground by 22 | height H 1.0–4.2 |
| Shallow ditch | 32 % | shoulder 0–1.6; U-shaped ditch 1.6–6.0, deepest at 3.8; low spoil ridge (+0.12) at 6–10 | depth 0.5–1.4 |
| Flat verge | 29 % | flat to 1.6, then rises 0.18 by 8 and back to 0 by 22 | — |

- **Variation:** the weights of the three profiles are smooth noise (scale 280 studs) sampled 40 studs out from each road-edge point, so the two sides of the road vary independently. A softmax with k = 11 gives long stretches of one type and crossfades of a few tens of studs. H uses noise at 130 studs and depth at 110.
- **Blending across the medial line:** each ground vertex averages the profile weights of the road-edge samples within 5 studs of its nearest one, so hairpin insides and junction corners have no seams.
- **Outer edge:** the offset fades to zero within 12 studs of the old ground's outer edge, so the fill seam keeps its heights.
- **Textures:** ground = the field-grass SurfaceAppearance copied from the old ground (ColorMap 89217039789495), top-down planar at 90 studs per tile. A transparent **soil band** (image 134612564342755, Poly Haven `excavated_soil_wall`, ragged alpha top and bottom) covers d 0.25–5.6 only where a bank stands; its width scales with bank strength, so it narrows to a point as the bank fades. A **verge strip** (image 129363932779934) runs along every road edge from 0.7 studs over the gravel to 1.3 out.

## Pipeline

Kit folder: `ROBLOXDEV\rrc_revamp_kit\stages\poland\terrain\` (approved for Studio MCP uploads). Studio steps are functions in `RRC_Poland_Terrain.lua`; load it in Studio with `loadstring(HttpService:GetAsync("http://127.0.0.1:8765/kit/stages/poland/terrain/RRC_Poland_Terrain.lua"))()`.

1. **File server.** In Blender: `g={"__name__":"rrcfs","__file__":p}; exec(open(p).read(),g)` with `p` = the kit's `fileserver.py`. It dies when Blender resets; start it again before any Studio GET/POST.
2. **Dump (Studio).** `T.dump()` posts `road_tris.txt`, `ground_tris.txt`, `extroad_tris.txt` (one triangle per wedge, its TOP face) to the kit folder.
3. **Generate (sandbox).** Request access to the kit folder, `device_stage_files` the three dumps, `pip install --break-system-packages shapely triangle trimesh scipy pillow`, then `POLAND_DATA=<staged dir>/ POLAND_OUT=<out> python3 run_poland.py`. It runs `build_mesh.py` (TIN), `heights.py` (profiles), `export.py` (GLBs), `collision.py` (plates + collision meshes), `col_fix.py` (junction split). Preview any spot with `python3 preview.py X Z HALF out.png` (hillshade + profile colours).
4. **Send back.** Copy outputs to `/mnt/user-data/outputs/poland/` and `device_commit_files` them into the kit folder (same names, `col/` subfolder).
5. **Upload.** `open_cloud_invoke` POST `/assets/v1/assets`, group 5642821: models `poland_ground_g2a.glb`, `poland_ground_g2b.glb`, `poland_overlay_g2.glb`, `col/poland_col_a.glb`, `col/poland_col_b.glb`, `col/poland_colfix.glb`; images only if the textures changed. Poll the operations until Approved.
6. **Place.** `T.place({groundA, groundB}, overlay, {soilBand=134612564342755, verge=129363932779934, soilNormal=120853002899388})`. Wait about 20 s before any capture; new meshes render late.
7. **Collision.** `T.collision({colA, colB}, colFix)`: plates from `col/plates_*.txt`, collision meshes minus the chunks named in `col/wedge_chunks.txt`, plus wedge pairs from `col/wedge_tris.txt`. The visual ground is set CanCollide and CanQuery off.
8. **Re-drop.** `T.redrop()` while the OLD ground is still in place: each tree, trunk, card and road-side prop moves by (new ground − old ground) at its X/Z. Nothing over the road moves.
9. **Retire.** `T.retire()` moves `MapMeshes.Ground`, the Grass wedges and `RRC_Polish.Banks` to `ServerStorage.RRC_Revamp_Backup` with `OrigParent` attributes.
10. **Gates, captures, save.** Run the gates below, capture driver-height views of a bank, a ditch and a bank-to-verge change, then `save_place` (test stage: never publish) and post to chilays-bot-updates.

## Collision

The visible ground never collides. Roblox MeshPart collision is convex decomposition, and on terrain chunks it put lids over ditches (collision up to 3.9 studs above the visible ground in about 30 % of near-road samples) and hulls across the road on curves (145 of 2,962 cross-road samples, up to 3.7 studs high: invisible walls).

| Layer | Covers | Built from | Count (2026-12-09) |
| --- | --- | --- | --- |
| Plates | 0–14 studs from the gravel | one thin Part per profile band (0, 1.6, 2.6, 3.6, 4.6, 6, 8, 10.5, 14) per 8-stud station, plane-fitted to the visible surface, 1 stud thick, ends overlapped 0.4 | 32,589 (p99 plane error 0.04 studs) |
| Collision meshes | beyond 13 studs, plus the 363 skipped plate spots | invisible MeshParts, PreciseConvexDecomposition, grouped per road side in 64-stud stretches (cells of 192 beyond 60 studs) | 758 |
| Junction split | collision chunks whose 2D footprint reaches the road | recursive halving until no piece's convex footprint overlaps the road by more than 0.3 studs² | 524 pieces |
| Wedge pairs | pieces that reach a single triangle | exact triangles, 0.5 thick, top face on the surface | 40 triangles |

- Road rings are resampled evenly every 8 studs before plates are made. Segmentizing alone keeps the original close vertices and made 14,000 sliver quads.
- A plate corner at d = 0 reads its height 0.12 studs out, because the exact road edge often falls just inside the road where no ground triangle exists.
- A plate is skipped only if it overlaps the road by more than 0.5 studs²; the straight chord between two 8-stud samples always touches the road on curves.

## Gates

All measured with rays against `RRC_Polish.Terrain.Collision` (raycasts on MeshParts hit their collision geometry, so they show lids and hulls).

| Gate | How | Pass | 2026-12-09 |
| --- | --- | --- | --- |
| Collision above the road | rays at 14 offsets (−13 to +13) across every PaceNote Path node; hit above the gravel by > 0.05 | ≤ 0.1 % and < 0.1 stud | 1 of 4,559, 0.06 |
| Collision vs visible ground near the road | 3,000 vertices at d 0.8–12 (`colcheck.txt` from the sandbox) | mean < 0.05 per profile | bank 0.022, ditch 0.014, flat 0.009 |
| Holes | 5,000 area-weighted random points over the whole new ground (`holecheck.txt`) | 0 rays without collision | 0 |
| Far accuracy | same 5,000 points | mean < 0.2 | mean 0.118; 285 points > 0.5 (far meshes) |
| Faces | normals of every exported face | all up, none degenerate | 0 down; 9,166 slivers dropped before export |
| Re-drop | items moved vs items in the band | every item on the changed ground moved once | 21,941 moved by the change + 0.25 lift |
| Looks | driver-height captures: a tall bank, a ditch, a bank fading to verge | no open bank ends, no floating cards, soil only where a bank stands | passed (Studio captures) |

Preview a profile spot before uploading: `python3 preview.py -4400 -1990 120 p.png` shows the hillshade and the bank / ditch / flat weights.

## Gotchas

- **Triangle parts are 0.5 studs thick.** The drivable surface is the wedge's top X-face, 0.25 above its centre plane. The first run dumped centre planes, so all new ground came out 0.25 low and was lifted after placing (with the same lift for every moved item). `T.dump()` now dumps the top face; leave `LIFT` at 0 in `collision.py` unless the dump is old.
- **Unique GLB node names.** Two strips named `Verge_0_40` in different runs of one ring made the importer keep 39 of 547 meshes. Names now carry ring, run and start index.
- **Degenerate triangles break the upload.** Collinear ring points give zero-area faces; the first ground GLB failed with "Unknown Error". Faces under 0.001 studs² are dropped; ground is split into two GLBs (about 5 MB each).
- **Triangle quality flag runs out of memory.** `triangle` with `q` (minimum angle) on the dense rings never finishes on 8 GB. Use `pa700` and extra rings at 34 and 48 studs to soften fans.
- **Big UV values smear.** UVs counted along a whole chain (up to about 240) lose precision on import. Every mesh re-bases its UVs near 0.
- **bmesh vertex index is −1** until `index_update()`. Building UVs by `vert.index` gave every vertex the same UV (flat colour per piece). Build meshes with `from_pydata` and set UVs per loop.
- **`GetPartBoundsInBox` tests bounding boxes only.** Probe collision with `GetPartsInPart` or rays.
- **Studio may close or reload.** `list_roblox_studios` again, match the place id (80066829179454), and expect the file server to need a restart if Blender reset.
- **Captures right after placing show nothing**: new meshes stream in about 20 s later. Nudge the camera between before/after captures (cached frames).

## Assets, files and undo

| Asset | Id | Note |
| --- | --- | --- |
| Ground A / B | 116022765280424 / 105032922239551 | 811 chunks, field-grass SurfaceAppearance copied from the old ground |
| Overlay (soil band + verge) | 78367582835162 | 127 soil + 629 verge meshes; placed with +0.25 lift (old dump) |
| Collision meshes A / B | 112624166914623 / 114411252407992 | 119 chunks dropped (named in `col/wedge_chunks.txt`) |
| Collision junction split | 127099233928092 | 524 pieces |
| Soil band image | 134612564342755 | ragged alpha, soil tint baked in |
| Verge image | 129363932779934 | from the 2026-12-08 blend strips |
| Soil normal / roughness | 120853002899388 / 132318561767941 | Poly Haven `excavated_soil_wall` 1k |

**Kit files** (`stages\poland\terrain\`): `RRC_Poland_Terrain.lua`, `run_poland.py`, `load.py`, `build_mesh.py`, `heights.py`, `export.py`, `collision.py`, `col_fix.py`, `preview.py`, `blend_soilband_c.png`, the dumps, the GLBs and `col\`. The soil scan and the field-grass hex dump are in `stages\poland\banks\`.

**Backups** in `ServerStorage.RRC_Revamp_Backup`: `OldGround` (28 meshes), `OldGroundWedges` (850 collision wedges), `OldBanks` (2026-12-08 DR2 banks and blend strips), `OldBankBerms` (the 3 original Fence models), `OldBankTextures`.

**Undo:** delete `RRC_Polish.Terrain`; move `OldGround` back to `RRC_Polish.MapMeshes` and the Grass wedges back to `TriangleTerrain`; then move every vegetation item and prop back by re-running the re-drop with the old and new folders swapped, or revert to place version 50 (before this rebuild).
