# jchen-RRC-AI-Capabilities

The AI agent work behind Roblox Rally Championship (RRC): the playbooks Claude follows, the tool kits it built and runs, and the artifacts it published. Shared so the RRC group can reuse the same workflows.

## What's here

```
TOOLS.md                      Most-used tools (Roblox Studio MCP, Blender, sandbox, browser, Discord) and their gotchas
playbooks/
  map-revamp-playbook.md      Revamp an existing map: remesh, retexture, vegetation, hitboxes, racing line, pace notes, far landscape
  stage-generation-playbook-v6.md   Generate a new stage from a real rally stage
  stage-refinement-and-fix-playbook.md  Fix a stage from playtest screenshots (problem classes, causes, gates)
kits/
  rrc_revamp_kit/             The merged revamp kit (Studio module + Python pipeline)
    RRC_Revamp.lua            Studio module: dump, place, hitboxes, backup, scatter, trunks, fences, bales, buildings, systems, M.go
    run.py + rrk/             Python: load, racing line, pace notes, overlay/convert builders, UV preview, tree impostors
    fileserver.py             127.0.0.1:8765 file server between Studio and the PC
    stages/<map>/             Per-map scripts (Poland far landscape, gap scans, jumps, blend strips, Mosel extension, Simba remake, Finland terrain...)
  sanremo_kit/                SmoothRoad (road collision), RoadsideAudit (gates), RRC_AutoNotes (pace notes), SR_* dressing/systems
artifacts/
  racing-line-calculator/     The Racing Line Calculator web page (open index.html in a browser)
  docs/                       Published docs: Poland revamp one-prompt playbook, Academy spec, feature ideas,
                              replay length limit write-up, Shinshiro criticisms and advice
```

## How to use it

1. Pick the playbook for the job and paste its "0. The prompt" into Claude, with the map name filled in.
2. Claude needs: Roblox Studio with the MCP plugin, Blender with its MCP, and access to the `ROBLOXDEV` folder (or a checkout of `kits/`).
3. For a revamp, put `RRC_Revamp.lua` in the place as a ModuleScript, start `fileserver.py`, add the map to `rrk/maps.py` and the `MAPS` table, then follow the playbook phase by phase.

## Notes

- Only code and docs are here. Large data (GLBs, textures, dumps, `.blend`, `.rbxl`) stays in `ROBLOXDEV` on the owner's PC.
- Some per-stage scripts still have sandbox or PC paths hard-coded; change them before running elsewhere.
- Every playbook opens with what is not done or still weak. Read that first.
