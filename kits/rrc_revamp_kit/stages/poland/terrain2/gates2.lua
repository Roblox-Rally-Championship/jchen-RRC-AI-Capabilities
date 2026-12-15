-- final gates (independent seeds): collision above road (uniform over road area), holes + collision-vs-visual near and far
return function(triFolders, seed)
	local ter = workspace.RRC_Polish.Terrain
	local pG = RaycastParams.new() pG.FilterType = Enum.RaycastFilterType.Include pG.FilterDescendantsInstances = { ter.Collision }
	local pR = RaycastParams.new() pR.FilterType = Enum.RaycastFilterType.Include pR.FilterDescendantsInstances = triFolders
	local pv = RaycastParams.new() pv.FilterType = Enum.RaycastFilterType.Include pv.FilterDescendantsInstances = { ter.Ground }
	for _, g in ipairs(ter.Ground:GetChildren()) do g.CanQuery = true end
	local road, grass = {}, {}
	for _, f in ipairs(triFolders) do for _, p in ipairs(f:GetDescendants()) do
		if p:IsA("WedgePart") and p.Size.X <= 0.6 and p.Material ~= Enum.Material.Grass then table.insert(road, p) end end end
	local rng = Random.new(seed or 77)
	local function pt(p)
		local cf, s = p.CFrame, p.Size
		local u, v = rng:NextNumber(), rng:NextNumber() if u + v > 1 then u, v = 1 - u, 1 - v end
		local a = (cf * CFrame.new(0, -s.Y / 2, -s.Z / 2)).Position local b = (cf * CFrame.new(0, -s.Y / 2, s.Z / 2)).Position local c = (cf * CFrame.new(0, s.Y / 2, s.Z / 2)).Position
		return a + (b - a) * u + (c - a) * v, (b - a), (c - a)
	end
	local n, over, worst = 0, 0, 0
	for i = 1, 20000 do
		local q = pt(road[rng:NextInteger(1, #road)])
		local o = q + Vector3.new(0, 30, 0)
		local r = workspace:Raycast(o, Vector3.new(0, -70, 0), pR)
		if r and r.Instance.Material ~= Enum.Material.Grass then
			n += 1
			local g = workspace:Raycast(o, Vector3.new(0, -70, 0), pG)
			if g and g.Position.Y > r.Position.Y + 0.05 then over += 1 worst = math.max(worst, g.Position.Y - r.Position.Y) end
		end
		if i % 2000 == 0 then task.wait() end
	end
	-- near-road ground: points 0.5–14 studs off random road edges, and far ground: random visual-ground points
	local nN, sN, bN, hN = 0, 0, 0, 0
	for i = 1, 8000 do
		local p = road[rng:NextInteger(1, #road)]
		local q, e1 = pt(p)
		local dir = Vector3.new(e1.Z, 0, -e1.X).Unit * (rng:NextNumber() < 0.5 and -1 or 1)
		local x = q + dir * rng:NextNumber(0.5, 14)
		local o = Vector3.new(x.X, x.Y + 30, x.Z)
		local rr = workspace:Raycast(o, Vector3.new(0, -70, 0), pR)
		if not (rr and rr.Instance.Material ~= Enum.Material.Grass) then
			local v = workspace:Raycast(o, Vector3.new(0, -70, 0), pv)
			if v then
				nN += 1
				local g = workspace:Raycast(o, Vector3.new(0, -70, 0), pG)
				if not g then hN += 1 else local d = math.abs(g.Position.Y - v.Position.Y) sN += d if d > 0.5 then bN += 1 end end
			end
		end
		if i % 2000 == 0 then task.wait() end
	end
	local gp = ter.Ground:GetChildren()
	local nF, sF, bF, hF = 0, 0, 0, 0
	for i = 1, 8000 do
		local m = gp[rng:NextInteger(1, #gp)]
		local x = m.Position + Vector3.new(rng:NextNumber(-0.5, 0.5) * m.Size.X, 0, rng:NextNumber(-0.5, 0.5) * m.Size.Z)
		local o = Vector3.new(x.X, m.Position.Y + m.Size.Y / 2 + 10, x.Z)
		local v = workspace:Raycast(o, Vector3.new(0, -m.Size.Y - 40, 0), pv)
		if v then
			local rr = workspace:Raycast(o, Vector3.new(0, -m.Size.Y - 40, 0), pR)
			if not (rr and rr.Instance.Material ~= Enum.Material.Grass and rr.Position.Y > v.Position.Y - 0.5) then
				nF += 1
				local g = workspace:Raycast(o, Vector3.new(0, -m.Size.Y - 40, 0), pG)
				if not g then hF += 1 else local d = math.abs(g.Position.Y - v.Position.Y) sF += d if d > 0.5 then bF += 1 end end
			end
		end
		if i % 2000 == 0 then task.wait() end
	end
	for _, g in ipairs(ter.Ground:GetChildren()) do g.CanQuery = false end
	return string.format("above road: %d of %d (%.3f%%), worst %.2f\nnear road (0.5-14): %d pts, holes %d, mean |col-vis| %.3f, >0.5: %.1f%%\nwhole new ground: %d pts, holes %d, mean |col-vis| %.3f, >0.5: %.1f%%",
		over, n, over / math.max(n, 1) * 100, worst, nN, hN, sN / math.max(1, nN - hN), bN / math.max(1, nN) * 100, nF, hF, sF / math.max(1, nF - hF), bF / math.max(1, nF) * 100)
end
