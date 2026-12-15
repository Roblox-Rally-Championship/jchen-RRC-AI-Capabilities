
-- SR_Kit part 3: rule-based dressing from the hitbox ground (walls on the uphill side, rails on drops and bridges, card vegetation, tree hitboxes).
return function(K)
	-- zones.json: what the onboard, Street View and satellite showed per stretch of real chain metres (veg, wall and rail per side). Where a key is missing the terrain rule decides.
	local zones
	function K.zone(ch)
		if not zones then local ok, src = pcall(K.get, K.stage .. "/zones.json"); zones = ok and game:GetService("HttpService"):JSONDecode(src) or {} end
		-- base zones first, then per-corner overlays ("ov") from the comparison override key by key
		local out, hit = {}, false
		for _, z in ipairs(zones) do if not z.ov and ch >= z.a and ch < z.b then for k, v in pairs(z) do out[k] = v end; hit = true; break end end
		for _, z in ipairs(zones) do if z.ov and ch >= z.a and ch < z.b then for k, v in pairs(z) do if k ~= "a" and k ~= "b" and k ~= "ov" then out[k] = v end end end end
		return out
	end
	local function params() local _, hb = K.root(); local gp = RaycastParams.new(); gp.FilterType = Enum.RaycastFilterType.Include; gp.FilterDescendantsInstances = { hb.Road, hb.Ground }; return gp end
	local function gyf() local gp = params(); return function(p) local h = workspace:Raycast(Vector3.new(p.X, p.Y + 500, p.Z), Vector3.new(0, -1100, 0), gp); return h and h.Position.Y end end
	local hash
	local function nearOther(p, i, pad)
		local R = K.route()
		if not hash then hash = {}; for m = 1, #R, 2 do local k = math.floor(R[m][1] / 64) .. "," .. math.floor(R[m][3] / 64); hash[k] = hash[k] or {}; table.insert(hash[k], m) end end
		local cx, cz = math.floor(p.X / 64), math.floor(p.Z / 64)
		for dx = -1, 1 do for dz = -1, 1 do local l = hash[(cx + dx) .. "," .. (cz + dz)]; if l then for _, m in ipairs(l) do
			if math.abs(m - i) > 40 then local dxx, dzz = R[m][1] - p.X, R[m][3] - p.Z; if dxx * dxx + dzz * dzz < (R[m][4] / 2 + pad) ^ 2 then return true end end
		end end end end
		return false
	end
	-- side profile: ground height relative to the road at 9 and 16 studs outside each edge, every second route point
	function K.profile()
		if K.prof then return K.prof end
		local R = K.route(); local gy = gyf(); local prof = { [-1] = {}, [1] = {} }
		for i = 1, #R, 2 do
			local c, r, hw = K.P(i), K.Rt(i), R[i][4] / 2
			for _, s in ipairs({ -1, 1 }) do
				local a, b, c3 = gy(c + r * (s * (hw + 9))), gy(c + r * (s * (hw + 16))), gy(c + r * (s * (hw + 40)))
				prof[s][i] = { (a or c.Y) - c.Y, (b or c.Y) - c.Y, (c3 or c.Y) - c.Y }
			end
			if i % 801 == 0 then task.wait() end
		end
		K.prof = prof; return prof
	end
	local function runs(flag, n, minLen, gap)   -- flag[i] for odd i; returns list of {a, b}
		local idx = {}; for i = 1, n, 2 do idx[#idx + 1] = i end
		local f = {}; for k, i in ipairs(idx) do f[k] = flag[i] and true or false end
		local k = 1
		while k <= #f do if not f[k] then local j = k; while j <= #f and not f[j] do j += 1 end; if k > 1 and j <= #f and j - k <= gap then for t = k, j - 1 do f[t] = true end end; k = j else k += 1 end end
		local out = {}; k = 1
		while k <= #f do if f[k] then local j = k; while j < #f and f[j + 1] do j += 1 end; if j - k + 1 >= minLen then out[#out + 1] = { idx[k], idx[j] } end; k = j + 1 else k += 1 end end
		return out
	end
	function K.walls()
		local R = K.route(); local prof = K.profile(); local f = K.folder("RetainingWalls", true); local n, total = 0, 0
		K.wallFlag = { [-1] = {}, [1] = {} }
		for _, s in ipairs({ -1, 1 }) do
			local flag = {}
			for i = 1, #R, 2 do
				local z = K.zone(R[i][7]); local mode = (s == -1) and z.wl or z.wr
				if mode == "none" then flag[i] = false elseif mode == "parapet" then flag[i] = true elseif mode == "tall" or mode == "low" or mode == "rock" or mode == "rocklow" then flag[i] = prof[s][i][3] > -4 else flag[i] = prof[s][i][1] > 0.6 end
			end
			for _, run in ipairs(runs(flag, #R, 6, 2)) do
				local m = Instance.new("Model"); m.Name = string.format("Wall_%s_%dm", s == 1 and "R" or "L", R[run[1]][7])
				for i = run[1], run[2] - 2, 2 do
					local j = i + 2; K.wallFlag[s][i] = true; K.wallFlag[s][j] = true
					local pa = K.P(i) + K.Rt(i) * (s * (R[i][4] / 2 + 3.2)); local pb = K.P(j) + K.Rt(j) * (s * (R[j][4] / 2 + 3.2))
					local zz = K.zone(R[i][7]); local md = (s == -1) and zz.wl or zz.wr
					local H = math.clamp(math.max(prof[s][i][1], prof[s][j][1]) + 0.9, 2.2, 8)
					local rock = md == "rock" or md == "rocklow"
					if md == "tall" then H = math.max(H, 10 + 2.5 * math.noise(i * 0.045, s * 3.1)) elseif md == "low" then H = math.clamp(H, 2.4, 3.6)
					elseif md == "rock" then H = math.max(H, 13 + 5 * math.noise(i * 0.07, s * 1.7)) elseif md == "rocklow" then H = math.max(H, 5 + 2.5 * math.noise(i * 0.09, s * 2.3))
					elseif md == "parapet" then H = 1.6 end
					-- taper the ends of a run
					local e = math.min(i - run[1], run[2] - j) / 2; if e < 3 then H = math.max(1.4, H * (0.45 + 0.18 * e)) end
					local mid = (pa + pb) / 2; local L = (pb - pa).Magnitude
					local p = Instance.new("Part"); p.Size = Vector3.new(1.7, H + 2.5, L + 0.5); p.Anchored = true; p.Material = Enum.Material.Cobblestone; p.MaterialVariant = "SRX_LigurianWall"; local wk = 0.92 + 0.07 * math.noise(mid.X / 160, mid.Z / 160); p.Color = Color3.fromRGB(232 * wk, 226 * wk, 212 * wk)
					if rock then p.Size = Vector3.new(4.5 + 2.5 * math.abs(math.noise(i * 0.11, s)), H + 2.5 + 3 * math.abs(math.noise(i * 0.31, s)), L + 1.2); p.Material = Enum.Material.Rock; local rv = { "SRX_Rock", "SRX_Rock1", "SRX_Rock2", "SRX_Rock3" }; p.MaterialVariant = rv[1 + (i // 2) % 4]; local v = 0.82 + 0.23 * math.abs(math.noise(i * 0.21, 7)); p.Color = Color3.fromRGB(200 * v, 190 * v, 172 * v)
					elseif md == "parapet" then p.Size = Vector3.new(1.2, H + 2.5, L + 0.5); p.Material = Enum.Material.Concrete; p.MaterialVariant = "SRX_Kerb"; p.Color = Color3.fromRGB(196, 192, 182)
					elseif md == "low" and (i // 60) % 3 == 1 then p.Material = Enum.Material.Ground; p.MaterialVariant = ""; p.Color = Color3.fromRGB(104, 92, 66) end
					p.CFrame = CFrame.lookAt(mid + Vector3.new(0, (H + 2.5) / 2 - 2.5, 0), pb + Vector3.new(0, (H + 2.5) / 2 - 2.5 + (mid.Y - pb.Y), 0)); p.Name = "WallSeg"
					if rock then
						p.CFrame = p.CFrame * CFrame.new(s * (p.Size.X / 2 - 0.8), 0, 0) * CFrame.Angles(math.rad(10 * math.noise(i * 0.37, 1)), math.rad(8 * math.noise(i * 0.29, 2)), -s * math.rad(9 + 9 * math.noise(i * 0.08, 3)))
						-- jagged ledges on the face
						for k = 1, 2 do local q = p:Clone(); q.Name = "RockLedge"; q.CanCollide = false; q.Size = Vector3.new(p.Size.X * 0.6, p.Size.Y * (0.25 + 0.2 * k), L * 0.7); q.Color = p.Color:Lerp(Color3.fromRGB(95, 90, 78), 0.3 * k)
							q.CFrame = p.CFrame * CFrame.new(-s * 0.9, (k - 1.5) * p.Size.Y * 0.35, (k - 1.5) * L * 0.2) * CFrame.Angles(math.rad(14 * math.noise(i, k)), math.rad(20 * math.noise(k, i * 0.1)), math.rad(12 * math.noise(i * 0.2, k * 3))); q.Parent = m end
					end
					p.Parent = m; n += 1; total += L
				end
				m.Parent = f
			end
			task.wait()
		end
		return string.format("walls: %d segments, %.0f studs (tall and low stretches from zones.json; elsewhere rule: ground more than 0.6 stud above the road at 9 studs out)", n, total)
	end
	function K.rails(bridgeCh)
		local R = K.route(); local prof = K.profile(); local f = K.folder("Guardrails", true); local n, total = 0, 0
		local okb, beamT = pcall(function() return game:GetService("InsertService"):CreateMeshPartAsync("rbxassetid://78975633659542", Enum.CollisionFidelity.Box, Enum.RenderFidelity.Automatic) end)
		K.railFlag = { [-1] = {}, [1] = {} }
		for _, s in ipairs({ -1, 1 }) do
			local flag = {}
			for i = 1, #R, 2 do
				local onBridge = false; for _, ch in ipairs(bridgeCh or {}) do if math.abs(R[i][7] - ch) < 11 then onBridge = true end end
				local z = K.zone(R[i][7]); local rm = z[s == -1 and "rl" or "rr"]; local nowall = not (K.wallFlag and K.wallFlag[s][i])
				if rm == true then flag[i] = nowall elseif rm == false then flag[i] = onBridge else flag[i] = onBridge or (prof[s][i][3] < -5 and nowall) end
			end
			for _, run in ipairs(runs(flag, #R, 5, 3)) do
				local m = Instance.new("Model"); m.Name = string.format("Rail_%s_%dm", s == 1 and "R" or "L", R[run[1]][7])
				for i = run[1], run[2] - 2, 2 do
					local j = i + 2; K.railFlag[s][i] = true; K.railFlag[s][j] = true
					local pa = K.P(i) + K.Rt(i) * (s * (R[i][4] / 2 + 2.0)); local pb = K.P(j) + K.Rt(j) * (s * (R[j][4] / 2 + 2.0))
					local mid = (pa + pb) / 2; local L = (pb - pa).Magnitude; local look = CFrame.lookAt(mid, pb)
					local beam = okb and beamT:Clone() or Instance.new("Part"); beam.Name = "WBeam"; beam.Size = Vector3.new(0.36, 1.1, L + 0.15); beam.Anchored = true; beam.CanCollide = false; beam.Material = Enum.Material.Metal; beam.Color = Color3.fromRGB(168, 173, 178)
					beam.CFrame = (look + Vector3.new(0, 2.05, 0)) * (s == -1 and CFrame.Angles(0, math.pi, 0) or CFrame.new()); beam.Parent = m
					local post = Instance.new("Part"); post.Name = "Post"; post.Size = Vector3.new(0.35, 2.9, 0.5); post.Anchored = true; post.CanCollide = false; post.Material = Enum.Material.Metal; post.Color = Color3.fromRGB(142, 147, 153)
					post.CFrame = (CFrame.lookAt(pa, pb) + Vector3.new(0, 1.15, 0)) * CFrame.new(s * 0.3, 0, 0); post.Parent = m
					local base = Instance.new("Part"); base.Name = "Base"; base.Size = Vector3.new(1.5, 1.6, L + 0.3); base.Anchored = true; base.CanCollide = false; base.Material = Enum.Material.Concrete; base.MaterialVariant = "SRX_Kerb"; base.Color = Color3.fromRGB(205, 201, 192)
					base.CFrame = (look + Vector3.new(0, -0.62, 0)) * CFrame.new(s * 0.35, 0, 0); base.Parent = m
					local hit = Instance.new("Part"); hit.Name = "RailHit"; hit.Size = Vector3.new(0.8, 3.6, L + 0.3); hit.Anchored = true; hit.Transparency = 1; hit.CanCollide = true; hit.CastShadow = false; hit.CFrame = look + Vector3.new(0, 1.4, 0); hit.Parent = m
					n += 1; total += L
				end
				m.Parent = f
			end
			task.wait()
		end
		return string.format("rails: %d segments, %.0f studs (stretches from zones.json; elsewhere rule: ground more than 5 studs below the road at 40 studs out, and both sides of mapped bridges); beam mesh %s", n, total, tostring(okb))
	end
	local CARD = "rbxassetid://133803184069167"; local ROUGH = "rbxassetid://85902672635125"
	local function tmpl(colormap)
		local mp = game:GetService("InsertService"):CreateMeshPartAsync(CARD, Enum.CollisionFidelity.Box, Enum.RenderFidelity.Automatic)
		mp.DoubleSided = true; mp.Anchored = true; mp.CanCollide = false; mp.CanQuery = false; mp.CanTouch = false; mp.Material = Enum.Material.Plastic
		local sa = Instance.new("SurfaceAppearance"); sa.ColorMap = "rbxassetid://" .. colormap; sa.RoughnessMap = ROUGH; sa.AlphaMode = Enum.AlphaMode.Transparency; sa.Parent = mp
		return mp
	end
	-- cfg: trees = { {map=, tint=Color3, w={lo,hi}, ratio={lo,hi}} ... }, bushes = same, rows = { {off=, sp=, kind="bush"|"tree", scale=} }
	function K.veg(cfg)
		local R = K.route(); local _, hb = K.root()
		workspace:SetAttribute("SR_job", "veg start")
		task.spawn(function()
			local ok, err = pcall(function()
				K.profile(); local gy = gyf(); local rng = Random.new(cfg.seed or 7)
				local T = { tree = {}, bush = {} }
				for kind, list in pairs({ tree = cfg.trees, bush = cfg.bushes }) do for _, t in ipairs(list) do T[kind][#T[kind] + 1] = { m = tmpl(t.map), t = t } end end
				if cfg.pine then T.pine = { m = tmpl(cfg.pine.map), t = cfg.pine } end
				local vf = K.folder("VegCards", true); hb.Trees:ClearAllChildren()
				local s = K.sAlong(); local count = { tree = 0, bush = 0, hit = 0, skipped = 0 }
				local chunk = Instance.new("Folder"); chunk.Name = "Chunk"; local hchunk = Instance.new("Model"); hchunk.Name = "c"; local inChunk = 0
				for _, row in ipairs(cfg.rows) do
					for _, side in ipairs({ -1, 1 }) do
						local nextS = rng:NextNumber(0, row.sp); local i = 1
						while i <= #R do
							if s[i] >= nextS then
								nextS = s[i] + row.sp * rng:NextNumber(0.65, 1.35)
								local io = i - (i + 1) % 2  -- odd index for flags
								local off = row.off * rng:NextNumber(0.8, 1.25)
								local wallHere = K.wallFlag and K.wallFlag[side][io]; local railHere = K.railFlag and K.railFlag[side][io]
								if wallHere and off < 8 then off = 8 + rng:NextNumber(0, 3) end
								if railHere and off < 5 then off = 5 + rng:NextNumber(0, 2) end
								local p = K.P(i) + K.Rt(i) * (side * (R[i][4] / 2 + off)) + K.Fw(i) * rng:NextNumber(-3, 3)
								local y = gy(p)
								local blocked = false
								local zv = K.zone(R[i][7]).veg
								if zv == "open" and row.kind == "tree" and rng:NextNumber() > 0.08 then blocked = true end
								if zv == "village" and off < 26 then blocked = true end
								if not blocked and K.sideBlock(p, row.kind == "tree" and 7 or 3) then blocked = true end
								if K.houseList then for _, hsx in ipairs(K.houseList) do local dxh, dzh = hsx[1] - p.X, hsx[2] - p.Z; if dxh * dxh + dzh * dzh < hsx[3] * hsx[3] then blocked = true; break end end end
								if cfg.skip and R[i][7] >= cfg.skip[1] and R[i][7] <= cfg.skip[2] and off < cfg.skip[3] then blocked = true end
								if y and not blocked and not nearOther(p, i, row.kind == "tree" and 9 or 4) then
									local pick = T[row.kind][rng:NextInteger(1, #T[row.kind])]; local t = pick.t
									local isPine = zv == "pines" and row.kind == "tree" and K.pineFoliage ~= nil and rng:NextNumber() < 0.85
									local w = rng:NextNumber(t.w[1], t.w[2]) * (row.scale or 1); local h = w * rng:NextNumber(t.ratio[1], t.ratio[2])
									local c = pick.m:Clone(); c.Size = Vector3.new(w, h, w); local v = rng:NextNumber(0.88, 1.08)
									c.Color = Color3.new(math.min(1, t.tint.R * v), math.min(1, t.tint.G * v), math.min(1, t.tint.B * v)); c.CastShadow = row.kind == "tree"
									c.CFrame = CFrame.new(p.X, y + h / 2 - (row.kind == "tree" and 1.0 or 0.4), p.Z) * CFrame.Angles(0, rng:NextNumber(0, math.pi), 0); c.Name = row.kind == "tree" and "Tree" or "Bush"
									if isPine then
										-- conifer: solid low-poly foliage mesh plus a trunk, taller and narrower than the cards
										c:Destroy(); h = w * rng:NextNumber(1.6, 2.1); local fw = w * 0.55
										c = K.pineFoliage:Clone(); c.Size = Vector3.new(fw, h * 0.84, fw); c.CFrame = CFrame.new(p.X, y + h * 0.16 + h * 0.42, p.Z) * CFrame.Angles(0, rng:NextNumber(0, math.pi), 0)
										c.Material = Enum.Material.Grass; c.MaterialVariant = ""; local gv = rng:NextNumber(0.85, 1.1); c.Color = Color3.fromRGB(54 * gv, 78 * gv, 50 * gv); c.Name = "Tree"; c.CastShadow = true
										local tk = Instance.new("Part"); tk.Name = "PineTrunk"; tk.Anchored = true; tk.CanCollide = false; tk.CanQuery = false; tk.Shape = Enum.PartType.Cylinder; tk.Material = Enum.Material.Wood; tk.Color = Color3.fromRGB(92, 70, 52)
										tk.Size = Vector3.new(h * 0.5, math.max(0.9, w * 0.031), math.max(0.9, w * 0.031)); tk.CFrame = CFrame.new(p.X, y + h * 0.25 - 0.5, p.Z) * CFrame.Angles(0, 0, math.pi / 2); tk.Parent = chunk
										w = fw * 1.4
									end
									c.Parent = chunk
									count[row.kind] += 1; inChunk += 1
									if row.kind == "tree" and off <= 130 then
										local tr = Instance.new("Part"); tr.Shape = Enum.PartType.Cylinder; tr.Size = Vector3.new(h * 0.55, 2.4, 2.4); tr.CFrame = CFrame.new(p.X, y + h * 0.275, p.Z) * CFrame.Angles(0, 0, math.pi / 2)
										local cr = Instance.new("Part"); cr.Shape = Enum.PartType.Cylinder; cr.Size = Vector3.new(h * 0.42, w * 0.5, w * 0.5); cr.CFrame = CFrame.new(p.X, y + h * 0.74, p.Z) * CFrame.Angles(0, 0, math.pi / 2)
										for _, q in ipairs({ tr, cr }) do q.Anchored = true; q.Transparency = 1; q.CastShadow = false; q.CanCollide = true; q.Name = q == tr and "Trunk" or "Crown"; q.Parent = hchunk end
										count.hit += 2
									end
									if inChunk >= 350 then chunk.Parent = vf; hchunk.Parent = hb.Trees; chunk = Instance.new("Folder"); chunk.Name = "Chunk"; hchunk = Instance.new("Model"); hchunk.Name = "c"; inChunk = 0; workspace:SetAttribute("SR_job", "veg " .. (count.tree + count.bush)); task.wait() end
								else count.skipped += 1 end
							end
							i += 1
						end
					end
				end
				chunk.Parent = vf; hchunk.Parent = hb.Trees
				workspace:SetAttribute("SR_job", string.format("DONE veg: trees %d, bushes %d, tree hitbox parts %d, skipped %d", count.tree, count.bush, count.hit, count.skipped))
			end)
			if not ok then workspace:SetAttribute("SR_job", "ERR veg " .. tostring(err)) end
		end)
		return "spawned"
	end
	function K.vegCheck()
		local vf = K.folder("VegCards"); local gy = gyf(); local R = K.route(); local onRoad, floating, n = 0, 0, 0
		local _, hb = K.root(); local rp = RaycastParams.new(); rp.FilterType = Enum.RaycastFilterType.Include; rp.FilterDescendantsInstances = { hb.Road }
		for _, c in ipairs(vf:GetDescendants()) do if c:IsA("MeshPart") then
			n += 1; local p = c.Position; local y = gy(p); local bottom = p.Y - c.Size.Y / 2
			if not y or math.abs(bottom - y) > 2.2 then floating += 1 end
			if workspace:Raycast(Vector3.new(p.X, p.Y + 300, p.Z), Vector3.new(0, -700, 0), rp) then onRoad += 1 end
			if n % 2000 == 0 then task.wait() end
		end end
		return string.format("plants %d: not seated within 2.2 studs %d, standing on the road ribbon %d", n, floating, onRoad)
	end
	-- side roads (side.json, studs in mesh plan coords: x, y -> world X, -Z)
	local sideHash
	function K.sideBlock(p, pad)
		if sideHash == nil then
			sideHash = false; local ok, src = pcall(K.get, K.stage .. "/side.json")
			if ok then sideHash = {}; for _, sd in ipairs(game:GetService("HttpService"):JSONDecode(src)) do for _, q in ipairs(sd.xy) do local k = math.floor(q[1] / 32) .. "," .. math.floor(-q[2] / 32); sideHash[k] = sideHash[k] or {}; table.insert(sideHash[k], { q[1], -q[2], sd.w / 2 }) end end end
		end
		if not sideHash then return false end
		local cx, cz = math.floor(p.X / 32), math.floor(p.Z / 32)
		for dx = -1, 1 do for dz = -1, 1 do local l = sideHash[(cx + dx) .. "," .. (cz + dz)]; if l then for _, q in ipairs(l) do
			local a, b = q[1] - p.X, q[2] - p.Z; if a * a + b * b < (q[3] + pad) ^ 2 then return true end
		end end end end
		return false
	end
	-- road lines (lines.txt: x1,y1,z1,x2,y2,z2,width per segment)
	function K.lines()
		local f = K.folder("RoadLines", true); local ok, src = pcall(K.get, K.stage .. "/lines.txt"); local n = 0
		if not ok or #src < 5 then return "lines: none for this stage" end
		local chunk = Instance.new("Folder"); chunk.Name = "c"
		for l in src:gmatch("[^\n]+") do
			local v = {}; for x in l:gmatch("[^,]+") do v[#v + 1] = tonumber(x) end
			local a, b = Vector3.new(v[1], v[2], v[3]), Vector3.new(v[4], v[5], v[6]); local L = (b - a).Magnitude
			if L > 0.2 then
				local p = Instance.new("Part"); p.Name = "Line"; p.Anchored = true; p.CanCollide = false; p.CanQuery = false; p.CanTouch = false; p.CastShadow = false
				p.Material = Enum.Material.SmoothPlastic; p.Color = Color3.fromRGB(226, 224, 214); p.Transparency = 0.12; p.Size = Vector3.new(v[7], 0.05, L + 0.05); p.CFrame = CFrame.lookAt((a + b) / 2, b); p.Parent = chunk; n += 1
				if n % 600 == 0 then chunk.Parent = f; chunk = Instance.new("Folder"); chunk.Name = "c"; task.wait() end
			end
		end
		chunk.Parent = f
		return string.format("lines: %d strips", n)
	end
	-- features.json: chevron, kmpost, sign (point, side s); delin, poles, fence (runs a..b, side s)
	function K.features()
		local R = K.route(); local f = K.folder("RoadsideFeatures", true); local gy = gyf(); local n = 0
		local ok, src = pcall(K.get, K.stage .. "/features.json"); if not ok then return "features: none" end
		local list = game:GetService("HttpService"):JSONDecode(src)
		local function at(ch) local best, bi = 1e9, 1; for i = 1, #R, 2 do local d = math.abs(R[i][7] - ch); if d < best then best, bi = d, i end end; return bi end
		local function part(par, sz, cf, mat, col, name) local p = Instance.new("Part"); p.Anchored = true; p.CanCollide = false; p.Size = sz; p.CFrame = cf; p.Material = mat; p.Color = col; p.Name = name or "P"; p.Parent = par; return p end
		local function edge(i, s, out) local p = K.P(i) + K.Rt(i) * (s * (R[i][4] / 2 + out)); local y = gy(p) or p.Y; return Vector3.new(p.X, y, p.Z) end
		local function label(par, text, face)
			local sg = Instance.new("SurfaceGui"); sg.Face = face; sg.PixelsPerStud = 40; sg.Parent = par
			local t = Instance.new("TextLabel"); t.Size = UDim2.fromScale(1, 1); t.BackgroundTransparency = 1; t.Text = text:gsub("\\n", "\n"); t.TextScaled = true; t.Font = Enum.Font.GothamBold; t.TextColor3 = Color3.new(1, 1, 1); t.Parent = sg
		end
		for _, ft in ipairs(list) do
			local m = Instance.new("Model"); m.Name = ft.t .. "_" .. tostring(ft.ch or ft.a)
			if ft.ch then
				local i = at(ft.ch); local s = ft.s or 1; local base = edge(i, s, ft.t == "kmpost" and 2.2 or 3.0); local face = CFrame.lookAt(base, base - K.Fw(i))
				if ft.t == "chevron" then
					for k = -1, 1 do local b = edge(math.clamp(i + k * 6, 1, #R), s, 3.0); part(m, Vector3.new(0.25, 4.2, 0.25), CFrame.new(b + Vector3.new(0, 2.1, 0)), Enum.Material.Metal, Color3.fromRGB(150, 150, 150), "Pole")
						local bd = part(m, Vector3.new(2.6, 2.6, 0.12), CFrame.lookAt(b + Vector3.new(0, 4.6, 0), b + Vector3.new(0, 4.6, 0) - K.Fw(i)), Enum.Material.SmoothPlastic, Color3.fromRGB(200, 30, 30), "Board")
						label(bd, s == 1 and "<" or ">", Enum.NormalId.Front) end
				elseif ft.t == "kmpost" then
					local c = part(m, Vector3.new(1.1, 2.6, 0.5), face + Vector3.new(0, 1.3, 0), Enum.Material.Concrete, Color3.fromRGB(235, 235, 230), "Cippo")
					part(m, Vector3.new(1.12, 0.6, 0.52), face + Vector3.new(0, 2.35, 0), Enum.Material.SmoothPlastic, Color3.fromRGB(190, 30, 30), "Cap")
					if ft.text then local sg = Instance.new("SurfaceGui"); sg.Face = Enum.NormalId.Front; sg.PixelsPerStud = 40; sg.Parent = c; local t = Instance.new("TextLabel"); t.Size = UDim2.fromScale(1, 0.5); t.Position = UDim2.fromScale(0, 0.4); t.BackgroundTransparency = 1; t.Text = ft.text; t.TextScaled = true; t.Font = Enum.Font.GothamBold; t.TextColor3 = Color3.new(0, 0, 0); t.Parent = sg end
				elseif ft.t == "sign" then
					part(m, Vector3.new(0.3, 7, 0.3), face + Vector3.new(0, 3.5, 0), Enum.Material.Metal, Color3.fromRGB(150, 150, 150), "Pole")
					local bd = part(m, Vector3.new(6.5, 2.6, 0.12), face + Vector3.new(0, 6.6, 0), Enum.Material.SmoothPlastic, Color3.fromRGB(20, 60, 150), "Board")
					label(bd, ft.text or "", Enum.NormalId.Front)
				end
			else
				local s = ft.s or 1; local ia, ib = at(ft.a), at(ft.b)
				local step = ft.t == "delin" and 8 or (ft.t == "poles" and 18 or 2); local prev
				for i = ia, ib, step do
					if ft.t == "delin" then local b = edge(i, s, 2.4); part(m, Vector3.new(0.35, 2.4, 0.35), CFrame.new(b + Vector3.new(0, 1.2, 0)), Enum.Material.SmoothPlastic, Color3.fromRGB(240, 240, 240), "Delin"); part(m, Vector3.new(0.37, 0.5, 0.37), CFrame.new(b + Vector3.new(0, 2.1, 0)), Enum.Material.SmoothPlastic, Color3.fromRGB(20, 20, 20), "Band")
					elseif ft.t == "poles" then local b = edge(i, s, 7); local top = b + Vector3.new(0, 17, 0); part(m, Vector3.new(0.9, 17, 0.9), CFrame.new(b + Vector3.new(0, 8.5, 0)), Enum.Material.Wood, Color3.fromRGB(96, 78, 58), "Pole"); part(m, Vector3.new(4.2, 0.35, 0.35), CFrame.lookAt(top - Vector3.new(0, 1, 0), top - Vector3.new(0, 1, 0) + K.Rt(i)), Enum.Material.Wood, Color3.fromRGB(90, 72, 54), "Arm")
						if prev then local mid = (prev + top) / 2 - Vector3.new(0, 1.6, 0); part(m, Vector3.new(0.08, 0.08, (top - prev).Magnitude), CFrame.lookAt(mid, top - Vector3.new(0, 1.6, 0)), Enum.Material.SmoothPlastic, Color3.fromRGB(30, 30, 30), "Wire") end; prev = top
					elseif ft.t == "fence" then local a, b = edge(i, s, 2.6), edge(math.min(i + 2, ib), s, 2.6); part(m, Vector3.new(0.3, 3, 0.3), CFrame.new(a + Vector3.new(0, 1.5, 0)), Enum.Material.Wood, Color3.fromRGB(110, 84, 58), "Post")
						for _, hy in ipairs({ 1.3, 2.5 }) do local ma, mb = a + Vector3.new(0, hy, 0), b + Vector3.new(0, hy, 0); part(m, Vector3.new(0.15, 0.3, (mb - ma).Magnitude), CFrame.lookAt((ma + mb) / 2, mb), Enum.Material.Wood, Color3.fromRGB(122, 94, 64), "Rail") end
					end
				end
			end
			m.Parent = f; n += 1
		end
		return string.format("features: %d placed", n)
	end
	-- villages and lay-bys. cfg = { cars = { {ch=, s=, kind="car"|"van", ang=0} }, pads = { {ch, side, len, depth} }, padStuff = { [ch] = "car"|"van"|"logs" },
	--   chapel = {ch=, s=}, tower = {ch=, s=}, lampSide = function(ch) or nil }
	function K.village(cfg)
		local R = K.route(); local f = K.folder("VillageDressing", true); local gy = gyf(); local rng = Random.new(21); local n = { lamp = 0, gutter = 0, car = 0, logs = 0, land = 0 }
		local function at(ch) local best, bi = 1e9, 1; for i = 1, #R, 2 do local d = math.abs(R[i][7] - ch); if d < best then best, bi = d, i end end; return bi end
		local function part(par, sz, cf, mat, col, name, coll) local p = Instance.new("Part"); p.Anchored = true; p.CanCollide = coll or false; p.Size = sz; p.CFrame = cf; p.Material = mat; p.Color = col; p.Name = name or "P"; p.Parent = par; return p end
		local function ground(p) local y = gy(p); return Vector3.new(p.X, y or p.Y, p.Z) end
		-- parked car: body, cabin, glass, 4 wheels; body and cabin collide
		local carCols = { Color3.fromRGB(232, 232, 228), Color3.fromRGB(150, 154, 160), Color3.fromRGB(40, 58, 96), Color3.fromRGB(150, 30, 30), Color3.fromRGB(60, 62, 64), Color3.fromRGB(196, 180, 140) }
		local function car(pos, look, kind)
			local m = Instance.new("Model"); m.Name = kind == "van" and "ParkedVan" or "ParkedCar"
			local L, W, Hb, Hc = 12.6, 5.4, 2.6, 2.2; if kind == "van" then L, W, Hb, Hc = 15, 6, 3.2, 3.6 end
			local cf = CFrame.lookAt(pos, pos + look); local col = carCols[rng:NextInteger(1, #carCols)]
			part(m, Vector3.new(W, Hb, L), cf * CFrame.new(0, 1.0 + Hb / 2, 0), Enum.Material.SmoothPlastic, col, "Body", true)
			local cl = kind == "van" and L * 0.78 or L * 0.52
			part(m, Vector3.new(W * 0.92, Hc, cl), cf * CFrame.new(0, 1.0 + Hb + Hc / 2, kind == "van" and L * 0.1 or L * 0.05), Enum.Material.SmoothPlastic, col, "Cabin", true)
			part(m, Vector3.new(W * 0.94, Hc * 0.62, cl * 0.9), cf * CFrame.new(0, 1.0 + Hb + Hc * 0.52, kind == "van" and L * 0.1 or L * 0.05), Enum.Material.Glass, Color3.fromRGB(30, 36, 44), "Glass")
			for _, wx in ipairs({ -1, 1 }) do for _, wz in ipairs({ -1, 1 }) do
				local w = part(m, Vector3.new(0.9, 2.2, 2.2), cf * CFrame.new(wx * (W / 2 - 0.3), 1.1, wz * (L / 2 - 2.4)), Enum.Material.SmoothPlastic, Color3.fromRGB(24, 24, 24), "Wheel"); w.Shape = Enum.PartType.Cylinder
			end end
			m.Parent = f; n.car += 1
		end
		local function logs(pos, look)
			local m = Instance.new("Model"); m.Name = "LogPile"; local cf = CFrame.lookAt(pos, pos + look)
			for row = 0, 2 do for k = 0, 4 - row do
				local l = part(m, Vector3.new(14, 1.6, 1.6), cf * CFrame.new(0, 0.8 + row * 1.35, (k - (4 - row) / 2) * 1.65) * CFrame.Angles(0, rng:NextNumber(-0.04, 0.04), 0), Enum.Material.Wood, Color3.fromRGB(120 + rng:NextInteger(-15, 15), 92, 62), "Log", true); l.Shape = Enum.PartType.Cylinder
			end end
			m.Parent = f; n.logs += 1
		end
		-- villages: lamp posts on the house side and stone gutters on both edges
		for i = 1, #R, 2 do
			local z = K.zone(R[i][7])
			if z.veg == "village" then
				local c, r, hw = K.P(i), K.Rt(i), R[i][4] / 2
				if cfg.gutters and i % 8 == 1 then for _, s in ipairs({ -1, 1 }) do
					local a, b = c + r * (s * (hw - 0.6)), K.P(math.min(#R, i + 8)) + K.Rt(math.min(#R, i + 8)) * (s * (R[math.min(#R, i + 8)][4] / 2 - 0.6))
					part(f, Vector3.new(1.4, 0.06, (b - a).Magnitude + 0.1), CFrame.lookAt((a + b) / 2 + Vector3.new(0, 0.04, 0), b + Vector3.new(0, 0.04, 0)), Enum.Material.Pavement, Color3.fromRGB(150, 146, 138), "Gutter").MaterialVariant = "SRX_Porphyry"; n.gutter += 1
				end end
				if i % 30 == 1 then
					local s = 1; if K.houseList then local best, bs = 1e9, 1; for _, sg in ipairs({ -1, 1 }) do local p = c + r * (sg * (hw + 20)); for _, h in ipairs(K.houseList) do local d = (Vector2.new(h[1], h[2]) - Vector2.new(p.X, p.Z)).Magnitude; if d < best then best, bs = d, sg end end end; s = bs end
					local b = ground(c + r * (s * (hw + 2.2))); local m = Instance.new("Model"); m.Name = "Lamp"
					part(m, Vector3.new(0.45, 15, 0.45), CFrame.new(b + Vector3.new(0, 7.5, 0)), Enum.Material.Metal, Color3.fromRGB(46, 50, 46), "Pole", true)
					part(m, Vector3.new(0.3, 0.3, 4), CFrame.lookAt(b + Vector3.new(0, 14.6, 0) - r * (s * 2), b + Vector3.new(0, 14.6, 0) - r * (s * 4)), Enum.Material.Metal, Color3.fromRGB(46, 50, 46), "Arm")
					part(m, Vector3.new(1.4, 0.7, 2.2), CFrame.lookAt(b + Vector3.new(0, 14.2, 0) - r * (s * 4), b + Vector3.new(0, 14.2, 0) - r * (s * 6)), Enum.Material.SmoothPlastic, Color3.fromRGB(70, 74, 70), "Head")
					m.Parent = f; n.lamp += 1
				end
			end
			if i % 801 == 0 then task.wait() end
		end
		for _, cs in ipairs(cfg.cars or {}) do local i = at(cs.ch); local p = ground(K.P(i) + K.Rt(i) * (cs.s * (R[i][4] / 2 + (cs.off or 4.2)))); car(p, K.Fw(i) * (cs.rev and -1 or 1), cs.kind) end
		for _, pd in ipairs(cfg.pads or {}) do local stuff = cfg.padStuff and cfg.padStuff[pd[1]]
			if stuff then local i = at(pd[1]); local p = ground(K.P(i) + K.Rt(i) * (pd[2] * (R[i][4] / 2 + math.min(pd[4] * 3 * 0.5, 9))))
				if stuff == "logs" then logs(p + K.Fw(i) * 4, K.Fw(i)) else car(p, K.Fw(i), stuff) end end end
		local function building(spec, kind)
			local i = at(spec.ch); local s = spec.s; local c, r, hw = K.P(i), K.Rt(i), R[i][4] / 2
			local off = spec.off or 18; local p = ground(c + r * (s * (hw + off))); local m = Instance.new("Model"); m.Name = kind
			local look = CFrame.lookAt(p, p - r * s)
			if kind == "Chapel" then
				part(m, Vector3.new(16, 22, 26), look * CFrame.new(0, 9, 0), Enum.Material.Plaster, Color3.fromRGB(232, 220, 196), "Nave", true).MaterialVariant = "SRX_Stucco3"
				for _, sg in ipairs({ -1, 1 }) do local w = part(m, Vector3.new(18.4, 6, 13.6), look * CFrame.new(0, 23, sg * 6.6) * CFrame.Angles(0, sg == 1 and 0 or math.pi, 0), Enum.Material.ClayRoofTiles, Color3.fromRGB(170, 104, 74), "Roof"); local wp = Instance.new("WedgePart"); wp.Anchored = true; wp.Size = w.Size; wp.CFrame = w.CFrame; wp.Material = w.Material; wp.Color = w.Color; wp.Name = "Roof"; wp.Parent = m; w:Destroy() end
				part(m, Vector3.new(6, 9, 1.6), look * CFrame.new(0, 29.5, -12.2), Enum.Material.Plaster, Color3.fromRGB(232, 220, 196), "BellGable")
				part(m, Vector3.new(2.2, 2.6, 1.7), look * CFrame.new(0, 29.5, -12.2), Enum.Material.Metal, Color3.fromRGB(120, 96, 50), "Bell")
				part(m, Vector3.new(4.5, 8, 0.4), look * CFrame.new(0, 4, -13.1), Enum.Material.Wood, Color3.fromRGB(90, 60, 40), "Door")
				part(m, Vector3.new(2.2, 2.2, 0.3), look * CFrame.new(0, 13, -13.1), Enum.Material.Glass, Color3.fromRGB(60, 70, 90), "Rose")
			else
				part(m, Vector3.new(14, 40, 14), look * CFrame.new(0, 18, 0), Enum.Material.Cobblestone, Color3.fromRGB(168, 158, 142), "Tower", true).MaterialVariant = "SRX_DryStone"
				for k = 0, 3 do for fl = 1, 3 do part(m, Vector3.new(2.4, 3.4, 0.3), look * CFrame.Angles(0, k * math.pi / 2, 0) * CFrame.new(0, fl * 10, -7.1), Enum.Material.Glass, Color3.fromRGB(36, 40, 46), "Window") end end
				for _, sg in ipairs({ -1, 1 }) do local wp = Instance.new("WedgePart"); wp.Anchored = true; wp.Size = Vector3.new(15.6, 4.5, 7.8); wp.CFrame = look * CFrame.new(0, 40.25, sg * 3.9) * CFrame.Angles(0, sg == 1 and 0 or math.pi, 0); wp.Material = Enum.Material.ClayRoofTiles; wp.MaterialVariant = "SRX_Coppi"; wp.Color = Color3.fromRGB(150, 110, 90); wp.Name = "Roof"; wp.Parent = m end
			end
			m.Parent = f; n.land += 1
			if K.houseList then K.houseList[#K.houseList + 1] = { p.X, p.Z, 20 } end
		end
		if cfg.chapel then building(cfg.chapel, "Chapel") end
		if cfg.tower then building(cfg.tower, "TowerHouse") end
		return string.format("village: lamps %d, gutter strips %d, parked cars/vans %d, log piles %d, landmarks %d", n.lamp, n.gutter, n.car, n.logs, n.land)
	end
	-- side-road hitbox plates where the ground hitbox has no triangle (heights from side.json "h")
	function K.sidePlates()
		local _, hb = K.root(); local sides = game:GetService("HttpService"):JSONDecode(K.get(K.stage .. "/side.json"))
		local rp = RaycastParams.new(); rp.FilterType = Enum.RaycastFilterType.Include; rp.FilterDescendantsInstances = { hb.Road, hb.Ground }
		local fold = hb.Ground:FindFirstChild("SidePlates") or Instance.new("Folder"); fold.Name = "SidePlates"; fold:ClearAllChildren(); fold.Parent = hb.Ground
		local n, segs = 0, 0
		for _, sd in ipairs(sides) do if sd.h then for k = 1, #sd.xy - 1 do segs += 1
			local a = Vector3.new(sd.xy[k][1], sd.h[k], -sd.xy[k][2]); local b = Vector3.new(sd.xy[k + 1][1], sd.h[k + 1], -sd.xy[k + 1][2]); local mid = (a + b) / 2
			local miss = false
			for _, q in ipairs({ a, mid, b }) do if not workspace:Raycast(q + Vector3.new(0, 30, 0), Vector3.new(0, -60, 0), rp) then miss = true end end
			if miss then
				local p = Instance.new("Part"); p.Name = "SidePlate"; p.Anchored = true; p.Transparency = 1; p.CastShadow = false; p.CanCollide = true
				p.Size = Vector3.new(sd.w + 1.2, 1, (b - a).Magnitude + 1); p.CFrame = CFrame.lookAt(mid, b) * CFrame.new(0, -0.5, 0); p.Parent = fold; n += 1
			end
		end end end
		return string.format("side plates: %d of %d side segments needed one", n, segs)
	end
	-- overlaps: buildings win over rails and walls (those segments go); small objects (lamps, cars, logs, signs, fans) lose to rails, walls, buildings and the road
	function K.resolveOverlaps()
		local _, hb = K.root(); local n = { segs = 0, small = 0, moved = 0 }
		local function parts(fn, pred) local t = {}; local f = K.folder(fn); for _, p in ipairs(f:GetDescendants()) do if p:IsA("BasePart") and (not pred or pred(p)) then t[#t + 1] = p end end; return t end
		local op = OverlapParams.new(); op.FilterType = Enum.RaycastFilterType.Include
		-- buildings off the road ribbon: push outward until clear
		op.FilterDescendantsInstances = { hb.Road }
		for _, m in ipairs(K.folder("Buildings"):GetChildren()) do if m:IsA("Model") then
			for k = 1, 12 do
				local cf, sz = m:GetBoundingBox(); if #workspace:GetPartBoundsInBox(cf, sz + Vector3.new(2, 0, 2), op) == 0 then break end
				local R = K.route(); local best, bi = 1e18, 1; for i = 1, #R, 4 do local d = (Vector3.new(R[i][1], 0, R[i][3]) - Vector3.new(cf.X, 0, cf.Z)).Magnitude; if d < best then best, bi = d, i end end
				local away = Vector3.new(cf.X - R[bi][1], 0, cf.Z - R[bi][3]).Unit; m:PivotTo(m:GetPivot() + away * 3); if k == 1 then n.moved += 1 end
			end
		end end
		-- rails and walls inside a building body: delete the segment
		local bodies = parts("Buildings", function(p) return p.Name == "Body" or p.Name == "Nave" or p.Name == "Tower" end); for _, p in ipairs(parts("VillageDressing", function(p) return p.Name == "Nave" end)) do bodies[#bodies + 1] = p end
		op.FilterDescendantsInstances = bodies
		for _, fn in ipairs({ "Guardrails", "RetainingWalls" }) do for _, m in ipairs(K.folder(fn):GetChildren()) do
			for _, p in ipairs(m:GetChildren()) do if p:IsA("BasePart") and (p.Name == "RailHit" or p.Name == "WallSeg") then
				if #workspace:GetPartBoundsInBox(p.CFrame, p.Size + Vector3.new(1, 0, 1), op) > 0 then
					-- drop every part of this rail/wall bay (same position along the run)
					for _, q in ipairs(m:GetChildren()) do if q:IsA("BasePart") and (q.Position - p.Position).Magnitude < p.Size.Z / 2 + 1 then q:Destroy() end end; n.segs += 1
				end
			end end
		end end
		-- small objects
		local hard = parts("Guardrails", function(p) return p.Name == "RailHit" end)
		for _, p in ipairs(parts("RetainingWalls", function(p) return p.Name == "WallSeg" end)) do hard[#hard + 1] = p end
		for _, p in ipairs(bodies) do hard[#hard + 1] = p end
		hard[#hard + 1] = hb.Road
		op.FilterDescendantsInstances = hard
		for _, fn in ipairs({ "VillageDressing", "RoadsideFeatures", "StageHardware" }) do local f = workspace.RRC_Polish:FindFirstChild(fn); if f then
			for _, m in ipairs(f:GetChildren()) do if m:IsA("Model") and m.Name ~= "Chapel" and not m:GetAttribute("OnRoad") then
				local hit = false
				for _, p in ipairs(m:GetDescendants()) do if p:IsA("BasePart") and p.Transparency < 1 then
					local box = p.Size - Vector3.new(0.3, 0.3, 0.3); if #workspace:GetPartBoundsInBox(p.CFrame, Vector3.new(math.max(box.X, 0.1), math.max(box.Y, 0.1), math.max(box.Z, 0.1)), op) > 0 then hit = true; break end end end
				if hit then m:Destroy(); n.small += 1 end
			end end
		end end
		return string.format("overlaps: buildings pushed off the road %d, rail/wall bays removed inside buildings %d, small objects removed %d", n.moved, n.segs, n.small)
	end
	-- stage hardware like Sanremo SS1: rally arrows and fans at slow corners, skid marks and chalk in hairpins, no-entry and direction signs at side roads, town signs.
	-- corners come from the pace-note bricks (attribute Note like "2R", "HPL").
	function K.hardware(cfg)
		local R = K.route(); local f = K.folder("StageHardware", true); local gy = gyf(); local rng = Random.new(31); local n = { arrow = 0, fan = 0, skid = 0, chalk = 0, noentry = 0, dir = 0, town = 0 }
		local _, hb = K.root(); local rpRoad = RaycastParams.new(); rpRoad.FilterType = Enum.RaycastFilterType.Include; rpRoad.FilterDescendantsInstances = { hb.Road }
		local FAN = { "115973319195089", "134941272823524", "116295772824787", "81481584275800", "133439766785717", "90056792914310", "120202198002206", "88124537647197" }
		local function nearest(p) local best, bi = 1e18, 1; for i = 1, #R, 2 do local dx, dz = R[i][1] - p.X, R[i][3] - p.Z; local d = dx * dx + dz * dz; if d < best then best, bi = d, i end end; return bi end
		local function part(par, cls, sz, cf, mat, col, name) local p = Instance.new(cls); p.Anchored = true; p.CanCollide = false; p.CanQuery = false; p.CanTouch = false; p.Size = sz; p.CFrame = cf; p.Material = mat; p.Color = col; p.Name = name; p.Parent = par; return p end
		local function txt(par, face, text, col, font, pad) local sg = Instance.new("SurfaceGui"); sg.Face = face; sg.PixelsPerStud = 60; sg.Parent = par; local t = Instance.new("TextLabel"); t.Size = UDim2.fromScale(1, 1); t.BackgroundTransparency = 1; t.Text = text; t.TextScaled = true; t.TextColor3 = col; t.FontFace = font or Font.fromEnum(Enum.Font.GothamBold); t.Parent = sg; return sg end
		local function edgeGround(i, s, out) local p = K.P(i) + K.Rt(i) * (s * (R[i][4] / 2 + out)); local y = gy(p); return Vector3.new(p.X, y or p.Y, p.Z) end
		local function roadY(p) local h = workspace:Raycast(Vector3.new(p.X, p.Y + 40, p.Z), Vector3.new(0, -80, 0), rpRoad); return h and h.Position.Y end
		local corners = {}
		local pns = workspace:FindFirstChild("Pace Note System")
		if pns then for _, b in ipairs(pns:GetChildren()) do if b:IsA("BasePart") then
			local note = tostring(b:GetAttribute("Note") or b.Name); local sv, sd = note:match("(%d)([LR])"); local hp = note:match("Hp([LR])")
			local sev = hp and 0 or tonumber(sv or "9"); local dd = hp or sd; local dir = dd == "L" and -1 or (dd == "R" and 1 or 0)
			if dir ~= 0 and sev <= 3 then corners[#corners + 1] = { i = nearest(b.Position), sev = sev, dir = dir, note = note } end
		end end end
		table.sort(corners, function(a, b) return a.i < b.i end)
		local ded = {}; for _, c in ipairs(corners) do local last = ded[#ded]; if last and math.abs(c.i - last.i) < 30 then if c.sev < last.sev then ded[#ded] = c end else ded[#ded + 1] = c end end; corners = ded
		local chalkLeft = cfg.chalk or { "FORZA!", "VAI!", "SALTA!" }
		for ci, c in ipairs(corners) do
			local out = -c.dir   -- outside of the turn
			-- rally arrow board: on the outside, ~70 studs before the apex, facing oncoming cars, chevron pointing the way the stage turns
			if c.sev <= 2 then local ia = math.clamp(c.i + 20, 1, #R); local b = edgeGround(ia, out, 3.2); local fw = K.Fw(ia)
			local m = Instance.new("Model"); m.Name = "RallyArrow"
			local face = CFrame.lookAt(b, b - fw)
			part(m, "Part", Vector3.new(0.35, 5.4, 0.35), face * CFrame.new(0, 2.7, 0.2), Enum.Material.Wood, Color3.fromRGB(150, 120, 84), "Stake")
			local board = part(m, "Part", Vector3.new(5.2, 2.2, 0.15), face * CFrame.new(0, 4.8, 0), Enum.Material.SmoothPlastic, Color3.fromRGB(255, 205, 0), "Board")
			-- three black chevrons, each two bars meeting at a point on the turn side (board front faces the driver, local -Z)
			local pt = c.dir   -- +1: point to driver's right
			for k = -1, 1 do
				for _, sg in ipairs({ 1, -1 }) do
					local bar = part(m, "Part", Vector3.new(0.38, 1.25, 0.05), board.CFrame * CFrame.new(k * 1.45 - pt * 0.22, sg * 0.42, -0.1) * CFrame.Angles(0, 0, pt * sg * math.rad(-38)), Enum.Material.SmoothPlastic, Color3.fromRGB(15, 15, 15), "Chevron")
				end
			end
			m.Parent = f; n.arrow += 1 end
			-- fans on the outside of slow corners: a short row of cards 16 to 24 studs off the edge, facing the road
			if c.sev <= 1 then
				local row = Instance.new("Model"); row.Name = "FanRow"
				local off = rng:NextNumber(9, 13)
				for k = -3, 3 do
					local ii = math.clamp(c.i + k * 3, 1, #R); local p = edgeGround(ii, out, off + rng:NextNumber(-1.2, 1.2))
					local card = part(row, "Part", Vector3.new(6.4, 8, 0.1), CFrame.lookAt(p + Vector3.new(0, 4, 0), Vector3.new(K.P(ii).X, p.Y + 4, K.P(ii).Z)), Enum.Material.SmoothPlastic, Color3.new(1, 1, 1), "Fan")
					card.Transparency = 1; local id = "rbxthumb://type=Asset&id=" .. FAN[rng:NextInteger(1, #FAN)] .. "&w=420&h=420"
					for _, fc in ipairs({ Enum.NormalId.Front, Enum.NormalId.Back }) do local d = Instance.new("Decal"); d.Texture = id; d.Face = fc; d.Parent = card end
					n.fan += 1
				end
				row.Parent = f
				-- skid marks through the corner, flush on the road
				local sk = Instance.new("Model"); sk.Name = "SkidMarks"; sk:SetAttribute("OnRoad", true)
				for k = -1, 1 do local ii = math.clamp(c.i + k * 5, 2, #R - 2); local jj = math.min(#R, ii + 5)
					for _, lat in ipairs({ -1.0, 1.0 }) do
						local a = K.P(ii) + K.Rt(ii) * (c.dir * 2.5 + lat); local bb = K.P(jj) + K.Rt(jj) * (c.dir * 2.5 + lat)
						local ya, yb = roadY(a), roadY(bb); if ya and yb then a = Vector3.new(a.X, ya + 0.03, a.Z); bb = Vector3.new(bb.X, yb + 0.03, bb.Z)
							local s = part(sk, "Part", Vector3.new(1.5, 0.05, (bb - a).Magnitude), CFrame.lookAt((a + bb) / 2, bb), Enum.Material.SmoothPlastic, Color3.new(0, 0, 0), "Skid"); s.Transparency = 1
							local t = Instance.new("Texture"); t.Texture = "rbxthumb://type=Asset&id=81692527150896&w=420&h=420"; t.Face = Enum.NormalId.Top; t.Transparency = 0.15; t.StudsPerTileU = 1.5; t.StudsPerTileV = s.Size.Z; t.Parent = s; n.skid += 1 end
					end end
				sk.Parent = f
				-- chalk on the road before some hairpins
				if c.sev == 0 and #chalkLeft > 0 and ci % 3 == 1 then
					local ii = math.clamp(c.i - 18, 1, #R); local p = K.P(ii); local y = roadY(p)
					if y then local ch = Instance.new("Model"); ch.Name = "Chalk"; ch:SetAttribute("OnRoad", true)
						local fwd = K.Fw(ii); local rt = K.Rt(ii); local pos = Vector3.new(p.X, y + 0.03, p.Z)
						local cp = part(ch, "Part", Vector3.new(8, 0.05, 15), CFrame.fromMatrix(pos, -rt, Vector3.yAxis, fwd), Enum.Material.Plastic, Color3.new(1, 1, 1), "Chalk"); cp.Transparency = 1
						cp.CFrame = CFrame.fromMatrix(pos, -fwd, Vector3.yAxis, -rt); cp.Size = Vector3.new(15, 0.05, 8)
						txt(cp, Enum.NormalId.Top, table.remove(chalkLeft, 1), Color3.new(1, 1, 1), Font.new("rbxasset://fonts/families/PermanentMarker.json"))
						ch.Parent = f; n.chalk += 1 end
				end
			end
		end
		-- side roads: no-entry sign at each mouth (stage roads are closed), direction sign for paved roads
		local ok, src = pcall(K.get, K.stage .. "/side.json")
		if ok then for _, sd in ipairs(game:GetService("HttpService"):JSONDecode(src)) do
			if #sd.xy >= 4 then
				local a = Vector3.new(sd.xy[2][1], 0, -sd.xy[2][2]); local b = Vector3.new(sd.xy[4][1], 0, -sd.xy[4][2]); local dir = (b - a).Unit; local rt = dir:Cross(Vector3.yAxis).Unit
				local p = a + rt * (sd.w / 2 + 1.5); local y = gy(Vector3.new(p.X, 2000, p.Z)) or 0; p = Vector3.new(p.X, y, p.Z)
				local m = Instance.new("Model"); m.Name = "NoEntry"; local face = CFrame.lookAt(p, p - dir)
				part(m, "Part", Vector3.new(0.3, 7.4, 0.3), face * CFrame.new(0, 3.7, 0), Enum.Material.Metal, Color3.fromRGB(150, 152, 156), "Pole")
				part(m, "Part", Vector3.new(2.6, 2.6, 0.14), face * CFrame.new(0, 6.4, -0.2), Enum.Material.SmoothPlastic, Color3.fromRGB(200, 30, 30), "Disc").Shape = Enum.PartType.Block
				part(m, "Part", Vector3.new(1.9, 0.5, 0.06), face * CFrame.new(0, 6.4, -0.3), Enum.Material.SmoothPlastic, Color3.fromRGB(250, 250, 250), "Bar")
				m.Parent = f; n.noentry += 1
				if sd.kind ~= "track" and sd.name ~= "" then
					local q = a - rt * (sd.w / 2 + 2.0); local qy = gy(Vector3.new(q.X, 2000, q.Z)) or y; q = Vector3.new(q.X, qy, q.Z)
					local d = Instance.new("Model"); d.Name = "DirectionSign"; local fc = CFrame.lookAt(q, q + rt)
					part(d, "Part", Vector3.new(0.3, 8, 0.3), fc * CFrame.new(0, 4, 0), Enum.Material.Metal, Color3.fromRGB(150, 152, 156), "Pole")
					local bd = part(d, "Part", Vector3.new(6.6, 1.9, 0.18), CFrame.lookAt(q + Vector3.new(0, 7, 0), q + Vector3.new(0, 7, 0) + rt) * CFrame.new(0, 0, 0), Enum.Material.SmoothPlastic, Color3.fromRGB(28, 74, 150), "Board")
					bd.CFrame = CFrame.lookAt(q + Vector3.new(0, 7, 0) + dir * 3.3, q + Vector3.new(0, 7, 0) + dir * 3.3 + rt)
					txt(bd, Enum.NormalId.Front, sd.name, Color3.new(1, 1, 1)); txt(bd, Enum.NormalId.Back, sd.name, Color3.new(1, 1, 1))
					d.Parent = f; n.dir += 1
				end
			end
		end end
		-- town signs: white board, black frame, red speed disc behind
		for _, ts in ipairs(cfg.towns or {}) do
			local i = K.idx(ts.ch); local p = edgeGround(i, ts.s or 1, 3.5); local face = CFrame.lookAt(p, p - K.Fw(i)); local m = Instance.new("Model"); m.Name = "TownSign_" .. ts.name
			part(m, "Part", Vector3.new(0.35, 8.4, 0.35), face * CFrame.new(0, 4.2, 0.2), Enum.Material.Metal, Color3.fromRGB(150, 152, 156), "Pole")
			part(m, "Part", Vector3.new(7.7, 2.5, 0.14), face * CFrame.new(0, 6.6, 0.02), Enum.Material.SmoothPlastic, Color3.fromRGB(20, 20, 20), "Frame")
			local bd = part(m, "Part", Vector3.new(7.4, 2.2, 0.16), face * CFrame.new(0, 6.6, 0), Enum.Material.SmoothPlastic, Color3.fromRGB(250, 250, 250), "Board")
			txt(bd, Enum.NormalId.Front, ts.name, Color3.new(0, 0, 0))
			local lim = part(m, "Part", Vector3.new(2.6, 2.6, 0.14), face * CFrame.new(0, 3.7, 0), Enum.Material.SmoothPlastic, Color3.fromRGB(200, 30, 30), "Limit")
			local lf = part(m, "Part", Vector3.new(2.0, 2.0, 0.16), face * CFrame.new(0, 3.7, -0.01), Enum.Material.SmoothPlastic, Color3.fromRGB(250, 250, 250), "LimitFace"); txt(lf, Enum.NormalId.Front, "50", Color3.new(0, 0, 0))
			m.Parent = f; n.town += 1
		end
		return string.format("hardware: arrows %d, fan cards %d, skid strips %d, chalk %d, no-entry %d, direction signs %d, town signs %d (corners from %d notes)", n.arrow, n.fan, n.skid, n.chalk, n.noentry, n.dir, n.town, #corners)
	end
	-- clear plants (and their tree hitboxes) around fan rows, arrow boards and signs
	function K.clearAroundHardware()
		local _, hb = K.root(); local pts = {}
		for _, m in ipairs(K.folder("StageHardware"):GetChildren()) do if not m:GetAttribute("OnRoad") then for _, p in ipairs(m:GetDescendants()) do if p:IsA("BasePart") then pts[#pts + 1] = { p.Position, m.Name == "FanRow" and 6 or 3.5 } end end end end
		local hash = {}; for _, q in ipairs(pts) do local k = math.floor(q[1].X / 16) .. "," .. math.floor(q[1].Z / 16); hash[k] = hash[k] or {}; table.insert(hash[k], q) end
		local function near(p) local cx, cz = math.floor(p.X / 16), math.floor(p.Z / 16); for dx = -1, 1 do for dz = -1, 1 do local l = hash[(cx + dx) .. "," .. (cz + dz)]; if l then for _, q in ipairs(l) do local a, b = q[1].X - p.X, q[1].Z - p.Z; if a * a + b * b < q[2] * q[2] then return true end end end end end; return false end
		local n = 0
		for _, c in ipairs(K.folder("VegCards"):GetDescendants()) do if c:IsA("BasePart") and (c.Name == "Tree" or c.Name == "Bush" or c.Name == "PineTrunk") and near(c.Position) then c:Destroy(); n += 1 end end
		for _, h in ipairs(hb.Trees:GetDescendants()) do if h:IsA("BasePart") and near(h.Position) then h:Destroy() end end
		return "plants cleared around hardware " .. n
	end
	-- village houses from OpenStreetMap footprints (moved with the exaggerated road). One Model per building.
	function K.houses()
		local f = K.folder("Buildings", true); local gy = gyf(); local rng = Random.new(3); K.houseList = {}
		local stucco = { { "SRX_Stucco", Color3.fromRGB(226, 205, 160) }, { "SRX_Stucco2", Color3.fromRGB(214, 170, 130) }, { "SRX_Stucco3", Color3.fromRGB(232, 222, 200) }, { "SRX_Stucco", Color3.fromRGB(205, 150, 120) }, { "SRX_Stucco2", Color3.fromRGB(236, 214, 150) } }
		local shut = { Color3.fromRGB(52, 86, 60), Color3.fromRGB(88, 60, 44), Color3.fromRGB(70, 92, 110) }
		local n = 0
		for line in K.get(K.stage .. "/buildings.txt"):gmatch("[^\n]+") do
			local v = {}; for x in line:gmatch("[^,]+") do v[#v + 1] = tonumber(x) end
			local x, z, ang, w, d, ri = v[1], v[2], v[3], v[4], v[5], v[6]
			local ys = {}; for _, o in ipairs({ { 0, 0 }, { w / 2, d / 2 }, { -w / 2, d / 2 }, { w / 2, -d / 2 }, { -w / 2, -d / 2 } }) do
				local ca, sa = math.cos(ang), math.sin(ang); local px, pz = x + o[1] * ca - o[2] * sa, z - (o[1] * sa + o[2] * ca); local y = gy(Vector3.new(px, K.P(ri).Y, pz)); if y then ys[#ys + 1] = y end end
			local road = K.P(ri).Y; local lo, hi = road, road; for _, y in ipairs(ys) do lo = math.min(lo, y); hi = math.max(hi, y) end
			local floors = (w * d > 900) and 3 or 2; if rng:NextNumber() < 0.3 then floors += 1 end
			local H = floors * 9.5; local base = math.max(hi, road) ; local st = stucco[rng:NextInteger(1, #stucco)]
			local cf = CFrame.new(x, base, z) * CFrame.Angles(0, ang, 0)   -- local X along the long side, local Z across
			local m = Instance.new("Model"); m.Name = string.format("House_%dm", v[7])
			local body = Instance.new("Part"); body.Name = "Body"; body.Anchored = true; body.Size = Vector3.new(w, H + (base - lo) + 3, d); body.CFrame = cf * CFrame.new(0, (H - (base - lo) - 3) / 2, 0); body.Material = Enum.Material.Plaster; body.MaterialVariant = st[1]; body.Color = st[2]; body.Parent = m
			local rh = math.clamp(d * 0.22, 3, 7)
			for _, sg in ipairs({ -1, 1 }) do
				local wg = Instance.new("WedgePart"); wg.Name = "Roof"; wg.Anchored = true; wg.Size = Vector3.new(w + 2.4, rh, d / 2 + 1.4); wg.Material = Enum.Material.ClayRoofTiles; wg.MaterialVariant = "SRX_Coppi"; wg.Color = Color3.fromRGB(176, 110, 78)
				wg.CFrame = cf * CFrame.new(0, H + rh / 2, sg * (d / 4 + 0.7)) * CFrame.Angles(0, sg == 1 and math.pi or 0, 0); wg.Parent = m
			end
			local sc = shut[rng:NextInteger(1, #shut)]
			-- windows with shutters on both long faces, a door on the face nearest the road
			local toRoad = K.P(ri) - Vector3.new(x, K.P(ri).Y, z); local faceSign = (cf:VectorToObjectSpace(toRoad).Z >= 0) and 1 or -1
			local cols = math.max(1, math.floor(w / 11))
			for _, sg in ipairs({ -1, 1 }) do
				for fl = 1, floors do for c = 1, cols do
					local lx = -w / 2 + (c - 0.5) * (w / cols); local ly = (fl - 0.5) * 9.5 + 0.6
					if fl == 1 and sg == faceSign and c == math.ceil(cols / 2) then
						local dr = Instance.new("Part"); dr.Name = "Door"; dr.Anchored = true; dr.CanCollide = false; dr.Size = Vector3.new(3.6, 7.2, 0.3); dr.Material = Enum.Material.Wood; dr.Color = Color3.fromRGB(84, 58, 40); dr.CFrame = cf * CFrame.new(lx, 3.6, sg * (d / 2 + 0.1)); dr.Parent = m
					else
						local gl = Instance.new("Part"); gl.Name = "Window"; gl.Anchored = true; gl.CanCollide = false; gl.Size = Vector3.new(3, 4.6, 0.25); gl.Material = Enum.Material.Glass; gl.Color = Color3.fromRGB(40, 48, 56); gl.Reflectance = 0.15; gl.CFrame = cf * CFrame.new(lx, ly, sg * (d / 2 + 0.05)); gl.Parent = m
						for _, sh in ipairs({ -1, 1 }) do local s2 = Instance.new("Part"); s2.Name = "Shutter"; s2.Anchored = true; s2.CanCollide = false; s2.Size = Vector3.new(1.5, 4.8, 0.3); s2.Material = Enum.Material.WoodPlanks; s2.Color = sc; s2.CFrame = cf * CFrame.new(lx + sh * 2.3, ly, sg * (d / 2 + 0.12)); s2.Parent = m end
					end
				end end
			end
			m.PrimaryPart = body; m.Parent = f; n += 1; K.houseList[#K.houseList + 1] = { x, z, math.sqrt(w * w + d * d) / 2 + 4 }
			if n % 25 == 0 then task.wait() end
		end
		return "houses " .. n
	end
	-- far forest: big cards on the mesh vertices beyond the hitbox band (heights come from the mesh itself), no hitboxes
	function K.far(maps)
		local f = K.folder("VegFar", true); local rng = Random.new(19); local T = {}
		for _, t in ipairs(maps) do
			local mp = game:GetService("InsertService"):CreateMeshPartAsync("rbxassetid://133803184069167", Enum.CollisionFidelity.Box, Enum.RenderFidelity.Automatic)
			mp.DoubleSided = true; mp.Anchored = true; mp.CanCollide = false; mp.CanQuery = false; mp.CanTouch = false; mp.CastShadow = false
			local sa = Instance.new("SurfaceAppearance"); sa.ColorMap = "rbxassetid://" .. t.map; sa.RoughnessMap = "rbxassetid://85902672635125"; sa.AlphaMode = Enum.AlphaMode.Transparency; sa.Parent = mp
			T[#T + 1] = { m = mp, tint = t.tint }
		end
		local n = 0; local chunk = Instance.new("Folder"); chunk.Name = "Chunk"
		for line in K.get(K.stage .. "/far.txt"):gmatch("[^\n]+") do
			local x, y, z = line:match("([^,]+),([^,]+),([^,]+)"); x, y, z = tonumber(x), tonumber(y), tonumber(z)
			local pick = T[rng:NextInteger(1, #T)]; local w = rng:NextNumber(44, 66); local h = w * rng:NextNumber(1.0, 1.3); local v = rng:NextNumber(0.86, 1.05)
			local c = pick.m:Clone(); c.Size = Vector3.new(w, h, w); c.Color = Color3.new(math.min(1, pick.tint.R * v), math.min(1, pick.tint.G * v), math.min(1, pick.tint.B * v)); c.Name = "FarTree"
			c.CFrame = CFrame.new(x, y + h / 2 - 2, z) * CFrame.Angles(0, rng:NextNumber(0, math.pi), 0); c.Parent = chunk; n += 1
			if n % 400 == 0 then chunk.Parent = f; chunk = Instance.new("Folder"); chunk.Name = "Chunk"; task.wait() end
		end
		chunk.Parent = f
		return "far trees " .. n
	end
end
