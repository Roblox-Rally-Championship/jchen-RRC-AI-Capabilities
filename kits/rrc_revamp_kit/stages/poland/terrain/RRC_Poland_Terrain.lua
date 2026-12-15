--[[ RRC_Poland_Terrain.lua  (rrc_revamp_kit/stages/poland/terrain)
Replaces the near-road ground of "Poland Test Stage" with a generated mesh
(cut banks / flat verges / shallow ditches), keeps the road untouched.
Run the steps in order from the Studio MCP (execute_luau, Edit datamodel):
  local T = loadstring(<this file>)()   -- or paste and call the functions
  T.dump()                      -- 1. road + ground triangles -> file server (Blender fileserver.py on 127.0.0.1:8765)
  -- 2. sandbox: build_mesh.py, heights.py, export.py  -> poland_ground_*.glb, poland_overlay_*.glb (+ textures)
  -- 3. upload GLBs + textures with open_cloud_invoke (group 5642821), poll until Approved
  T.place({groundIdA, groundIdB}, overlayAssetId, ids)   -- 4. places meshes into RRC_Polish.Terrain (new folder)
  T.collision({colIdA, colIdB}, colFixId)  -- 4b. collision plates + invisible collision meshes; visual ground stops colliding
  T.redrop()                    -- 5. moves vegetation, trunks and road-side props onto the new surface (needs the OLD ground still in place)
  T.retire()                    -- 6. backs up old ground meshes, old collision wedges and the old banks
  T.gates()                     -- 7. checks; then save_place (test stage: save only, never publish)
]]
local T = {}
local HS = game:GetService("HttpService")
local SS = game:GetService("ServerStorage")
local FS = "http://127.0.0.1:8765/kit/stages/poland/terrain/"

local function backupFolder(name)
	local bk = SS:FindFirstChild("RRC_Revamp_Backup") or Instance.new("Folder", SS)
	bk.Name = "RRC_Revamp_Backup"
	local f = bk:FindFirstChild(name) or Instance.new("Folder", bk)
	f.Name = name
	return f
end

