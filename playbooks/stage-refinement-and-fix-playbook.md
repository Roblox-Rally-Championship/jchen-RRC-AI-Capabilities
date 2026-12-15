# RRC stage refinement and fix playbook

Written 2026-11-29 from fixing Apricale (passes 2–6), Lake Mikawako (passes 2–9) and the Sweden pace notes after owner and playtester feedback. Use it whenever the owner or playtesters report problems on a stage that already exists. For building a new stage, use `stage-generation-playbook-v6.md`. Every gate and rule from that playbook applies here too.

## 0. The prompt

> Fix [stage] from these playtest screenshots and notes. Follow `stage-refinement-and-fix-playbook.md`. Explain why each problem happened, fix it at the root, run every gate, compare in Blender, then publish and post.

## 1. Intake

1. **Read every screenshot.** Note the stage-progress km and what is circled. Playtesters screenshot with the progress bar visible.
2. **Map km to place.**
   - The progress-bar km is about the route km plus 0.06–0.15.
   - Find the PaceNote Path node at fraction km / total length.
   - If the owner's Google Maps link runs in the opposite direction, match places, not distances.
3. **Sort each item into a problem class** (section 2). Most reports are several instances of a few classes, so fix the class across the whole stage, not just the circled spot.
4. Read the stage's build log (`/home/claude/research/<stage>_build.md` or `japan_build.md`) and its last "not done" list first.

## 2. Problem classes: cause, fix, check

