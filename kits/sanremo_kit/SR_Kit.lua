
-- SR_Kit part 1: route, hitboxes, mesh import, checks. Loaded into a ModuleScript by the session; K.stage and K.cfg are set by the caller.
local K = {}
local Http = game:GetService("HttpService")
K.base = "http://127.0.0.1:8765/"
K.stage = "shakedown"
function K.get(p) return Http:GetAsync(K.base .. p, true) end
local R
function K.route()
	if R then return R end
	R = {}
	for line in K.get(K.stage .. "/ex_route.txt"):gmatch("[^\n]+") do
		local v = {}; for x in line:gmatch("[^,]+") do v[#v + 1] = tonumber(x) end; R[#R + 1] = v
	end
	return R
end
function K.P(i) local v = R[i]; return Vector3.new(v[1], v[2], v[3]) end
function K.Rt(i) local v = R[i]; return Vector3.new(v[5], 0, v[6]).Unit end
function K.Fw(i) local a, b = math.max(1, i - 1), math.min(#R, i + 1); return (K.P(b) - K.P(a)).Unit end
function K.idx(ch) K.route(); local b, bd = 1, 1e18; for i, v in ipairs(R) do local d = math.abs(v[7] - ch); if d < bd then b, bd = i, d end end; return b end
function K.root()
	local root = workspace:FindFirstChild("RRC_Polish") or Instance.new("Folder"); root.Name = "RRC_Polish"; root.Parent = workspace
	local hb = root:FindFirstChild("Hitboxes") or Instance.new("Folder"); hb.Name = "Hitboxes"; hb.Parent = root
	for _, n in ipairs({ "Road", "Ground", "Trees" }) do if not hb:FindFirstChild(n) then local f = Instance.new("Folder"); f.Name = n; f.Parent = hb end end
	if not root:FindFirstChild("MapMeshes") then local m = Instance.new("Folder"); m.Name = "MapMeshes"; m.Parent = root end
	return root, hb
end
function K.folder(name, clear)
	local root = K.root(); local f = root:FindFirstChild(name)
	if f and clear then f:Destroy(); f = nil end
	if not f then f = Instance.new("Folder"); f.Name = name; f.Parent = root end
	return f
end
local THICK = 1
function K.wedges(a, b, c, parent, mat, col)
	local abd, acd, bcd = (b - a).Magnitude, (c - a).Magnitude, (c - b).Magnitude
	if abd > acd and abd > bcd then c, a = a, c elseif acd > bcd and acd > abd then a, b = b, a end
	local ab, ac, bc = b - a, c - a, c - b
	local cr = ac:Cross(ab); if cr.Magnitude < 1e-4 then return 0, 0 end
	local right = cr.Unit; local up = bc:Cross(right).Unit; local back = bc.Unit
	local height = math.abs(ab:Dot(up)); if height < 0.02 then return 0, 0 end
	local n = right.Y > 0 and right or -right; local sh = -n * (THICK / 2)
	local w1 = Instance.new("WedgePart"); w1.Size = Vector3.new(THICK, height, math.abs(ab:Dot(back))); w1.CFrame = CFrame.fromMatrix((a + b) / 2 + sh, right, up, back)
	local w2 = Instance.new("WedgePart"); w2.Size = Vector3.new(THICK, height, math.abs(ac:Dot(back))); w2.CFrame = CFrame.fromMatrix((a + c) / 2 + sh, -right, up, -back)
	local L = 0
	for _, w in ipairs({ w1, w2 }) do w.Anchored = true; w.Material = mat; w.Color = col; w.Transparency = 1; w.CastShadow = false; w.Parent = parent; L += math.max(w.Size.Y, w.Size.Z) end
	return 2, L
end
function K.ribbon()
	K.route(); local _, hb = K.root(); hb.Road:ClearAllChildren()
	local C, Lp, Rp = {}, {}, {}
	for i = 1, #R do local c = K.P(i); local r = K.Rt(i); local hw = R[i][4] / 2 + 0.6; C[i] = c; Lp[i] = c - r * hw; Rp[i] = c + r * hw end
	local function within(Pt, a, b, k)
		local A, B, X = Pt[a], Pt[b], Pt[k]; local ab = B - A; local t = math.clamp((X - A):Dot(ab) / ab:Dot(ab), 0, 1); local d = X - (A + ab * t)
		return math.abs(d.Y) <= 0.03 and Vector3.new(d.X, 0, d.Z).Magnitude <= 0.35
	end
	local keep = { 1 }; local a = 1
	while a < #R do
		local b = a + 1
		while b < #R do
			local nb = b + 1
			if (C[nb] - C[a]).Magnitude > 40 then break end
			local ok = true
			for k = a + 1, nb - 1 do if not (within(C, a, nb, k) and within(Lp, a, nb, k) and within(Rp, a, nb, k)) then ok = false; break end end
			if not ok then break end
			b = nb
		end
		keep[#keep + 1] = b; a = b
	end
	-- inner edges that run backwards are collapsed to a pivot
	local folded = 0
	for _, E in ipairs({ Lp, Rp }) do
		local q = 1
		while q < #keep do
			local i, j = keep[q], keep[q + 1]
			if (E[j] - E[i]):Dot(C[j] - C[i]) <= 0 then
				local q2 = q
				while q2 < #keep and (E[keep[q2 + 1]] - E[keep[q2]]):Dot(C[keep[q2 + 1]] - C[keep[q2]]) <= 0 do q2 += 1 end
				local s = Vector3.zero; for t = q, q2 do s += E[keep[t]] end; s /= (q2 - q + 1)
				for t = q, q2 do E[keep[t]] = s end
				folded += 1; q = q2 + 1
			else q += 1 end
		end
	end
	local made, lenSum = 0, 0
	local chunk = Instance.new("Model"); chunk.Name = "ribbon1"
	local mat, col = Enum.Material.Concrete, Color3.fromRGB(86, 86, 88)
	for q = 1, #keep - 1 do
		local i, j = keep[q], keep[q + 1]; local l0, r0, l1, r1 = Lp[i], Rp[i], Lp[j], Rp[j]
		local n1, L1, n2, L2
		if (l0 - r1).Magnitude <= (r0 - l1).Magnitude then n1, L1 = K.wedges(l0, r0, r1, chunk, mat, col); n2, L2 = K.wedges(l0, r1, l1, chunk, mat, col)
		else n1, L1 = K.wedges(l0, r0, l1, chunk, mat, col); n2, L2 = K.wedges(r0, r1, l1, chunk, mat, col) end
		made += n1 + n2; lenSum += L1 + L2
		if q % 150 == 0 then chunk.Parent = hb.Road; chunk = Instance.new("Model"); chunk.Name = "ribbon" .. (q / 150 + 1); task.wait() end
	end
	chunk.Parent = hb.Road
	return string.format("ribbon: kept %d of %d points, %d wedges, mean %.1f studs, folded %d", #keep, #R, made, lenSum / math.max(made, 1), folded)
end
function K.ground()   -- spawned; progress in workspace attribute SR_job
	local _, hb = K.root(); hb.Ground:ClearAllChildren()
	local g = K.get(K.stage .. "/tri_ground.txt")
	workspace:SetAttribute("SR_job", "ground start")
	task.spawn(function()
		local n = 0; local chunk = Instance.new("Model"); chunk.Name = "c1"
		local mat, col = Enum.Material.Ground, Color3.fromRGB(96, 86, 58)
		for line in g:gmatch("[^\n]+") do
			local v = {}; for x in line:gmatch("[^,]+") do v[#v + 1] = tonumber(x) end
			K.wedges(Vector3.new(v[1], v[2], v[3]), Vector3.new(v[4], v[5], v[6]), Vector3.new(v[7], v[8], v[9]), chunk, mat, col); n += 1
			if n % 400 == 0 then chunk.Parent = hb.Ground; chunk = Instance.new("Model"); chunk.Name = "c" .. (n / 400 + 1); workspace:SetAttribute("SR_job", "ground " .. n); task.wait() end
		end
		chunk.Parent = hb.Ground; workspace:SetAttribute("SR_job", "DONE ground " .. n)
	end)
	return "spawned"
end
function K.wait(maxs)
	for _ = 1, (maxs or 40) * 2 do local s = tostring(workspace:GetAttribute("SR_job")); if s:sub(1, 4) == "DONE" or s:sub(1, 3) == "ERR" then break end; task.wait(0.5) end
	return tostring(workspace:GetAttribute("SR_job"))
end
function K.importMesh(ids, clear)
	local root = K.root(); local mm = root.MapMeshes; if clear then mm:ClearAllChildren() end
	local out = {}
	for _, id in ipairs(ids) do
		local objs = game:GetObjects("rbxassetid://" .. id); local parts, mk = {}, {}
		for _, o in ipairs(objs) do for _, d in ipairs(o:GetDescendants()) do if d:IsA("MeshPart") then local m = d.Name:match("^(Marker_%a)"); if m then mk[m] = d else parts[#parts + 1] = d end end end end
		local O, X, N, U = mk.Marker_O.Position, mk.Marker_X.Position, mk.Marker_N.Position, mk.Marker_U.Position
		local k = 500 / (X - O).Magnitude; local F = CFrame.fromMatrix(O, (X - O).Unit, (U - O).Unit, -(N - O).Unit); local big = 0
		for _, p in ipairs(parts) do
			local rel = F:Inverse() * p.CFrame; p.Size = p.Size * k; big = math.max(big, p.Size.X, p.Size.Y, p.Size.Z)
			p.CFrame = CFrame.new(rel.Position * k) * rel.Rotation
			p.Anchored = true; p.CanCollide = false; p.CanTouch = false; p.CanQuery = false
			p.Name = p.Name:gsub("_x.*$", ""):gsub("%.%d+$", "")
			if p.Name:match("^Road") then p.Material = Enum.Material.Asphalt; p.Color = Color3.fromRGB(74, 74, 76) else p.Material = Enum.Material.Ground; p.Color = Color3.fromRGB(96, 86, 58) end
			p.Parent = mm
		end
		for _, o in ipairs(objs) do o:Destroy() end
		out[#out + 1] = string.format("%s: %d parts, scale %.4f, largest %.0f", tostring(id), #parts, k, big)
		task.wait()
	end
	return table.concat(out, " | ")
end
function K.checks()
	K.route(); local _, hb = K.root()
	local rp = RaycastParams.new(); rp.FilterType = Enum.RaycastFilterType.Include; rp.FilterDescendantsInstances = { hb.Road }
	local gp = RaycastParams.new(); gp.FilterType = Enum.RaycastFilterType.Include; gp.FilterDescendantsInstances = { hb.Road, hb.Ground }
	local function scan()
		local miss, off, maxd, rays = 0, 0, 0, 0
		for i = 1, #R - 1 do
			local c = K.P(i); local r = Vector3.new(R[i][5], 0, R[i][6]); local w = R[i][4]; local fwd = K.P(i + 1) - c
			for k, f in ipairs({ -0.47, -0.31, -0.16, 0.01, 0.17, 0.32, 0.47 }) do
				local p = c + r * (w * f) + fwd * (0.13 + 0.09 * k); rays += 1
				local hit = workspace:Raycast(p + Vector3.new(0, 30, 0), Vector3.new(0, -60, 0), rp)
				if not hit then miss += 1 else local d = math.abs(hit.Position.Y - p.Y); if d > maxd then maxd = d end; if d > 0.2 then off += 1 end end
			end
			if i % 400 == 0 then task.wait() end
		end
		return miss, off, maxd, rays
	end
	local miss, off, maxd, rays = scan()
	local smiss, srays, worst = 0, 0, {}
	for i = 1, #R - 1 do
		local c = K.P(i); local r = Vector3.new(R[i][5], 0, R[i][6]); local w = R[i][4]
		for _, sgn in ipairs({ -1, 1 }) do for _, d in ipairs({ 2, 4, 8, 12, 25, 40, 60 }) do
			local p = c + r * (sgn * (w / 2 + d)); srays += 1
			if not workspace:Raycast(p + Vector3.new(0, 500, 0), Vector3.new(0, -1100, 0), gp) and not workspace:Raycast(p + Vector3.new(0.5, 500, 0.37), Vector3.new(0, -1100, 0), gp) then smiss += 1; if #worst < 8 then worst[#worst + 1] = i .. ":" .. (sgn * d) end end
		end end
		if i % 300 == 0 then task.wait() end
	end
	local victim = hb.Road:GetChildren()[2]; victim.Parent = nil; local pm = scan(); victim.Parent = hb.Road
	return string.format("road rays %d: misses %d, off>0.2: %d, max dev %.3f | shoulder rays %d: misses %d %s | planted case misses %d | road wedges %d ground wedges %d", rays, miss, off, maxd, srays, smiss, table.concat(worst, " "), pm, #hb.Road:GetDescendants() - #hb.Road:GetChildren(), #hb.Ground:GetDescendants() - #hb.Ground:GetChildren())
end
return K
