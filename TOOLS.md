# Most-used AI tools on RRC, and how to use them

What Claude actually calls when working on Roblox Rally Championship, roughly in order of how often, with the lessons that cost time to learn. The full per-task rules live in `playbooks/`.

## 1. Roblox Studio MCP (the main interface)

| Tool | Used for | Notes |
|---|---|---|
| `list_roblox_studios` | Find the open Studio windows | Call with no parameters. Ids change when Studio restarts or a place is reopened: call again and check `game.Name` / `PlaceId` before writing. A window titled "Place1" can be a real stage. |
| `execute_luau` | Almost everything: inspection, property edits, running kit modules (`M.go`, `M.systems`), scans and gates | Use `datamodel_type="Edit"` for StarterGui and edit-time changes. Stop Play mode first (`start_stop_play` with `is_start: false`): calls fail silently in Play mode. Keep outputs small (counts, not lists); big results get cut. Long jobs: `task.spawn` and poll a workspace attribute. |
| `search_game_tree` | Find instances | `path` + `max_depth=6` to drill a subtree; `keywords` for fuzzy name search. |
| `script_grep` | Search script **contents** | Not instance names. 50-match cap. |
| `script_read` | Read a script | Full dot paths; quoted names work, e.g. `game.StarterGui["Modular RRC Main Menu..."]`. |
| `multi_edit` | Edit scripts | More reliable than str_replace in nested GUI LocalScripts. Whitespace must match exactly (tabs, not spaces). |
| `open_cloud_invoke` | Upload GLB models and images (POST `/assets/v1/assets`, group 5642821), poll operations and moderation | Open Cloud rejects `.rbxmx`, accepts binary `.rbxm`. Images in "Reviewing" render pale/opaque: poll until "Approved". |
| `screen_capture` | Quick looks | Returns a cached image if the camera hasn't moved: nudge the camera. Can hang after hours of work: use the Blender rig or desktop screenshots for comparisons. |
| `start_stop_play`, `get_console_output` | Play tests | Check gravity 175, car at rest on `Hitboxes.Road`, timing tag set. |
| `save_place`, `close_place` / `open_place` | Save; reopen to clear white (unfetched) textures | Production stages are save-only. Publishing is Alt+P in the right window (computer use). |

Studio gotchas:
- `Raycast` and `GetPartBoundsIn*` skip `CanQuery = false` parts, so visual meshes are invisible to them. Seat objects on `Hitboxes.Ground` / `Hitboxes.Road`, never on MapMeshes.
- MeshParts from `GetObjects` keep the GLB `TextureID`, which overrides `Color`: clear it if you colour by material.
- Studio reaches the PC file server at `127.0.0.1:8765` (not `localhost`); `PostAsync` caps at 1 MB.
- Cloned UI inherits hidden/transparent state from the panel-transition system: set `Visible`, `BackgroundTransparency` and child transparency directly.
- In A-Chassis cars P is the handbrake: never bind it to a new UI key.

## 2. Blender MCP

- Builds and checks meshes (closed solids, normals out, open-edge checks), bakes textures (numpy on `image.pixels`), renders comparison frames with backface culling on, and hosts the kit's `fileserver.py` (`exec` with `__file__` in globals).
- The namespace does not persist between calls: send helper functions again every time.
- Never `os.walk` OneDrive from Blender (it hangs the MCP).
- `read_factory_settings` is blocked; `read_homefile(use_empty=True, use_factory_startup=True)` works.

## 3. The cloud sandbox (Python)

Heavy geometry runs here: numpy, scipy, shapely, pillow, `triangle`. The revamp kit's `run.py` (`load`, `line`, `notes`, `build`, `uvpreview`, `trees`, `all`), far-landscape generator, gap scans and blend strips all run in the sandbox and write GLB + JSON that Studio then places.

Moving files between the sandbox and the PC: `device_stage_files` (PC → sandbox) and `device_commit_files` (sandbox → PC, only from `/mnt/user-data/outputs/`). Files can arrive stale: tag each build with a new name.

## 4. Built-in browser

- Street View for buildings, signs and villages (click the preview thumbnail on a place page; `map_action=pano` URLs often say "no imagery" on rural roads).
- Onboard videos: YouTube can't be downloaded from the sandbox. Seek the `<video>` element with JavaScript and read frames through a canvas; skip ads by seeking past them.
- Satellite and OSM for route registration, land cover and building footprints (GSI for rural Japan).

## 5. Computer use

Only for what nothing else can do: Alt+P publishing, ticking AutoUpdate on packages (scripts can't), desktop screenshots of Studio, opening Blender. Subagents can't use it, so the parent session does these.

## 6. Discord

- `#chilays-bot-updates`: every session posts what was done, what to test, what's next. Player-facing summary first, technical detail after, very compressed ("caveman") style.
- Playtester channel `1267399075142176819`: customer language only, ask for screenshots with the stage progress bar visible.

## 7. Claude project docs and artifacts

- Every pass writes a project doc that opens with "Not done / weak", and new lessons go back into the playbooks.
- Published artifacts (Docs, the Racing Line Calculator page) are copied into `artifacts/` in this repo.

## Working rules that apply to every tool

- Read and verify before changing: explore the game tree and grep scripts; check spec claims against live code.
- Back up before deleting (`ServerStorage.RRC_Revamp_Backup` with an `OrigParent` attribute).
- Regenerate, don't patch: road collision, kerbs and road-side items are rebuilt from the final road, never nudged.
- Compare against reality, always: real left, game right, and say what wasn't compared.
- Feature flags for unreleased features; Beta Init / Preprod Init packages roll out to every map without republishing each place.
