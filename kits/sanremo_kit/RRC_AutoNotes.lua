-- RRC auto pace notes + speed zones, built from workspace["PaceNote Path"].
-- Output format is the RRC Pacenote Tool's: bricks in workspace["Pace Note System"], zones in PaceNote Path.SpeedZones.
-- Everything it creates carries the attribute Auto = true; a re-run only replaces those.
local M = {}
M.SLOW_AHEAD = 325 -- samples of 4 studs (1,300 studs): how far ahead a slow corner is called after a fast stretch
M.LEAD = 10 -- seconds between hearing a note and reaching its corner, at the estimated speed
local DS = 4
local STUDS_PER_M = 2.92
local GEAR = { {"1st",55}, {"2nd",85}, {"3rd",115}, {"4th",145}, {"5th",170} }
local RLIM = { 61, 124, 210, 307, 426 } -- radius (studs) upper bound for corner 1..5, above = 6
local DIST = { {50,"50"},{60,"60"},{80,"80"},{90,"90"},{100,"100"},{150,"150"},{200,"200"},{300,"300"},{500,"500"},{800,"800"},{1000,"1KM"} }

function M.run(apply)
	local HS = game:GetService("HttpService")
	local PF = workspace["PaceNote Path"]
	local K = {}
	for _, c in ipairs(PF:GetChildren()) do if c:IsA("BasePart") and tonumber(c.Name) then K[#K+1] = c end end
	table.sort(K, function(a, b) return tonumber(a.Name) < tonumber(b.Name) end)
	-- resample
	local Q = { K[1].Position }
	local carry = 0
	for i = 1, #K - 1 do
		local a, b = K[i].Position, K[i+1].Position
		local L = (b - a).Magnitude
		local d = DS - carry
		while d <= L do Q[#Q+1] = a:Lerp(b, d / L) d += DS end
		carry = L - (d - DS)
	end
	local n = #Q
	for pass = 1, 2 do
		local R = table.create(n)
		for i = 1, n do
			local lo, hi = math.max(1, i - 5), math.min(n, i + 5)
			local w = math.min(i - lo, hi - i)
			local s = Vector3.zero
			for j = i - w, i + w do s += Q[j] end
			R[i] = s / (2 * w + 1)
		end
		Q = R
	end
	-- elevation from the hitboxes
	local rp = RaycastParams.new() rp.FilterType = Enum.RaycastFilterType.Include
	local pol = workspace:FindFirstChild("RRC_Polish")
	rp.FilterDescendantsInstances = { pol and pol:FindFirstChild("Hitboxes") or workspace }
	for i = 1, n do
		local h = workspace:Raycast(Q[i] + Vector3.new(0, 40, 0), Vector3.new(0, -120, 0), rp)
		if h then Q[i] = Vector3.new(Q[i].X, h.Position.Y, Q[i].Z) end
		if i % 4000 == 0 then task.wait() end
	end
	-- heading (unwrapped) and curvature
	local th = table.create(n, 0)
	local prev
	for i = 1, n do
		local a, b = Q[math.max(1, i - 3)], Q[math.min(n, i + 3)]
		local ang = math.atan2(b.Z - a.Z, b.X - a.X)
		if prev then local d = ang - (prev % (2 * math.pi)) d = (d + math.pi) % (2 * math.pi) - math.pi ang = prev + d end
		th[i] = ang prev = ang
	end
	local kap = table.create(n, 0)
	for i = 1, n do local a, b = math.max(1, i - 3), math.min(n, i + 3) kap[i] = (th[b] - th[a]) / math.max(1, (b - a) * DS) end
	-- corner runs
	local K0 = 1 / 700
	local runs = {}
	local i = 1
	while i <= n do
		if math.abs(kap[i]) > K0 then
			local sg = kap[i] > 0 and 1 or -1
			local j = i
			while j < n and kap[j+1] * sg > K0 do j += 1 end
			local last = runs[#runs]
			if last and last.sg == sg and i - last.b <= 5 then last.b = j else runs[#runs+1] = { a = i, b = j, sg = sg } end
			i = j + 1
		else i += 1 end
	end
	local events = {}
	for _, r in ipairs(runs) do
		local ang = math.abs(th[r.b] - th[r.a])
		local L = (r.b - r.a) * DS
		local maxA = 0
		for k = r.a, r.b do local e = math.min(r.b, k + 15) maxA = math.max(maxA, math.abs(th[e] - th[k])) end
		local reff = math.min(math.max(L, DS), 60) / math.max(maxA, 1e-4)
		local deg = math.deg(ang)
		local num = 6
		for c = 1, 5 do if reff < RLIM[c] then num = c break end end
		if deg < 25 then num = math.min(6, num + 1) end
		local keep = deg >= 12 and not (num == 6 and deg < 20)
		if keep then
			local side = r.sg > 0 and "R" or "L"
			local word, caution, zone = num .. side, false, num
			if deg >= 135 and reff < 90 then word = "Hp" .. side caution = true zone = 1
			elseif deg >= 75 and deg <= 112 and reff < 50 then word = "Sq" .. side caution = true zone = 1 end
			local words = { word }
			if L > 250 and deg > 80 and word:sub(1, 2) ~= "Hp" then words[2] = "Long" end
			events[#events+1] = { a = r.a, b = r.b, words = words, corner = true, caution = caution, zone = zone, num = num, deg = deg, reff = reff }
		end
	end
	-- crests / jumps
	local Y = table.create(n)
	for i = 1, n do local lo, hi = math.max(1, i - 3), math.min(n, i + 3) local s = 0 for j = lo, hi do s += Q[j].Y end Y[i] = s / (hi - lo + 1) end
	local function slope(i) local a, b = math.max(1, i - 5), math.min(n, i + 5) return (Y[b] - Y[a]) / math.max(1, (b - a) * DS) end
	local cand = {}
	for i = 16, n - 16 do local d = slope(i - 10) - slope(i + 10) if d >= 0.13 then cand[#cand+1] = { i = i, d = d } end end
	table.sort(cand, function(a, b) return a.d > b.d end)
	local crests = {}
	for _, c in ipairs(cand) do
		local ok = true
		for _, e in ipairs(crests) do if math.abs(e.i - c.i) * DS < 180 then ok = false break end end
		if ok then crests[#crests+1] = c end
	end
	local nCr, nJp = 0, 0
	for _, c in ipairs(crests) do
		local w = c.d >= 0.26 and "Jp" or "Cr"
		if w == "Jp" then nJp += 1 else nCr += 1 end
		local inside
		for _, e in ipairs(events) do if e.corner and c.i >= e.a and c.i <= e.b then inside = e break end end
		if inside then if not inside.crest then inside.crest = true table.insert(inside.words, "Over") table.insert(inside.words, w) end
		else events[#events+1] = { a = c.i, b = c.i, words = { w }, corner = false, caution = (w == "Jp") } end
	end
	table.sort(events, function(a, b) return a.a < b.a end)
	-- groups
	local groups = {}
	local g
	for idx, e in ipairs(events) do
		local pe = events[idx - 1]
		local gap = pe and (e.a - pe.b) * DS or math.huge
		-- slow corners (3 or tighter, hairpins, squares) always get a note of their own; fast ones chain at most two
		local eSlow = e.corner and e.zone <= 3
		if g and gap < 140 and g.count < 2 and not eSlow and not g.slow then
			if e.corner or g.words[#g.words] ~= e.words[1] then
				table.insert(g.words, (not e.corner) and "Over" or (gap < 50 and "Into" or "And"))
				for _, w in ipairs(e.words) do table.insert(g.words, w) end
			end
			g.b = e.b g.count += 1 g.lastA = e.a
			g.caution = g.caution or e.caution
		else
			g = { a = e.a, b = e.b, lastA = e.a, words = {}, count = 1, caution = e.caution, slow = eSlow, pe = pe, gap = gap }
			local m = pe and gap / STUDS_PER_M or 0
			if m >= 40 then
				local best, bd = nil, math.huge
				for _, d in ipairs(DIST) do local x = math.abs(d[1] - m) if x < bd then best, bd = d[2], x end end
				table.insert(g.words, best)
				if m >= 200 and e.corner and e.num <= 2 then g.caution = true end
			end
			for _, w in ipairs(e.words) do table.insert(g.words, w) end
			groups[#groups+1] = g
		end
	end
	-- trigger positions: a fixed TIME ahead of the corner, using an estimate of the car's speed along the line
	-- (same model as the racing line: gear speed inside each zone, braking before it, accelerating after it),
	-- so notes sit closer to the corner in slow sections and further away on fast ones.
	local vmax, brake, accel = 130, 25, 8
	local V = table.create(n, vmax)
	for _, e in ipairs(events) do
		if e.corner and e.zone <= 5 then local vz = GEAR[e.zone][2] * 1.07 for k = e.a, e.b do V[k] = math.min(V[k], vz) end end
	end
	for k = n - 1, 1, -1 do V[k] = math.min(V[k], math.sqrt(V[k+1] ^ 2 + 2 * brake * DS)) end
	V[1] = math.min(V[1], 40)
	for k = 2, n do V[k] = math.min(V[k], math.sqrt(V[k-1] ^ 2 + 2 * accel * DS)) end
	local tm = table.create(n, 0)
	for k = 2, n do tm[k] = tm[k-1] + DS / math.max(V[k], 20) end
	local function idxAt(t)
		local lo, hi = 1, n
		while lo < hi do local mid = (lo + hi) // 2 if tm[mid] >= t then hi = mid else lo = mid + 1 end end
		return lo
	end
	local freeAt, lastEnd = 0, 2
	for j, G in ipairs(groups) do
		local T
		if G.slow then
			-- a slow corner after a straight or a fast corner: called a long way ahead (about 450 m) so there is time to brake
			T = G.a - M.SLOW_AHEAD
			local pe = G.pe
			if pe and pe.corner and pe.zone <= 3 then
				-- a slow corner after another slow corner: one call at a time, never before the previous corner
				-- (at its entry when the two are linked, otherwise at its exit)
				T = math.max(T, G.gap < 200 and math.min(pe.a, G.a - 90) or math.min(pe.b + 2, G.a - 110))
			end
		else
			local T0 = idxAt(tm[G.a] - M.LEAD)
			local vb = (G.a - T0) * DS / M.LEAD -- average approach speed, studs/s
			local lead = 6 + (M.LEAD - 6) * math.clamp((vb - 60) / 70, 0, 1)
			T = idxAt(math.max(tm[G.a] - lead, freeAt))
		end
		T = math.max(T, lastEnd + 3, 3)
		G.T = T
		G.leadT = tm[G.a] - tm[math.min(n, T)]
		lastEnd = T + (#G.words - 1) * 2
		freeAt = tm[math.min(n, T)] + #G.words * 0.9 + 0.8
	end
	local fin = { T = math.max(lastEnd + 3, n - 75), words = { "Finish" }, a = n, caution = false }
	groups[#groups+1] = fin
	-- report
	local hist, rep = {}, {}
	for _, e in ipairs(events) do local w = e.words[1] hist[w] = (hist[w] or 0) + 1 end
	local hk = {} for k, v in pairs(hist) do hk[#hk+1] = k .. "=" .. v end table.sort(hk)
	local leadMin, leadSum, late, short = math.huge, 0, 0, 0
	for j, G in ipairs(groups) do
		local lead = (G.a - G.T) * DS
		leadMin = math.min(leadMin, lead) leadSum += lead
		if lead < 150 then late += 1 end
		if j <= 45 then rep[#rep+1] = ("%d@%d(+%d studs, %.0fs) %s%s"):format(j, G.T * DS, lead, G.leadT or 0, table.concat(G.words, " "), G.caution and " !" or "") end
		if G.leadT and G.leadT < 5 and j < #groups then short = (short or 0) + 1 end
	end
	local zones = 0
	for _, e in ipairs(events) do if e.corner and e.zone <= 5 then zones += 1 end end
	local out = ("length=%d studs (%.1f km) corners+crests=%d notes=%d zones=%d Cr=%d Jp=%d lead avg=%d min=%d under150=%d\n%s\n%s"):format(
		n * DS, n * DS / STUDS_PER_M / 1000, #events, #groups, zones, nCr, nJp, leadSum / #groups, leadMin, late, table.concat(hk, " "), table.concat(rep, "\n"))
	out = "notes under 5 s ahead=" .. short .. " | " .. out
	if not apply then return out end
	-- write zones
	local zf = PF:FindFirstChild("SpeedZones") or Instance.new("Folder") zf.Name = "SpeedZones" zf.Parent = PF
	for _, c in ipairs(zf:GetChildren()) do if c:GetAttribute("Auto") then c:Destroy() end end
	for _, e in ipairs(events) do
		if e.corner and e.zone <= 5 then
			local c = Instance.new("Configuration") c.Name = "Zone"
			c:SetAttribute("StartPos", Q[e.a]) c:SetAttribute("EndPos", Q[e.b])
			c:SetAttribute("MaxKmh", GEAR[e.zone][2]) c:SetAttribute("Label", GEAR[e.zone][1]) c:SetAttribute("Auto", true)
			c.Parent = zf
		end
	end
	-- write bricks
	local nf = workspace:FindFirstChild("Pace Note System") or Instance.new("Folder") nf.Name = "Pace Note System" nf.Parent = workspace
	for _, c in ipairs(nf:GetChildren()) do if c:GetAttribute("Auto") then c:Destroy() end end
	local bricks = 0
	for _, G in ipairs(groups) do
		local id, text = HS:GenerateGUID(false), table.concat(G.words, " ")
		for j, w in ipairs(G.words) do
			local k = math.clamp(G.T + (j - 1) * 2, 2, n - 1)
			local dir = Q[k+1] - Q[k-1] dir = Vector3.new(dir.X, 0, dir.Z) dir = dir.Magnitude > 1e-3 and dir.Unit or Vector3.xAxis
			local p = Instance.new("Part") p.Name = w p.Material = Enum.Material.SmoothPlastic p.Color = Color3.fromRGB(255, 150, 0)
			p.Size = Vector3.new(1, 15, 40) p.Anchored = true p.CanCollide = false p.CanTouch = true p.CanQuery = false p.Transparency = 0.5 p.CastShadow = false
			p.CFrame = CFrame.fromMatrix(Q[k] + Vector3.new(0, 5, 0), dir, Vector3.yAxis)
			local cv = Instance.new("BoolValue") cv.Name = "CVal" cv.Value = G.caution and j == 1 cv.Parent = p
			local dv = Instance.new("BoolValue") dv.Name = "DCVal" dv.Value = false dv.Parent = p
			p:SetAttribute("NoteId", id) p:SetAttribute("Note", text) p:SetAttribute("Auto", true)
			p.Parent = nf bricks += 1
		end
	end
	game:GetService("ChangeHistoryService"):SetWaypoint("auto pace notes")
	return "APPLIED bricks=" .. bricks .. " | " .. out
end

-- replace the numbered points of workspace["PaceNote Path"] with the stored line for this stage
function M.place(key)
	local data = M.lines[key] if not data then return "no line for " .. tostring(key) end
	local PF = workspace:FindFirstChild("PaceNote Path") or Instance.new("Folder") PF.Name = "PaceNote Path" PF.Parent = workspace
	for _, c in ipairs(PF:GetChildren()) do if c:IsA("BasePart") then c:Destroy() end end
	local pol = workspace.RRC_Polish
	local function params(list, mode) local p = RaycastParams.new() p.FilterType = mode p.FilterDescendantsInstances = list return p end
	local pRoad = params({ pol.Hitboxes.Road }, Enum.RaycastFilterType.Include)
	local pHit = params({ pol.Hitboxes }, Enum.RaycastFilterType.Include)
	local ex = { PF } for _, n in ipairs({ "Vegetation", "Spectators", "JunctionArrows", "Fences", "Bales", "Machines", "MapMeshes", "Buildings", "Hitboxes" }) do local c = pol:FindFirstChild(n) if c then ex[#ex+1] = c end end
	local nf = workspace:FindFirstChild("Pace Note System") if nf then ex[#ex+1] = nf end
	local pAny = params(ex, Enum.RaycastFilterType.Exclude)
	local lastY, n, road, other, none = 0, 0, 0, 0, 0
	local buf = Instance.new("Folder")
	for xs, zs in data:gmatch("([%-%d%.]+),([%-%d%.]+)") do
		local x, z = tonumber(xs), tonumber(zs)
		local o, dn = Vector3.new(x, 6000, z), Vector3.new(0, -12000, 0)
		local h = workspace:Raycast(o, dn, pRoad)
		if h then road += 1 else
			local near = workspace:Raycast(Vector3.new(x, lastY + 40, z), Vector3.new(0, -90, 0), pAny)
			h = near or workspace:Raycast(o, dn, pHit)
			if h then other += 1 else none += 1 end
		end
		if h then lastY = h.Position.Y end
		n += 1
		local p = Instance.new("Part") p.Name = tostring(n) p.Shape = Enum.PartType.Ball p.Size = Vector3.new(2, 2, 2) p.Transparency = 1
		p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
		p.Position = Vector3.new(x, lastY, z) p.Parent = buf
		if n % 400 == 0 then for _, c in ipairs(buf:GetChildren()) do c.Parent = PF end task.wait() end
	end
	for _, c in ipairs(buf:GetChildren()) do c.Parent = PF end buf:Destroy()
	for k, v in pairs({ VMax = 180, BrakeDec = 45, Accel = 30, LatGrip = 55 }) do if PF:GetAttribute(k) == nil then PF:SetAttribute(k, v) end end
	return ("path nodes=%d on road=%d other surface=%d no ground=%d"):format(n, road, other, none)
end

M.lines = {}
M.signs = {}
return M
