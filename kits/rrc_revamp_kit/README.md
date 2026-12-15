# RRC revamp kit

One kit for giving an existing RRC map a new look: remesh, retexture, vegetation, buildings, hitboxes, racing line, speed zones and pace notes. It replaces `rrc_stages\pipeline` (test stages) and `rally_new_england\pipeline` (New England). Those folders are left as they were. The method and the owner's rules are in the project doc `claude/map-revamp-playbook.md`.

## Files
| File | What it does |
|---|---|
| `RRC_Revamp.lua` | The Studio module. It dumps the stage, places the terrain import and handles both modes. It also does hitboxes, the backup, card vegetation with **one trunk cylinder per tree**, lighting, people, bales, fences, machines, buildings, the PaceNote Path, speed zones, pace notes and timing. |
| `run.py` | Command line for the Python steps (`load`, `line`, `notes`, `build`, `uvpreview`, `all`, `trees`). |
| `rrk/maps.py` | One table per map: mode, look, publish policy, notes keep/generate, start/finish/via. Keep the `MAPS` table at the top of `RRC_Revamp.lua` in step with it. |
| `rrk/load.py` | Reads both dump formats into `base.npz`. |
| `rrk/build_overlay.py` | Method A (test stages). Same output as `build2_v3.py`, byte for byte. |
| `rrk/build_convert.py` | Method B (New England). Same output as `build.py`, byte for byte. |
| `rrk/line.py` | Route, then the **optimised racing line** (the Racing Line Calculator method, margin 5.5), then path nodes, corners graded on the owner's reference-turn scale, crests, dips, jumps and don't-cut checks. |
| `rrk/notes.py` | Speed zones, and pace notes **only where a stage has none**. Uses the approved timing rule, the one-turn-ahead rule, Brake / Brake…For, Dp, don't cut, and halved distances. |
| `rrk/trees.py` | Photo tree to silhouette-fitted 3-card impostor (144 tris) plus a processed image. |
| `rrk/uvpreview.py` | Top-down road-UV test render. Look at it before every upload. |
| `fileserver.py` | Serves this folder to Studio at `http://127.0.0.1:8765/kit/` and `rrc_stages` at `/rrc/`. Needs only standard Python, so no Blender session is required. |

## Run a map
1. **PC:** `python fileserver.py`. Stop the old Blender file server first if it is running, because both use port 8765.
2. **Studio** (command bar or MCP):
   `local M = loadstring(game:GetService("HttpService"):GetAsync("http://127.0.0.1:8765/kit/RRC_Revamp.lua", true))()`
   then `print(M.dump("<map>"))`. This writes `stages/<map>/tris.txt` and `extra.txt`.
3. **Python** (the sandbox or the PC; needs numpy, scipy, shapely and pillow): `python run.py <map> all --tag t1`. Check the printed line and notes report, and run `uvpreview` at a few spots.
4. **Upload** `stages/<map>/<map>_t1.glb` as a Model to group 5642821.
5. **Studio:** `M.go("<map>", <asset id>, "t1")`, then poll `print(M.status())`.
6. **Gates, compare and publish** as in the playbook. Test stages are **save only**. New England places are published.

Single steps: `M.place`, `M.hide`, `M.hitboxes`, `M.check` / `M.compare`, `M.backup`, `M.lighting`, `M.scatter`, `M.trunks` (rebuilds trunk cylinders for trees already in the map), `M.spectators`, `M.bales`, `M.fences`, `M.machines`, `M.buildings`, `M.systems`, `M.repaint`, `M.rebuild`.

## Rules built in
- **Trunks:** exactly one invisible cylinder per tree, 2 studs below the ground to 16 above it. Diameter is 0.025 × tree height (1.2–3.2 studs). Only trees within 110 studs of the road get one, and none are placed on the road. Bushes, grass and ferns get none.
- **Signs:** the kit never replaces signs. Every location has its own sign types and the old map already has them. If a sign needs redoing, rebuild it as the same local type from real photos.
- **Pace notes:** hand-made notes are never touched. They are fingerprinted before and after `M.systems`, and a change prints a WARNING. Generated bricks carry `Auto` and are replaced on a re-run.
- **Road:** road vertices stay exactly on the original triangles (deviation 0.000), so there are no micro bumps.
- **Textures:** photo scans through SurfaceAppearance (box-mapped ground, centreline road UVs).
- **Unknown things:** search real photos first.

## Racing line, compared with the old line (same stage data, sampled every 3 studs)
| Stage | Bending, old → new | Tightest radius, old → new | Min clearance | CC crossed |
|---|---|---|---|---|
| Kenya | 0.095 → 0.067 (−30%) | 67 → 54 studs at the bale chicane (threads it) | 5.6 | 0 / 4 |
| Monte Carlo | 0.135 → 0.081 (−40%) | 55 → 59 studs | 5.5 | 0 / 5 |
