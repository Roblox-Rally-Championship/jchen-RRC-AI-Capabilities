-- road-edge seam skirt: opaque strip from just under the road edge out to where the ground starts (closes slots and holes)
return function(assetId)
	local ter = workspace.RRC_Polish.Terrain
	local old = ter:FindFirstChild("Seam") if old then old:Destroy() end
	local gsa
	for _, p in ipairs(ter.Ground:GetChildren()) do gsa = p:FindFirstChildOfClass("SurfaceAppearance") if gsa then break end end
	local root = game:GetObjects("rbxassetid://" .. assetId)[1]
	local parts, marks = {}, {}
	for _, d in ipairs(root:GetDescendants()) do if d:IsA("BasePart") then if d.Name:match("^Mark") then marks[d.Name:sub(1, 5)] = d else table.insert(parts, d) end end end
	local A, B, C = marks.MarkA.Position, marks.MarkB.Position, marks.MarkC.Position
	local sc = (B - A).Magnitude / 500 local ex, ez = (B - A).Unit, (C - A).Unit
	local F = CFrame.fromMatrix(A, ex, ez:Cross(ex), ez)
	local f = Instance.new("Folder") f.Name = "Seam"
	for i, p in ipairs(parts) do
		local rel = F:Inverse() * p.CFrame p.CFrame = CFrame.new(rel.Position / sc) * (rel - rel.Position) p.Size = p.Size / sc
		p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
		p.Material = Enum.Material.Grass p.Color = Color3.new(1, 1, 1)
		for _, k in ipairs(p:GetChildren()) do k:Destroy() end
		gsa:Clone().Parent = p p.Parent = f
		if i % 50 == 0 then task.wait() end
	end
	f.Parent = ter
	return "seam skirt meshes: " .. #parts .. " (scale " .. string.format("%.4f", sc) .. ")"
end
