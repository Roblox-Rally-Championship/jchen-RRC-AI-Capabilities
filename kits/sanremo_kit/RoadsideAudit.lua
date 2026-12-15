-- RoadsideAudit (RRC stage kit, pass 5 of Rallye Sanremo SS4 Apricale, 2026-11-28)
-- Automatic roadside check for any RRC stage built with the SR kit layout:
--   workspace.RRC_Polish.{Hitboxes.Road, MapMeshes (Road_*, Side_*, Grass_*, Meadow_*), RoadLines, VillageDressing, StageHardware, ...}
--
-- Checks
--   (a) footprint : every visible non-road part/model whose plan footprint lies over Hitboxes.Road
--                   (road lines, kerbs/gutters, painted marks, overhead banners and listed stage hardware excluded). Target 0.
--   (b) kerbs     : kerb / gutter / edge-line segments: gaps > 1 stud (between 1 and maxGap), height off the road hitbox > 0.2,
--                   yaw mismatch to the road tangent > 5 deg, segments lying inside the road (more than 2.5 studs in from the edge).
--   (c) coplanar  : sample points over the road; any two visible surfaces within 0.05 studs (road mesh vs side/ground mesh,
--                   road mesh vs road mesh, flat parts vs road mesh), plus any non-road mesh standing above the road surface.
--   (d) signs     : DirectionSign boards: arrow points towards the side road they name, the readable face looks at stage traffic.
--
-- Usage (edit mode, command bar or execute_luau):
--   local A = require(game.ServerStorage.SRA_Kit.RoadsideAudit:Clone())
--   A.start({ route = R, sides = S })        -- runs in a thread; progress in workspace attribute "RoadsideAudit"
--   ... later: A.result (table) / A.text (string)   or   _G.RoadsideAuditText
--   A.run(opts) does the same synchronously (may take several minutes on a full stage).
-- opts (all optional):
--   root        workspace.RRC_Polish
--   route       array of {x,y,z,width,rightX,rightZ[,chain]} (ex_route.txt rows). Without it the PaceNote Path nodes are used
--               (tangents only; width checks are skipped).
--   sides       array of {name=string, pts={Vector3,...}} side-road centre lines, first point at the stage road.
--   checks      {a=true,b=true,c=true,d=true}
--   step        coplanar sample spacing along the road (8)
--   inset       footprint inset in studs (0.25)
--   maxGap      gaps above this are treated as intended run ends (junction mouths) (8)
--   excludeNames  extra object names to skip in (a)
--   hardwareOnRoad names of deliberate on-road hardware (default SkidMarks, Chalk, StartLine, FinishLine, Split)

local A = {}

local DEFAULT_EXCLUDE_FOLDERS = { Hitboxes = true, MapMeshes = true, RoadLines = true }
local KERB_NAMES = { Gutter = true, Kerb = true, EdgeLine = true, Line = true, KerbStrip = true }
local HW_ON_ROAD = { SkidMarks = true, Chalk = true, StartLine = true, FinishLine = true, Split = true, Banner = true }

local function hpos(v) return Vector3.new(v.X, 0, v.Z) end

