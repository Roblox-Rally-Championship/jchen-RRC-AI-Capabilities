--[[ RRC_Poland_Terrain2.lua  (rrc_revamp_kit/stages/poland/terrain)
General version of RRC_Poland_Terrain.lua for ORIGINAL triangle-part stages (no RRC_Polish overlay),
first used on Poland SS2 Baranowo and SS3 Lejno (2026-12-09).
Differences from the Test Stage version:
  * road / ground are picked by MATERIAL over cfg.triFolders (Grass = ground, everything else = road);
    the road wedges stay visible and untouched.
  * only old ground wedges within BAND (40) studs of the road are replaced (retire_idx.txt from build_mesh.py);
    the rest of the old ground stays as it is, so the seam is an edge of an untouched wedge.
  * houses get keep-flat zones (no bank or ditch under a building).
  * redrop walks cfg.redrop folders down to item level (Models under 80 studs, BaseParts).
Use:  local T = loadstring(HttpService:GetAsync(".../RRC_Poland_Terrain2.lua"))()
      T.setup{stage="baranowo", triFolders={workspace.TriangleTerrain, workspace["Section 2"]}, banks={workspace.Banks},
              houses={workspace.Houses}, redrop={...}}
      T.dump() -> sandbox run_poland.py -> upload -> T.place(groundIds, overlayIds) -> T.collision(colIds, fixId) -> T.redrop()
      -> T.footprint() -> T.retire() -> T.gates()
]]
local T = {}
local HS = game:GetService("HttpService")
local SS = game:GetService("ServerStorage")
local C
local FS

local GROUND_SA = { ColorMap = "rbxassetid://89217039789495", NormalMap = "rbxassetid://130307227109377",
	RoughnessMap = "rbxassetid://140416569777284", Color = Color3.new(0.698039, 0.8, 0.52549) }
local SOIL_BAND, VERGE, SOIL_NOR = 134612564342755, 129363932779934, 120853002899388

local function backupFolder(name)
	local bk = SS:FindFirstChild("RRC_Revamp_Backup") or Instance.new("Folder", SS)
	bk.Name = "RRC_Revamp_Backup"
	local f = bk:FindFirstChild(name) or Instance.new("Folder", bk)
	f.Name = name
	return f
end

local function root()
	local r = workspace:FindFirstChild("RRC_Polish") or Instance.new("Folder", workspace)
	r.Name = "RRC_Polish"
	return r
end

function T.setup(cfg)
	C = cfg
	FS = "http://127.0.0.1:8765/kit/stages/poland/" .. cfg.stage .. "/"
	return "ok " .. FS
end

-- triangle parts in dump order (deterministic: folder order, then GetDescendants order)
local function wedges()
	local road, ground = {}, {}
	for _, f in ipairs(C.triFolders) do
		for _, p in ipairs(f:GetDescendants()) do
			if p:IsA("WedgePart") and p.Size.X <= 0.6 then
				if p.Material == Enum.Material.Grass then table.insert(ground, p) else table.insert(road, p) end
			end
		end
	end
	return road, ground
end
T.wedges = wedges

local function tri(p)
	local cf, s = p.CFrame, p.Size
	local sx = (cf.RightVector.Y >= 0) and s.X / 2 or -s.X / 2
	local a = (cf * CFrame.new(sx, -s.Y / 2, -s.Z / 2)).Position
	local b = (cf * CFrame.new(sx, -s.Y / 2, s.Z / 2)).Position
	local c = (cf * CFrame.new(sx, s.Y / 2, s.Z / 2)).Position
	return string.format("%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f", a.X, a.Y, a.Z, b.X, b.Y, b.Z, c.X, c.Y, c.Z)
end

local function post(name, txt)
	if #txt == 0 then HS:PostAsync(FS .. name, "", Enum.HttpContentType.TextPlain) return end
	for st = 1, #txt, 800000 do
		HS:PostAsync(FS .. name .. (st > 1 and "?append=1" or ""), txt:sub(st, st + 799999), Enum.HttpContentType.TextPlain)
	end
end