| Class (owner's words) | Usual root cause | Fix | Check that proves it |
|---|---|---|---|
| "Sign or object in the middle of the road" | Placed by a rule (OSM point, offset) and checked from the centre only; later passes moved it with the road | Re-place from the final road edge; footprint clear of the asphalt at every height | RoadsideAudit (a) = 0 |
| "Blocked side road" | Walls and rails drawn along the whole edge; barriers dropped at the mouth centre | Walls and rails end at mouths; barriers 2–10 studs inside the side road, facing the stage | Mouth gate: 0 crossers, all barriers inside the rule |
| "Kerb broken, doesn't follow the road" | Old long slabs moved instead of regenerated | Delete and regenerate in pieces of 3.9 studs or less from the final edge | RoadsideAudit (b) = 0 |
| "Weird shading or road mesh" | Side-road and road faces coplanar; bent normals; sliver triangles at mouths | Side faces at least 0.05 below the edge; flatten and smooth normals; re-mesh mouths | RoadsideAudit (c) = 0; no faces over 53° near mouths |
| "Microbumps" | Road collision patched over several passes; boxes mixed with wedges; lips and slivers | Rebuild with SmoothRoad from the final visual road, in one generation | SmoothRoad scan: 0 kinks over 2°, max 2nd diff under 0.05, 0 side hits |
| "Floating fence, sign or post" | Seated on MapMeshes, or the ground was rebuilt under it | Reseat on hitboxes; panels follow the slope | MK_Float = 0; Blender visual-mesh float check = 0 |
| "Fence not solid" | Built without collision | Collidable box per panel or segment | Fence hitboxes CanCollide, count = panels |
| "Telephone wires disconnected" | Poles moved without rebuilding wires; wired in creation order | Pole lines from Street View; `rebuildWires()` | Every pole has neighbour spans; no arm over the road |
| "Bridge: no space under, see-through, gaps" | River and bridge placed separately; deck made of open, inside-out sheets; nothing under the road edge at the ends | Bridge on the river; closed solid deck with normals out; abutments and end blocks | Water at least 6 below; 0 see-through rays at the ends; 0 open edges |
| "Green patch or odd piece under something" | A leftover tile from an earlier pass (e.g. a paddy bank) | Find it by name and position, cut its faces, re-upload | Blender render from below with cull ON |
| "Minecraft terrain or paddies" | 12-stud land-cover raster; 3-stud paddy grid | Smooth contour outlines from the satellite; paddy terraces follow the contours | Top-down satellite vs game |
| "Buildings missing or wrong" | OSM/GSI incomplete; filler houses; merged footprints | Footprints plus a Street View inventory CSV; templates; split clusters; trimmed annexes | Every visible building checked in the CSV; 0 float or clash |
| "Famous turn doesn't look right" | Corner exaggeration applied | Real geometry with no exaggeration, blended over 150–300 studs | Plan overlay on OSM within 0.5 m |
| "Chicane doesn't slow you down" | Bales placed beside the road | Bales on the road; racing line threads them; manual note; bypass penalties | Car-width sweep clears the line; a straight line hits the bales |
| "Co-driver too early or late" | Fixed time lead (12 s) on fast roads | One-turn-ahead rule (`apply_notes.lua`) | "Fast notes turns early" 2+ = 0 |
| "Car falls through after a crash" | Ground hitbox reach too short, or a gutter strip with no collision | Extend reach to 130/300 studs; fill the gutter strip | Edge scan −1…+6 = 0 gaps; reach rays = 0 misses |
| "Gravity feels wrong" | Gravity set per place | Beta Init v50+ forces 175 | Play test reads 175 on server and client |

**Always explain why.** For each class, the report gives the root cause (generator rule or pass history) and the check that would have caught it. If a check is missing, add it to the stage kit and to the playbook.

## 3. How to run a fix

1. **One agent per place at a time**, in parts (A, B, C…). Give each part a written brief: `/home/claude/research/<stage>_fix_brief.md` with the screenshots, problem classes, rules and gates.
2. **Part A:** road and objects. Junctions, objects on the road, the bridge, mouth meshes, poles and wires, fences.
3. **Part B:** look. Buildings, smooth land cover and paddies, the SmoothRoad rebuild, kerbs and lines.
4. **Part C:** close the gates. Leftover misses, pace notes, anything part B couldn't finish.
5. **Each part:**
   - save after every major step;
   - append "Pass N" to the build log, opening with what's not done;
   - return a summary starting with "GATES: ALL PASS" or "GATES: FAIL (…)".
6. **Never move the route or the road unless the owner says so.** For example, the Mikawako 15–25 m offset was left as the owner decided.
7. **Back up everything removed** in ServerStorage (`<KIT>_passN_backup`) until the owner has driven the stage.

## 4. Gates before publishing

All of `stage-generation-playbook-v6` phase 6:
- SmoothRoad scan, edge scan, reach;
- RoadsideAudit a–d (name the known false positives and accept them, e.g. Mikawako's start arch and tourist apron);
- junction gates;
- MK_Float;
- bridge rays;
- mesh check;
- play test.

If any gate fails, do not publish. Run another part.

## 5. Comparisons

- **Blender rig, not Studio `screen_capture`.**
  - Export every Studio object to JSON and load it on the map GLBs.
  - Render with backface culling ON.
  - Renders: chase frames every 100 studs; views matched to each owner screenshot and each Street View spot; top-downs against the satellite.
- **Desktop screenshots of Studio** (parent only, computer use) for the final look at key spots. Move the camera with `workspace.CurrentCamera.CFrame` first.
- Real left, game right. Send the 6 best to the owner.

## 6. Publish and report

1. **Parent publishes:** Alt+P in the stage's Studio window, then check the output shows "Place published".
   - Switch windows by clicking the Studio taskbar icon, then the thumbnail.
   - If the user hits emergency stop, ask for access again before continuing.
2. **chilays-bot-updates:** player-facing summary first, then the details: causes, numbers, asset ids, what's still open.
3. **Playtester channel** (1267399075142176819): customer language with no technical terms. Ask for a retest, frame rate feedback when the part count grew, and screenshots with the progress bar visible.
4. **Owner reply:** what changed, why it happened, what's still open, and any decision needed. Keep it short.
5. **Docs:** update the stage build log and, if a new rule came out, this playbook and the generation playbook.

## 7. Watch-outs

- **Part count grows with fixes.** Mikawako went from ~459k to ~695k parts after the buildings. Report it, and ask playtesters about frame rate. Simplify yards and details first if it drops.
- **Package copies that were edited in a place lock AutoUpdate.** Live servers still load the latest Beta Init.
- **Pace notes must be re-run after any profile or path change.** Keep manual bricks and delete their auto twins.
- **Studio windows can be titled "Place1".** Check `game.Name` before publishing.
- **Context:** fixes are heavy. Keep reports in files, keep chat replies short, and record state in `/home/claude/research/STATE.md`.
