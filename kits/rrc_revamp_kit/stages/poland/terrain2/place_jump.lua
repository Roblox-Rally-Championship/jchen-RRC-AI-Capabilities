-- Jump area remesh: one ground + one road mesh over the jump parts (kept as invisible hitboxes)
return function(assetId, jumpParts)
	local pol = workspace.RRC_Polish
	local ter = pol.Terrain
	local fold = ter:FindFirstChild("Jumps") or Instance.new("Folder", ter) fold.Name = "Jumps"
	local tag = "Jump_" .. assetId
	local prev = fold:FindFirstChild(tag) if prev then prev:Destroy() end
	local function saFrom(f)
		for _, p in ipairs(f:GetDescendants()) do local s = p:IsA("MeshPart") and p:FindFirstChildOfClass("SurfaceAppearance") if s then return s end end
	end
	local saG = saFrom(ter.Ground)
	local saR, saP
	for _, p in ipairs(pol.MapMeshes:GetDescendants()) do
		if p:IsA("MeshPart") then
			local s = p:FindFirstChildOfClass("SurfaceAppearance")
			if s and not saR and p.Name:match("^Road%d") then saR = s end
			if s and not saP and p.Name:match("^RoadPlain") then saP = s end
		end
	end
	local root = game:GetObjects("rbxassetid://" .. assetId)[1]
	local parts, marks = {}, {}
	for _, d in ipairs(root:GetDescendants()) do if d:IsA("BasePart") then if d.Name:match("^Mark") then marks[d.Name:sub(1, 5)] = d else table.insert(parts, d) end end end
	local A, B, C = marks.MarkA.Position, marks.MarkB.Position, marks.MarkC.Position
	local sc = (B - A).Magnitude / 500 local ex, ez = (B - A).Unit, (C - A).Unit
	local F = CFrame.fromMatrix(A, ex, ez:Cross(ex), ez)
	local out = Instance.new("Folder") out.Name = tag
	local names = {}
	for _, p in ipairs(parts) do
		local rel = F:Inverse() * p.CFrame p.CFrame = CFrame.new(rel.Position / sc) * (rel - rel.Position) p.Size = p.Size / sc
		p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false
		p.RenderFidelity = Enum.RenderFidelity.Precise
		for _, k in ipairs(p:GetChildren()) do k:Destroy() end
		local sa
		if p.Name:match("^JumpRoadPlain") then sa = saP p.Material = Enum.Material.Pebble
		elseif p.Name:match("^JumpRoad") then sa = saR p.Material = Enum.Material.Pebble
		else sa = saG p.Material = Enum.Material.Grass p.CastShadow = true end
		p.Color = Color3.new(1, 1, 1)
		if sa then sa:Clone().Parent = p end
		p.Parent = out table.insert(names, p.Name)
	end
	out.Parent = fold
	-- hide the old jump parts, keep their collision
	local hidden = 0
	for _, jp in ipairs(jumpParts) do
		if jp:GetAttribute("RRC_T") == nil then jp:SetAttribute("RRC_T", jp.Transparency) end
		jp.Transparency = 1 jp.CastShadow = false hidden += 1
	end
	-- vegetation: remove cards on the jump plates, lift cards buried in the mound
	local inc = RaycastParams.new() inc.FilterType = Enum.RaycastFilterType.Include inc.FilterDescendantsInstances = jumpParts
	local col = RaycastParams.new() col.FilterType = Enum.RaycastFilterType.Include col.FilterDescendantsInstances = { ter:FindFirstChild("Collision") }
	local lo, hi = Vector3.new(math.huge, 0, math.huge), Vector3.new(-math.huge, 0, -math.huge)
	for _, jp in ipairs(jumpParts) do local cf, sz = jp.CFrame, jp.Size
		for _, sx in ipairs({ -1, 1 }) do for _, sy in ipairs({ -1, 1 }) do for _, sz2 in ipairs({ -1, 1 }) do
			local w = cf * Vector3.new(sx * sz.X / 2, sy * sz.Y / 2, sz2 * sz.Z / 2) lo = Vector3.new(math.min(lo.X, w.X), 0, math.min(lo.Z, w.Z)) hi = Vector3.new(math.max(hi.X, w.X), 0, math.max(hi.Z, w.Z)) end end end end
	local removed, lifted = 0, 0
	local veg = pol:FindFirstChild("Vegetation")
	local list = {}
	if veg then for _, d in ipairs(veg:GetDescendants()) do if d:IsA("BasePart") then table.insert(list, d) end end end
	local trunks = pol:FindFirstChild("TreeTrunks")
	if trunks then for _, d in ipairs(trunks:GetDescendants()) do if d:IsA("BasePart") then table.insert(list, d) end end end
	for i, p in ipairs(list) do
		local q = p.Position
		if q.X > lo.X and q.X < hi.X and q.Z > lo.Z and q.Z < hi.Z then
			local top = Vector3.new(q.X, q.Y + 300, q.Z)
			local r1 = workspace:Raycast(top, Vector3.new(0, -700, 0), inc)
			if r1 then
				local r0 = workspace:Raycast(top, Vector3.new(0, -700, 0), col)
				local g0 = r0 and r0.Position.Y or (q.Y - p.Size.Y / 2)
				local d = r1.Position.Y - g0
				if r1.Instance.Material == Enum.Material.Pebble and p.Name ~= "Trunk" then p:Destroy() removed += 1
				elseif d > 0.3 then p.Position = q + Vector3.new(0, d, 0) lifted += 1 end
			end
		end
		if i % 2000 == 0 then task.wait() end
	end
	return ("jump meshes %s | parts hidden %d | veg removed %d lifted %d"):format(table.concat(names, ","), hidden, removed, lifted)
end