-- 1. dump wedge triangles (the triangle is the wedge's X-face: (-Y/2,-Z/2),(-Y/2,+Z/2),(+Y/2,+Z/2))
function T.dump()
	-- the drivable surface is the wedge's TOP X-face, X/2 (0.25 for 0.5-thick parts) above the centre plane.
	-- (2026-12-09: dumping the centre plane left the whole new ground 0.25 low; it had to be lifted after placing.)
	local function tri(p)
		local cf, s = p.CFrame, p.Size
		local sx = (cf.RightVector.Y >= 0) and s.X / 2 or -s.X / 2
		local a = (cf * CFrame.new(sx, -s.Y / 2, -s.Z / 2)).Position
		local b = (cf * CFrame.new(sx, -s.Y / 2, s.Z / 2)).Position
		local c = (cf * CFrame.new(sx, s.Y / 2, s.Z / 2)).Position
		return string.format("%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f", a.X, a.Y, a.Z, b.X, b.Y, b.Z, c.X, c.Y, c.Z)
	end
	local sets = {
		road = workspace.TriangleTerrain["Pebble (107,70,49)"],
		ground = workspace.TriangleTerrain["Grass (124,156,107)"],
		extroad = workspace.RRC_Polish.Hitboxes.ExtRoad,
	}
	local out = {}
	for name, f in pairs(sets) do
		local lines = {}
		for i, p in ipairs(f:GetDescendants()) do
			if p:IsA("WedgePart") then table.insert(lines, tri(p)) end
			if i % 1000 == 0 then task.wait() end
		end
		local txt = table.concat(lines, "\n")
		for st = 1, #txt, 800000 do
			HS:PostAsync(FS .. name .. "_tris.txt" .. (st > 1 and "?append=1" or ""), txt:sub(st, st + 799999), Enum.HttpContentType.TextPlain)
		end
		table.insert(out, name .. " " .. #lines)
	end
	return table.concat(out, ", ")
end

-- marker solve (importer moves/rotates the model): A=(0,0,0) B=(500,0,0) C=(0,0,500)
local function solve(root)
	local parts, marks = {}, {}
	for _, d in ipairs(root:GetDescendants()) do
		if d:IsA("BasePart") then
			if d.Name:match("^Mark") then marks[d.Name:sub(1, 5)] = d else table.insert(parts, d) end
		end
	end
	local A, B, C = marks.MarkA.Position, marks.MarkB.Position, marks.MarkC.Position
	local sc = (B - A).Magnitude / 500
	local ex, ez = (B - A).Unit, (C - A).Unit
	local F = CFrame.fromMatrix(A, ex, ez:Cross(ex), ez)
	for _, p in ipairs(parts) do
		local rel = F:Inverse() * p.CFrame
		p.CFrame = CFrame.new(rel.Position / sc) * (rel - rel.Position)
		p.Size = p.Size / sc
	end
	return parts, sc, ez:Cross(ex)
end

-- 4. place. ids = {soilBand=, verge=, soilNormal=}
function T.place(groundId, overlayId, ids)
	local root = workspace.RRC_Polish
	local out = root:FindFirstChild("Terrain") or Instance.new("Folder", root)
	out.Name = "Terrain"
	out:ClearAllChildren()
	local gF = Instance.new("Folder", out) gF.Name = "Ground"
	local sF = Instance.new("Folder", out) sF.Name = "Soil"
	local vF = Instance.new("Folder", out) vF.Name = "Verge"
	-- the old ground SurfaceAppearance (field grass) is the look for the new ground
	local gSA = root.MapMeshes:FindFirstChild("Ground") and root.MapMeshes.Ground:FindFirstChildWhichIsA("SurfaceAppearance", true)
	if not gSA then gSA = SS.RRC_Revamp_Backup.OldGround:FindFirstChildWhichIsA("SurfaceAppearance", true) end
	-- groundId may be one id or a list (the ground is split into several GLBs to stay under upload limits)
	local gParts, sc1, ey1 = {}, 1, Vector3.yAxis
	for _, gid in ipairs(type(groundId) == "table" and groundId or { groundId }) do
		local ps
		ps, sc1, ey1 = solve(game:GetObjects("rbxassetid://" .. gid)[1])
		for _, p in ipairs(ps) do table.insert(gParts, p) end
	end
	for i, p in ipairs(gParts) do
		p.Anchored = true p.CanCollide = true p.CanQuery = true p.CanTouch = false p.CastShadow = true
		p.Material = Enum.Material.Grass p.Color = Color3.new(1, 1, 1)
		for _, k in ipairs(p:GetChildren()) do k:Destroy() end
		gSA:Clone().Parent = p
		p.CollisionFidelity = Enum.CollisionFidelity.PreciseConvexDecomposition
		p.Parent = gF
		if i % 100 == 0 then task.wait() end
	end
	local function sa(col, nor)
		local s = Instance.new("SurfaceAppearance")
		s.ColorMap = "rbxassetid://" .. col
		if nor then s.NormalMap = "rbxassetid://" .. nor end
		s.AlphaMode = Enum.AlphaMode.Transparency
		return s
	end
	local soilSA, vergeSA = sa(ids.soilBand, ids.soilNormal), sa(ids.verge, ids.soilNormal)
	local oParts, sc2, ey2 = solve(game:GetObjects("rbxassetid://" .. overlayId)[1])
	for i, p in ipairs(oParts) do
		p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
		p.Color = Color3.new(1, 1, 1)
		for _, k in ipairs(p:GetChildren()) do k:Destroy() end
		if p.Name:match("^Soil") then soilSA:Clone().Parent = p p.Parent = sF else vergeSA:Clone().Parent = p p.Parent = vF end
		if i % 100 == 0 then task.wait() end
	end
	return string.format("ground %d (scale %.3f up %s) overlay %d (scale %.3f up %s)", #gParts, sc1, tostring(ey1), #oParts, sc2, tostring(ey2))
end

-- 5. move things that stood on the old ground by (new surface - old surface) at their X/Z
function T.redrop()
	local pOld = RaycastParams.new() pOld.FilterType = Enum.RaycastFilterType.Include
	pOld.FilterDescendantsInstances = { workspace.TriangleTerrain["Grass (124,156,107)"], workspace.RRC_Polish.MapMeshes:FindFirstChild("Ground") }
	local pNew = RaycastParams.new() pNew.FilterType = Enum.RaycastFilterType.Include
	pNew.FilterDescendantsInstances = { workspace.RRC_Polish.Terrain.Ground }
	local pRoad = RaycastParams.new() pRoad.FilterType = Enum.RaycastFilterType.Include
	pRoad.FilterDescendantsInstances = { workspace.TriangleTerrain["Pebble (107,70,49)"] }
	local function delta(pos)
		local o = Vector3.new(pos.X, pos.Y + 60, pos.Z)
		if workspace:Raycast(o, Vector3.new(0, -160, 0), pRoad) then return nil end -- over the road: leave it
		local a = workspace:Raycast(o, Vector3.new(0, -160, 0), pOld)
		local b = workspace:Raycast(o, Vector3.new(0, -160, 0), pNew)
		if a and b then return b.Position.Y - a.Position.Y end
		return nil
	end
	local moved, skipped = 0, 0
	local veg = workspace.RRC_Polish.Vegetation
	local list = {}
	local tops = { veg.Trees, veg.Undergrowth, veg.RoadsideGrass, workspace.RRC_Polish.Hitboxes.Trees }
	local isTop = {} for _, f in ipairs(tops) do isTop[f] = true end
	-- items sit directly in these folders AND in sub-folders (most cards are nested): take every Model/BasePart whose parent is a Folder
	for _, f in ipairs(tops) do
		for _, d in ipairs(f:GetDescendants()) do
			if (d:IsA("Model") or d:IsA("BasePart")) and d.Parent:IsA("Folder") then table.insert(list, d) end
		end
	end
	for _, c in ipairs(workspace.Props:GetChildren()) do
		local n = c.Name
		if not (n:match("Split") or n:match("Finish") or n:match("Start") or n:match("Countdown") or n:match("Spawn")) then
			table.insert(list, c)
		end
	end
	for i, c in ipairs(list) do
		local pos = c:IsA("Model") and c:GetPivot().Position or (c:IsA("BasePart") and c.Position)
		if pos then
			local dy = delta(pos)
			if dy and math.abs(dy) > 0.03 then
				if c:IsA("Model") then c:PivotTo(c:GetPivot() + Vector3.new(0, dy, 0)) else c.CFrame = c.CFrame + Vector3.new(0, dy, 0) end
				moved += 1
			else
				skipped += 1
			end
		end
		if i % 400 == 0 then task.wait() end
	end
	return "moved " .. moved .. " unchanged " .. skipped .. " of " .. #list
end

-- 5b. collision. The visual ground is NOT collision (convex decomposition put lids over ditches and
-- hulls over the road). Collision = (a) thin plates 0–14 studs from the road, one per profile band per
-- 8-stud station (plates_*.txt from collision.py), (b) invisible MeshParts beyond 13 studs grouped per road
-- side (poland_col_*.glb), (c) chunks whose footprint still reaches the road split recursively
-- (poland_colfix.glb from col_fix.py) and single triangles as wedge pairs (wedge_tris.txt).
function T.collision(colIds, fixId)
	local ter = workspace.RRC_Polish.Terrain
	for _, p in ipairs(ter.Ground:GetChildren()) do p.CanCollide = false p.CanQuery = false end
	local col = ter:FindFirstChild("Collision") or Instance.new("Folder", ter) col.Name = "Collision"
	col:ClearAllChildren()
	-- (a) plates
	local pl = Instance.new("Folder", col) pl.Name = "Plates"
	local proto = Instance.new("Part")
	proto.Anchored = true proto.CanCollide = true proto.CanQuery = true proto.CanTouch = false proto.CastShadow = false
	proto.Transparency = 1 proto.Material = Enum.Material.Grass proto.Locked = true proto.Name = "GroundPlate"
	local np = 0
	for k = 0, 3 do
		local txt = HS:GetAsync(FS .. "col/plates_" .. k .. ".txt")
		local batch = Instance.new("Folder") batch.Name = "b" .. k
		local c = 0
		for line in txt:gmatch("[^\n]+") do
			local v = {} for x in line:gmatch("[^,]+") do v[#v + 1] = tonumber(x) end
			local p = proto:Clone()
			p.Size = Vector3.new(v[10], v[11], v[12])
			p.CFrame = CFrame.fromMatrix(Vector3.new(v[1], v[2], v[3]), Vector3.new(v[4], v[5], v[6]), Vector3.new(v[7], v[8], v[9]))
			p.Parent = batch np += 1 c += 1
			if c % 1500 == 0 then batch.Parent = pl batch = Instance.new("Folder") batch.Name = "b" .. k .. "_" .. c task.wait() end
		end
		batch.Parent = pl task.wait()
	end
	-- (b)+(c) meshes; names listed in col/wedge_chunks.txt are replaced by the colfix pieces
	local mf = Instance.new("Folder", col) mf.Name = "Meshes"
	local drop = {} for n in HS:GetAsync(FS .. "col/wedge_chunks.txt"):gmatch("[^\n]+") do drop[n] = true end
	local nm = 0
	local ids = table.clone(colIds) table.insert(ids, fixId)
	for _, id in ipairs(ids) do
		local parts = solve(game:GetObjects("rbxassetid://" .. id)[1])
		for i, p in ipairs(parts) do
			if drop[p.Name] then p:Destroy() else
				p.Anchored = true p.CanCollide = true p.CanQuery = true p.CanTouch = false p.CastShadow = false
				p.Transparency = 1 p.Material = Enum.Material.Grass
				for _, k in ipairs(p:GetChildren()) do k:Destroy() end
				p.CollisionFidelity = Enum.CollisionFidelity.PreciseConvexDecomposition
				p.Parent = mf nm += 1
			end
			if i % 100 == 0 then task.wait() end
		end
	end
	-- (d) single triangles as wedge pairs
	local wf = Instance.new("Folder", col) wf.Name = "Wedges"
	local TH = 0.5
	local function mk() local w = Instance.new("WedgePart") w.Anchored = true w.CanCollide = true w.CanQuery = true w.CanTouch = false w.CastShadow = false w.Transparency = 1 w.Material = Enum.Material.Grass w.Locked = true return w end
	local nw = 0
	for line in HS:GetAsync(FS .. "col/wedge_tris.txt"):gmatch("[^\n]+") do
		local v = {} for x in line:gmatch("[^,]+") do v[#v + 1] = tonumber(x) end
		if #v == 9 then
			local a, b, c = Vector3.new(v[1], v[2], v[3]), Vector3.new(v[4], v[5], v[6]), Vector3.new(v[7], v[8], v[9])
			local ab, ac, bc = b - a, c - a, c - b
			local abd, acd, bcd = ab:Dot(ab), ac:Dot(ac), bc:Dot(bc)
			if abd > acd and abd > bcd then c, a = a, c elseif acd > bcd and acd > abd then a, b = b, a end
			ab, ac, bc = b - a, c - a, c - b
			local right = ac:Cross(ab).Unit local up = bc:Cross(right).Unit local back = bc.Unit
			local n = (b - a):Cross(c - a).Unit if n.Y < 0 then n = -n end
			local h = math.abs(ab:Dot(up))
			local w1 = mk() w1.Size = Vector3.new(TH, h, math.abs(ab:Dot(back))) w1.CFrame = CFrame.fromMatrix((a + b) / 2 - n * TH / 2, right, up, back) w1.Parent = wf
			local w2 = mk() w2.Size = Vector3.new(TH, h, math.abs(ac:Dot(back))) w2.CFrame = CFrame.fromMatrix((a + c) / 2 - n * TH / 2, -right, up, -back) w2.Parent = wf
			nw += 1
		end
	end
	return string.format("plates %d, collision meshes %d, wedge triangles %d", np, nm, nw)
end

-- 6. retire the old ground (backups keep OrigParent)
function T.retire()
	local moved = {}
	local function mv(inst, folder)
		if not inst then return end
		inst:SetAttribute("OrigParent", inst.Parent:GetFullName())
		inst.Parent = backupFolder(folder)
		table.insert(moved, inst.Name)
	end
	mv(workspace.RRC_Polish.MapMeshes:FindFirstChild("Ground"), "OldGround")
	mv(workspace.TriangleTerrain:FindFirstChild("Grass (124,156,107)"), "OldGroundWedges")
	mv(workspace.RRC_Polish:FindFirstChild("Banks"), "OldBanks")
	return "retired: " .. table.concat(moved, ", ")
end

-- 7. gates
function T.gates()
	local out = {}
	local ter = workspace.RRC_Polish.Terrain
	local pG = RaycastParams.new() pG.FilterType = Enum.RaycastFilterType.Include pG.FilterDescendantsInstances = { ter.Collision }
	local pR = RaycastParams.new() pR.FilterType = Enum.RaycastFilterType.Include pR.FilterDescendantsInstances = { workspace.TriangleTerrain["Pebble (107,70,49)"] }
	local pAll = RaycastParams.new() pAll.FilterType = Enum.RaycastFilterType.Include
	pAll.FilterDescendantsInstances = { ter.Collision, workspace.TriangleTerrain["Pebble (107,70,49)"], workspace.RRC_Polish.Hitboxes.ExtRoad, workspace.RRC_Polish.Hitboxes.FillNear }
	-- a) ground above the road surface (ground mesh must never cover gravel)
	local over, roadN = 0, 0
	-- b) holes: rays that hit nothing inside the old footprint
	local holes, n = 0, 0
	local mn, mx = Vector3.new(-8590, 0, -2310), Vector3.new(350, 0, 2320)
	local rng = Random.new(7)
	for i = 1, 40000 do
		local x, z = rng:NextNumber(mn.X, mx.X), rng:NextNumber(mn.Z, mx.Z)
		local o = Vector3.new(x, 200, z)
		local r = workspace:Raycast(o, Vector3.new(0, -400, 0), pR)
		if r then
			roadN += 1
			local g = workspace:Raycast(o, Vector3.new(0, -400, 0), pG)
			if g and g.Position.Y > r.Position.Y + 0.05 then over += 1 end
		end
		local a = workspace:Raycast(o, Vector3.new(0, -400, 0), pAll)
		n += 1
		if not a then holes += 1 end
		if i % 2000 == 0 then task.wait() end
	end
	table.insert(out, string.format("ground over road: %d of %d road samples", over, roadN))
	table.insert(out, string.format("no-surface rays in footprint box: %d of %d (box includes outside-map corners)", holes, n))
	local c = 0 for _, p in ipairs(ter:GetDescendants()) do if p:IsA("BasePart") then c += 1 end end
	table.insert(out, "terrain parts " .. c)
	return table.concat(out, "\n")
end

return T
