-- collision vs VISIBLE ground, using vis_samples.txt (x,y,z,d,nx,ny,nz from the TIN). patch=true adds an invisible
-- plate (1.4 studs, smaller near the gravel so it never reaches it) at the visible surface for every hole sample >= 0.15 from the gravel.
return function(fsdir, patch, extra)
	local HS = game:GetService("HttpService")
	local ter = workspace.RRC_Polish.Terrain
	local pG = RaycastParams.new() pG.FilterType = Enum.RaycastFilterType.Include local inc = { ter.Collision } for _, f in ipairs(extra or {}) do table.insert(inc, f) end
	pG.FilterDescendantsInstances = inc  -- full terrain: the hidden old wedges are the collision beyond the band
	local txt = HS:GetAsync(fsdir .. "vis_samples.txt")
	local pf = ter.Collision:FindFirstChild("HolePatches") or Instance.new("Folder", ter.Collision) pf.Name = "HolePatches"
	local st = { near = { n = 0, h = 0, s = 0, b = 0, up = 0 }, far = { n = 0, h = 0, s = 0, b = 0, up = 0 } }
	local made, i = 0, 0
	for line in txt:gmatch("[^\n]+") do
		i += 1
		local v = {} for x in line:gmatch("[^,]+") do v[#v + 1] = tonumber(x) end
		local P = Vector3.new(v[1], v[2], v[3])
		local k = v[4] < 14 and st.near or st.far
		k.n += 1
		local r = workspace:Raycast(P + Vector3.new(0, 6, 0), Vector3.new(0, -12, 0), pG)
		if not r then
			k.h += 1
			if patch and v[4] >= 0.15 then
				local nn = Vector3.new(v[5], v[6], v[7]).Unit
				local fx = (Vector3.xAxis - nn * nn.X).Unit
				local part = Instance.new("Part") part.Anchored = true part.CanTouch = false part.CastShadow = false
				part.Transparency = 1 part.Material = Enum.Material.Grass part.Locked = true part.Name = "HolePatch"
				local w = math.min(1.4, 1.4 * (v[4] - 0.05)) -- corner stays off the gravel
				part.Size = Vector3.new(w, 1, w)
				part.CFrame = CFrame.fromMatrix(P - nn * 0.5, fx, nn)
				part.Parent = pf made += 1
			end
		else
			local d = r.Position.Y - P.Y
			k.s += math.abs(d) if math.abs(d) > 0.5 then k.b += 1 end if d > 0.5 then k.up += 1 end
		end
		if i % 3000 == 0 then task.wait() end
	end
	local function f(k, name) return string.format("%s: %d pts, holes %d, mean |col-vis| %.3f, >0.5 off %.1f%% (collision above visible %.1f%%)", name, k.n, k.h, k.s / math.max(1, k.n - k.h), k.b / math.max(1, k.n) * 100, k.up / math.max(1, k.n) * 100) end
	return f(st.near, "near road d<14") .. "\n" .. f(st.far, "beyond 14") .. (patch and ("\npatches " .. made) or "")
end
