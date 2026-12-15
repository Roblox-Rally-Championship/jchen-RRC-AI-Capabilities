-- fill pinholes in the new collision along the road edge: sample 0.4–3 studs off every road-triangle edge,
-- where the ray finds neither road nor collision but the visual ground is there, add an invisible 1.4-stud plate
return function(triFolders)
	local ter = workspace.RRC_Polish.Terrain
	local pAll = RaycastParams.new() pAll.FilterType = Enum.RaycastFilterType.Include
	local inc = { ter.Collision } for _, f in ipairs(triFolders) do table.insert(inc, f) end
	pAll.FilterDescendantsInstances = inc
	local pv = RaycastParams.new() pv.FilterType = Enum.RaycastFilterType.Include pv.FilterDescendantsInstances = { ter.Ground }
	for _, g in ipairs(ter.Ground:GetChildren()) do g.CanQuery = true end
	local pf = ter.Collision:FindFirstChild("EdgePatches") or Instance.new("Folder", ter.Collision) pf.Name = "EdgePatches"
	local road = {}
	for _, f in ipairs(triFolders) do for _, p in ipairs(f:GetDescendants()) do
		if p:IsA("WedgePart") and p.Size.X <= 0.6 and p.Material ~= Enum.Material.Grass then table.insert(road, p) end end end
	local done = {}
	local rays, made = 0, 0
	for i, p in ipairs(road) do
		local cf, s = p.CFrame, p.Size
		local A = (cf * CFrame.new(0, -s.Y / 2, -s.Z / 2)).Position
		local B = (cf * CFrame.new(0, -s.Y / 2, s.Z / 2)).Position
		local Cc = (cf * CFrame.new(0, s.Y / 2, s.Z / 2)).Position
		local cen = (A + B + Cc) / 3
		for _, e in ipairs({ { A, B }, { B, Cc }, { Cc, A } }) do
			local a, b = e[1], e[2]
			local d = Vector3.new(b.X - a.X, 0, b.Z - a.Z)
			local L = d.Magnitude
			if L > 0.5 then
				local t = d.Unit
				local n = Vector3.new(-t.Z, 0, t.X)
				local mid = (a + b) / 2
				if n:Dot(Vector3.new(mid.X - cen.X, 0, mid.Z - cen.Z)) < 0 then n = -n end -- outward
				for u = 0.5, L - 0.5, 1 do
					for _, off in ipairs({ 0.4, 1.2, 2.2, 3.0 }) do
						local q = a + t * u + n * off
						local key = math.floor(q.X) .. "," .. math.floor(q.Z)
						if not done[key] then
							done[key] = true
							rays += 1
							local o = Vector3.new(q.X, q.Y + 30, q.Z)
							if not workspace:Raycast(o, Vector3.new(0, -70, 0), pAll) then
								local v = workspace:Raycast(o, Vector3.new(0, -70, 0), pv)
								if v then
									local nn = v.Normal
									local fx = (Vector3.xAxis - nn * nn.X).Unit
									local part = Instance.new("Part") part.Anchored = true part.CanTouch = false part.CastShadow = false
									part.Transparency = 1 part.Material = Enum.Material.Grass part.Locked = true part.Name = "EdgePatch"
									part.Size = Vector3.new(1.4, 1, 1.4)
									part.CFrame = CFrame.fromMatrix(v.Position - nn * 0.5, fx, nn)
									part.Parent = pf made += 1
								end
							end
						end
					end
				end
			end
		end
		if i % 60 == 0 then task.wait() end
	end
	for _, g in ipairs(ter.Ground:GetChildren()) do g.CanQuery = false end
	return string.format("edge patch: %d rays, %d patches", rays, made)
end
