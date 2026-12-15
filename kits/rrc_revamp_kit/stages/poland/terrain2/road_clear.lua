-- keep new collision from standing above the road: dense samples over road triangles; an EdgePatch that sits
-- above the road is deleted, a GroundPlate is lowered by the overlap (+0.02), max 0.8 (else reported)
return function(triFolders, N)
	local ter = workspace.RRC_Polish.Terrain
	local pG = RaycastParams.new() pG.FilterType = Enum.RaycastFilterType.Include pG.FilterDescendantsInstances = { ter.Collision }
	local pR = RaycastParams.new() pR.FilterType = Enum.RaycastFilterType.Include pR.FilterDescendantsInstances = triFolders
	local road = {}
	for _, f in ipairs(triFolders) do for _, p in ipairs(f:GetDescendants()) do
		if p:IsA("WedgePart") and p.Size.X <= 0.6 and p.Material ~= Enum.Material.Grass then table.insert(road, p) end end end
	-- area weights
	local cum, tot = {}, 0
	for i, p in ipairs(road) do tot += p.Size.Y * p.Size.Z / 2 cum[i] = tot end
	local rng = Random.new(21)
	local lower, deleted, big, n = {}, 0, 0, 0
	local function pick()
		local x = rng:NextNumber() * tot local lo, hi = 1, #cum
		while lo < hi do local m = (lo + hi) // 2 if cum[m] < x then lo = m + 1 else hi = m end end
		return road[lo]
	end
	for pass = 1, 2 do
		for i = 1, N do
			local p = pick()
			local cf, s = p.CFrame, p.Size
			local u, v = rng:NextNumber(), rng:NextNumber() if u + v > 1 then u, v = 1 - u, 1 - v end
			local a = (cf * CFrame.new(0, -s.Y / 2, -s.Z / 2)).Position local b = (cf * CFrame.new(0, -s.Y / 2, s.Z / 2)).Position local c = (cf * CFrame.new(0, s.Y / 2, s.Z / 2)).Position
			local q = a + (b - a) * u + (c - a) * v
			local o = q + Vector3.new(0, 30, 0)
			local r = workspace:Raycast(o, Vector3.new(0, -70, 0), pR)
			if r and r.Instance.Material ~= Enum.Material.Grass then
				n += 1
				local g = workspace:Raycast(o, Vector3.new(0, -70, 0), pG)
				if g and g.Position.Y > r.Position.Y + 0.05 then
					local d = g.Position.Y - r.Position.Y
					if g.Instance.Name == "EdgePatch" or g.Instance.Name == "HolePatch" then g.Instance:Destroy() deleted += 1
					elseif g.Instance.Name == "GroundPlate" then
						local cur = lower[g.Instance] or 0
						if d + 0.02 <= 0.8 then lower[g.Instance] = math.max(cur, d + 0.02) else big += 1 end
					else big += 1 end
				end
			end
			if i % 3000 == 0 then task.wait() end
		end
		local k = 0
		for pl, d in pairs(lower) do pl.CFrame = pl.CFrame - Vector3.new(0, d, 0) k += 1 end
		lower = {}
		if pass == 1 then workspace:SetAttribute("RRC_RoadClear1", "plates lowered " .. k) end
	end
	return string.format("road samples %d, patches deleted %d, unfixable %d, %s", n, deleted, big, tostring(workspace:GetAttribute("RRC_RoadClear1")))
end
