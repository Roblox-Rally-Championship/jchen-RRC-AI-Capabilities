-- Wedge hitboxes from col_<tag>.txt ('G'/'R' + 9 coords per line): G -> Hitboxes.KE_Ground (Grass), R -> Hitboxes.KE_RoadExt (Pebble).
-- return function(path, statusKey)
local H = game:GetService("HttpService")
local C = Color3.fromRGB
return function(path, statusKey)
	local txt = H:GetAsync("http://127.0.0.1:8765/kit/" .. path, true)
	local r = workspace.RRC_Polish
	local HB = r:FindFirstChild("Hitboxes") or Instance.new("Folder") HB.Name = "Hitboxes" HB.Parent = r
	for _, n in ipairs({"KE_Ground", "KE_RoadExt"}) do local o = HB:FindFirstChild(n) if o then o:Destroy() end end
	local FG = Instance.new("Folder") FG.Name = "KE_Ground" local FR = Instance.new("Folder") FR.Name = "KE_RoadExt"
	local T = 0.5 local total = 0
	local chunk, cn = Instance.new("Folder"), 0
	local function wedge(a, d, c, mat, col, parent)
		local z = d - a local y = c - d local lz, ly = z.Magnitude, y.Magnitude
		if lz < 0.05 or ly < 0.05 then return end
		z = z / lz y = y / ly local x = y:Cross(z)
		local w = Instance.new("WedgePart")
		w.Name = "TrianglePart" w.Anchored = true w.Size = Vector3.new(T, ly, lz)
		w.CFrame = CFrame.fromMatrix((a + c) / 2 + x * ((x.Y > 0 and -1 or 1) * T / 2), x, y, z)
		w.Material = mat w.Color = col w.Transparency = 1 w.CastShadow = false w.CanTouch = false
		w.TopSurface = Enum.SurfaceType.Smooth w.BottomSurface = Enum.SurfaceType.Smooth
		w.Parent = parent total += 1
	end
	local chunks = {}
	local function chunkFor(kind, p)
		local k = kind .. math.floor(p.X / 1000) .. "_" .. math.floor(p.Z / 1000)
		local f = chunks[k]
		if not f then f = Instance.new("Folder") f.Name = k f.Parent = kind == "G" and FG or FR chunks[k] = f end
		return f
	end
	local nl = 0
	for line in txt:gmatch("[^\n]+") do
		local t = string.split(line, " ")
		local kind = t[1]
		local P = { Vector3.new(tonumber(t[2]), tonumber(t[3]), tonumber(t[4])), Vector3.new(tonumber(t[5]), tonumber(t[6]), tonumber(t[7])), Vector3.new(tonumber(t[8]), tonumber(t[9]), tonumber(t[10])) }
		local l = {(P[2] - P[3]).Magnitude, (P[3] - P[1]).Magnitude, (P[1] - P[2]).Magnitude}
		local k = 1 if l[2] > l[k] then k = 2 end if l[3] > l[k] then k = 3 end
		local Cc = P[k] local A = P[k % 3 + 1] local B = P[(k + 1) % 3 + 1]
		local ab = B - A local D = A + ab * ((Cc - A):Dot(ab) / ab:Dot(ab))
		local mat = kind == "R" and Enum.Material.Pebble or Enum.Material.Grass
		local col = kind == "R" and C(124, 92, 70) or C(62, 81, 61)
		local par = chunkFor(kind, Cc)
		wedge(A, D, Cc, mat, col, par) wedge(B, D, Cc, mat, col, par)
		nl += 1
		if nl % 3000 == 0 then _G[statusKey] = "tris " .. nl .. " wedges " .. total task.wait() end
	end
	FG.Parent = HB FR.Parent = HB
	_G[statusKey] = "DONE tris " .. nl .. " wedges " .. total
	return _G[statusKey]
end
