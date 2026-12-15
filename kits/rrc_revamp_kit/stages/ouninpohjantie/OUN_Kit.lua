-- OUN_Kit.lua: Finland SS10 Ouninpohjantie (generated 2026-12-11). Route, mesh import, Kaskisentie-style road wedges, checks.
local K = {}
local Http = game:GetService("HttpService")
K.base = "http://127.0.0.1:8765/kit/stages/ouninpohjantie/"
function K.get(p) return Http:GetAsync(K.base .. p, true) end
function K.post(p, body) return Http:PostAsync(K.base .. p, body, Enum.HttpContentType.TextPlain) end
local R
function K.route()
	if R then return R end
	R = {}
	for line in K.get("ex_route.txt"):gmatch("[^\n]+") do
		local v = {}; for x in line:gmatch("[^,]+") do v[#v + 1] = tonumber(x) end; R[#R + 1] = v
	end
	return R
end
function K.P(i) local v = R[i]; return Vector3.new(v[1], v[2], v[3]) end
function K.Rt(i) local v = R[i]; return Vector3.new(v[5], 0, v[6]).Unit end
function K.Fw(i) local a, b = math.max(1, i - 1), math.min(#R, i + 1); return (K.P(b) - K.P(a)).Unit end
function K.idx(ch) K.route(); local b, bd = 1, 1e18; for i, v in ipairs(R) do local d = math.abs(v[7] - ch); if d < bd then b, bd = i, d end end; return b end
function K.root()
	local root = workspace:FindFirstChild("RRC_Polish") or Instance.new("Folder"); root.Name = "RRC_Polish"; root.Parent = workspace
	local hb = root:FindFirstChild("Hitboxes") or Instance.new("Folder"); hb.Name = "Hitboxes"; hb.Parent = root
	for _, n in ipairs({ "Road", "Ground", "Trees" }) do if not hb:FindFirstChild(n) then local f = Instance.new("Folder"); f.Name = n; f.Parent = hb end end
	if not root:FindFirstChild("MapMeshes") then local m = Instance.new("Folder"); m.Name = "MapMeshes"; m.Parent = root end
	return root, hb
end
function K.folder(name, clear, parent)
	local root = parent or K.root(); local f = root:FindFirstChild(name)
	if f and clear then f:Destroy(); f = nil end
	if not f then f = Instance.new("Folder"); f.Name = name; f.Parent = root end
	return f
end
local THICK = 1
function K.wedges(a, b, c, parent, mat, col)
	local abd, acd, bcd = (b - a).Magnitude, (c - a).Magnitude, (c - b).Magnitude
	if abd > acd and abd > bcd then c, a = a, c elseif acd > bcd and acd > abd then a, b = b, a end
	local ab, ac, bc = b - a, c - a, c - b
	local cr = ac:Cross(ab); if cr.Magnitude < 1e-4 then return 0 end
	local right = cr.Unit; local up = bc:Cross(right).Unit; local back = bc.Unit
	local height = math.abs(ab:Dot(up)); if height < 0.02 then return 0 end
	local n = right.Y > 0 and right or -right; local sh = -n * (THICK / 2)
	local w1 = Instance.new("WedgePart"); w1.Size = Vector3.new(THICK, height, math.abs(ab:Dot(back))); w1.CFrame = CFrame.fromMatrix((a + b) / 2 + sh, right, up, back)
	local w2 = Instance.new("WedgePart"); w2.Size = Vector3.new(THICK, height, math.abs(ac:Dot(back))); w2.CFrame = CFrame.fromMatrix((a + c) / 2 + sh, -right, up, -back)
	for _, w in ipairs({ w1, w2 }) do w.Anchored = true; w.Material = mat; w.Color = col; w.Transparency = 1; w.CastShadow = false; w.Locked = true; w.Parent = parent end
	return 2
end
function K.tris(file, folderName, mat, col, per)   -- spawned; progress in workspace attribute OUN_job
	local _, hb = K.root(); local dst = hb:FindFirstChild(folderName) or Instance.new("Folder"); dst.Name = folderName; dst.Parent = hb; dst:ClearAllChildren()
	local g = K.get(file); per = per or 400
	workspace:SetAttribute("OUN_job", folderName .. " start")
	task.spawn(function()
		local ok, err = pcall(function()
			local n, w = 0, 0; local chunk = Instance.new("Model"); chunk.Name = "c1"
			for line in g:gmatch("[^\n]+") do
				local v = {}; for x in line:gmatch("[^,]+") do v[#v + 1] = tonumber(x) end
				w += K.wedges(Vector3.new(v[1], v[2], v[3]), Vector3.new(v[4], v[5], v[6]), Vector3.new(v[7], v[8], v[9]), chunk, mat, col); n += 1
				if n % per == 0 then chunk.Parent = dst; chunk = Instance.new("Model"); chunk.Name = "c" .. (n / per + 1); workspace:SetAttribute("OUN_job", folderName .. " " .. n); task.wait() end
			end
			chunk.Parent = dst; workspace:SetAttribute("OUN_job", "DONE " .. folderName .. " tris " .. n .. " wedges " .. w)
		end)
		if not ok then workspace:SetAttribute("OUN_job", "ERR " .. tostring(err)) end
	end)
	return "spawned"
end
function K.road() return K.tris("tri_road.txt", "Road", Enum.Material.Pebble, Color3.fromRGB(149, 126, 109), 300) end
function K.ground() return K.tris("tri_ground.txt", "Ground", Enum.Material.Grass, Color3.fromRGB(96, 110, 70), 500) end
function K.status() return tostring(workspace:GetAttribute("OUN_job")) end
local LOOK = {
	Road = { c = 136097602052120, n = 107188178389346, tint = Color3.fromRGB(214, 204, 188), mat = Enum.Material.Pebble, col = Color3.fromRGB(190, 180, 164) },
	Side = { c = 120623573691511, n = 80825820764800, tint = Color3.fromRGB(206, 196, 180), mat = Enum.Material.Pebble, col = Color3.fromRGB(184, 174, 158) },
	Forest = { c = 122597103541513, n = 102472955783346, r = 91589313165966, tint = Color3.fromRGB(176, 196, 150), mat = Enum.Material.LeafyGrass, col = Color3.fromRGB(86, 104, 66) },
	Verge = { c = 89217039789495, n = 130307227109377, r = 140416569777284, tint = Color3.fromRGB(170, 200, 130), mat = Enum.Material.Grass, col = Color3.fromRGB(98, 126, 66) },
	Field = { c = 89217039789495, n = 130307227109377, r = 140416569777284, tint = Color3.fromRGB(196, 204, 132), mat = Enum.Material.Grass, col = Color3.fromRGB(128, 140, 78) },
	Water = { mat = Enum.Material.SmoothPlastic, col = Color3.fromRGB(46, 66, 78), refl = 0.22 },
}
K.LOOK = LOOK
function K.dress(p, cls)
	local L = LOOK[cls]; if not L then return end
	p.Material = L.mat; p.Color = L.col; if L.refl then p.Reflectance = L.refl end
	local old = p:FindFirstChildOfClass("SurfaceAppearance"); if old then old:Destroy() end
	if L.c then
		local s = Instance.new("SurfaceAppearance"); s.ColorMap = "rbxassetid://" .. L.c; s.NormalMap = "rbxassetid://" .. L.n
		if L.r then s.RoughnessMap = "rbxassetid://" .. L.r end; s.Color = L.tint; s.Parent = p
	end
end
function K.importMesh(ids, clear)
	local root = K.root(); local mm = root.MapMeshes; if clear then mm:ClearAllChildren() end
	local out = {}
	for _, id in ipairs(ids) do
		local objs = game:GetObjects("rbxassetid://" .. id); local parts, mk = {}, {}
		for _, o in ipairs(objs) do for _, d in ipairs(o:GetDescendants()) do if d:IsA("MeshPart") then local m = d.Name:match("(Marker_%a)"); if m then mk[m] = d else parts[#parts + 1] = d end end end end
		local O, X, N, U = mk.Marker_O.Position, mk.Marker_X.Position, mk.Marker_N.Position, mk.Marker_U.Position
		local k = 500 / (X - O).Magnitude; local F = CFrame.fromMatrix(O, (X - O).Unit, (U - O).Unit, -(N - O).Unit); local big = 0
		for _, p in ipairs(parts) do
			local rel = F:Inverse() * p.CFrame; p.Size = p.Size * k; big = math.max(big, p.Size.X, p.Size.Y, p.Size.Z)
			p.CFrame = CFrame.new(rel.Position * k) * rel.Rotation
			p.Anchored = true; p.CanCollide = false; p.CanTouch = false; p.CanQuery = false; p.Locked = true
			p.Name = p.Name:gsub("_x.*$", ""):gsub("%.%d+$", "")
			local cls = p.Name:match("^OUN_(%a+)_") or "Forest"
			p.CastShadow = false; K.dress(p, cls)
			p.Parent = K.folder(cls, false, mm)
		end
		for _, o in ipairs(objs) do o:Destroy() end
		out[#out + 1] = string.format("%s: %d parts, scale %.4f, largest %.0f", tostring(id), #parts, k, big)
		task.wait()
	end
	return table.concat(out, " | ")
end
-- Kaskisentie-style road audit: ray every 2 studs on centre and +-0.3 width; reports misses, deviation from the route height, kinks
function K.roadScan()
	K.route(); local _, hb = K.root()
	local rp = RaycastParams.new(); rp.FilterType = Enum.RaycastFilterType.Include; rp.FilterDescendantsInstances = { hb.Road }
	local miss, rays, maxd, side = 0, 0, 0, 0
	for i = 1, #R - 1 do
		local c = K.P(i); local r = K.Rt(i); local w = R[i][4]; local fw = K.P(i + 1) - c
		for _, f in ipairs({ -0.46, -0.3, 0, 0.3, 0.46 }) do
			for _, t in ipairs({ 0.1, 0.6 }) do
				local p = c + r * (w * f) + fw * t; rays += 1
				local hit = workspace:Raycast(p + Vector3.new(0, 30, 0), Vector3.new(0, -70, 0), rp)
				if not hit then miss += 1 else
					if hit.Normal.Y < 0.7 then side += 1 end
					if f == 0 then local d = math.abs(hit.Position.Y - (c.Y + (K.P(i + 1).Y - c.Y) * t)); if d > maxd then maxd = d end end
				end
			end
		end
		if i % 500 == 0 then task.wait() end
	end
	return string.format("road rays %d: misses %d, side-face hits %d, centre max dev %.3f, wedges %d", rays, miss, side, maxd, #hb.Road:GetDescendants() - #hb.Road:GetChildren())
end
function K.groundScan(folders, dists)
	K.route(); local _, hb = K.root(); local inc = {}
	for _, n in ipairs(folders or { "Road", "Ground" }) do inc[#inc + 1] = hb:FindFirstChild(n) or K.root().MapMeshes:FindFirstChild(n) end
	local gp = RaycastParams.new(); gp.FilterType = Enum.RaycastFilterType.Include; gp.FilterDescendantsInstances = inc
	local smiss, srays, worst = 0, 0, {}
	for i = 1, #R - 1, 2 do
		local c = K.P(i); local r = K.Rt(i); local w = R[i][4]
		for _, sgn in ipairs({ -1, 1 }) do for _, d in ipairs(dists or { -1, 0.5, 2, 4, 6, 12, 25, 40, 55 }) do
			local p = c + r * (sgn * (w / 2 + d)); srays += 1
			if not workspace:Raycast(p + Vector3.new(0, 500, 0), Vector3.new(0, -1100, 0), gp) and not workspace:Raycast(p + Vector3.new(0.5, 500, 0.37), Vector3.new(0, -1100, 0), gp) then smiss += 1; if #worst < 10 then worst[#worst + 1] = i .. ":" .. (sgn * d) end end
		end end
		if i % 300 == 1 then task.wait() end
	end
	return string.format("shoulder rays %d: misses %d %s", srays, smiss, table.concat(worst, " "))
end
return K
