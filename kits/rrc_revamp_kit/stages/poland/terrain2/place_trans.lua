-- gravel/paving transition strips, same SurfaceAppearance as the road-edge blend
return function(assetId)
	local ter = workspace.RRC_Polish.Terrain
	local old = ter:FindFirstChild("Transitions") if old then old:Destroy() end
	local sa for _, p in ipairs(ter.Blend:GetChildren()) do sa = p:FindFirstChildOfClass("SurfaceAppearance") if sa then break end end
	local root = game:GetObjects("rbxassetid://" .. assetId)[1]
	local parts, marks = {}, {}
	for _, d in ipairs(root:GetDescendants()) do if d:IsA("BasePart") then if d.Name:match("^Mark") then marks[d.Name:sub(1, 5)] = d else table.insert(parts, d) end end end
	local A, B, C = marks.MarkA.Position, marks.MarkB.Position, marks.MarkC.Position
	local sc = (B - A).Magnitude / 500 local ex, ez = (B - A).Unit, (C - A).Unit
	local F = CFrame.fromMatrix(A, ex, ez:Cross(ex), ez)
	local f = Instance.new("Folder") f.Name = "Transitions"
	for _, p in ipairs(parts) do
		local rel = F:Inverse() * p.CFrame p.CFrame = CFrame.new(rel.Position / sc) * (rel - rel.Position) p.Size = p.Size / sc
		p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
		p.Material = Enum.Material.Pebble p.Color = Color3.new(1, 1, 1) p.RenderFidelity = Enum.RenderFidelity.Precise
		for _, k in ipairs(p:GetChildren()) do k:Destroy() end
		sa:Clone().Parent = p p.Parent = f
	end
	f.Parent = ter
	return "transition meshes " .. #parts
end
