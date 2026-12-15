-- junction side roads (gravel stubs running off into the countryside): visual, road texture with ruts
return function(assetId)
	local ter = workspace.RRC_Polish.Terrain
	local old = ter:FindFirstChild("Stubs") if old then old:Destroy() end
	-- borrow the gravel road look from the revamp road meshes
	local src
	for _, d in ipairs(workspace.RRC_Polish:GetDescendants()) do
		if d:IsA("MeshPart") and d.Name:match("^Road") and d:FindFirstChildOfClass("SurfaceAppearance") then src = d break end
	end
	local root = game:GetObjects("rbxassetid://" .. assetId)[1]
	local parts, marks = {}, {}
	for _, d in ipairs(root:GetDescendants()) do if d:IsA("BasePart") then if d.Name:match("^Mark") then marks[d.Name:sub(1, 5)] = d else table.insert(parts, d) end end end
	local A, B, C = marks.MarkA.Position, marks.MarkB.Position, marks.MarkC.Position
	local sc = (B - A).Magnitude / 500 local ex, ez = (B - A).Unit, (C - A).Unit
	local F = CFrame.fromMatrix(A, ex, ez:Cross(ex), ez)
	local f = Instance.new("Folder") f.Name = "Stubs"
	for _, p in ipairs(parts) do
		local rel = F:Inverse() * p.CFrame p.CFrame = CFrame.new(rel.Position / sc) * (rel - rel.Position) p.Size = p.Size / sc
		p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
		for _, k in ipairs(p:GetChildren()) do k:Destroy() end
		if src then src:FindFirstChildOfClass("SurfaceAppearance"):Clone().Parent = p p.Material = src.Material else p.Material = Enum.Material.Pebble p.Color = Color3.fromRGB(150, 130, 100) end
		pcall(function() p.RenderFidelity = Enum.RenderFidelity.Precise end)
		p.Parent = f
	end
	f.Parent = ter
	return "stubs " .. #parts .. " (road look from " .. (src and src:GetFullName() or "none") .. ")"
end
