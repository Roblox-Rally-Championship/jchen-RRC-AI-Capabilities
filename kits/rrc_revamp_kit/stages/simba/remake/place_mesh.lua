-- Simba full-mesh rebuild: place one uploaded GLB model (road t4 parts or ground g1 parts) into RRC_Polish.MapMeshes.
-- return function(assetId, metaPath, dest) ; dest = "road" (Road/RoadPlain/Tarmac folders) or "ground" (MapMeshes.KE_Ground/<layer>)
local H = game:GetService("HttpService")
local BASE = "http://127.0.0.1:8765/kit/"
local M = _G.RRK
local C = Color3.fromRGB
local W = C(255, 255, 255)
return function(assetId, metaPath, dest)
	local mt = H:JSONDecode(H:GetAsync(BASE .. metaPath, true))
	local cfg = {mode = "overlay"}
	local L = table.clone(M.LOOKS.simba)
	L.ground = {
		KE_sav = {"withered", C(226, 206, 150)}, KE_grn = {"grass", C(196, 204, 132)}, KE_for = {"mudleaves", C(206, 192, 156)},
		KE_red = {"laterite", W}, KE_snd = {"laterite", C(242, 222, 190)}, KE_rck = {"rockface", C(178, 152, 132)}, ["*"] = {"withered", C(226, 206, 150)},
	}
	L.fillAt = nil
	local imp = game:GetService("InsertService"):LoadAsset(assetId)
	imp.Parent = workspace
	local mk = {}
	for _, d in ipairs(imp:GetDescendants()) do if d:IsA("MeshPart") and d.Name:sub(1, 6) == "Marker" then mk[d.Name:sub(1, 7)] = d.Position end end
	assert(mk.MarkerA and mk.MarkerB and mk.MarkerC, "markers missing")
	local o = mk.MarkerA local x = (mk.MarkerB - o).Unit local z = (mk.MarkerC - o).Unit local y = z:Cross(x)
	local scale = (mk.MarkerB - o).Magnitude / 500
	local Minv = CFrame.fromMatrix(o, x, y, z):Inverse()
	local r = workspace.RRC_Polish local mm = r.MapMeshes
	local top = dest == "ground" and (mm:FindFirstChild("KE_Ground") or Instance.new("Folder")) or mm
	if dest == "ground" then top.Name = "KE_Ground" top.Parent = mm end
	local folders = {}
	local function folder(n)
		if folders[n] then return folders[n] end
		local f = top:FindFirstChild(n) if not f then f = Instance.new("Folder") f.Name = n f.Parent = top end
		folders[n] = f return f
	end
	local n, bad = 0, 0
	for _, d in ipairs(imp:GetDescendants()) do
		if d:IsA("MeshPart") and d.Name:sub(1, 6) ~= "Marker" then
			local layer, idx = d.Name:match("^(%a+)(%d*)_")
			if layer then
				local cf = Minv * d.CFrame
				d.Anchored = true d.CanCollide = false d.CanTouch = false d.CanQuery = false
				d.CastShadow = false
				d.Size = d.Size / scale d.CFrame = CFrame.new(cf.Position / scale) * cf.Rotation d.Color = W
				local okey = (idx ~= "" and mt.keys) and mt.keys[idx] or nil
				d:SetAttribute("Key", okey) d:SetAttribute("Layer", layer)
				d.RenderFidelity = (layer == "Road" or layer == "RoadPlain" or layer == "Tarmac" or layer == "Ground") and Enum.RenderFidelity.Precise or Enum.RenderFidelity.Automatic
				M.paintLayer(d, L, layer, okey, cfg)
				d.Parent = folder(layer) n += 1
				local m = mt.meshes and mt.meshes[d.Name]
				if m and m.center and (d.Position - Vector3.new(m.center[1], m.center[2], m.center[3])).Magnitude > 2 then bad += 1 end
			end
		end
	end
	imp:Destroy()
	return ("placed %d (%s) scale %.4f, off-centre %d"):format(n, dest, scale, bad)
end
