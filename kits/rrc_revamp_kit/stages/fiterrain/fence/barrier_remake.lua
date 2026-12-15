-- Orange spectator barrier (owner 2026-12-11: "this orange thing needs a retexture or remeshing. its supposed to be the
-- orange thing barring spectators"). Old solid orange panels and poles stay as invisible hitboxes (collision unchanged);
-- each panel gets a see-through orange plastic net (image NET_ID on both faces), each pole a round wooden stake.
local NET_ID = 97981110366034
local function isPanel(p)
	if not p:IsA("BasePart") then return false end
	local c = p.Color
	if not (c.R > 0.75 and c.G > 0.35 and c.G < 0.55 and c.B < 0.3) then return false end
	local s = p.Size
	return math.min(s.X, s.Z) <= 0.75 and s.Y > 3 and s.Y < 10 and math.max(s.X, s.Z) > 3
end
local out = Instance.new("Folder") out.Name = "BarrierNet"
local old = workspace:FindFirstChild("RRC_Polish") and workspace.RRC_Polish:FindFirstChild("BarrierNet") if old then old:Destroy() end
local np, ns, models = 0, 0, {}
for _, p in ipairs(workspace:GetDescendants()) do
	if isPanel(p) and not p:IsDescendantOf(workspace.RRC_Polish) then
		models[p.Parent] = true
		if p:GetAttribute("RRC_OrigTransparency") == nil then p:SetAttribute("RRC_OrigTransparency", p.Transparency) end
		p.Transparency = 1
		local s = p.Size
		local thinX = s.X <= s.Z
		local len = thinX and s.Z or s.X
		local n = Instance.new("Part") n.Name = "Net" n.Anchored = true n.CanCollide = false n.CanQuery = false n.CanTouch = false n.CastShadow = false
		n.Transparency = 1
		n.Size = thinX and Vector3.new(0.05, s.Y - 0.5, len) or Vector3.new(len, s.Y - 0.5, 0.05)
		n.CFrame = p.CFrame * CFrame.new(0, -0.25, 0)
		for _, face in ipairs(thinX and { Enum.NormalId.Left, Enum.NormalId.Right } or { Enum.NormalId.Front, Enum.NormalId.Back }) do
			local t = Instance.new("Texture") t.Texture = "rbxassetid://" .. NET_ID t.Face = face
			t.StudsPerTileU = 5.5 t.StudsPerTileV = n.Size.Y t.Parent = n
		end
		n.Parent = out np += 1
	end
end
-- poles of those fence models: hide, add a round wooden stake
for m in pairs(models) do
	for _, q in ipairs(m:GetDescendants()) do
		if q:IsA("BasePart") and not isPanel(q) and q.Size.Y > 4 and math.max(q.Size.X, q.Size.Z) < 1.5 then
			if q:GetAttribute("RRC_OrigTransparency") == nil then q:SetAttribute("RRC_OrigTransparency", q.Transparency) end
			q.Transparency = 1
			local h = q.Size.Y
			local st = Instance.new("Part") st.Name = "Stake" st.Anchored = true st.CanCollide = false st.CanQuery = false st.CanTouch = false
			st.Shape = Enum.PartType.Cylinder st.Material = Enum.Material.Wood st.Color = Color3.fromRGB(122, 94, 66)
			st.Size = Vector3.new(h, 0.42, 0.42)
			st.CFrame = CFrame.new(q.Position) * CFrame.Angles(0, 0, math.pi / 2)
			st.TopSurface = Enum.SurfaceType.Smooth st.BottomSurface = Enum.SurfaceType.Smooth
			st.Parent = out ns += 1
		end
	end
end
out.Parent = workspace.RRC_Polish
return string.format("barrier nets %d, stakes %d, fence models %d", np, ns, (function() local c = 0 for _ in pairs(models) do c += 1 end return c end)())
