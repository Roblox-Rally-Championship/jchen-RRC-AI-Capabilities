
-- SR_Kit part 2: materials, lighting, init scripts, timing, props, racing-line path, penalties, notes.
return function(K)
	local Http = game:GetService("HttpService")
	local donor
	local function D() if not donor then donor = Http:JSONDecode(K.get("kit/donor.json")) end; return donor end
	local function c3(t) return Color3.fromRGB(t[1], t[2], t[3]) end
	function K.materials(roadMV, groundMV, groundBase, groundCol, roadCol)
		local ms = game:GetService("MaterialService"); local n = 0
		for _, m in ipairs(D().mats) do
			if not ms:FindFirstChild(m.n, true) then
				local mv = Instance.new("MaterialVariant"); mv.Name = m.n; mv.BaseMaterial = Enum.Material[m.base]; mv.ColorMap = m.col; mv.NormalMap = m.nor; mv.RoughnessMap = m.rou; mv.MetalnessMap = m.met
				mv.StudsPerTile = m.spt; mv.MaterialPattern = Enum.MaterialPattern[m.pat]; mv.Parent = ms; n += 1
			end
		end
		local function base(name) local mv = ms:FindFirstChild(name, true); return mv and mv.BaseMaterial end
		for _, p in ipairs(K.root().MapMeshes:GetChildren()) do
			if p.Name:match("^Road") then p.Material = base(roadMV) or Enum.Material.Asphalt; p.MaterialVariant = roadMV; p.Color = roadCol
			else p.Material = base(groundMV) or groundBase; p.MaterialVariant = groundMV; p.Color = groundCol end
		end
		return "material variants added " .. n
	end
	function K.lighting()
		local L = game.Lighting; local d = D().lighting
		for k, v in pairs(d.props or {}) do if type(v) == "table" then L[k] = c3(v) else L[k] = v end end
		for _, ch in ipairs(L:GetChildren()) do if ch:IsA("Sky") or ch:IsA("Atmosphere") or ch:IsA("PostEffect") then ch:Destroy() end end
		for _, t in ipairs(d) do
			local o = Instance.new(t.c); o.Name = t.n
			for k, v in pairs(t) do if k ~= "c" and k ~= "n" then if type(v) == "table" then o[k] = c3(v) else o[k] = v end end end
			o.Parent = L
		end
		return "lighting copied"
	end
	function K.init()
		local sss = game.ServerScriptService; local out = {}
		if not sss:FindFirstChild("Beta Init") then
			local ok, objs = pcall(function() return game:GetObjects("rbxassetid://140397768875076") end)
			if ok and objs[1] then objs[1].Name = "Beta Init"; objs[1].Parent = sss; out[#out + 1] = "Beta Init package inserted (" .. #objs[1]:GetDescendants() .. " descendants)" else out[#out + 1] = "Beta Init FAILED: " .. tostring(objs) end
		else out[#out + 1] = "Beta Init already there" end
		local sps = game.StarterPlayer.StarterPlayerScripts
		local old = sps:FindFirstChild("RacingLineAssist"); if old then old:Destroy() end
		local ls = Instance.new("LocalScript"); ls.Name = "RacingLineAssist"; ls.Source = D().rla; ls.Parent = sps; out[#out + 1] = "RacingLineAssist " .. #ls.Source
		if not workspace:FindFirstChild("CameraSystem") then local f = Instance.new("Folder"); f.Name = "CameraSystem"; f.Parent = workspace end
		if not workspace:FindFirstChild("Pace Note System") then local f = Instance.new("Folder"); f.Name = "Pace Note System"; f.Parent = workspace end
		return table.concat(out, "; ")
	end
	local function brick(name, i, size, kind, extra)
		local R = K.route(); local p = K.P(i); local f = K.Fw(i); f = Vector3.new(f.X, 0, f.Z).Unit
		local b = Instance.new("Part"); b.Name = name; b.Size = size; b.Anchored = true; b.CanCollide = false; b.Transparency = 1; b.CastShadow = false
		b.CFrame = CFrame.lookAt(p + Vector3.new(0, size.Y / 2, 0), p + Vector3.new(0, size.Y / 2, 0) + f)
		b:SetAttribute("TimingBrickType", kind); for k, v in pairs(extra or {}) do b:SetAttribute(k, v) end
		return b
	end
	function K.sAlong() -- cumulative studs along the route
		local R = K.route(); local s = { 0 }; for i = 2, #R do s[i] = s[i - 1] + (K.P(i) - K.P(i - 1)).Magnitude end; return s
	end
	function K.timing(cfg)
		local R = K.route(); local i0, i1 = K.idx(cfg.startCh), K.idx(cfg.finCh); local s = K.sAlong()
		local old = workspace:FindFirstChild("RRC Timing System"); if old then old:Destroy() end
		local ts = Instance.new("Configuration"); ts.Name = "RRC Timing System"
		local bricks = Instance.new("Model"); bricks.Name = "Bricks"; bricks.Parent = ts
		brick("Start", i0, Vector3.new(R[i0][4] + 14, 12, 2), "Start").Parent = bricks
		brick("End", i1, Vector3.new(R[i1][4] + 28, 22, 2), "End").Parent = bricks
		local secIdx = {}
		for k = 1, cfg.sectors do
			local target = s[i0] + (s[i1] - s[i0]) * k / (cfg.sectors + 1); local j = i0
			while s[j] < target do j += 1 end
			-- keep sector bricks off tight bends
			local guard = 0
			while guard < 60 do
				local a = K.Fw(math.max(1, j - 12)); local b2 = K.Fw(math.min(#R, j + 12)); if a:Dot(b2) > 0.97 then break end; j += 6; guard += 1
			end
			secIdx[k] = j; brick("Sector" .. k, j, Vector3.new(R[j][4] + 38, 26, 2), "Sector", { Sector = k }).Parent = bricks
		end
		local function back(studs) local j = i0; while j > 1 and s[i0] - s[j] < studs do j -= 1 end; return j end
		local jr = back(64); local rp = Instance.new("Part"); rp.Name = "RestartPoint"; rp.Size = Vector3.new(unpack(D().restartSize)); rp.Anchored = true; rp.CanCollide = false; rp.Transparency = 1
		local fr = K.Fw(jr); rp.CFrame = CFrame.lookAt(K.P(jr) + Vector3.new(0, 1.8, 0), K.P(jr) + Vector3.new(0, 1.8, 0) + Vector3.new(fr.X, 0, fr.Z)); rp.Parent = ts
		local js = back(399); local sp = workspace:FindFirstChildOfClass("SpawnLocation") or Instance.new("SpawnLocation"); sp.Anchored = true
		local fs = K.Fw(js); sp.CFrame = CFrame.lookAt(K.P(js) + Vector3.new(0, 1, 0), K.P(js) + Vector3.new(0, 1, 0) + Vector3.new(fs.X, 0, fs.Z)); sp.Parent = workspace
		ts:SetAttribute("IsTimingSystem", true); ts:SetAttribute("SplitCount", cfg.sectors); ts:SetAttribute("StageType", cfg.stageType); ts:SetAttribute("SystemName", cfg.name)
		ts:SetAttribute("StageLengthKm", math.round((s[i1] - s[i0]) / 2.92 / 10) / 100)
		ts.Parent = workspace
		K.i0, K.i1, K.secIdx = i0, i1, secIdx
		return string.format("timing: start idx %d end idx %d, %d sectors, %.0f studs, StageLengthKm %.2f (centreline/2.92, replaced after the path is built)", i0, i1, cfg.sectors, s[i1] - s[i0], ts:GetAttribute("StageLengthKm"))
	end
	local meshCache = {}
	local function build(t, ref, parent, dx)
		local o
		if t.c == "MeshPart" then
			local ok, mp = pcall(function() return game:GetService("InsertService"):CreateMeshPartAsync(t.mesh, Enum.CollisionFidelity.Box, Enum.RenderFidelity.Automatic) end)
			if ok then o = mp else o = Instance.new("Part") end
			if ok then o.TextureID = t.tex or ""; o.DoubleSided = t.dbl or false end
		else
			local ok, inst = pcall(Instance.new, t.c); if not ok then return nil end; o = inst
		end
		o.Name = t.n
		if t.at then for k, v in pairs(t.at) do o:SetAttribute(k, v) end end
		if o:IsA("BasePart") then
			o.Anchored = true; o.Size = Vector3.new(t.size[1], t.size[2], t.size[3]); o.Color = c3(t.col); o.Material = Enum.Material[t.mat]; o.MaterialVariant = t.mv or ""
			o.Transparency = t.tr; o.CanCollide = t.cc; o.CastShadow = t.cs; o.Reflectance = t.refl or 0
			if t.shape and o:IsA("Part") then o.Shape = Enum.PartType[t.shape] end
			o.CFrame = ref * (CFrame.new(dx, 0, 0) * CFrame.new(unpack(t.cf)))
		elseif o:IsA("Decal") then o.Texture = t.tex; o.Face = Enum.NormalId[t.face]; o.Transparency = t.tr; o.Color3 = c3(t.col); if o:IsA("Texture") then o.StudsPerTileU = t.su; o.StudsPerTileV = t.sv end
		elseif o:IsA("SurfaceGui") then o.Face = Enum.NormalId[t.face]; o.SizingMode = Enum.SurfaceGuiSizingMode[t.sizing]; o.CanvasSize = Vector2.new(t.canvas[1], t.canvas[2]); o.PixelsPerStud = t.pps; o.LightInfluence = t.li; o.Brightness = t.br; o.AlwaysOnTop = t.aot
		elseif o:IsA("GuiObject") then
			o.Size = UDim2.new(unpack(t.size)); o.Position = UDim2.new(unpack(t.pos)); o.AnchorPoint = Vector2.new(t.ap[1], t.ap[2]); o.BackgroundColor3 = c3(t.bg); o.BackgroundTransparency = t.bgt; o.BorderSizePixel = t.bsp; o.Visible = t.vis; o.ZIndex = t.z
			if o:IsA("TextLabel") then o.Text = t.text; o.TextColor3 = c3(t.tc); o.TextScaled = t.ts; o.TextSize = t.tsz; o.Font = Enum.Font[t.font]; o.TextStrokeTransparency = t.tst; o.TextTransparency = t.tt; o.RichText = t.rich; o.TextXAlignment = Enum.TextXAlignment[t.xa]; o.TextYAlignment = Enum.TextYAlignment[t.ya] end
		elseif o:IsA("LuaSourceContainer") then o.Source = t.src; if t.rc and o:IsA("Script") then o.RunContext = Enum.RunContext[t.rc] end; if t.en ~= nil then o.Enabled = t.en end
		end
		for _, ch in ipairs(t.k or {}) do local c = build(ch, ref, o, dx); if c then c.Parent = o end end
		return o
	end
	function K.props()
		local ts = workspace["RRC Timing System"]; local bricks = ts.Bricks; local R = K.route()
		local old = workspace:FindFirstChild("props"); if old then old:Destroy() end
		local props = Instance.new("Folder"); props.Name = "props"
		local fold = {}; for _, n in ipairs({ "Start Line", "Finish line", "Splits" }) do local f = Instance.new("Folder"); f.Name = n; f.Parent = props; fold[n] = f end
		local _, hb = K.root(); local gp = RaycastParams.new(); gp.FilterType = Enum.RaycastFilterType.Include; gp.FilterDescendantsInstances = { hb.Road, hb.Ground }
		local n, seated = 0, 0
		local function firstCf(t) if t.cf then return t.cf end; for _, ch in ipairs(t.k or {}) do local c = firstCf(ch); if c then return c end end end
		local function place(p, target, donorHalf, rename)
			local i = (target.Name == "Start") and K.i0 or (target.Name == "End" and K.i1 or K.secIdx[tonumber(target.Name:match("%d+"))])
			local cfx = firstCf(p.data); local side = (cfx and cfx[1] >= 0) and 1 or -1
			local dx = side * (R[i][4] / 2 - donorHalf)
			local o = build(p.data, target.CFrame, nil, dx); if not o then return end
			if rename then o.Name = rename end
			o.Parent = fold[p.folder]; n += 1
			-- seat on the ground: lowest point of the prop onto the hitbox surface under its centre
			local cf, size
			if o:IsA("Model") then cf, size = o:GetBoundingBox() elseif o:IsA("BasePart") then cf, size = o.CFrame, o.Size end
			if cf then
				local parts = o:IsA("BasePart") and { o } or {}
				for _, d in ipairs(o:GetDescendants()) do if d:IsA("BasePart") then parts[#parts + 1] = d end end
				local low = math.huge; for _, d in ipairs(parts) do low = math.min(low, d.Position.Y - d.Size.Y / 2) end
				local hit = workspace:Raycast(Vector3.new(cf.Position.X, cf.Position.Y + 200, cf.Position.Z), Vector3.new(0, -500, 0), gp)
				if hit and math.abs(size.X) < 40 and math.abs(size.Z) < 40 then local dy = hit.Position.Y - low; if math.abs(dy) < 30 then for _, d in ipairs(parts) do d.CFrame = d.CFrame + Vector3.new(0, dy, 0) end; seated += 1 end end
			end
		end
		for _, p in ipairs(D().props) do
			if p.brick == "Start" then place(p, bricks.Start, 15)
			elseif p.brick == "End" then place(p, bricks.End, 11)
			elseif p.brick == "Sector1" then for k = 1, #K.secIdx do place(p, bricks["Sector" .. k], 11, "Split_Sector" .. k) end end
			task.wait()
		end
		props.Parent = workspace
		return string.format("props placed %d, seated %d", n, seated)
	end
	-- minimum-curvature racing line (playbook section 6), from the Start brick to the End brick
	function K.path()
		local R = K.route(); local i0, i1 = K.i0, K.i1
		workspace:SetAttribute("SR_job", "path start")
		task.spawn(function()
			local ok, err = pcall(function()
				local src = {}; for i = i0, i1 do src[#src + 1] = { p = K.P(i), w = R[i][4] } end
				local cum = { 0 }; for i = 2, #src do cum[i] = cum[i - 1] + Vector3.new(src[i].p.X - src[i - 1].p.X, 0, src[i].p.Z - src[i - 1].p.Z).Magnitude end
				local total = cum[#cum]; local step = 3; local c = {}; local k = 1
				local s = 0
				while s <= total do
					while k < #src - 1 and cum[k + 1] < s do k += 1 end
					local f = math.clamp((s - cum[k]) / math.max(cum[k + 1] - cum[k], 1e-9), 0, 1)
					c[#c + 1] = { p = src[k].p:Lerp(src[k + 1].p, f), w = src[k].w + (src[k + 1].w - src[k].w) * f }; s += step
				end
				local m = #c; local nx, nz, lim, a = table.create(m, 0), table.create(m, 0), table.create(m, 0), table.create(m, 0)
				for i = 1, m do local p, q = c[math.max(1, i - 1)].p, c[math.min(m, i + 1)].p; local fx, fz = q.X - p.X, q.Z - p.Z; local L = math.sqrt(fx * fx + fz * fz); if L == 0 then L = 1 end; fx /= L; fz /= L; nx[i] = -fz; nz[i] = fx; lim[i] = math.max(0, c[i].w / 2 - 5.5) end
				local function px(i) return c[i].p.X + nx[i] * a[i] end
				local function pz(i) return c[i].p.Z + nz[i] * a[i] end
				for _, st in ipairs({ 32, 16, 8, 4, 2, 1 }) do
					local idx = {}; local i = 1; while i <= m do idx[#idx + 1] = i; i += st end; if idx[#idx] ~= m then idx[#idx + 1] = m end
					local q = #idx; local sweeps = st == 1 and 320 or 240; local w = table.create(q, 1)
					for it = 0, sweeps - 1 do
						if it % 8 == 0 then
							for u = 2, q - 1 do
								local h = math.max(0.5, (math.sqrt((px(idx[u]) - px(idx[u - 1])) ^ 2 + (pz(idx[u]) - pz(idx[u - 1])) ^ 2) + math.sqrt((px(idx[u + 1]) - px(idx[u])) ^ 2 + (pz(idx[u + 1]) - pz(idx[u])) ^ 2)) / 2)
								w[u] = 1 / (h * h * h)
							end
							w[1] = w[2]; w[q] = w[q - 1]
						end
						for u = 3, q - 2 do
							local i, im1, ip1, im2, ip2 = idx[u], idx[u - 1], idx[u + 1], idx[u - 2], idx[u + 2]
							local X, Z, n1, n2, w0, w1, w2 = c[i].p.X, c[i].p.Z, nx[i], nz[i], w[u - 1], w[u], w[u + 1]
							local q0 = (px(im2) - 2 * px(im1) + X) * n1 + (pz(im2) - 2 * pz(im1) + Z) * n2
							local q1 = (px(im1) + px(ip1) - 2 * X) * n1 + (pz(im1) + pz(ip1) - 2 * Z) * n2
							local q2 = (px(ip2) - 2 * px(ip1) + X) * n1 + (pz(ip2) - 2 * pz(ip1) + Z) * n2
							a[i] = math.clamp((2 * w1 * q1 - w0 * q0 - w2 * q2) / (w0 + 4 * w1 + w2), -lim[i], lim[i])
						end
						if q >= 4 then a[idx[2]] = math.clamp((a[idx[1]] + a[idx[3]]) / 2, -lim[idx[2]], lim[idx[2]]); a[idx[q - 1]] = math.clamp((a[idx[q]] + a[idx[q - 2]]) / 2, -lim[idx[q - 1]], lim[idx[q - 1]]) end
						if it % 20 == 0 then workspace:SetAttribute("SR_job", "path level " .. st .. " sweep " .. it); task.wait() end
					end
					for u = 1, q - 1 do local a0, a1 = idx[u], idx[u + 1]; for i2 = a0 + 1, a1 - 1 do local f = (i2 - a0) / (a1 - a0); a[i2] = math.clamp(a[a0] + (a[a1] - a[a0]) * f, -lim[i2], lim[i2]) end end
				end
				local line = {}; for i = 1, m do line[i] = Vector3.new(px(i), c[i].p.Y, pz(i)) end
				local function curv(Pt, i, g) local A, B, C = Pt[i - g], Pt[i], Pt[i + g]; local ax, az, bx, bz = B.X - A.X, B.Z - A.Z, C.X - B.X, C.Z - B.Z; local la, lb = math.sqrt(ax * ax + az * az), math.sqrt(bx * bx + bz * bz); if la < 1e-6 or lb < 1e-6 then return 0 end; return math.abs(ax * bz - az * bx) / (la * lb) / ((la + lb) / 2) end
				local cl = {}; for i = 1, m do cl[i] = c[i].p end
				local function stats(Pt) local L, bend, tight = 0, 0, 0; for i = 2, m do L += Vector3.new(Pt[i].X - Pt[i - 1].X, 0, Pt[i].Z - Pt[i - 1].Z).Magnitude end; for i = 4, m - 3 do local kk = curv(Pt, i, 3); bend += kk * step; if kk > 1 / 60 then tight += step end end; return L, bend, tight end
				local L0, B0, T0 = stats(cl); local L1, B1, T1 = stats(line); local mo = 0; for i = 1, m do mo = math.max(mo, math.abs(a[i])) end
				local old = workspace:FindFirstChild("PaceNote Path"); if old then old:Destroy() end
				local pf = Instance.new("Folder"); pf.Name = "PaceNote Path"; for kk, v in pairs(D().pathAttrs) do pf:SetAttribute(kk, v) end
				local nodes = { line[1] }; local acc = 0
				for i = 4, m - 3 do acc += (line[i] - line[i - 1]).Magnitude; local want = math.clamp(0.35 / math.max(curv(line, i, 3), 1e-4), 9, 32); if acc >= want then acc = 0; nodes[#nodes + 1] = line[i] end end
				nodes[#nodes + 1] = line[m]
				for i, p in ipairs(nodes) do local n = Instance.new("Part"); n.Name = tostring(i); n.Size = Vector3.new(2, 2, 2); n.Anchored = true; n.CanCollide = false; n.CanQuery = false; n.Transparency = 1; n.CastShadow = false; n.Position = p + Vector3.new(0, 1, 0); n.Parent = pf end
				pf.Parent = workspace
				local ts = workspace:FindFirstChild("RRC Timing System"); if ts then ts:SetAttribute("StageLengthKm", math.round(L1 / 2.92 / 10) / 100) end
				workspace:SetAttribute("SR_job", string.format("DONE path: %d nodes | length %.0f (centre %.0f) | bending %.0f%% of centre | studs tighter than R60: %.0f (centre %.0f) | largest offset %.1f | StageLengthKm %.2f", #nodes, L1, L0, 100 * B1 / B0, T1, T0, mo, L1 / 2.92 / 1000))
			end)
			if not ok then workspace:SetAttribute("SR_job", "ERR path " .. tostring(err)) end
		end)
		return "spawned"
	end
	function K.penalties()
		local R = K.route(); local i0, i1 = K.i0, K.i1; local bricks = workspace["RRC Timing System"].Bricks
		for _, b in ipairs(bricks:GetChildren()) do if b.Name:match("^Penalty") then b:Destroy() end end
		local hd = {}; for i = 1, #R do local f = K.Fw(i); hd[i] = math.atan2(f.X, -f.Z) end
		local function rad(i) local a, b = math.max(1, i - 4), math.min(#R, i + 4); local d = hd[b] - hd[a]; d = (d + math.pi) % (2 * math.pi) - math.pi; local L = (K.P(b) - K.P(a)).Magnitude; return math.abs(d) < 1e-4 and 1e6 or L / math.abs(d), d end
		local n = 0; local i = i0; local out = {}
		while i < i1 do
			local r, d = rad(i)
			if r < 75 then
				local j = i; local tot = 0; local best, bi = 1e9, i
				while j < i1 do local r2, d2 = rad(j); if r2 >= 75 then break end; if r2 < best then best, bi = r2, j end; j += 1 end
				local f0, f1 = K.Fw(i), K.Fw(j); local ang = math.deg(math.acos(math.clamp(f0:Dot(f1), -1, 1)))
				if ang >= 45 then
					local _, dd = rad(bi); local inside = (dd > 0) and K.Rt(bi) or -K.Rt(bi)   -- heading increases clockwise = right turn: inside is on the right
					local hw = R[bi][4] / 2; local L = 140
					local function clear(len)
						for t = 0, len, 6 do
							local q = K.P(bi) + inside * (hw + 9 + t)
							for m = 1, #R, 3 do if math.abs(m - bi) > 25 then local pm = K.P(m); if Vector3.new(pm.X - q.X, 0, pm.Z - q.Z).Magnitude < R[m][4] / 2 + 10 then return false end end end
						end
						return true
					end
					while L > 20 and not clear(L) do L -= 10 end
					if L > 20 then
						n += 1; local b = Instance.new("Part"); b.Name = "Penalty" .. n; b.Size = Vector3.new(L, 58, 1); b.Anchored = true; b.CanCollide = false; b.Transparency = 1; b.CastShadow = false
						local centre = K.P(bi) + inside * (hw + 9 + L / 2); local f = K.Fw(bi); f = Vector3.new(f.X, 0, f.Z).Unit
						b.CFrame = CFrame.lookAt(centre, centre + f); b:SetAttribute("TimingBrickType", "Penalty"); b:SetAttribute("PenaltyAmount", 5); b.Parent = bricks
						out[#out + 1] = string.format("%d@%.0fm %s %.0fdeg R%.0f L%d", n, R[bi][7], dd > 0 and "R" or "L", ang, best, L)
					end
				end
				i = j + 1
			else i += 1 end
		end
		-- none within a car width of any road
		local bad = 0
		for _, b in ipairs(bricks:GetChildren()) do if b.Name:match("^Penalty") then
			for m = 1, #R, 2 do local pm = K.P(m); local loc = b.CFrame:PointToObjectSpace(pm); if math.abs(loc.X) < b.Size.X / 2 + R[m][4] / 2 + 8.9 and math.abs(loc.Z) < 0.5 + R[m][4] / 2 and math.abs(loc.X) < b.Size.X / 2 + R[m][4] / 2 then bad += 1; break end end
		end end
		return "penalties " .. n .. " (too close to a road: " .. bad .. "): " .. table.concat(out, "; ")
	end
	function K.notes(apply)
		local ss = game:GetService("ServerStorage"); local old = ss:FindFirstChild("RRC_AutoNotes"); if old then old:Destroy() end
		local m = Instance.new("ModuleScript"); m.Name = "RRC_AutoNotes"; m.Source = K.get("kit/RRC_AutoNotes.lua"); m.Parent = ss
		local M = require(m); local r = M.run(apply)
		return type(r) == "string" and r or Http:JSONEncode(r or "nil")
	end
end
