-- far landscape: rolling farmland, Mazury lakes, forest canopy out to the horizon
-- names: FarN_/FarF_<Type>_..., Forest_..., Lake_...   (FarN = within ~700 studs of the stage: collides)
local M = {}
function M.place(ids, reset)
	local ter = workspace.RRC_Polish.Terrain
	local f = ter:FindFirstChild("Far")
	if reset and f then f:Destroy() f = nil end
	if not f then f = Instance.new("Folder") f.Name = "Far" f.Parent = ter end
	local gsa, ssa
	for _, p in ipairs(ter.Ground:GetChildren()) do gsa = p:FindFirstChildOfClass("SurfaceAppearance") if gsa then break end end
	for _, p in ipairs(ter.Soil:GetChildren()) do ssa = p:FindFirstChildOfClass("SurfaceAppearance") if ssa then break end end
	local roadSrc, tarSrc
	for _, d in ipairs(workspace.RRC_Polish.MapMeshes:GetDescendants()) do
		if d:IsA("MeshPart") and d:FindFirstChildOfClass("SurfaceAppearance") then
			if not roadSrc and d.Name:match("^RoadPlain") then roadSrc = d end
			if not tarSrc and (d.Name:match("^Tarmac") or d.Name:match("Concrete")) then tarSrc = d end
		end
	end
	tarSrc = tarSrc or roadSrc
	local tint = {
		Grass = Color3.new(1, 1, 1), Meadow = Color3.fromRGB(205, 235, 195),
		Wheat = Color3.fromRGB(255, 226, 140), Stubble = Color3.fromRGB(240, 222, 170),
	}
	local n = { far = 0, coll = 0, forest = 0, lake = 0 }
	for _, id in ipairs(ids) do
		local root = game:GetObjects("rbxassetid://" .. id)[1]
		local parts, marks = {}, {}
		for _, d in ipairs(root:GetDescendants()) do if d:IsA("BasePart") then if d.Name:match("^Mark") then marks[d.Name:sub(1, 5)] = d else table.insert(parts, d) end end end
		local A, B, C = marks.MarkA.Position, marks.MarkB.Position, marks.MarkC.Position
		local sc = (B - A).Magnitude / 500 local ex, ez = (B - A).Unit, (C - A).Unit
		local F = CFrame.fromMatrix(A, ex, ez:Cross(ex), ez)
		for i, p in ipairs(parts) do
			local rel = F:Inverse() * p.CFrame p.CFrame = CFrame.new(rel.Position / sc) * (rel - rel.Position) p.Size = p.Size / sc
			p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
			for _, k in ipairs(p:GetChildren()) do k:Destroy() end
			p.TextureID = ""
			local nm = p.Name
			if nm:match("^Forest") then
				local s = gsa:Clone() pcall(function() s.Color = Color3.fromRGB(70, 100, 55) end) s.Parent = p
				p.Material = Enum.Material.Grass p.Color = Color3.fromRGB(38, 58, 30)
				n.forest += 1
			elseif nm:match("^FRoad") then
				local src = nm:match("^FRoadA") and tarSrc or roadSrc
				if src then src:FindFirstChildOfClass("SurfaceAppearance"):Clone().Parent = p p.Material = src.Material p.Color = Color3.new(1, 1, 1)
				else p.Material = Enum.Material.Pebble p.Color = Color3.fromRGB(150, 130, 100) end
				pcall(function() p.RenderFidelity = Enum.RenderFidelity.Precise end)
				n.road = (n.road or 0) + 1
			elseif nm:match("^Lake") then
				p.Material = Enum.Material.SmoothPlastic p.Color = Color3.fromRGB(84, 112, 128) p.Reflectance = 0.45 p.Transparency = 0
				n.lake += 1
			else
				local typ = nm:match("^Far[NF]_(%a+)_") or "Grass"
				if typ == "Plowed" then
					p.Material = Enum.Material.Ground p.Color = Color3.fromRGB(112, 92, 70)
				else
					local sa = gsa:Clone() if tint[typ] then pcall(function() sa.Color = tint[typ] end) end
					sa.Parent = p p.Material = Enum.Material.Grass p.Color = Color3.new(1, 1, 1)
				end
				if nm:match("^FarN") then
					p.CanCollide = true p.CanQuery = true
					pcall(function() p.CollisionFidelity = Enum.CollisionFidelity.PreciseConvexDecomposition end)
					n.coll += 1
				end
				n.far += 1
			end
			if not nm:match("^FRoad") then pcall(function() p.RenderFidelity = Enum.RenderFidelity.Automatic end) end
			p.Parent = f
			if i % 40 == 0 then task.wait() end
		end
	end
	return string.format("far %d (collide %d) forest %d lakes %d roads %d", n.far, n.coll, n.forest, n.lake, n.road or 0)
end

-- card trees along the forest edges (+ one cylinder trunk hitbox each, like the rest of the map)
function M.fringe(url)
	local pts = game:GetService("HttpService"):JSONDecode(game:GetService("HttpService"):GetAsync(url, true))
	local veg = workspace.RRC_Polish.Vegetation.Trees
	local old = veg:FindFirstChild("Fringe") if old then old:Destroy() end
	local oldT = workspace.RRC_Polish.TreeTrunks:FindFirstChild("FringeTrunks") if oldT then oldT:Destroy() end
	local tpl = {}
	for _, d in ipairs(veg:GetDescendants()) do if d:IsA("MeshPart") and not tpl[d.Name] then tpl[d.Name] = d end end
	local mix = { { "ScotsPineA", 3 }, { "ScotsPineB", 3 }, { "SpruceF", 2 }, { "BirchG", 2 }, { "Oak", 2 }, { "Beech", 2 }, { "Maple", 1 } }
	local bag = {} for _, m in ipairs(mix) do if tpl[m[1]] then for _ = 1, m[2] do table.insert(bag, tpl[m[1]]) end end end
	local tsrc = workspace.RRC_Polish.TreeTrunks:FindFirstChildWhichIsA("BasePart", true)
	local F = Instance.new("Folder") F.Name = "Fringe"
	local TF = Instance.new("Folder") TF.Name = "FringeTrunks"
	local rng = Random.new(5)
	for i, p in ipairs(pts) do
		local t = bag[rng:NextInteger(1, #bag)]:Clone()
		local s = rng:NextNumber(0.85, 1.3)
		t.Size = t.Size * s
		local g = Vector3.new(p[1], p[2], p[3])
		t.CFrame = CFrame.new(g + Vector3.new(0, t.Size.Y / 2, 0)) * CFrame.Angles(0, rng:NextNumber(0, math.pi * 2), 0)
		t.CastShadow = false t.Parent = F
		local k = tsrc:Clone()
		k.Size = Vector3.new(18, t.Size.X * 0.05, t.Size.X * 0.05)
		k.CFrame = CFrame.new(g + Vector3.new(0, 9, 0)) * CFrame.Angles(0, 0, math.pi / 2)
		k.Parent = TF
		if i % 300 == 0 then task.wait() end
	end
	F.Parent = veg TF.Parent = workspace.RRC_Polish.TreeTrunks
	return "fringe trees " .. #pts
end

return M