function T.dump()
	local road, ground = wedges()
	local out = {}
	for name, list in pairs({ road = road, ground = ground }) do
		local lines = {}
		for i, p in ipairs(list) do
			table.insert(lines, tri(p))
			if name == "ground" then p:SetAttribute("RRC_GI", i) end
			if i % 1000 == 0 then task.wait() end
		end
		post(name .. "_tris.txt", table.concat(lines, "\n"))
		table.insert(out, name .. " " .. #lines)
	end
	post("extroad_tris.txt", "")
	-- keep-flat boxes around houses (padded 12 studs)
	local boxes = {}
	for _, f in ipairs(C.houses or {}) do
		for _, m in ipairs(f:GetChildren()) do
			local cf, sz
			if m:IsA("Model") then cf, sz = m:GetBoundingBox() elseif m:IsA("BasePart") then cf, sz = m.CFrame, m.Size end
			if cf then
				local r = math.max(sz.X, sz.Z) / 2 + 12
				table.insert(boxes, string.format("%.1f,%.1f,%.1f,%.1f", cf.X - r, cf.Z - r, cf.X + r, cf.Z + r))
			end
		end
	end
	post("keepflat_boxes.txt", table.concat(boxes, "\n"))
	table.insert(out, "houses " .. #boxes)
	return table.concat(out, ", ")
end

local function solve(rootM)
	local parts, marks = {}, {}
	for _, d in ipairs(rootM:GetDescendants()) do
		if d:IsA("BasePart") then
			if d.Name:match("^Mark") then marks[d.Name:sub(1, 5)] = d else table.insert(parts, d) end
		end
	end
	local A, B, Cc = marks.MarkA.Position, marks.MarkB.Position, marks.MarkC.Position
	local sc = (B - A).Magnitude / 500
	local ex, ez = (B - A).Unit, (Cc - A).Unit
	local F = CFrame.fromMatrix(A, ex, ez:Cross(ex), ez)
	for _, p in ipairs(parts) do
		local rel = F:Inverse() * p.CFrame
		p.CFrame = CFrame.new(rel.Position / sc) * (rel - rel.Position)
		p.Size = p.Size / sc
	end
	for _, m in pairs(marks) do m:Destroy() end
	return parts, sc, ez:Cross(ex)
end

function T.place(groundIds, overlayIds)
	local out = root():FindFirstChild("Terrain") or Instance.new("Folder", root())
	out.Name = "Terrain"
	out:ClearAllChildren()
	local gF = Instance.new("Folder", out) gF.Name = "Ground"
	local sF = Instance.new("Folder", out) sF.Name = "Soil"
	local vF = Instance.new("Folder", out) vF.Name = "Verge"
	local gSA = Instance.new("SurfaceAppearance")
	gSA.ColorMap = GROUND_SA.ColorMap gSA.NormalMap = GROUND_SA.NormalMap gSA.RoughnessMap = GROUND_SA.RoughnessMap
	gSA.AlphaMode = Enum.AlphaMode.Overlay gSA.Color = GROUND_SA.Color
	local ng, no = 0, 0
	for _, gid in ipairs(groundIds) do
		local ps = solve(game:GetObjects("rbxassetid://" .. gid)[1])
		for i, p in ipairs(ps) do
			p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = true
			p.Material = Enum.Material.Grass p.Color = Color3.new(1, 1, 1)
			for _, k in ipairs(p:GetChildren()) do k:Destroy() end
			gSA:Clone().Parent = p
			p.CollisionFidelity = Enum.CollisionFidelity.Box
			p.Parent = gF ng += 1
			if i % 100 == 0 then task.wait() end
		end
	end
	local function sa(col, nor)
		local s = Instance.new("SurfaceAppearance")
		s.ColorMap = "rbxassetid://" .. col
		if nor then s.NormalMap = "rbxassetid://" .. nor end
		s.AlphaMode = Enum.AlphaMode.Transparency
		return s
	end
	local soilSA, vergeSA = sa(SOIL_BAND, SOIL_NOR), sa(VERGE, SOIL_NOR)
	for _, oid in ipairs(overlayIds) do
		local oParts = solve(game:GetObjects("rbxassetid://" .. oid)[1])
		for i, p in ipairs(oParts) do
			p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
			p.Color = Color3.new(1, 1, 1)
			for _, k in ipairs(p:GetChildren()) do k:Destroy() end
			if p.Name:match("^Soil") then soilSA:Clone().Parent = p p.Parent = sF else vergeSA:Clone().Parent = p p.Parent = vF end
			no += 1
			if i % 100 == 0 then task.wait() end
		end
	end
	return string.format("ground %d overlay %d", ng, no)
end

-- items: BaseParts, and Models no bigger than 80 studs; bigger Models / Folders are walked into
local SKIP = { "Split", "Finish", "Start", "Countdown", "Spawn", "Timing", "Camera", "Running Order", "TP HERE", "Baseplate", "dontdel", "Line", "jump", "Jump", "Wheel", "RRC_Polish", "TriangleTerrain", "Section 2", "Nodes", "TimeStamps", "Houses", "Banks", "Material Colors", "MapCharacteristics" }
local function skip(n) for _, s in ipairs(SKIP) do if n:find(s, 1, true) then return true end end return false end
local function collect(inst, list)
	if skip(inst.Name) then return end
	if inst:IsA("BasePart") then table.insert(list, inst) return end
	if inst:IsA("Model") then
		local _, sz = inst:GetBoundingBox()
		if math.max(sz.X, sz.Z) < 80 then table.insert(list, inst) return end
	end
	if inst:IsA("Model") or inst:IsA("Folder") then
		for _, c in ipairs(inst:GetChildren()) do collect(c, list) end
	end
end

function T.redrop()
	local pOld = RaycastParams.new() pOld.FilterType = Enum.RaycastFilterType.Include
	pOld.FilterDescendantsInstances = C.triFolders
	local pNew = RaycastParams.new() pNew.FilterType = Enum.RaycastFilterType.Include
	pNew.FilterDescendantsInstances = { root().Terrain.Collision }  -- run after T.collision (MeshPart rays hit collision geometry)
	local list = {}
	for _, c in ipairs(workspace:GetChildren()) do collect(c, list) end
	local moved, skipped, overRoad = 0, 0, 0
	for i, c in ipairs(list) do
		local pos = c:IsA("Model") and c:GetPivot().Position or c.Position
		local o = Vector3.new(pos.X, pos.Y + 60, pos.Z)
		local a = workspace:Raycast(o, Vector3.new(0, -160, 0), pOld)
		if a and a.Instance.Material ~= Enum.Material.Grass then
			overRoad += 1
		elseif a then
			local b = workspace:Raycast(o, Vector3.new(0, -160, 0), pNew)
			local dy = b and (b.Position.Y - a.Position.Y)
			if dy and math.abs(dy) > 0.03 and math.abs(dy) < 8 then
				if c:IsA("Model") then c:PivotTo(c:GetPivot() + Vector3.new(0, dy, 0)) else c.CFrame = c.CFrame + Vector3.new(0, dy, 0) end
				moved += 1
			else skipped += 1 end
		else skipped += 1 end
		if i % 400 == 0 then task.wait() end
	end
	return string.format("moved %d, unchanged %d, over road %d, of %d items", moved, skipped, overRoad, #list)
end

function T.collision(colIds, fixId)
	local ter = root().Terrain
	for _, p in ipairs(ter.Ground:GetChildren()) do p.CanCollide = false p.CanQuery = false end
	local col = ter:FindFirstChild("Collision") or Instance.new("Folder", ter) col.Name = "Collision"
	col:ClearAllChildren()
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

-- sample points on the OLD ground that is about to be retired (for the holes gate); stored in ServerStorage
function T.footprint(n)
	n = n or 6000
	local idx = {}
	for s in HS:GetAsync(FS .. "retire_idx.txt"):gmatch("%d+") do idx[tonumber(s)] = true end
	local _, ground = wedges()
	local pts = {}
	local rng = Random.new(3)
	local list = {}
	for _, p in ipairs(ground) do if idx[p:GetAttribute("RRC_GI")] then table.insert(list, p) end end
	for i = 1, n do
		local p = list[rng:NextInteger(1, #list)]
		local cf, s = p.CFrame, p.Size
		local u, v = rng:NextNumber(), rng:NextNumber()
		if u + v > 1 then u, v = 1 - u, 1 - v end
		local a = (cf * CFrame.new(0, -s.Y / 2, -s.Z / 2)).Position
		local b = (cf * CFrame.new(0, -s.Y / 2, s.Z / 2)).Position
		local c = (cf * CFrame.new(0, s.Y / 2, s.Z / 2)).Position
		local q = a + (b - a) * u + (c - a) * v
		table.insert(pts, string.format("%.2f,%.2f,%.2f", q.X, q.Y, q.Z))
	end
	local sv = SS:FindFirstChild("RRC_Footprint") or Instance.new("StringValue", SS)
	sv.Name = "RRC_Footprint" sv.Value = table.concat(pts, ";")
	return "footprint points " .. #pts .. " from " .. #list .. " wedges"
end

function T.retire()
	local idx = {}
	for s in HS:GetAsync(FS .. "retire_idx.txt"):gmatch("%d+") do idx[tonumber(s)] = true end
	local _, ground = wedges()
	local wf = backupFolder("OldGroundWedges")
	local n = 0
	for i, p in ipairs(ground) do
		if idx[p:GetAttribute("RRC_GI")] then
			p:SetAttribute("OrigParent", p.Parent:GetFullName())
			p.Parent = wf n += 1
			if n % 500 == 0 then task.wait() end
		end
	end
	local nb = 0
	for _, f in ipairs(C.banks or {}) do
		f:SetAttribute("OrigParent", f.Parent:GetFullName())
		f.Parent = backupFolder("OldBankBerms") nb += 1
	end
	return string.format("retired %d ground wedges (of %d), %d bank folders", n, #ground, nb)
end

function T.gates()
	local out = {}
	local ter = root().Terrain
	local road, ground = wedges()
	local pG = RaycastParams.new() pG.FilterType = Enum.RaycastFilterType.Include pG.FilterDescendantsInstances = { ter.Collision }
	local pAll = RaycastParams.new() pAll.FilterType = Enum.RaycastFilterType.Include
	pAll.FilterDescendantsInstances = { ter.Collision, table.unpack(C.triFolders) }
	-- a) collision above the road: rays across every road wedge centroid sample
	local over, n, worst = 0, 0, 0
	local rng = Random.new(5)
	local pR = RaycastParams.new() pR.FilterType = Enum.RaycastFilterType.Include pR.FilterDescendantsInstances = C.triFolders
	for i = 1, 6000 do
		local p = road[rng:NextInteger(1, #road)]
		local q = p.Position + Vector3.new(rng:NextNumber(-3, 3), 0, rng:NextNumber(-3, 3))
		local o = Vector3.new(q.X, q.Y + 80, q.Z)
		local r = workspace:Raycast(o, Vector3.new(0, -200, 0), pR)
		if r and r.Instance.Material ~= Enum.Material.Grass then
			n += 1
			local g = workspace:Raycast(o, Vector3.new(0, -200, 0), pG)
			if g and g.Position.Y > r.Position.Y + 0.05 then over += 1 worst = math.max(worst, g.Position.Y - r.Position.Y) end
		end
		if i % 1000 == 0 then task.wait() end
	end
	table.insert(out, string.format("collision above road: %d of %d (worst %.2f)", over, n, worst))
	-- b) holes + accuracy over the old footprint
	local sv = SS:FindFirstChild("RRC_Footprint")
	if sv then
		local holes, m, sum, big = 0, 0, 0, 0
		for s in sv.Value:gmatch("[^;]+") do
			local x, y, z = s:match("([^,]+),([^,]+),([^,]+)")
			x, y, z = tonumber(x), tonumber(y), tonumber(z)
			local o = Vector3.new(x, y + 40, z)
			local a = workspace:Raycast(o, Vector3.new(0, -100, 0), pAll)
			m += 1
			if not a then holes += 1 else
				local d = math.abs(a.Position.Y - y)
				sum += d if d > 6 then big += 1 end
			end
			if m % 1000 == 0 then task.wait() end
		end
		table.insert(out, string.format("holes: %d of %d; mean |new-old| %.2f; >6 studs %d", holes, m, sum / math.max(1, m - holes), big))
	end
	local c, tr = 0, 0
	for _, p in ipairs(ter:GetDescendants()) do if p:IsA("BasePart") then c += 1 end end
	table.insert(out, "terrain parts " .. c)
	return table.concat(out, "\n")
end

-- re-generation: move items by (new collision - previous collision). Call after renaming the old
-- RRC_Polish.Terrain to Terrain_prev and running T.place + T.collision for the new version.
function T.redrop2()
	local prev = root():FindFirstChild("Terrain_prev")
	local pOld = RaycastParams.new() pOld.FilterType = Enum.RaycastFilterType.Include
	pOld.FilterDescendantsInstances = { prev.Collision }
	local pNew = RaycastParams.new() pNew.FilterType = Enum.RaycastFilterType.Include
	pNew.FilterDescendantsInstances = { root().Terrain.Collision }
	local list = {}
	for _, c in ipairs(workspace:GetChildren()) do collect(c, list) end
	local moved, skipped = 0, 0
	for i, c in ipairs(list) do
		local pos = c:IsA("Model") and c:GetPivot().Position or c.Position
		local o = Vector3.new(pos.X, pos.Y + 60, pos.Z)
		local a = workspace:Raycast(o, Vector3.new(0, -160, 0), pOld)
		local b = a and workspace:Raycast(o, Vector3.new(0, -160, 0), pNew)
		local dy = b and (b.Position.Y - a.Position.Y)
		if dy and math.abs(dy) > 0.03 and math.abs(dy) < 10 then
			if c:IsA("Model") then c:PivotTo(c:GetPivot() + Vector3.new(0, dy, 0)) else c.CFrame = c.CFrame + Vector3.new(0, dy, 0) end
			moved += 1
		else skipped += 1 end
		if i % 400 == 0 then task.wait() end
	end
	return string.format("redrop2 moved %d, unchanged %d, of %d", moved, skipped, #list)
end

-- snap items that float more than `lim` studs above the new collision (e.g. trees that stood on the old box banks)
function T.unfloat(lim)
	lim = lim or 1.5
	local ter = root().Terrain
	local p = RaycastParams.new() p.FilterType = Enum.RaycastFilterType.Include
	local inc = { ter.Collision } for _, f in ipairs(C.triFolders) do table.insert(inc, f) end
	p.FilterDescendantsInstances = inc
	local pn = RaycastParams.new() pn.FilterType = Enum.RaycastFilterType.Include pn.FilterDescendantsInstances = { ter.Collision }
	local list = {}
	for _, c in ipairs(workspace:GetChildren()) do collect(c, list) end
	local fixed, n = 0, 0
	for i, c in ipairs(list) do
		local cf, sz
		if c:IsA("Model") then cf, sz = c:GetBoundingBox() else cf, sz = c.CFrame, c.Size end
		-- loose BaseParts can be tree canopies (Lejno "Листья" leaves stand apart from their trunks): only small parts
		local okItem = c:IsA("Model") or (sz.Y < 10 and not c.Name:find("Лист") and not c.Name:lower():find("leaf"))
		local o = cf.Position + Vector3.new(0, sz.Y / 2 + 5, 0)
		if okItem and workspace:Raycast(o, Vector3.new(0, -sz.Y - 30, 0), pn) then
			n += 1
			local r = workspace:Raycast(o, Vector3.new(0, -sz.Y - 60, 0), p)
			local bottom = cf.Position.Y - sz.Y / 2
			if r and r.Instance.Material == Enum.Material.Grass and bottom - r.Position.Y > lim and bottom - r.Position.Y < 6 then
				local dy = r.Position.Y - 0.3 - bottom
				if c:IsA("Model") then c:PivotTo(c:GetPivot() + Vector3.new(0, dy, 0)) else c.CFrame = c.CFrame + Vector3.new(0, dy, 0) end
				fixed += 1
			end
		end
		if i % 400 == 0 then task.wait() end
	end
	return string.format("unfloat: %d of %d items over new ground snapped down", fixed, n)
end

-- ===== full terrain: hide the old ground wedges that were not retired (they stay as collision under the new mesh)
function T.hideOldGround()
	local _, ground = wedges()
	local n = 0
	for i, p in ipairs(ground) do
		if p:GetAttribute("RRC_T") == nil then p:SetAttribute("RRC_T", p.Transparency) end
		p.Transparency = 1 p.CastShadow = false n += 1
		if i % 1000 == 0 then task.wait() end
	end
	return "old ground wedges hidden (still collide): " .. n
end

-- ===== vegetation: move old vegetation to the backup, plant card plans (one MeshPart per plant)
function T.retireVeg(names)
	local bf = backupFolder("OldVegetation") local n = 0
	for _, nm in ipairs(names) do
		for _, c in ipairs(workspace:GetChildren()) do
			if c.Name == nm then c:SetAttribute("OrigParent", "Workspace") c.Parent = bf n += 1 task.wait() end
		end
	end
	return "old vegetation containers moved: " .. n
end
local CARDMESH = "rbxassetid://133803184069167"
local MATTE = 85902672635125
local K = {
	pine_a = {"ScotsPineA", 0.5, 58, 84, 89675315683443}, pine_b = {"ScotsPineB", 0.5, 56, 80, 72145845816082}, hbirch = {"Birch", 0.51, 46, 66, 106535051685417},
	hspruce = {"SpruceF", 0.5, 50, 74, 110377608724349}, hbush = {"Bush", 1.0, 9, 16, 138232101456713},
	maple = {"Maple", 0.8, 50, 74, 109513476849895}, birch = {"BirchG", 0.545, 54, 78, 121244086038778}, oak = {"Oak", 0.853, 48, 70, 112879467960191}, beech = {"Beech", 0.8, 46, 66, 117650665616184},
	bush = {"BushGreen", 2, 7, 11, 133177321982796}, fern = {"Fern", 2.67, 3.2, 4.8, 122402589429163},
	grass_strip = {"GrassStrip", 3.1, 3.0, 4.4, 106494425904645}, grass_tall = {"GrassTall", 1.82, 4.2, 5.8, 100459453771061},
	grass_dry = {"GrassDry", 2.4, 3.0, 4.4, 102057259079133}, grass_tall_dry = {"GrassTallDry", 1.8, 4.2, 6.2, 110913682582859},
	goldenrod = {"Goldenrod", 2.67, 3.6, 5.4, 101312015733115},
}
local NOTRUNK = { bush = true, hbush = true, fern = true, goldenrod = true, grass_strip = true, grass_tall = true, grass_dry = true, grass_tall_dry = true }
function T.plant(planFile, folderName)
	local AS = game:GetService("AssetService")
	local tmpl = AS:CreateMeshPartAsync(Content.fromUri(CARDMESH))
	tmpl.Anchored = true tmpl.CanCollide = false tmpl.CanTouch = false tmpl.CanQuery = false tmpl.CastShadow = false
	local VG = root():FindFirstChild("Vegetation") or Instance.new("Folder", root()) VG.Name = "Vegetation"
	local out = VG:FindFirstChild(folderName) if out then out:Destroy() end
	out = Instance.new("Folder") out.Name = folderName
	local TF = root():FindFirstChild("TreeTrunks") or Instance.new("Folder", root()) TF.Name = "TreeTrunks"
	local road = {} for _, f in ipairs(C.triFolders) do table.insert(road, f) end
	local op = OverlapParams.new() op.FilterType = Enum.RaycastFilterType.Include op.FilterDescendantsInstances = road op.MaxParts = 1
	local SA = {}
	local function sa(id, tint)
		local key = id .. (tint or "")
		if not SA[key] then
			local s = Instance.new("SurfaceAppearance") s.ColorMap = "rbxassetid://" .. id s.RoughnessMap = "rbxassetid://" .. MATTE s.AlphaMode = Enum.AlphaMode.Transparency
			if tint then local c3 = string.split(tint, ",") s.Color = Color3.fromRGB(tonumber(c3[1]), tonumber(c3[2]), tonumber(c3[3])) end
			SA[key] = s
		end
		return SA[key]:Clone()
	end
	local n, trunks = 0, 0 local chunk = Instance.new("Folder") chunk.Name = "c0"
	for line in HS:GetAsync(FS .. planFile):gmatch("[^\n]+") do
		local tk = string.split(line, " ")
		local kind, x, y, z, hs, yaw, sh, tint = tk[1], tonumber(tk[2]), tonumber(tk[3]), tonumber(tk[4]), tonumber(tk[5]), tonumber(tk[6]), tk[7], tk[8]
		local k = K[kind]
		if k then
			local h = k[3] + (k[4] - k[3]) * hs local w = h * k[2]
			local p = tmpl:Clone() p.Name = k[1] p.Size = Vector3.new(w, h, w)
			local sink = NOTRUNK[kind] and 0.6 or 0.9
			p.CFrame = CFrame.new(x, y + h * 0.47 - sink, z) * CFrame.Angles(0, yaw, 0)
			p.CastShadow = sh == "s"
			sa(k[5], tint).Parent = p p.Parent = chunk n += 1
			if not NOTRUNK[kind] and h >= 16 and #workspace:GetPartBoundsInRadius(Vector3.new(x, y, z), 110, op) > 0 then
				local dia = math.clamp(h * 0.025, 1.2, 3.2)
				local c = Instance.new("Part") c.Shape = Enum.PartType.Cylinder c.Name = "Trunk"
				c.Size = Vector3.new(18, dia, dia) c.CFrame = CFrame.new(x, y + 7, z) * CFrame.Angles(0, 0, math.pi / 2)
				c.Anchored = true c.CanCollide = true c.CanQuery = true c.CanTouch = false c.CastShadow = false c.Transparency = 1 c.Locked = true
				c.Parent = TF trunks += 1
			end
			if n % 1500 == 0 then chunk.Parent = out chunk = Instance.new("Folder") chunk.Name = "c" .. n task.wait() end
		end
	end
	chunk.Parent = out out.Parent = VG tmpl:Destroy()
	return ("%s: cards=%d trunks=%d"):format(folderName, n, trunks)
end

-- swap only the visible ground meshes (collision, overlay and vegetation stay)
function T.replaceGround(groundIds)
	local ter = root().Terrain
	local old = ter:FindFirstChild("Ground") if old then old.Name = "Ground_prev" end
	local gF = Instance.new("Folder") gF.Name = "Ground"
	local gSA = Instance.new("SurfaceAppearance")
	gSA.ColorMap = GROUND_SA.ColorMap gSA.NormalMap = GROUND_SA.NormalMap gSA.RoughnessMap = GROUND_SA.RoughnessMap
	gSA.AlphaMode = Enum.AlphaMode.Overlay gSA.Color = GROUND_SA.Color
	local ng = 0
	for _, gid in ipairs(groundIds) do
		local ps = solve(game:GetObjects("rbxassetid://" .. gid)[1])
		for i, p in ipairs(ps) do
			p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = true
			p.Material = Enum.Material.Grass p.Color = Color3.new(1, 1, 1)
			for _, k in ipairs(p:GetChildren()) do k:Destroy() end
			gSA:Clone().Parent = p p.Parent = gF ng += 1
			if i % 100 == 0 then task.wait() end
		end
	end
	gF.Parent = ter
	if old then old:Destroy() end
	return "ground replaced: " .. ng
end

-- road-edge blend strips (playbook 5b): gravel fades over the road edge into a ragged dirt spill on the grass.
-- Replaces the old 2-stud Verge strip. Visual only: no collision, no queries, no shadows.
function T.placeBlend(ids, colorId, normalId)
	local ter = root().Terrain
	local old = ter:FindFirstChild("Verge") if old then old:Destroy() end
	local prev = ter:FindFirstChild("Blend") if prev then prev:Destroy() end
	local bF = Instance.new("Folder") bF.Name = "Blend"
	local sa = Instance.new("SurfaceAppearance")
	sa.ColorMap = "rbxassetid://" .. colorId sa.NormalMap = "rbxassetid://" .. normalId sa.RoughnessMap = "rbxassetid://" .. MATTE
	sa.AlphaMode = Enum.AlphaMode.Transparency sa.Color = Color3.new(1, 1, 1)
	local n, tris = 0, 0
	for _, id in ipairs(ids) do
		local ps = solve(game:GetObjects("rbxassetid://" .. id)[1])
		for i, p in ipairs(ps) do
			p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
			p.Material = Enum.Material.Pebble p.Color = Color3.new(1, 1, 1)
			for _, k in ipairs(p:GetChildren()) do k:Destroy() end
			sa:Clone().Parent = p p.Parent = bF n += 1
			if i % 100 == 0 then task.wait() end
		end
	end
	bF.Parent = ter
	return "blend strips placed: " .. n
end
-- lighter, sandy cut-bank soil (owner: the dark rocky band read badly next to the sandy road)
function T.soil(colorId)
	local n = 0
	for _, sa in ipairs(root().Terrain.Soil:GetDescendants()) do
		if sa:IsA("SurfaceAppearance") then
			local c = sa:Clone() c.ColorMap = "rbxassetid://" .. colorId local p = sa.Parent sa:Destroy() c.Parent = p n += 1
		end
	end
	return "soil retextured: " .. n
end

return T
