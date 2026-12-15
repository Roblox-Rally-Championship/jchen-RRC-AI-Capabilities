-- Place road-edge blend strips (playbook section 5b) from an uploaded blend GLB into RRC_Polish.MapMeshes.Blend.
-- usage: local place = loadstring(HttpService:GetAsync("http://127.0.0.1:8765/kit/blend_place.lua", true))()
--        print(place(<asset id>, Color3.fromRGB(196, 188, 174)))
-- The importer moves/rotates the model: solve it back from MarkerA/B/C (as M.place). Strips never collide, answer rays or cast shadows.
local IMG, NRM, MATTE = 103928633332608, 133778092437852, 85902672635125   -- Finland gravel-spill verge (alpha both sides); El Condor dry earth was 122568713255971
return function(assetId, tint)
	local CP = game:GetService("ContentProvider")
	local pre = {} for _, id in ipairs({IMG, NRM, MATTE}) do local d = Instance.new("Decal") d.Texture = "rbxassetid://" .. id pre[#pre + 1] = d end
	pcall(function() CP:PreloadAsync(pre) end)
	local m = game:GetService("InsertService"):LoadAsset(assetId) m.Parent = workspace
	local mk = {}
	for _, d in ipairs(m:GetDescendants()) do if d:IsA("MeshPart") and d.Name:sub(1, 6) == "Marker" then mk[d.Name:sub(1, 7)] = d.Position end end
	assert(mk.MarkerA and mk.MarkerB and mk.MarkerC, "markers missing")
	local o = mk.MarkerA local x = (mk.MarkerB - o).Unit local z = (mk.MarkerC - o).Unit local y = z:Cross(x)
	local scale = (mk.MarkerB - o).Magnitude / 500 local Minv = CFrame.fromMatrix(o, x, y, z):Inverse()
	local mm = workspace.RRC_Polish.MapMeshes
	local old = mm:FindFirstChild("Blend") if old then old:Destroy() end
	local B = Instance.new("Folder") B.Name = "Blend" B.Parent = mm
	local n = 0
	for _, d in ipairs(m:GetDescendants()) do
		if d:IsA("MeshPart") and d.Name:sub(1, 6) ~= "Marker" then
			local cf = Minv * d.CFrame
			d.Anchored = true d.CanCollide = false d.CanTouch = false d.CanQuery = false d.CastShadow = false
			d.Size = d.Size / scale d.CFrame = CFrame.new(cf.Position / scale) * cf.Rotation
			d.Material = Enum.Material.Ground d.Color = Color3.new(1, 1, 1) d.TextureID = ""
			local sa = Instance.new("SurfaceAppearance") sa.ColorMap = "rbxassetid://" .. IMG sa.NormalMap = "rbxassetid://" .. NRM
			sa.RoughnessMap = "rbxassetid://" .. MATTE sa.AlphaMode = Enum.AlphaMode.Transparency sa.Color = tint or Color3.fromRGB(196, 188, 174)
			sa.Parent = d d:SetAttribute("Layer", "Blend") d.Parent = B n += 1
		end
	end
	m:Destroy()
	return ("blend strips placed: %d (scale %.4f)"):format(n, scale)
end
