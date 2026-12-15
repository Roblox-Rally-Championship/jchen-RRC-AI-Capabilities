-- Simba blend ribbons: place an uploaded blend GLB into RRC_Polish.MapMeshes.KE_Blend and give each mesh its feather image.
-- return function(assetId, IMG)   IMG = {LAT = id, WIT = id, RCK = id}
local C = Color3.fromRGB
return function(assetId, IMG)
	local SPEC = { -- mesh prefix -> image, tint
		BlendLAT = {"LAT", C(255, 255, 255)}, BlendSND = {"LAT", C(242, 222, 190)}, BlendROAD = {"LAT", C(236, 214, 196)},
		BlendRCK = {"RCK", C(178, 152, 132)}, BlendSAV = {"WIT", C(226, 206, 150)}, BlendFOR = {"WIT", C(150, 136, 98)},
	}
	local imp = game:GetService("InsertService"):LoadAsset(assetId)
	imp.Parent = workspace
	local mk = {}
	for _, d in ipairs(imp:GetDescendants()) do if d:IsA("MeshPart") and d.Name:sub(1, 6) == "Marker" then mk[d.Name:sub(1, 7)] = d.Position end end
	local o = mk.MarkerA local x = (mk.MarkerB - o).Unit local z = (mk.MarkerC - o).Unit local y = z:Cross(x)
	local scale = (mk.MarkerB - o).Magnitude / 500
	local Minv = CFrame.fromMatrix(o, x, y, z):Inverse()
	local mm = workspace.RRC_Polish.MapMeshes
	local top = mm:FindFirstChild("KE_Blend") or Instance.new("Folder") top.Name = "KE_Blend" top.Parent = mm
	local n = 0
	for _, d in ipairs(imp:GetDescendants()) do
		if d:IsA("MeshPart") and d.Name:sub(1, 6) ~= "Marker" then
			local pre = d.Name:match("^(Blend%u+)_")
			local sp = pre and SPEC[pre]
			if sp then
				local cf = Minv * d.CFrame
				d.Anchored = true d.CanCollide = false d.CanTouch = false d.CanQuery = false d.CastShadow = false
				d.Size = d.Size / scale d.CFrame = CFrame.new(cf.Position / scale) * cf.Rotation
				d.Material = Enum.Material.SmoothPlastic d.Color = Color3.new(1, 1, 1)
				for _, c in ipairs(d:GetChildren()) do if c:IsA("SurfaceAppearance") then c:Destroy() end end
				local sa = Instance.new("SurfaceAppearance")
				sa.ColorMap = "rbxassetid://" .. IMG[sp[1]] sa.AlphaMode = Enum.AlphaMode.Transparency sa.Color = sp[2]
				sa.Parent = d
				local f = top:FindFirstChild(pre) or Instance.new("Folder") f.Name = pre f.Parent = top
				d.Parent = f n += 1
			end
		end
	end
	imp:Destroy()
	return ("blend placed %d scale %.4f"):format(n, scale)
end
