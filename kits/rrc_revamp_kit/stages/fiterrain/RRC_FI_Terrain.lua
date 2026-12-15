--[[ RRC_FI_Terrain.lua (rrc_revamp_kit/stages/fiterrain) -- Finland version of RRC_Poland_Terrain2.lua (2026-12-10).
Owner (Kaskisentie / Ouninpohja): "replace all terrain if you have to. only thing that really matters is the road hitboxes".
Road = Pebble wedges in TriangleTerrain (kept, untouched, still the road hitboxes). Ground = Grass AND Slate wedges (rock cuts):
all replaced by a new TIN (FULL, BAND = everything) with new collision; old ground wedges go to the backup.
Ground scan = forest floor; verge strip = Finland gravel spill (Street View Ouninpohjantie). Tree plan uses the Finland cards.
--- original header:
RRC_Poland_Terrain2.lua  (rrc_revamp_kit/stages/poland/terrain)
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

local GROUND_SA = { ColorMap = "rbxassetid://122597103541513", NormalMap = "rbxassetid://102472955783346",
	RoughnessMap = "rbxassetid://91589313165966", Color = Color3.fromRGB(176, 196, 150) }   -- forest floor scan (finland look)
local SOIL_BAND, VERGE, SOIL_NOR = 103928633332608, 103928633332608, 120853002899388   -- soil band = Finland gravel spill too (Poland red soil read as a dark stripe)     -- verge = Finland gravel spill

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
	FS = "http://127.0.0.1:8765/kit/stages/fiterrain/" .. cfg.stage .. "/"
	return "ok " .. FS
end

-- triangle parts in dump order (deterministic: folder order, then GetDescendants order)
local function wedges()
	local road, ground = {}, {}
	for _, f in ipairs(C.triFolders) do
		for _, p in ipairs(f:GetDescendants()) do
			if p:IsA("WedgePart") and p.Size.X <= 0.7 then
				if p.Material == Enum.Material.Grass or p.Material == Enum.Material.Slate then table.insert(ground, p) else table.insert(road, p) end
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
	local hs = C.houses or {}
	if #hs == 0 and root():FindFirstChild("Buildings") then hs = { root().Buildings } end
	for _, f in ipairs(hs) do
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
	local rSA = Instance.new("SurfaceAppearance")
	rSA.ColorMap = "rbxassetid://124425343479605" rSA.NormalMap = "rbxassetid://121262119713443"
	rSA.AlphaMode = Enum.AlphaMode.Overlay rSA.Color = Color3.fromRGB(196, 196, 190)
	-- Finland overlay maps: the old Ground / Steep overlay meshes are replaced by the new TIN (Fill*, FarHills, roads stay)
	local mm = root():FindFirstChild("MapMeshes")
	if mm then
		for _, nm in ipairs({ "Ground", "Steep" }) do
			local f = mm:FindFirstChild(nm)
			if f then f:SetAttribute("OrigParent", mm:GetFullName()) f.Parent = backupFolder("OldOverlayGround") end
		end
	end
	local ng, no = 0, 0
	for _, gid in ipairs(groundIds) do
		local ps = solve(game:GetObjects("rbxassetid://" .. gid)[1])
		for i, p in ipairs(ps) do
			p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = true
			p.Material = Enum.Material.Grass p.Color = Color3.new(1, 1, 1)
			for _, k in ipairs(p:GetChildren()) do k:Destroy() end
			if p.Name:match("^GroundRock") then p.Material = Enum.Material.Rock rSA:Clone().Parent = p else gSA:Clone().Parent = p end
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
	vergeSA.Color = Color3.fromRGB(176, 156, 130) soilSA.Color = Color3.fromRGB(170, 160, 138)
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
	fi_pine_a = {"ScotsPine", 0.374, 66, 82, 115822047517708}, fi_pine_b = {"ScotsPine", 0.44, 70, 86, 108411112856687}, fi_pine_c = {"ScotsPine", 0.411, 56, 70, 71376669960834},
	fi_spruce_a = {"NorwaySpruce", 0.406, 60, 78, 119116225173264}, fi_spruce_b = {"NorwaySpruce", 0.345, 68, 88, 85974852708573}, fi_spruce_young = {"SpruceYoung", 0.426, 16, 30, 95007186792807},
	fi_birch_a = {"SilverBirch", 0.428, 46, 62, 85352823011315}, fi_birch_b = {"SilverBirch", 0.54, 40, 54, 130490191083108},
	fi_brush_a = {"RoadsideBrush", 0.814, 10, 16, 121350584726894}, fi_brush_b = {"RoadsideBrush", 1.134, 8, 13, 94378037074358},
}
local NOTRUNK = { bush = true, hbush = true, fern = true, goldenrod = true, grass_strip = true, grass_tall = true, grass_dry = true, grass_tall_dry = true, fi_brush_a = true, fi_brush_b = true }
function T.plant(planFile, folderName)
	local AS = game:GetService("AssetService")
	local tmpl = AS:CreateMeshPartAsync(Content.fromUri(CARDMESH))
	tmpl.Anchored = true tmpl.CanCollide = false tmpl.CanTouch = false tmpl.CanQuery = false tmpl.CastShadow = false
	local VG = root():FindFirstChild("Vegetation") or Instance.new("Folder", root()) VG.Name = "Vegetation"
	local out = VG:FindFirstChild(folderName) if out then out:Destroy() end
	out = Instance.new("Folder") out.Name = folderName
	local TF = VG:FindFirstChild("TreeHitboxes") or Instance.new("Folder", VG) TF.Name = "TreeHitboxes"   -- same folder as RRC_Revamp M.scatter trunks
	for _, c in ipairs(TF:GetChildren()) do if c.Name == "Trunk" then c:Destroy() end end   -- re-plant: drop this plan's old trunks (kit trunks are "TrunkHitbox")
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
				c.Anchored = true c.CanCollide = true c.CanQuery = false c.CanTouch = false c.CastShadow = false c.Transparency = 1 c.Locked = true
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

-- after T.retire (old ground gone): settle loose map items on the new ground. Floating 0.15-3 studs -> dropped;
-- buried 1.2-3 studs (ditch got raised under them) -> lifted to 0.5 sunk. Includes RRC_Polish.Buildings.
function T.resettle()
	local ter = root().Terrain
	local p = RaycastParams.new() p.FilterType = Enum.RaycastFilterType.Include
	local inc = { ter.Collision } for _, f in ipairs(C.triFolders) do table.insert(inc, f) end
	p.FilterDescendantsInstances = inc
	local list = {}
	for _, c in ipairs(workspace:GetChildren()) do collect(c, list) end
	local b = root():FindFirstChild("Buildings")
	if b then for _, m in ipairs(b:GetChildren()) do table.insert(list, m) end end
	local down, up, n = 0, 0, 0
	for i, c in ipairs(list) do
		local cf, sz
		if c:IsA("Model") then cf, sz = c:GetBoundingBox() else cf, sz = c.CFrame, c.Size end
		if sz.Y < 60 then
			local bottom = cf.Position.Y - sz.Y / 2
			local r = workspace:Raycast(cf.Position + Vector3.new(0, sz.Y / 2 + 4, 0), Vector3.new(0, -sz.Y - 20, 0), p)
			if r and r.Instance:IsDescendantOf(ter) then
				n += 1
				local gap = bottom - r.Position.Y
				local dy = 0
				if gap > 0.15 and gap < 3 then dy = -gap - 0.1 down += 1
				elseif gap < -1.2 and gap > -3 then dy = -gap - 0.5 up += 1 end
				if dy ~= 0 then
					if c:IsA("Model") then c:PivotTo(c:GetPivot() + Vector3.new(0, dy, 0)) else c.CFrame = c.CFrame + Vector3.new(0, dy, 0) end
				end
			end
		end
		if i % 400 == 0 then task.wait() end
	end
	return string.format("resettle: %d items over new ground, %d dropped, %d lifted", n, down, up)
end

-- fill / side-road collision triangles around the old ground (RRC_Polish.Hitboxes): the new TIN edge is stitched to them
function T.dumpFill()
	local lines = {}
	local H = root():FindFirstChild("Hitboxes")
	for i, p in ipairs(H and H:GetDescendants() or {}) do
		if p:IsA("WedgePart") then table.insert(lines, tri(p)) end
		if i % 2000 == 0 then task.wait() end
	end
	post("fill_tris.txt", table.concat(lines, "\n"))
	return "fill tris " .. #lines
end

-- ===== Finnish roadside props (owner 2026-12-10: "the neighborhood has to feel like a neighborhood")
function T.dumpExt()
	local lines = {}
	local H = root():FindFirstChild("Hitboxes")
	local f = H and H:FindFirstChild("ExtRoad")
	for i, p in ipairs(f and f:GetDescendants() or {}) do
		if p:IsA("WedgePart") then table.insert(lines, tri(p)) end
		if i % 2000 == 0 then task.wait() end
	end
	post("ext_tris.txt", table.concat(lines, "\n"))
	return "ext road tris " .. #lines
end
-- drawn images (stages/yellowhouse), group 5642821
local YH = { long = 126147004960559, ends = 103892277419159, tile = 99565125878018, upwin = 74889921139986, diamond = 103133522502152 }
local GIVEWAY = 100790069028604
function T.setImages(t) for k, v in pairs(t) do if k == "giveway" then GIVEWAY = v else YH[k] = v end end end
local function part(m, name, size, cf, mat, col, collide, class)
	local p = Instance.new(class or "Part") p.Name = name p.Size = size p.CFrame = cf p.Anchored = true p.Material = mat p.Color = col
	p.CanCollide = collide or false p.CanTouch = false p.TopSurface = Enum.SurfaceType.Smooth p.BottomSurface = Enum.SurfaceType.Smooth p.Parent = m return p
end
local function texture(p, id, face, u, v) local t = Instance.new("Texture") t.Texture = "rbxassetid://" .. id t.Face = face t.StudsPerTileU = u t.StudsPerTileV = v t.Parent = p end
local function decal(p, id, face) local d = Instance.new("Decal") d.Texture = "rbxassetid://" .. id d.Face = face d.Parent = p end
local SP, WOOD = Enum.Material.SmoothPlastic, Enum.Material.Wood
local WHITE, ROOF = Color3.fromRGB(242, 240, 232), Color3.fromRGB(58, 60, 64)
-- the "yellow house" (Ouninpohja jump, Neste Rally Finland): pale yellow horizontal boards, white trim and casings,
-- 1.5 storeys with a steep dark roof, a diamond window and an upper window in the gable, a dormer on the road side
function T.yellowHouse(base, yaw, parent)
	local m = Instance.new("Model") m.Name = "KeltainenTalo"
	local O = CFrame.new(base) * CFrame.Angles(0, yaw, 0)
	local L, W, H, pitch = 30, 22, 13, math.rad(42) local gh = (W / 2) * math.tan(pitch) local fy = 2.2
	part(m, "Foundation", Vector3.new(L + 0.6, 18, W + 0.6), O * CFrame.new(0, fy - 9, 0), Enum.Material.Concrete, Color3.fromRGB(96, 94, 92), true)   -- deep plinth: on a slope the low side shows a basement wall, like the real one
	local body = part(m, "Body", Vector3.new(L, H, W), O * CFrame.new(0, fy + H / 2, 0), SP, Color3.fromRGB(236, 204, 118), true)
	texture(body, YH.long, Enum.NormalId.Front, L, H) texture(body, YH.long, Enum.NormalId.Back, L, H)
	texture(body, YH.ends, Enum.NormalId.Left, W, H) texture(body, YH.ends, Enum.NormalId.Right, W, H)
	local top = fy + H
	for _, sg in ipairs({ -1, 1 }) do
		local g = part(m, "Gable", Vector3.new(L, gh, W / 2), O * CFrame.new(0, top + gh / 2, sg * W / 4) * CFrame.Angles(0, sg > 0 and math.pi or 0, 0), SP, Color3.fromRGB(236, 204, 118), false, "WedgePart")
		texture(g, YH.tile, Enum.NormalId.Left, 13.2, 13.2) texture(g, YH.tile, Enum.NormalId.Right, 13.2, 13.2)
	end
	local slope = (W / 2) / math.cos(pitch) + 2
	for sgn = -1, 1, 2 do
		local dir = Vector3.new(0, -math.sin(pitch), sgn * math.cos(pitch)) local c = Vector3.new(0, top + gh + 0.35, 0) + dir * (slope / 2)
		part(m, "Roof", Vector3.new(L + 2.6, 0.5, slope), O * CFrame.new(c) * CFrame.Angles(sgn * pitch, 0, 0), Enum.Material.Metal, ROOF, false)
		for sx = -1, 1, 2 do part(m, "Barge", Vector3.new(0.4, 1, slope), O * CFrame.new(c + Vector3.new(sx * (L / 2 + 1.3), -0.25, 0)) * CFrame.Angles(sgn * pitch, 0, 0), SP, WHITE, false) end
	end
	part(m, "Ridge", Vector3.new(L + 2.6, 0.5, 1.2), O * CFrame.new(0, top + gh + 0.55, 0), Enum.Material.Metal, ROOF, false)
	for sx = -1, 1, 2 do for sz = -1, 1, 2 do part(m, "CornerBoard", Vector3.new(0.9, H, 0.9), O * CFrame.new(sx * L / 2, fy + H / 2, sz * W / 2), SP, WHITE, false) end end
	part(m, "Fascia", Vector3.new(L + 0.6, 0.8, W + 0.6), O * CFrame.new(0, top - 0.2, 0), SP, WHITE, false)
	-- gable ends: upper window + diamond
	for sx = -1, 1, 2 do
		local up = part(m, "UpperWindow", Vector3.new(0.2, 5, 4.2), O * CFrame.new(sx * (L / 2 + 0.12), top + 3, 0), SP, Color3.fromRGB(236, 204, 118), false)
		decal(up, YH.upwin, sx > 0 and Enum.NormalId.Right or Enum.NormalId.Left)
		local dm = part(m, "DiamondWindow", Vector3.new(0.2, 2.4, 2.4), O * CFrame.new(sx * (L / 2 + 0.12), top + 3, W * 0.3), SP, Color3.fromRGB(236, 204, 118), false)
		dm.Transparency = 1 decal(dm, YH.diamond, sx > 0 and Enum.NormalId.Right or Enum.NormalId.Left)
	end
	-- dormer on the front slope
	local dz = -W / 2 + 4.2
	local dyb = top + (W / 2 - 4.2) * 0 + 1.2
	local dbody = part(m, "Dormer", Vector3.new(8, 6, 6), O * CFrame.new(L * 0.18, top + 3, dz + 1), SP, Color3.fromRGB(236, 204, 118), false)
	texture(dbody, YH.tile, Enum.NormalId.Front, 13.2, 13.2)
	local dw = part(m, "DormerWindow", Vector3.new(4.2, 5, 0.2), O * CFrame.new(L * 0.18, top + 3, dz - 2.1), SP, Color3.fromRGB(236, 204, 118), false)
	decal(dw, YH.upwin, Enum.NormalId.Front)
	part(m, "DormerRoof", Vector3.new(9.2, 0.45, 8), O * CFrame.new(L * 0.18, top + 6.4, dz + 1) * CFrame.Angles(math.rad(-8), 0, 0), Enum.Material.Metal, ROOF, false)
	part(m, "Chimney", Vector3.new(2.6, gh + 5, 2.6), O * CFrame.new(-L * 0.05, top + (gh + 5) / 2 - 1, 1.5), Enum.Material.Brick, Color3.fromRGB(70, 68, 66), false)
	part(m, "Door", Vector3.new(4, 7.6, 0.3), O * CFrame.new(-L * 0.3, fy + 3.8, W / 2 + 0.16), Enum.Material.WoodPlanks, Color3.fromRGB(150, 120, 80), false)
	part(m, "DoorFrame", Vector3.new(5.2, 8.4, 0.2), O * CFrame.new(-L * 0.3, fy + 4.2, W / 2 + 0.08), SP, WHITE, false)
	part(m, "Steps", Vector3.new(6, fy, 3.4), O * CFrame.new(-L * 0.3, fy / 2, W / 2 + 1.8), Enum.Material.Concrete, Color3.fromRGB(150, 148, 144), true)
	part(m, "Downpipe", Vector3.new(0.5, H, 0.5), O * CFrame.new(L / 2 - 0.2, fy + H / 2, -W / 2 - 0.5), SP, WHITE, false)
	m.PrimaryPart = body m.Parent = parent
	return m
end
local function post_(m, x, h, cf) return part(m, "Post", Vector3.new(0.3, h, 0.3), cf * CFrame.new(x, h / 2, 0), Enum.Material.Metal, Color3.fromRGB(150, 152, 156), false) end
-- B5 give way: yellow centre, red border (Finland)
local KOLMIO_ID = 130644813042481
local kT
local function kolmioTemplate()
	if kT then return kT end
	local m = game:GetObjects("rbxassetid://" .. KOLMIO_ID)[1]
	local out = Instance.new("Model") out.Name = "Kolmio"
	for _, d in ipairs(m:GetDescendants()) do
		if d:IsA("BasePart") then
			d.Anchored = true d.CanCollide = false d.CanTouch = false d.CanQuery = false
			if d.Name:match("^Plate") then d.Name = "Plate" d.TextureID = "rbxassetid://" .. GIVEWAY d.Color = Color3.new(1, 1, 1) d.Material = Enum.Material.SmoothPlastic
			else d.Name = "Clamp" d.Color = Color3.fromRGB(120, 122, 126) d.Material = Enum.Material.Metal end
			d.Parent = out
		end
	end
	out.PrimaryPart = out.Plate
	out.WorldPivot = out.Plate.CFrame
	kT = out return out
end
-- B5 give way (Blender plate, image on the front, plain metal back): yellow centre, red border (Finland)
function T.giveWay(cf, parent)
	local m = Instance.new("Model") m.Name = "Kolmio"
	post_(m, 0, 7.4, cf)
	local k = kolmioTemplate():Clone()
	k:PivotTo(cf * CFrame.new(0, 6.3, -0.2) * CFrame.Angles(0, math.pi, 0))   -- plate front (+Z in the model) faces the driver (-Z of cf)
	for _, p in ipairs(k:GetChildren()) do p.Parent = m end
	m.Parent = parent return m
end
-- local direction sign: drawn image (stages/yellowhouse/signs: blue, white border and text, pointed end), decal only,
-- plain galvanised back. Image ids by "name|km|L/R"; aspect from the image (240 px high = 1.5 studs)
local SIGNS = {
	["Autori|6|L"] = {111842938702178, 812}, ["Halli|8|L"] = {108157850482903, 812}, ["Halli|8|R"] = {92820305172984, 812},
	["Kakaristo|3|L"] = {82505085140740, 1240}, ["Kakaristo|3|R"] = {117571665347699, 1240},
	["Kolmikoura|8|L"] = {124538255988504, 1316}, ["Kolmikoura|8|R"] = {110194288567371, 1316},
	["Länkipohja|4|L"] = {113600427587575, 1328}, ["Mökkiperä|7|L"] = {104260142688520, 1240}, ["Mökkiperä|7|R"] = {105518770521394, 1240},
	["Päijälä|1|L"] = {111531183816560, 996}, ["Ruuhimäki|5|L"] = {132644491530639, 1356},
}
function T.dirSign(cf, text, km, pointLeft, parent)
	local m = Instance.new("Model") m.Name = "Opaste_" .. text
	local key = text .. "|" .. tostring(km) .. "|" .. (pointLeft and "L" or "R")
	local e = SIGNS[key]
	if not e then warn("no sign image for " .. key) return end
	local h = 1.5 local w = h * e[2] / 240
	post_(m, 0, 7.4, cf)
	-- the board runs out from the post toward the side road (local +X is the viewer's left)
	local cx = (pointLeft and 1 or -1) * (w / 2 - 0.4)
	local face = part(m, "Face", Vector3.new(w, h, 0.05), cf * CFrame.new(cx, 6.5, -0.26), SP, Color3.new(1, 1, 1), false)
	face.Transparency = 1 decal(face, e[1], Enum.NormalId.Front)
	local back = part(m, "Back", Vector3.new(w - h / 2, h - 0.04, 0.06), cf * CFrame.new(cx - (pointLeft and 1 or -1) * (h / 4), 6.5, -0.2), Enum.Material.Metal, Color3.fromRGB(160, 164, 168), false)
	m.Parent = parent return m
end
-- rural mailbox stand: a row of Finnish postboxes (arched lid, front door, side flag; Blender model
-- stages/yellowhouse/postilaatikko.glb) on a wooden plank on two posts
local MAILBOX_ID = 105288059917597   -- Finnish postbox: sloped lid with front lip, name plate, lock (Blender, smooth shaded)
local mbT
local function mailboxTemplate()
	if mbT then return mbT end
	local m = game:GetObjects("rbxassetid://" .. MAILBOX_ID)[1]
	local parts = {} for _, d in ipairs(m:GetDescendants()) do if d:IsA("BasePart") then table.insert(parts, d) end end
	local body for _, p in ipairs(parts) do if p.Name:match("^Body") then body = p end end
	local sc = 1.25 / math.max(body.Size.X, 0.01)
	local c0 = body.Position
	local out = Instance.new("Model") out.Name = "Postilaatikko"
	for _, p in ipairs(parts) do
		p.Size = p.Size * sc p.CFrame = CFrame.new(c0 + (p.Position - c0) * sc) * p.CFrame.Rotation
		p.Anchored = true p.CanCollide = false p.CanTouch = false p.CanQuery = false
		for _, k in ipairs(p:GetChildren()) do if not k:IsA("SpecialMesh") then k:Destroy() end end
		p.Name = p.Name:gsub("%.%d+$", "") p.Parent = out
	end
	out.PrimaryPart = out:FindFirstChild("Body")
	local cf, sz = out:GetBoundingBox()
	out.WorldPivot = CFrame.new(cf.X, cf.Y - sz.Y / 2, cf.Z) * out.PrimaryPart.CFrame.Rotation
	mbT = out return out
end
function T.mailboxes(cf, n, parent)
	local m = Instance.new("Model") m.Name = "Postilaatikot"
	local len = n * 1.6 + 0.6
	for _, x in ipairs({ -len / 2 + 0.4, len / 2 - 0.4 }) do part(m, "Post", Vector3.new(0.45, 4.2, 0.45), cf * CFrame.new(x, 2.1, 0), WOOD, Color3.fromRGB(110, 92, 70), false) end
	part(m, "Plank", Vector3.new(len, 0.3, 2.4), cf * CFrame.new(0, 4.05, 0), WOOD, Color3.fromRGB(120, 100, 76), false)
	local cols = { Color3.fromRGB(0, 98, 64), Color3.fromRGB(150, 156, 160), Color3.fromRGB(0, 98, 64), Color3.fromRGB(226, 226, 220), Color3.fromRGB(36, 64, 110) }
	local t = mailboxTemplate()
	for i = 1, n do
		local x = -len / 2 + 0.3 + (i - 0.5) * 1.6
		local c = cols[(i - 1) % #cols + 1]
		local b = t:Clone()
		for _, p in ipairs(b:GetChildren()) do
			if p.Name == "Body" or p.Name == "Lid" or p.Name == "Lip" then p.Color = c
			elseif p.Name == "Plate" then p.Color = Color3.fromRGB(236, 236, 230)
			else p.Color = Color3.fromRGB(150, 152, 156) end
			p.Material = Enum.Material.Metal
		end
		b:PivotTo(cf * CFrame.new(x, 4.2, 0) * CFrame.Angles(0, math.pi, 0))   -- model door is +Z; stand front (-Z) faces the road
		local bcf, bsz = b:GetBoundingBox() local top = (cf * CFrame.new(x, 4.2, 0)).Position.Y
		b:PivotTo(b:GetPivot() + Vector3.new(0, top - (bcf.Y - bsz.Y / 2), 0))   -- sit on the plank
		b.Parent = m
	end
	m.Parent = parent return m
end
-- plan lines: kind x z yaw [args...]; seated on the new ground (Terrain.Collision) or the road
function T.props(planFile)
	local out = root():FindFirstChild("Props") if out then out:Destroy() end
	out = Instance.new("Folder") out.Name = "Props"
	local rp = RaycastParams.new() rp.FilterType = Enum.RaycastFilterType.Include
	local inc = { root().Terrain.Collision } for _, f in ipairs(C.triFolders) do table.insert(inc, f) end
	local H = root():FindFirstChild("Hitboxes") if H then table.insert(inc, H) end
	rp.FilterDescendantsInstances = inc
	local n = 0
	for line in HS:GetAsync(FS .. planFile, true):gmatch("[^\n]+") do
		local tk = string.split(line, "|")
		local kind, x, z, yaw = tk[1], tonumber(tk[2]), tonumber(tk[3]), tonumber(tk[4])
		local r = workspace:Raycast(Vector3.new(x, 3000, z), Vector3.new(0, -6000, 0), rp)
		if r then
			local cf = CFrame.new(r.Position - Vector3.new(0, 0.3, 0)) * CFrame.Angles(0, yaw, 0)
			if kind == "giveway" then T.giveWay(cf, out)
			elseif kind == "dir" then T.dirSign(cf, tk[5], tk[6] ~= "" and tk[6] or nil, tk[7] == "L", out)
			elseif kind == "mail" then T.mailboxes(cf, tonumber(tk[5]) or 3, out)
			elseif kind == "yellowhouse" then
				local hi = r.Position.Y   -- seat on the highest corner; the deep plinth covers the low side
				for _, o in ipairs({ { -15, -11 }, { 15, -11 }, { -15, 11 }, { 15, 11 } }) do
					local w = (CFrame.new(x, 0, z) * CFrame.Angles(0, yaw, 0)) * Vector3.new(o[1], 0, o[2])
					local q = workspace:Raycast(Vector3.new(w.X, 3000, w.Z), Vector3.new(0, -6000, 0), rp) if q then hi = math.max(hi, q.Position.Y) end
				end
				T.yellowHouse(Vector3.new(x, hi - 1.6, z), yaw, out)
			end
			n += 1
		end
	end
	out.Parent = root()
	return "props placed: " .. n
end

-- one call for a full re-place after a pipeline run: ground, collision, resettle, buildings, stumps, plants, props, gates
function T.rebuild(groundIds, overlayIds, colIds, fixId)
	local o = {}
	local function st(x) workspace:SetAttribute("RRC_Job", x) end
	st("place") o[#o + 1] = T.place(groundIds, overlayIds)
	st("collision") o[#o + 1] = T.collision(colIds, fixId)
	o[#o + 1] = T.retire()
	o[#o + 1] = T.resettle()
	local rpG = RaycastParams.new() rpG.FilterType = Enum.RaycastFilterType.Include rpG.FilterDescendantsInstances = { root().Terrain.Collision }
	local nb = 0
	local B = root():FindFirstChild("Buildings")
	for _, m in ipairs(B and B:GetChildren() or {}) do
		local body = m:FindFirstChild("Body")
		if body then
			local hi = -math.huge local hx, hz = body.Size.X / 2, body.Size.Z / 2
			for _, q in ipairs({ { 0, 0 }, { hx, hz }, { -hx, hz }, { hx, -hz }, { -hx, -hz } }) do
				local w = body.CFrame * Vector3.new(q[1], 0, q[2])
				local g = workspace:Raycast(Vector3.new(w.X, 3000, w.Z), Vector3.new(0, -6000, 0), rpG) if g then hi = math.max(hi, g.Position.Y) end
			end
			if hi > -math.huge then local base = body.Position.Y - body.Size.Y / 2 - 0.9 if math.abs(hi - base) > 0.2 then m:PivotTo(m:GetPivot() + Vector3.new(0, hi - base, 0)) nb += 1 end end
		end
	end
	o[#o + 1] = "buildings reseated " .. nb
	-- stumps / small rocks of the old map: onto the new ground
	local rp = RaycastParams.new() rp.FilterType = Enum.RaycastFilterType.Include
	local inc = { root().Terrain.Collision } for _, f in ipairs(C.triFolders) do table.insert(inc, f) end
	rp.FilterDescendantsInstances = inc
	local ns = 0
	for _, fn in ipairs({ "Stumps", "Stumps2", "Treestumps", "Rocks" }) do
		local f = workspace:FindFirstChild(fn)
		for i, p in ipairs(f and f:GetDescendants() or {}) do
			if p:IsA("BasePart") then
				local bottom = p.Position.Y - p.Size.Y / 2 * math.abs(p.CFrame.UpVector.Y)
				local r = workspace:Raycast(p.Position + Vector3.new(0, 80, 0), Vector3.new(0, -200, 0), rp)
				if r then local dy = r.Position.Y - 0.25 - bottom if math.abs(dy) > 0.3 then p.CFrame = p.CFrame + Vector3.new(0, dy, 0) ns += 1 end end
			end
			if i % 2000 == 0 then task.wait() end
		end
	end
	o[#o + 1] = "stumps/rocks settled " .. ns
	st("plant") o[#o + 1] = T.plant("veg_plan.txt", "TIN")
	o[#o + 1] = T.props("props_plan.txt")
	local P = {}
	for _, f in ipairs({ root():FindFirstChild("Props"), B }) do
		for _, m in ipairs(f and f:GetChildren() or {}) do local cf, sz = m:GetBoundingBox() P[#P + 1] = { cf.Position, math.max(sz.X, sz.Z) / 2 + (f == B and 3 or (m.Name == "KeltainenTalo" and 8 or 4)) } end
	end
	local n = 0
	for i, p in ipairs(root().Vegetation:GetDescendants()) do
		if p:IsA("BasePart") then
			for _, q in ipairs(P) do local dx, dz = p.Position.X - q[1].X, p.Position.Z - q[1].Z if dx * dx + dz * dz < q[2] * q[2] then p:Destroy() n += 1 break end end
		end
		if i % 5000 == 0 then task.wait() end
	end
	o[#o + 1] = "plants cleared around props/buildings " .. n
	o[#o + 1] = T.gates()
	return table.concat(o, "\n")
end

-- owner 2026-12-11: side roads looked broken (grass across them, ragged edges) because the old kit fill ran across the
-- extension roads. fillfix.py clips the fill at the road; this swaps in the clipped hitboxes and the new FillNear visual.
local function wedgeTri(a, b, c, thick, props, parent)
	local ab, ac, bc = b - a, c - a, c - b
	local abd, acd, bcd = ab:Dot(ab), ac:Dot(ac), bc:Dot(bc)
	if abd > acd and abd > bcd then c, a = a, c elseif acd > bcd and acd > abd then a, b = b, a end
	ab, ac, bc = b - a, c - a, c - b
	local right = ac:Cross(ab).Unit
	local up = bc:Cross(right).Unit
	local back = bc.Unit
	local h = math.abs(ab:Dot(up))
	local down = (right.Y > 0 and -right or right) * (thick / 2)
	local out = {}
	for k, q in ipairs({ { ab, (a + b) / 2, right, back }, { ac, (a + c) / 2, -right, -back } }) do
		local len = math.abs(q[1]:Dot(back))
		if h > 0.01 and len > 0.01 then
			local w = Instance.new("WedgePart")
			for kk, v in pairs(props) do w[kk] = v end
			w.Size = Vector3.new(thick, h, len)
			w.CFrame = CFrame.fromMatrix(q[2] + down, q[3], up, q[4])
			w.Parent = parent
			table.insert(out, w)
		end
	end
	return out
end
T.wedgeTri = wedgeTri

function T.fixFill(visualIds)
	local H = root().Hitboxes
	local all = {}
	for _, p in ipairs(H:GetDescendants()) do if p:IsA("WedgePart") then table.insert(all, p) end end
	local bk = backupFolder("OldFillWedges")
	local n = 0
	local sample
	for s in HS:GetAsync(FS .. "fillfix_idx.txt"):gmatch("%d+") do
		local p = all[tonumber(s)]
		if p then sample = sample or p p:SetAttribute("OrigParent", p.Parent:GetFullName()) p.Parent = bk n += 1 end
	end
	local fx = H.FillNear:FindFirstChild("FillFix") if fx then fx:Destroy() end
	fx = Instance.new("Folder") fx.Name = "FillFix"
	local props = { Anchored = true, CanCollide = true, CanTouch = false, CanQuery = true, Transparency = 1, Material = Enum.Material.Grass,
		Color = sample and sample.Color or Color3.fromRGB(100, 120, 70), CastShadow = false, TopSurface = Enum.SurfaceType.Smooth, BottomSurface = Enum.SurfaceType.Smooth }
	local nw, nt = 0, 0
	for line in HS:GetAsync(FS .. "fillfix_tris.txt"):gmatch("[^\n]+") do
		local v = {} for x in line:gmatch("[^,]+") do table.insert(v, tonumber(x)) end
		if #v == 9 then
			nt += 1
			nw += #wedgeTri(Vector3.new(v[1], v[2], v[3]), Vector3.new(v[4], v[5], v[6]), Vector3.new(v[7], v[8], v[9]), 0.2, props, fx)
		end
	end
	fx.Parent = H.FillNear
	-- visual
	local mm = root().MapMeshes
	local old = mm:FindFirstChild("FillNear")
	local tmpl = old and old:FindFirstChildWhichIsA("MeshPart", true)
	local sa = tmpl and tmpl:FindFirstChildWhichIsA("SurfaceAppearance")
	if old then old:SetAttribute("OrigParent", mm:GetFullName()) old.Parent = backupFolder("OldFillNearVisual") end
	local nf = Instance.new("Folder") nf.Name = "FillNear"
	local nv = 0
	for _, id in ipairs(visualIds) do
		local ps = solve(game:GetObjects("rbxassetid://" .. id)[1])
		for i, p in ipairs(ps) do
			p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false
			p.CastShadow = tmpl and tmpl.CastShadow or true
			p.Material = tmpl and tmpl.Material or Enum.Material.LeafyGrass p.Color = Color3.new(1, 1, 1)
			p.CollisionFidelity = Enum.CollisionFidelity.Box
			for _, k in ipairs(p:GetChildren()) do k:Destroy() end
			if sa then sa:Clone().Parent = p end
			p.Parent = nf nv += 1
			if i % 100 == 0 then task.wait() end
		end
	end
	nf.Parent = mm
	return string.format("fill wedges replaced %d -> %d new triangles (%d wedges); FillNear visual parts %d", n, nt, nw, nv)
end

-- old kit visual meshes without hitbox data (FillMid / FillFar / FarHills) that run across side roads:
-- list them, dump chosen ones (EditableMesh), and swap in clipped copies (meshclip.py)
local MESH_FOLDERS = { "FillMid", "FillFar", "FarHills", "FillNear" }
local function meshList(folders)
	local L = {}
	for _, fn in ipairs(folders or MESH_FOLDERS) do
		local f = root().MapMeshes:FindFirstChild(fn)
		for i, p in ipairs(f and f:GetChildren() or {}) do if p:IsA("MeshPart") then table.insert(L, { fn .. "/" .. i .. "/" .. p.Name, p }) end end
	end
	return L
end
function T.listMeshes(folders, fname)
	local lines = {}
	for _, e in ipairs(meshList(folders)) do
		local p = e[2] local cf, s = p.CFrame, p.Size
		local c = { cf:GetComponents() }
		table.insert(lines, e[1] .. "|" .. table.concat(c, ",") .. "|" .. s.X .. "," .. s.Y .. "," .. s.Z)
	end
	post(fname or "meshlist.txt", table.concat(lines, "\n"))
	return "meshes " .. #lines
end
function T.dumpMeshes(keys, fname, folders)
	fname = fname or "meshdump.txt"
	local want = {} for _, k in ipairs(keys) do local f, _, n = k:match("^(.-)/(%d+)/(.*)$") want[f .. "/" .. n] = true end
	local AS = game:GetService("AssetService")
	local out, n = {}, 0
	post(fname, "")
	for _, e in ipairs(meshList(folders)) do
		local ef, _, en = e[1]:match("^(.-)/(%d+)/(.*)$")
		if want[ef .. "/" .. en] and not e[2]:GetAttribute("RRC_Clipped") then
			local p = e[2]
			local em = AS:CreateEditableMeshAsync(Content.fromUri(p.MeshId))
			local sc = p.Size / p.MeshSize
			local lines = { "#" .. e[1] }
			for _, f in ipairs(em:GetFaces()) do
				local vs = em:GetFaceVertices(f)
				local uvs = em:GetFaceUVs(f)
				local row = {}
				for k = 1, 3 do
					local w = p.CFrame:PointToWorldSpace(em:GetPosition(vs[k]) * sc)
					local uv = uvs[k] and em:GetUV(uvs[k]) or Vector2.zero
					table.insert(row, string.format("%.3f,%.3f,%.3f,%.5f,%.5f", w.X, w.Y, w.Z, uv.X, uv.Y))
				end
				table.insert(lines, table.concat(row, ","))
			end
			em:Destroy()
			local txt = table.concat(lines, "\n") .. "\n"
			for st = 1, #txt, 700000 do
				HS:PostAsync(FS .. fname .. "?append=1", txt:sub(st, st + 699999), Enum.HttpContentType.TextPlain)
			end
			n += 1
			task.wait()
		end
	end
	return "dumped " .. n
end
function T.swapMeshes(assetIds)
	local byName = {}
	for _, e in ipairs(meshList()) do local f, _, n = e[1]:match("^(.-)/(%d+)/(.*)$") byName[f .. "/" .. n] = e[2] end
	local bk = backupFolder("OldClippedMeshes")
	local n = 0
	for _, id in ipairs(assetIds) do
		local ps = solve(game:GetObjects("rbxassetid://" .. id)[1])
		for _, p in ipairs(ps) do
			local f, _, nm = p.Name:match("^(.-)__(%d+)__(.*)$")
			local old = f and byName[f .. "/" .. nm]
			if old then
				p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false
				p.CastShadow = old.CastShadow p.Material = old.Material p.Color = old.Color p.TextureID = old.TextureID
				p.CollisionFidelity = Enum.CollisionFidelity.Box
				for _, k in ipairs(p:GetChildren()) do k:Destroy() end
				for _, k in ipairs(old:GetChildren()) do k:Clone().Parent = p end
				p.Name = old.Name
				p:SetAttribute("RRC_Clipped", true)
				p.Parent = old.Parent
				if old:GetAttribute("RRC_Clipped") then old:Destroy() else old:SetAttribute("OrigParent", old.Parent:GetFullName()) old.Parent = bk end
				n += 1
			else p:Destroy() end
		end
	end
	return "meshes swapped " .. n
end
function T.fillVisual(visualIds)
	local mm = root().MapMeshes
	local old = mm:FindFirstChild("FillNear")
	local tmpl = old and old:FindFirstChildWhichIsA("MeshPart", true)
	local sa = tmpl and tmpl:FindFirstChildWhichIsA("SurfaceAppearance")
	local nf = Instance.new("Folder") nf.Name = "FillNear"
	local nv = 0
	for _, id in ipairs(visualIds) do
		local ps = solve(game:GetObjects("rbxassetid://" .. id)[1])
		for i, p in ipairs(ps) do
			p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false
			p.CastShadow = tmpl and tmpl.CastShadow or true
			p.Material = tmpl and tmpl.Material or Enum.Material.LeafyGrass p.Color = Color3.new(1, 1, 1)
			p.CollisionFidelity = Enum.CollisionFidelity.Box
			for _, k in ipairs(p:GetChildren()) do k:Destroy() end
			if sa then sa:Clone().Parent = p end
			p.Parent = nf nv += 1
		end
	end
	if old then old:Destroy() end
	nf.Parent = mm
	return "FillNear visual parts " .. nv
end

function T.apron(ids)
	local mm = root().MapMeshes
	local tmpl = mm.ExtRoad:FindFirstChildWhichIsA("MeshPart", true)
	local sa = tmpl and tmpl:FindFirstChildWhichIsA("SurfaceAppearance")
	local old = mm:FindFirstChild("RoadApron") if old then old:Destroy() end
	local f = Instance.new("Folder") f.Name = "RoadApron"
	local n = 0
	for _, id in ipairs(ids) do
		for _, p in ipairs((solve(game:GetObjects("rbxassetid://" .. id)[1]))) do
			p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
			p.Material = Enum.Material.Pebble p.Color = Color3.new(1, 1, 1)
			p.CollisionFidelity = Enum.CollisionFidelity.Box
			for _, k in ipairs(p:GetChildren()) do k:Destroy() end
			if sa then sa:Clone().Parent = p end
			p.Parent = f n += 1
		end
	end
	f.Parent = mm
	return "apron parts " .. n
end

-- v2 (eased fill): undo the earlier swap, then pick the wedges to replace by their centroid (dump order shifts after a restore)
function T.fixFill2(visualIds)
	local H = root().Hitboxes
	local bk = backupFolder("OldFillWedges")
	local nr = 0
	for _, p in ipairs(bk:GetChildren()) do
		local op = p:GetAttribute("OrigParent")
		local par = op and H.Parent:FindFirstChild("Hitboxes", true)
		local target = H
		for seg in (op or ""):gmatch("[^%.]+") do if seg ~= "Workspace" and seg ~= "RRC_Polish" and seg ~= "Hitboxes" then target = target and target:FindFirstChild(seg) end end
		if target then p.Parent = target nr += 1 end
	end
	local fx = H.FillNear:FindFirstChild("FillFix") if fx then fx:Destroy() end
	local map = {}
	for _, p in ipairs(H.FillNear:GetDescendants()) do
		if p:IsA("WedgePart") then
			local cf, s = p.CFrame, p.Size
			local sx = (cf.RightVector.Y >= 0) and s.X / 2 or -s.X / 2
			local a = (cf * CFrame.new(sx, -s.Y / 2, -s.Z / 2)).Position
			local b = (cf * CFrame.new(sx, -s.Y / 2, s.Z / 2)).Position
			local c = (cf * CFrame.new(sx, s.Y / 2, s.Z / 2)).Position
			local m = (a + b + c) / 3
			map[string.format("%.1f,%.1f", m.X, m.Z)] = p
		end
	end
	local n, miss = 0, 0
	for line in HS:GetAsync(FS .. "fillfix_cent.txt"):gmatch("[^\n]+") do
		local p = map[line]
		if p then p:SetAttribute("OrigParent", p.Parent:GetFullName()) p.Parent = bk n += 1 else miss += 1 end
	end
	fx = Instance.new("Folder") fx.Name = "FillFix"
	local props = { Anchored = true, CanCollide = true, CanTouch = false, CanQuery = true, Transparency = 1, Material = Enum.Material.Grass,
		Color = Color3.fromRGB(100, 120, 70), CastShadow = false, TopSurface = Enum.SurfaceType.Smooth, BottomSurface = Enum.SurfaceType.Smooth }
	local nw, nt = 0, 0
	for line in HS:GetAsync(FS .. "fillfix_tris.txt"):gmatch("[^\n]+") do
		local v = {} for x in line:gmatch("[^,]+") do table.insert(v, tonumber(x)) end
		if #v == 9 then
			nt += 1
			nw += #wedgeTri(Vector3.new(v[1], v[2], v[3]), Vector3.new(v[4], v[5], v[6]), Vector3.new(v[7], v[8], v[9]), 0.2, props, fx)
			if nt % 2000 == 0 then task.wait() end
		end
	end
	fx.Parent = H.FillNear
	local vis = T.fillVisual(visualIds)
	return string.format("restored %d; fill wedges replaced %d (missed %d) -> %d tris (%d wedges); %s", nr, n, miss, nt, nw, vis)
end

-- vegetation next to the eased fill: dump bases, then move / remove by vegfix.py's answer (same GetDescendants order)
local function vegParts()
	local L = {}
	for _, p in ipairs(root().Vegetation:GetDescendants()) do if p:IsA("BasePart") then table.insert(L, p) end end
	return L
end
function T.vegDump()
	local L, lines = vegParts(), {}
	for i, p in ipairs(L) do
		local b = p.Position.Y - p.Size.Y / 2 * math.abs(p.CFrame.UpVector.Y)
		table.insert(lines, string.format("%.2f,%.2f,%.2f", p.Position.X, b, p.Position.Z))
		if i % 20000 == 0 then task.wait() end
	end
	post("veg_pos.txt", table.concat(lines, "\n"))
	return "veg parts " .. #L
end
function T.vegApply(expect)
	local L = vegParts()
	if #L ~= expect then return "count changed " .. #L .. " vs " .. expect end
	local nd, nm = 0, 0
	for line in HS:GetAsync(FS .. "veg_fix.txt"):gmatch("[^\n]+") do
		local i, dy = line:match("^(%d+),(.+)$")
		local p = L[tonumber(i)]
		if p then
			if dy == "x" then p:Destroy() nd += 1 else p.CFrame = p.CFrame + Vector3.new(0, tonumber(dy), 0) nm += 1 end
		end
	end
	return string.format("veg removed %d moved %d", nd, nm)
end

-- danger tape (owner 2026-12-11: "put some tape here to show drivers this is a dangerous spot"): red/white stripe tape on
-- white metal stakes like the map's own tape, sagging between stakes. Plan lines "run|x|z". Visual only (no collision).
local TAPE_TEX = 130879675488789
function T.tape(planFile, folderName)
	local runs, order = {}, {}
	for line in HS:GetAsync(FS .. planFile):gmatch("[^\n]+") do
		local r, x, z = line:match("^(%d+)|([^|]+)|([^|]+)$")
		if r then if not runs[r] then runs[r] = {} table.insert(order, r) end table.insert(runs[r], Vector2.new(tonumber(x), tonumber(z))) end
	end
	local rp = RaycastParams.new() rp.FilterType = Enum.RaycastFilterType.Include
	local inc = { root().Terrain.Collision, root().Hitboxes } if workspace:FindFirstChild("TriangleTerrain") then table.insert(inc, workspace.TriangleTerrain) end
	rp.FilterDescendantsInstances = inc
	local P = root():FindFirstChild("Props") or Instance.new("Folder", root()) P.Name = "Props"
	local old = P:FindFirstChild(folderName) if old then old:Destroy() end
	local m = Instance.new("Model") m.Name = folderName
	local rng = Random.new(11)
	local function part(name, size, cf, col, mat, shape)
		local q = Instance.new("Part") q.Name = name q.Size = size q.CFrame = cf q.Anchored = true q.CanCollide = false q.CanQuery = false q.CanTouch = false
		q.Color = col q.Material = mat q.TopSurface = Enum.SurfaceType.Smooth q.BottomSurface = Enum.SurfaceType.Smooth if shape then q.Shape = shape end q.Parent = m return q
	end
	local nStake, nSeg = 0, 0
	for _, r in ipairs(order) do
		local tops = {}
		for _, v in ipairs(runs[r]) do
			local hit = workspace:Raycast(Vector3.new(v.X, 1500, v.Y), Vector3.new(0, -3000, 0), rp)
			if hit then
				local base = hit.Position - Vector3.new(0, 0.5, 0)
				local h = 3.9 + rng:NextNumber(-0.15, 0.15)
				local tilt = CFrame.Angles(math.rad(rng:NextNumber(-2, 2)), 0, math.rad(rng:NextNumber(-2, 2)))
				local cf = CFrame.new(base) * tilt
				part("Stake", Vector3.new(h, 0.2, 0.2), cf * CFrame.new(0, h / 2, 0) * CFrame.Angles(0, 0, math.pi / 2), Color3.fromRGB(236, 236, 232), Enum.Material.Metal, Enum.PartType.Cylinder)
				part("Foot", Vector3.new(0.7, 0.12, 0.7), cf * CFrame.new(0, 0.55, 0), Color3.fromRGB(90, 92, 96), Enum.Material.Metal)
				table.insert(tops, (cf * CFrame.new(0, h - 0.35, 0)).Position)
				nStake += 1
			end
		end
		for i = 1, #tops - 1 do
			local a, b = tops[i], tops[i + 1]
			local len = (b - a).Magnitude
			local sag = math.min(0.45, len * 0.03)
			local prev = a
			for k = 1, 5 do
				local t = k / 5
				local q = a:Lerp(b, t) - Vector3.new(0, sag * 4 * t * (1 - t), 0)
				local seg = part("Tape", Vector3.new(0.03, 0.3, (q - prev).Magnitude + 0.04), CFrame.lookAt((prev + q) / 2, q) * CFrame.Angles(0, 0, math.rad(rng:NextNumber(-5, 5))), Color3.new(1, 1, 1), Enum.Material.SmoothPlastic)
				for _, face in ipairs({ Enum.NormalId.Left, Enum.NormalId.Right }) do
					local tx = Instance.new("Texture") tx.Texture = "rbxassetid://" .. TAPE_TEX tx.Face = face tx.StudsPerTileU = 2.6 tx.StudsPerTileV = 0.3 tx.Parent = seg
				end
				prev = q nSeg += 1
			end
		end
	end
	m.Parent = P
	-- plants standing on the tape line
	local pts = {}
	for _, r in ipairs(order) do for _, v in ipairs(runs[r]) do table.insert(pts, v) end end
	local nc = 0
	local mnx, mxx, mnz, mxz = math.huge, -math.huge, math.huge, -math.huge
	for _, v in ipairs(pts) do mnx = math.min(mnx, v.X) mxx = math.max(mxx, v.X) mnz = math.min(mnz, v.Y) mxz = math.max(mxz, v.Y) end
	for _, f in ipairs(root().Vegetation:GetChildren()) do
		for i, p in ipairs(f:GetDescendants()) do
			if i % 20000 == 0 then task.wait() end
			if p:IsA("BasePart") and p.Size.Y < 12 and p.Position.X > mnx - 3 and p.Position.X < mxx + 3 and p.Position.Z > mnz - 3 and p.Position.Z < mxz + 3 then
				for _, v in ipairs(pts) do local dx, dz = p.Position.X - v.X, p.Position.Z - v.Y if dx * dx + dz * dz < 4 then p:Destroy() nc += 1 break end end
			end
		end
	end
	return string.format("tape %s: %d runs, %d stakes, %d tape pieces, %d small plants cleared", folderName, #order, nStake, nSeg, nc)
end

-- extra ground-textured meshes (skirts under road edges / hanging edges, hole patches); optional collision triangles
function T.addMeshes(ids, folderName, colFile)
	local mm = root().MapMeshes
	local tmpl = mm.FillNear:FindFirstChildWhichIsA("MeshPart", true)
	local sa = tmpl and tmpl:FindFirstChildWhichIsA("SurfaceAppearance")
	local old = mm:FindFirstChild(folderName) if old then old:Destroy() end
	local f = Instance.new("Folder") f.Name = folderName
	local n = 0
	for _, id in ipairs(ids) do
		for _, p in ipairs((solve(game:GetObjects("rbxassetid://" .. id)[1]))) do
			p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
			p.Material = tmpl and tmpl.Material or Enum.Material.LeafyGrass p.Color = Color3.new(1, 1, 1)
			p.CollisionFidelity = Enum.CollisionFidelity.Box
			for _, k in ipairs(p:GetChildren()) do k:Destroy() end
			if sa then sa:Clone().Parent = p end
			p.Parent = f n += 1
		end
	end
	f.Parent = mm
	local nw = 0
	if colFile then
		local H = root().Hitboxes
		local c = H:FindFirstChild(folderName) if c then c:Destroy() end
		c = Instance.new("Folder") c.Name = folderName
		local props = { Anchored = true, CanCollide = true, CanTouch = false, CanQuery = true, Transparency = 1, Material = Enum.Material.Grass,
			Color = Color3.fromRGB(100, 120, 70), CastShadow = false }
		for line in HS:GetAsync(FS .. colFile):gmatch("[^\n]+") do
			local v = {} for x in line:gmatch("[^,]+") do table.insert(v, tonumber(x)) end
			if #v == 9 then nw += #wedgeTri(Vector3.new(v[1], v[2], v[3]), Vector3.new(v[4], v[5], v[6]), Vector3.new(v[7], v[8], v[9]), 0.2, props, c) end
		end
		c.Parent = H
	end
	return string.format("%s: %d meshes, %d collision wedges", folderName, n, nw)
end

return T