-- ---------- route helpers ----------
local function buildRoute(opts, root)
	local R = {}
	if opts.route then
		for i, v in ipairs(opts.route) do
			R[i] = { p = Vector3.new(v[1], v[2], v[3]), w = v[4], r = Vector3.new(v[5], 0, v[6]).Unit, ch = v[7] }
		end
	else
		local pn = workspace:FindFirstChild("PaceNote Path")
		local nodes = {}
		if pn then for _, c in ipairs(pn:GetChildren()) do local k = tonumber(c.Name); if k and c:IsA("BasePart") then nodes[#nodes + 1] = { k, c.Position } end end end
		table.sort(nodes, function(a, b) return a[1] < b[1] end)
		for i, n in ipairs(nodes) do R[i] = { p = n[2] } end
		for i = 1, #R do
			local a, b = R[math.max(1, i - 1)].p, R[math.min(#R, i + 1)].p
			local f = hpos(b - a); f = f.Magnitude > 0 and f.Unit or Vector3.xAxis
			R[i].r = Vector3.new(-f.Z, 0, f.X)
		end
	end
	local C = 32; local H = {}
	for i, v in ipairs(R) do local k = math.floor(v.p.X / C) .. "," .. math.floor(v.p.Z / C); local l = H[k]; if not l then l = {}; H[k] = l end; l[#l + 1] = i end
	local function near(x, z)
		local cx, cz = math.floor(x / C), math.floor(z / C); local best, bi = math.huge, nil
		for r = 0, 60 do
			for dx = -r, r do for dz = -r, r do if math.max(math.abs(dx), math.abs(dz)) == r then
				local l = H[(cx + dx) .. "," .. (cz + dz)]
				if l then for _, i in ipairs(l) do local d = (R[i].p.X - x) ^ 2 + (R[i].p.Z - z) ^ 2; if d < best then best, bi = d, i end end end
			end end end
			if bi and (r * C) ^ 2 > best then break end
		end
		return bi, math.sqrt(best)
	end
	local function fwd(i) local a, b = R[math.max(1, i - 1)].p, R[math.min(#R, i + 1)].p; local f = hpos(b - a); return f.Magnitude > 0 and f.Unit or Vector3.xAxis end
	-- tangent at the projection of q on the centre line near i (vertex tangents interpolated along the segment)
	local function tangentAt(i, q)
		local best, bt, bj = math.huge, 0, i
		for _, j in ipairs({ i - 1, i }) do
			if j >= 1 and j < #R then
				local a, b = hpos(R[j].p), hpos(R[j + 1].p); local ab = b - a
				local t = math.clamp((hpos(q) - a):Dot(ab) / math.max(ab:Dot(ab), 1e-6), 0, 1)
				local d = (hpos(q) - (a + ab * t)).Magnitude
				if d < best then best, bt, bj = d, t, j end
			end
		end
		local f = fwd(bj):Lerp(fwd(math.min(#R, bj + 1)), bt)
		return f.Magnitude > 0 and f.Unit or fwd(i)
	end
	return R, near, fwd, tangentAt
end

-- ---------- road hitbox spatial hash (plan AABBs) ----------
local function aabb(part)
	local cf, s = part.CFrame, part.Size / 2
	local mn, mx = Vector3.new(math.huge, math.huge, math.huge), Vector3.new(-math.huge, -math.huge, -math.huge)
	for _, sx in ipairs({ -1, 1 }) do for _, sy in ipairs({ -1, 1 }) do for _, sz in ipairs({ -1, 1 }) do
		local p = cf * Vector3.new(s.X * sx, s.Y * sy, s.Z * sz); mn = mn:Min(p); mx = mx:Max(p)
	end end end
	return mn, mx
end
local function roadHash(roadFolder)
	local C = 24; local H = {}
	for _, p in ipairs(roadFolder:GetDescendants()) do
		if p:IsA("BasePart") then
			local mn, mx = aabb(p)
			for cx = math.floor(mn.X / C), math.floor(mx.X / C) do for cz = math.floor(mn.Z / C), math.floor(mx.Z / C) do H[cx * 1000003 + cz] = true end end
		end
	end
	return function(mn, mx)
		for cx = math.floor(mn.X / C), math.floor(mx.X / C) do for cz = math.floor(mn.Z / C), math.floor(mx.Z / C) do if H[cx * 1000003 + cz] then return true end end end
		return false
	end
end

local function rayRoad(params, x, z, yTop, yBot)
	local res = workspace:Raycast(Vector3.new(x, yTop, z), Vector3.new(0, yBot - yTop, 0), params)
	return res
end

-- ---------- (a) footprint ----------
local function checkFootprint(o, root, ctx)
	local roadParams = ctx.roadParams
	local inset = o.inset or 0.25
	local exclude = {}; for _, n in ipairs(o.excludeNames or {}) do exclude[n] = true end
	local onRoadHW = {}; for k in pairs(HW_ON_ROAD) do onRoadHW[k] = true end; for _, n in ipairs(o.hardwareOnRoad or {}) do onRoadHW[n] = true end
	local byCat, offenders, objCount, partCount, rays = {}, {}, 0, 0, 0
	local cardFolders = o.cardFolders or { VegCards = true, VegFar = true }
	local objEdge = {} -- obj -> {folder, worst edge distance (studs outside the painted edge; negative = on the asphalt), hit}
	local function objectOf(part, folder)
		local x = part
		while x.Parent and x.Parent ~= folder do x = x.Parent end
		-- vegetation chunks are folders of single cards: the card is the object
		if cardFolders[folder.Name] and x ~= part and (x:IsA("Folder") or x.Name == "Chunk") then return part end
		return x
	end
	local n = 0
	for _, folder in ipairs(root:GetChildren()) do
		if not DEFAULT_EXCLUDE_FOLDERS[folder.Name] and not (o.excludeFolders and o.excludeFolders[folder.Name]) then
			for _, part in ipairs(folder:GetDescendants()) do
				if part:IsA("BasePart") and part.Transparency < 0.95 then
					local obj = objectOf(part, folder)
					local nm = obj.Name
					local skip = exclude[nm] or KERB_NAMES[nm] or KERB_NAMES[part.Name]
					if folder.Name == "StageHardware" and onRoadHW[nm] then skip = true end
					if not skip then
						n += 1; if n % 1500 == 0 then task.wait(); if ctx.progress then ctx.progress("a " .. n) end end
						local mn, mx = aabb(part)
						if ctx.nearRoad(mn - Vector3.new(1, 0, 1), mx + Vector3.new(1, 0, 1)) then
							partCount += 1
							local cf, s = part.CFrame, part.Size
							-- plan footprint: project the part's box on the horizontal plane through its yaw
							local look = hpos(cf.LookVector); local right = hpos(cf.RightVector); local up = hpos(cf.UpVector)
							-- choose the two horizontal-most axes
							local axes = { { right, s.X }, { up, s.Y }, { look, s.Z } }
							table.sort(axes, function(a, b) return a[1].Magnitude > b[1].Magnitude end)
							local a1, a2 = axes[1], axes[2]
							local e1 = math.max(0, a1[2] / 2 * a1[1].Magnitude - inset); local e2 = math.max(0, a2[2] / 2 * a2[1].Magnitude - inset)
							if cardFolders[folder.Name] and s.Y > (o.cardTreeHeight or 12) then
								-- tall tree card: the crown may hang over the road; only the trunk zone is a footprint
								local tz = math.max(0.5, (o.trunkFrac or 0.12) * math.max(s.X, s.Z)); e1 = math.min(e1, tz); e2 = math.min(e2, tz)
							end
							local u1 = a1[1].Magnitude > 0 and a1[1].Unit or Vector3.xAxis; local u2 = a2[1].Magnitude > 0 and a2[1].Unit or Vector3.zAxis
							local c = cf.Position
							local pts = { c }
							local n1 = math.max(1, math.ceil(e1 / 1.5)); local n2 = math.max(1, math.ceil(e2 / 1.5))
							if cardFolders[folder.Name] then
								-- vegetation cards are round: sample a circle, not the bounding square
								local rr = math.min(e1, e2)
								for k = 0, 11 do local a = k * math.pi / 6; pts[#pts + 1] = c + u1 * (rr * math.cos(a)) + u2 * (rr * math.sin(a)) end
							else
								for i = -n1, n1, (n1 > 1 and 1 or 2) do for j = -n2, n2, (n2 > 1 and 1 or 2) do
									if math.abs(i) == n1 or math.abs(j) == n2 then pts[#pts + 1] = c + u1 * (e1 * i / n1) + u2 * (e2 * j / n2) end
								end end
							end
							for _, p in ipairs(pts) do
								rays += 1
								local r = rayRoad(roadParams, p.X, p.Z, mx.Y + 3, mn.Y - 4)
								if r and not (mn.Y > r.Position.Y + 10) then -- (overhead banners and wires are not footprints)
									local edge = 0
									local i = ctx.near(p.X, p.Z); local v = ctx.R[i]
									if v and v.w then edge = math.abs((Vector3.new(p.X, v.p.Y, p.Z) - v.p):Dot(v.r)) - v.w / 2 end
									local e = objEdge[obj]
									if not e then e = { folder.Name, edge, r.Position, i }; objEdge[obj] = e
									elseif edge < e[2] then e[2] = edge; e[3] = r.Position; e[4] = i end
								end
							end
						end
					end
				end
			end
		end
	end
	-- classify: on the asphalt (inside the painted edge + edgeTol) or only on the hitbox margin beyond the asphalt edge
	local edgeTol = o.edgeTol or 0.3
	local onAsphalt, marginOnly, byCatM = 0, 0, {}
	for obj, e in pairs(objEdge) do
		objCount += 1
		if e[2] <= edgeTol then onAsphalt += 1; byCat[e[1]] = (byCat[e[1]] or 0) + 1 else marginOnly += 1; byCatM[e[1]] = (byCatM[e[1]] or 0) + 1 end
		if #offenders < (o.maxList or 600) then
			offenders[#offenders + 1] = { obj = obj, name = e[1] .. "/" .. obj.Name, pos = e[3], i = e[4], ch = ctx.R[e[4]] and ctx.R[e[4]].ch, edge = e[2] }
		end
	end
	table.sort(offenders, function(a, b) return a.edge < b.edge end)
	return { objects = objCount, onAsphalt = onAsphalt, marginOnly = marginOnly, partsTested = partCount, rays = rays, byCategory = byCat, byCategoryMargin = byCatM, offenders = offenders }
end

-- ---------- (b) kerb / edge-line continuity ----------
local function kerbParts(o, root)
	if o.kerbParts then return o.kerbParts end
	local groups = {}
	local rl = root:FindFirstChild("RoadLines")
	if rl then for _, m in ipairs(rl:GetChildren()) do
		local g = {}; for _, p in ipairs(m:IsA("BasePart") and { m } or m:GetDescendants()) do if p:IsA("BasePart") and p.Transparency < 0.95 then g[#g + 1] = p end end
		groups["RoadLines/" .. m.Name] = g
	end end
	for _, f in ipairs(root:GetChildren()) do
		if f.Name ~= "RoadLines" and f.Name ~= "Hitboxes" and f.Name ~= "MapMeshes" then
			for _, p in ipairs(f:GetDescendants()) do
				if p:IsA("BasePart") and (p.Name == "Gutter" or p.Name == "Kerb" or p.Name == "KerbStrip") and p.Transparency < 0.95 then
					local key = f.Name .. "/" .. p.Name .. (p:GetAttribute("Side") and ("_" .. tostring(p:GetAttribute("Side"))) or "")
					groups[key] = groups[key] or {}; table.insert(groups[key], p)
				end
			end
		end
	end
	return groups
end
local function segOf(p)
	local cf, s = p.CFrame, p.Size
	local axis, len, wid
	if s.Z >= s.X then axis = cf.LookVector; len = s.Z; wid = s.X else axis = cf.RightVector; len = s.X; wid = s.Z end
	return cf.Position - axis * len / 2, cf.Position + axis * len / 2, axis, len, wid, s.Y
end
local function checkKerbs(o, root, ctx)
	local groups = kerbParts(o, root)
	local maxGap = o.maxGap or 8
	local res = { segments = 0, gaps = 0, runEnds = 0, heightOff = 0, offRoad = 0, yaw = 0, inside = 0, list = {} }
	local function note(kind, p, extra)
		if #res.list < (o.maxList or 400) then local i = ctx.near(p.X, p.Z); res.list[#res.list + 1] = { kind = kind, pos = p, i = i, ch = ctx.R[i] and ctx.R[i].ch, extra = extra } end
	end
	local nn = 0
	for gname, parts in pairs(groups) do
		local C = 8; local H = {}
		local S = {}
		for k, p in ipairs(parts) do
			local a, b, axis, len, wid, th = segOf(p)
			S[k] = { a = a, b = b, axis = axis, len = len, wid = wid, th = th, p = p }
			for _, q in ipairs({ a, b, p.Position }) do local key = math.floor(q.X / C) .. "," .. math.floor(q.Z / C); H[key] = H[key] or {}; table.insert(H[key], k) end
		end
		local function nearSegs(q, rad)
			local out, seenk = {}, {}
			for dx = -math.ceil(rad / C), math.ceil(rad / C) do for dz = -math.ceil(rad / C), math.ceil(rad / C) do
				local l = H[(math.floor(q.X / C) + dx) .. "," .. (math.floor(q.Z / C) + dz)]
				if l then for _, k in ipairs(l) do if not seenk[k] then seenk[k] = true; out[#out + 1] = k end end end
			end end
			return out
		end
		local function distToSeg(q, s)
			local ab = s.b - s.a; local t = math.clamp((q - s.a):Dot(ab) / math.max(ab:Dot(ab), 1e-6), 0, 1)
			return (q - (s.a + ab * t)).Magnitude
		end
		for k, s in ipairs(S) do
			res.segments += 1; nn += 1; if nn % 1500 == 0 then task.wait(); if ctx.progress then ctx.progress("b " .. nn) end end
			-- gaps
			for ei, e in ipairs({ s.a, s.b }) do
				-- only segments that continue beyond this end count (not the neighbour this segment overlaps behind it)
				local outward = (ei == 1) and -s.axis or s.axis
				local best = math.huge
				for _, j in ipairs(nearSegs(e, maxGap + s.len)) do
					if j ~= k then
						local sj = S[j]; local ab = sj.b - sj.a; local t = math.clamp((e - sj.a):Dot(ab) / math.max(ab:Dot(ab), 1e-6), 0, 1)
						local q = sj.a + ab * t
						local far = (sj.a - e):Dot(outward) > 0.3 or (sj.b - e):Dot(outward) > 0.3
						if far then best = math.min(best, (q - e).Magnitude) end
					end
				end
				if best <= 1 then
				elseif best <= maxGap then res.gaps += 1; note("gap", e, string.format("%.2f", best))
				else res.runEnds += 1 end
			end
			-- height + yaw + inside, at three points
			local bad = false
			for _, t in ipairs({ 0.1, 0.5, 0.9 }) do
				local q = s.a:Lerp(s.b, t)
				local r = rayRoad(ctx.roadParams, q.X, q.Z, q.Y + 3, q.Y - 3)
				local bottom = q.Y - s.th / 2
				if not r then if not bad then res.offRoad += 1; note("offroad", q); bad = true end
				elseif (bottom - r.Position.Y) > 0.2 or (q.Y + s.th / 2) < r.Position.Y - 0.01 then
					if not bad then res.heightOff += 1; note("height", q, string.format("%.2f", bottom - r.Position.Y)); bad = true end
				end
			end
			local mid = (s.a + s.b) / 2
			local i = ctx.near(mid.X, mid.Z)
			if i then
				local f = ctx.tangentAt(i, mid); local ax = hpos(s.axis); ax = ax.Magnitude > 0 and ax.Unit or f
				local ang = math.deg(math.acos(math.clamp(math.abs(ax:Dot(f)), 0, 1)))
				if ang > 5 then res.yaw += 1; note("yaw", mid, string.format("%.1f", ang)) end
				local v = ctx.R[i]
				if v.w then
					local lat = math.abs((mid - v.p):Dot(v.r))
					if lat < v.w / 2 - 2.5 then res.inside += 1; note("inside", mid, string.format("lat %.1f hw %.1f", lat, v.w / 2)) end
				end
			end
		end
	end
	return res
end

-- ---------- (c) coplanar surfaces ----------
local function loadTris(m)
	local AS = game:GetService("AssetService")
	local ok, em = pcall(function() return AS:CreateEditableMeshAsync(Content.fromUri(m.MeshId)) end)
	if not ok then return nil end
	local sc = m.Size / m.MeshSize; local cf = m.CFrame
	local P = {}
	for _, vid in ipairs(em:GetVertices()) do P[vid] = cf * (em:GetPosition(vid) * sc) end
	local T = {}
	for _, fid in ipairs(em:GetFaces()) do local vs = em:GetFaceVertices(fid); T[#T + 1] = { P[vs[1]], P[vs[2]], P[vs[3]] } end
	em:Destroy()
	return T
end
local function baryY(t, x, z, eps)
	local a, b, c = t[1], t[2], t[3]
	local d = (b.Z - c.Z) * (a.X - c.X) + (c.X - b.X) * (a.Z - c.Z); if math.abs(d) < 1e-9 then return nil end
	local l1 = ((b.Z - c.Z) * (x - c.X) + (c.X - b.X) * (z - c.Z)) / d
	local l2 = ((c.Z - a.Z) * (x - c.X) + (a.X - c.X) * (z - c.Z)) / d
	local l3 = 1 - l1 - l2
	if l1 < eps or l2 < eps or l3 < eps then return nil end
	return l1 * a.Y + l2 * b.Y + l3 * c.Y
end
local function checkCoplanar(o, root, ctx)
	local meshes = root:FindFirstChild("MapMeshes")
	local R = ctx.R
	local res = { samples = 0, coplanar = 0, meshAbove = 0, roadDup = 0, partCoplanar = 0, byKind = {}, list = {} }
	if not meshes or not R[1] or not R[1].w then res.skipped = "needs MapMeshes and a route with widths"; return res end
	-- which cells does the road cover (plan)
	local C = 16; local roadCells = {}
	for _, v in ipairs(R) do
		local hw = v.w / 2 + 2
		for _, s in ipairs({ -1, 0, 1 }) do local q = v.p + v.r * hw * s; roadCells[math.floor(q.X / C) * 1000003 + math.floor(q.Z / C)] = true end
	end
	local H = {} -- cell -> list of {tri, meshName, kind}
	local function add(t, name, kind)
		local x0 = math.min(t[1].X, t[2].X, t[3].X); local x1 = math.max(t[1].X, t[2].X, t[3].X)
		local z0 = math.min(t[1].Z, t[2].Z, t[3].Z); local z1 = math.max(t[1].Z, t[2].Z, t[3].Z)
		local keep = false
		for cx = math.floor(x0 / C), math.floor(x1 / C) do for cz = math.floor(z0 / C), math.floor(z1 / C) do if roadCells[cx * 1000003 + cz] then keep = true end end end
		if not keep then return end
		for cx = math.floor(x0 / C), math.floor(x1 / C) do for cz = math.floor(z0 / C), math.floor(z1 / C) do
			local k = cx * 1000003 + cz; if roadCells[k] then local l = H[k]; if not l then l = {}; H[k] = l end; l[#l + 1] = { t, name, kind } end
		end end
	end
	local n = 0
	local roadPrefix = o.roadPrefix or "Road_"
	for _, m in ipairs(meshes:GetChildren()) do
		if m:IsA("MeshPart") and m.Transparency < 0.95 then
			-- quick plan overlap with the road
			local mn, mx = aabb(m)
			local hit = false
			for cx = math.floor(mn.X / C), math.floor(mx.X / C) do for cz = math.floor(mn.Z / C), math.floor(mx.Z / C) do if roadCells[cx * 1000003 + cz] then hit = true end end end
			if hit or m.Name:sub(1, #roadPrefix) == roadPrefix then
				local T = loadTris(m)
				if T then
					local kind = m.Name:sub(1, #roadPrefix) == roadPrefix and "road" or (m.Name:match("^(%a+)_") or "mesh")
					for _, t in ipairs(T) do add(t, m.Name, kind) end
				end
				n += 1; if n % 4 == 0 then task.wait(); if ctx.progress then ctx.progress("c load " .. n) end end
			end
		end
	end
	-- visible flat parts over the road (not hitboxes)
	local partParams = RaycastParams.new(); partParams.FilterType = Enum.RaycastFilterType.Exclude
	local hb = root:FindFirstChild("Hitboxes")
	local ex = { meshes }; if hb then ex[#ex + 1] = hb end
	local pn = workspace:FindFirstChild("PaceNote Path"); if pn then ex[#ex + 1] = pn end
	local ps = workspace:FindFirstChild("Pace Note System"); if ps then ex[#ex + 1] = ps end
	partParams.FilterDescendantsInstances = ex
	local step = o.step or 8
	local acc = 0
	local function note(kind, q, extra)
		res.byKind[kind] = (res.byKind[kind] or 0) + 1
		if #res.list < (o.maxList or 400) then local i = ctx.near(q.X, q.Z); res.list[#res.list + 1] = { kind = kind, pos = q, i = i, ch = R[i] and R[i].ch, extra = extra } end
	end
	for i = 2, #R do
		acc += (R[i].p - R[i - 1].p).Magnitude
		if acc >= step then
			acc = 0
			local v = R[i]; local hw = v.w / 2
			for _, f in ipairs({ -0.97, -0.9, -0.5, 0, 0.5, 0.9, 0.97 }) do
				local q = v.p + v.r * (hw * f)
				local l = H[math.floor(q.X / C) * 1000003 + math.floor(q.Z / C)]
				res.samples += 1
				local roads, others = {}, {}
				if l then for _, e in ipairs(l) do
					local y = baryY(e[1], q.X, q.Z, 1e-3)
					if y then if e[3] == "road" then roads[#roads + 1] = { y, e[2] } else others[#others + 1] = { y, e[2], e[3] } end end
				end end
				local ry = nil; for _, r in ipairs(roads) do if not ry or r[1] > ry then ry = r[1] end end
				if ry then
					local flagged = false
					for _, r in ipairs(roads) do for _, r2 in ipairs(roads) do
						if r[2] < r2[2] and math.abs(r[1] - r2[1]) < 0.05 and not flagged then res.roadDup += 1; res.coplanar += 1; note("road-road", q, r[2] .. "/" .. r2[2]); flagged = true end
					end end
					for _, x in ipairs(others) do
						if not flagged and math.abs(x[1] - ry) < 0.05 then res.coplanar += 1; note("road-" .. x[3], q, x[2] .. string.format(" dy %.3f", x[1] - ry)); flagged = true
						elseif not flagged and x[1] - ry >= 0.05 then res.meshAbove += 1; note(x[3] .. "-above-road", q, x[2] .. string.format(" dy %.2f", x[1] - ry)); flagged = true end
					end
					-- flat parts lying on the road: top within 0.05 of the road mesh or of each other
					if not flagged then
						local r = workspace:Raycast(Vector3.new(q.X, ry + 2, q.Z), Vector3.new(0, -2.5, 0), partParams)
						if r and r.Instance and r.Instance.Transparency < 0.95 then
							local top = r.Position.Y
							if math.abs(top - ry) < 0.05 then res.partCoplanar += 1; res.coplanar += 1; note("part-road", q, r.Instance:GetFullName():sub(-60) .. string.format(" dy %.3f", top - ry)) end
						end
					end
				end
			end
			if i % 400 == 0 then task.wait(); if ctx.progress then ctx.progress("c " .. i) end end
		end
	end
	-- kerbs / gutters / edge lines against the road mesh (they are often CanQuery off, so rays miss them)
	res.kerbChecked, res.kerbLow = 0, 0
	local nk = 0
	for _, parts in pairs(kerbParts(o, root)) do
		for _, p in ipairs(parts) do
			local q = p.Position
			local l = H[math.floor(q.X / C) * 1000003 + math.floor(q.Z / C)]
			local ry = nil
			if l then for _, e in ipairs(l) do if e[3] == "road" then local y = baryY(e[1], q.X, q.Z, -1e-3); if y and (not ry or y > ry) then ry = y end end end end
			if ry then
				res.kerbChecked += 1
				local top = (p.CFrame * Vector3.new(0, p.Size.Y / 2, 0)).Y
				if top - ry < 0.05 then res.kerbLow += 1; res.coplanar += 1; note("kerb-road", q, string.format("%s top-road %.3f", p.Name, top - ry)) end
			end
			nk += 1; if nk % 3000 == 0 then task.wait() end
		end
	end
	return res
end

-- ---------- (d) signs facing ----------
local function checkSigns(o, root, ctx)
	local res = { signs = 0, ok = 0, wrongArrow = 0, wrongFace = 0, noArrow = 0, noSide = 0, list = {} }
	local sh = root:FindFirstChild("StageHardware"); if not sh then return res end
	local sides = o.sides or {}
	local function sideFor(sign, text)
		local want = sign:GetAttribute("Side")
		local best, bd = nil, math.huge
		local p = sign:GetPivot().Position
		for _, s in ipairs(sides) do
			local match = (want and s.name == want) or (not want and text and s.name ~= "" and text:lower():find(s.name:lower(), 1, true))
			if match then local d = (hpos(s.pts[1]) - hpos(p)).Magnitude; if d < bd then best, bd = s, d end end
		end
		return best, bd
	end
	for _, m in ipairs(sh:GetChildren()) do
		if m.Name == "DirectionSign" then
			res.signs += 1
			local board = m:FindFirstChild("Board"); local tip = m:FindFirstChild("Tip")
			local text = ""; for _, d in ipairs(m:GetDescendants()) do if d:IsA("TextLabel") then text = d.Text break end end
			local s, sd = sideFor(m, text)
			local p = m:GetPivot().Position
			local i = ctx.near(p.X, p.Z)
			local entry = { sign = m, text = text, pos = p, i = i, ch = ctx.R[i] and ctx.R[i].ch }
			if not s then res.noSide += 1; entry.kind = "noSide"
			elseif not (board and tip) then res.noArrow += 1; entry.kind = "noArrow"
			else
				-- side direction: from the mouth (first point) 40 studs along the side road
				local a = s.pts[1]; local b = s.pts[#s.pts]; local acc = 0
				for k = 2, #s.pts do acc += (s.pts[k] - s.pts[k - 1]).Magnitude; if acc >= 40 then b = s.pts[k]; break end end
				local sdir = hpos(b - a).Unit
				local adir = hpos(tip.Position - board.Position).Unit
				local f = ctx.fwd(i)
				local face = hpos(board.CFrame.LookVector).Unit -- readable face = Front
				entry.arrowDot = adir:Dot(sdir); entry.faceDot = face:Dot(-f)
				local okA = entry.arrowDot > 0.2
				local okF = entry.faceDot > 0.2
				if not okA then res.wrongArrow += 1 end
				if not okF then res.wrongFace += 1 end
				if okA and okF then res.ok += 1 end
				entry.kind = (okA and okF) and "ok" or ((not okA) and "wrongArrow" or "wrongFace")
			end
			res.list[#res.list + 1] = entry
		end
	end
	return res
end

-- ---------- driver ----------
function A.run(o)
	o = o or {}
	local root = o.root or workspace:FindFirstChild("RRC_Polish")
	assert(root, "RRC_Polish not found")
	local roadFolder = o.roadHitbox or root.Hitboxes.Road
	local R, near, fwd, tangentAt = buildRoute(o, root)
	local roadParams = RaycastParams.new(); roadParams.FilterType = Enum.RaycastFilterType.Include; roadParams.FilterDescendantsInstances = { roadFolder }
	local ctx = { R = R, near = near, fwd = fwd, tangentAt = tangentAt, roadParams = roadParams, nearRoad = roadHash(roadFolder) }
	ctx.progress = function(s) workspace:SetAttribute("RoadsideAudit", s) end
	local checks = o.checks or { a = true, b = true, c = true, d = true }
	local out = { time = os.time() }
	if checks.a then ctx.progress("a"); out.a = checkFootprint(o, root, ctx) end
	if checks.b then ctx.progress("b"); out.b = checkKerbs(o, root, ctx) end
	if checks.c then ctx.progress("c"); out.c = checkCoplanar(o, root, ctx) end
	if checks.d then ctx.progress("d"); out.d = checkSigns(o, root, ctx) end
	A.result = out
	A.text = A.format(out)
	_G.RoadsideAudit = out; _G.RoadsideAuditText = A.text
	ctx.progress("done")
	return out
end
function A.start(o) workspace:SetAttribute("RoadsideAudit", "start"); task.spawn(function() local ok, e = pcall(A.run, o); if not ok then workspace:SetAttribute("RoadsideAudit", "error: " .. tostring(e)) end end) end
function A.format(out)
	local t = {}
	if out.a then
		local cats = {}; for k, v in pairs(out.a.byCategory) do cats[#cats + 1] = k .. " " .. v end
		local catm = {}; for k, v in pairs(out.a.byCategoryMargin) do catm[#catm + 1] = k .. " " .. v end
		t[#t + 1] = string.format("(a) footprint over Hitboxes.Road: %d objects; on the asphalt %d [%s]; only on the hitbox margin outside the painted edge %d [%s] (%d parts near the road, %d rays)", out.a.objects, out.a.onAsphalt, table.concat(cats, ", "), out.a.marginOnly, table.concat(catm, ", "), out.a.partsTested, out.a.rays)
	end
	if out.b then t[#t + 1] = string.format("(b) kerbs/edge lines: %d segments; gaps 1-8 studs %d; height off >0.2 %d; off the road %d; yaw >5deg %d; inside the road %d; run ends %d", out.b.segments, out.b.gaps, out.b.heightOff, out.b.offRoad, out.b.yaw, out.b.inside, out.b.runEnds) end
	if out.c then
		if out.c.skipped then t[#t + 1] = "(c) coplanar: skipped (" .. out.c.skipped .. ")" else
			local ks = {}; for k, v in pairs(out.c.byKind) do ks[#ks + 1] = k .. " " .. v end
			t[#t + 1] = string.format("(c) coplanar: %d samples + %d kerb parts; within 0.05: %d (road-road %d, parts %d, kerbs %d); non-road mesh above road %d [%s]", out.c.samples, out.c.kerbChecked or 0, out.c.coplanar, out.c.roadDup, out.c.partCoplanar, out.c.kerbLow or 0, out.c.meshAbove, table.concat(ks, ", "))
		end
	end
	if out.d then t[#t + 1] = string.format("(d) direction signs: %d; ok %d; arrow wrong %d; face wrong %d; no arrow %d; side not found %d", out.d.signs, out.d.ok, out.d.wrongArrow, out.d.wrongFace, out.d.noArrow, out.d.noSide) end
	return table.concat(t, "\n")
end
return A
