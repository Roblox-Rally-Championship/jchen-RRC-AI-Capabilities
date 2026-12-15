-- SmoothRoad (RRC stage kit, pass 6 of Rallye Sanremo SS4 Apricale, 2026-11-28)
-- Smooth road collision in ONE generation from the final visual road mesh (Road_* MapMeshes).
-- The triangle layout is computed on the PC by kit\SmoothRoad.py (numpy/scipy); this module does the Studio side:
--   S.dumpRoadMesh()            -> text for roadmesh.txt (every Road_* MeshPart, world-space vertices + faces)
--   S.dumpPath()                -> text for path.txt (PaceNote Path node positions, in order)
--   S.decode(b64)               -> V (Vector3 list), I (1-based index list, 3 per triangle) from tri.z64 (zstd+base64)
--   S.build(V, I, opts)         -> Folder "SR6_NewRoad" in workspace with Models road1..N (<=400 WedgeParts each)
--                                  2 wedges per triangle, top face ON the surface, thickness 1 extruded DOWNWARD,
--                                  triangles grown 0.015 in-plane and the two halves overlap 0.02 across the altitude seam
--                                  (no ray/wheel can slip into a seam and hit a side face).
--                                  Material/friction from Hitboxes attributes (Concrete, RoadFriction, E0.05, FW1).
--   S.scan(roots, off, smooth, maxlen) -> gate string: misses, side-face hits (normal Y<0.7), 2nd-difference spikes, normal kinks
--                                  smooth=true offsets the PaceNote Path with a +-10 stud tangent (no node-joint artefacts);
--                                  smooth=false is the old per-segment scan (its spikes at path nodes are a measuring artefact).
--   S.reseat(oldRoots, newRoots, folders, skip) -> shifts parts/small models seated near the road by (new - old) road height
--   S.install(folder)           -> old Hitboxes.Road children to ServerStorage.SR6_OldRoadBackup, new models into Hitboxes.Road
-- Keep the folder name "Road": Beta Init's AutoCornerCut treats anything in a folder named Road as stage road.
local S = {}
local AS = game:GetService("AssetService")

function S.dumpRoadMesh(root)
	root = root or workspace.RRC_Polish.MapMeshes
	local out = {}
	for _, mp in ipairs(root:GetDescendants()) do
		if mp:IsA("MeshPart") and mp.Name:match("^Road") then
			local em = AS:CreateEditableMeshAsync(Content.fromUri(mp.MeshId))
			local sc, cf = mp.Size / mp.MeshSize, mp.CFrame
			local idx, vs, fs = {}, {}, {}
			for i, id in ipairs(em:GetVertices()) do idx[id] = i - 1; local p = cf * (em:GetPosition(id) * sc); vs[#vs + 1] = string.format("%.3f %.3f %.3f", p.X, p.Y, p.Z) end
			for _, f in ipairs(em:GetFaces()) do local a = em:GetFaceVertices(f); fs[#fs + 1] = idx[a[1]] .. " " .. idx[a[2]] .. " " .. idx[a[3]] end
			out[#out + 1] = "M " .. mp.Name .. " " .. #vs .. " " .. #fs .. " " .. mp.Material.Name .. " " .. mp.MaterialVariant
			out[#out + 1] = table.concat(vs, "\n"); out[#out + 1] = table.concat(fs, "\n")
			em:Destroy(); task.wait()
		end
	end
	return table.concat(out, "\n")
end

function S.dumpPath()
	local pp = workspace:FindFirstChild("PaceNote Path", true)
	local nodes = {}
	for _, c in ipairs(pp:GetChildren()) do local n = tonumber(c.Name); if n then nodes[n] = c.Position end end
	local o, i = {}, 1
	while nodes[i] do local p = nodes[i]; o[#o + 1] = string.format("%.3f %.3f %.3f", p.X, p.Y, p.Z); i += 1 end
	return table.concat(o, "\n")
end

function S.decode(b64)
	local ES = game:GetService("EncodingService")
	local raw = ES:DecompressBuffer(ES:Base64Decode(buffer.fromstring(b64)), Enum.CompressionAlgorithm.Zstd)
	local nV, nI = buffer.readi32(raw, 0), buffer.readi32(raw, 4)
	local function unshuf(off, n)
		local t = table.create(n)
		for i = 0, n - 1 do
			local v = buffer.readu8(raw, off + i) + buffer.readu8(raw, off + n + i) * 256 + buffer.readu8(raw, off + 2 * n + i) * 65536 + buffer.readu8(raw, off + 3 * n + i) * 16777216
			if v >= 2147483648 then v -= 4294967296 end
			t[i + 1] = v
		end
		return t
	end
	local d, di = unshuf(8, nV * 3), unshuf(8 + nV * 12, nI)
	local V, I, x, y, z, k = {}, {}, 0, 0, 0, 0
	for i = 1, nV do x += d[3 * i - 2]; y += d[3 * i - 1]; z += d[3 * i]; V[i] = Vector3.new(x / 1000, y / 1000, z / 1000) end
	for i = 1, nI do k += di[i]; I[i] = k + 1 end
	return V, I
end

function S.build(V, I, opts)
	opts = opts or {}
	local hb = workspace.RRC_Polish.Hitboxes
	local fr = hb:GetAttribute("RoadFriction") or 0.7
	local phys = PhysicalProperties.new(0.9, fr, 0.05, 1, 1)
	local mat, col = opts.material or Enum.Material.Concrete, Color3.fromRGB(86, 86, 88)
	local THICK, GROW, SEAM, CAP = 1, opts.grow or 0.015, opts.seam or 0.02, 0.05
	local function grow(a, b, c)
		local la, lb, lc = (b - c).Magnitude, (c - a).Magnitude, (a - b).Magnitude
		local per = la + lb + lc; if per < 1e-6 then return a, b, c end
		local In = (a * la + b * lb + c * lc) / per
		local function mv(v, p, q)
			local e1, e2 = (p - v).Unit, (q - v).Unit
			local half = math.acos(math.clamp(e1:Dot(e2), -1, 1)) / 2
			local dd = math.min(GROW / math.max(math.sin(half), 1e-3), CAP)
			local dir = v - In; if dir.Magnitude < 1e-6 then return v end
			return v + dir.Unit * dd
		end
		return mv(a, b, c), mv(b, c, a), mv(c, a, b)
	end
	local function wedges(a, b, c, parent)
		a, b, c = grow(a, b, c)
		local abd, acd, bcd = (b - a).Magnitude, (c - a).Magnitude, (c - b).Magnitude
		if abd > acd and abd > bcd then c, a = a, c elseif acd > bcd and acd > abd then a, b = b, a end
		local ab, ac, bc = b - a, c - a, c - b
		local cr = ac:Cross(ab); if cr.Magnitude < 1e-6 then return 0 end
		local right = cr.Unit; local up = bc:Cross(right).Unit; local back = bc.Unit
		local height = math.abs(ab:Dot(up)); if height < 0.001 then return 0 end
		local n = right.Y > 0 and right or -right; local sh = -n * (THICK / 2)
		local made = 0
		for s = 1, 2 do
			local len = s == 1 and math.abs(ab:Dot(back)) or math.abs(ac:Dot(back))
			if len > 0.001 then
				local w = Instance.new("WedgePart")
				w.Size = Vector3.new(THICK, height, len + SEAM)
				if s == 1 then w.CFrame = CFrame.fromMatrix((a + b) / 2 + sh + back * (SEAM / 2), right, up, back)
				else w.CFrame = CFrame.fromMatrix((a + c) / 2 + sh - back * (SEAM / 2), -right, up, -back) end
				w.Name = "TrianglePart"; w.Anchored = true; w.Material = mat; w.Color = col; w.Transparency = 1; w.CastShadow = false
				w.CanCollide = true; w.CanQuery = true; w.CanTouch = true; w.CustomPhysicalProperties = phys
				w.Parent = parent; made += 1
			end
		end
		return made
	end
	local stage = workspace:FindFirstChild("SR6_NewRoad"); if stage then stage:Destroy() end
	stage = Instance.new("Folder"); stage.Name = "SR6_NewRoad"; stage.Parent = workspace
	local chunk = Instance.new("Model"); chunk.Name = "road1"; local nch, cnt, total = 1, 0, 0
	for t = 1, #I, 3 do
		local m = wedges(V[I[t]], V[I[t + 1]], V[I[t + 2]], chunk); cnt += m; total += m
		if cnt >= 398 then chunk.Parent = stage; nch += 1; chunk = Instance.new("Model"); chunk.Name = "road" .. nch; cnt = 0; task.wait() end
	end
	chunk.Parent = stage
	return stage, string.format("wedges %d models %d", total, nch)
end

function S.scan(roots, off, smooth, maxlen)
	local pp = workspace:FindFirstChild("PaceNote Path", true)
	local nodes = {}
	for _, c in ipairs(pp:GetChildren()) do local n = tonumber(c.Name); if n then nodes[n] = c.Position end end
	local P, i = {}, 1
	while nodes[i] do P[#P + 1] = nodes[i]; i += 1 end
	local rp = RaycastParams.new(); rp.FilterType = Enum.RaycastFilterType.Include; rp.FilterDescendantsInstances = roots
	local pts = {}
	if smooth then
		local s = { 0 }
		for k = 2, #P do local d = P[k] - P[k - 1]; s[k] = s[k - 1] + Vector3.new(d.X, 0, d.Z).Magnitude end
		local L = s[#s]; if maxlen then L = math.min(L, maxlen) end
		local seg, n, X, Z, Y = 1, math.floor(L / 0.5), {}, {}, {}
		for q = 0, n do
			local x = q * 0.5
			while seg < #P - 1 and s[seg + 1] < x do seg += 1 end
			local t = (x - s[seg]) / math.max(s[seg + 1] - s[seg], 1e-6); local p = P[seg]:Lerp(P[seg + 1], t)
			X[q + 1], Z[q + 1], Y[q + 1] = p.X, p.Z, p.Y
		end
		for q = 1, #X do
			local a, b = math.max(1, q - 20), math.min(#X, q + 20)
			local tx, tz = X[b] - X[a], Z[b] - Z[a]; local m = math.sqrt(tx * tx + tz * tz); tx /= m; tz /= m
			pts[q] = Vector3.new(X[q] - tz * off, Y[q], Z[q] + tx * off)
		end
	else
		local total = 0
		for k = 2, #P do
			local a, b = P[k - 1], P[k]; local sg = b - a; local L = Vector3.new(sg.X, 0, sg.Z).Magnitude
			if L > 0 then
				local dir = Vector3.new(sg.X, 0, sg.Z) / L; local side = Vector3.new(-dir.Z, 0, dir.X); local st = math.floor(L / 0.5)
				for q = 0, st - 1 do pts[#pts + 1] = a + sg * (q / st) + side * off end
				total += L
			end
			if maxlen and total > maxlen then break end
		end
	end
	local hs, ns, miss, side = {}, {}, 0, 0
	for q, p in ipairs(pts) do
		local r = workspace:Raycast(p + Vector3.new(0, 25, 0), Vector3.new(0, -70, 0), rp)
		if r then hs[q] = r.Position.Y; ns[q] = r.Normal; if r.Normal.Y < 0.7 then side += 1 end
		else miss += 1; hs[q] = hs[q - 1] or 0; ns[q] = ns[q - 1] or Vector3.yAxis end
		if q % 20000 == 0 then task.wait() end
	end
	local sp3, sp5, mx, k2, k5, mk = 0, 0, 0, 0, 0, 0
	for j = 2, #hs - 1 do local d = math.abs(hs[j + 1] - 2 * hs[j] + hs[j - 1]); if d > 0.03 then sp3 += 1 end; if d > 0.05 then sp5 += 1 end; if d > mx then mx = d end end
	for j = 2, #ns do local a = math.deg(math.acos(math.clamp(ns[j]:Dot(ns[j - 1]), -1, 1))); if a > 2 then k2 += 1 end; if a > 5 then k5 += 1 end; if a > mk then mk = a end end
	return string.format("n=%d miss %d side %d | d2>0.03 %d >0.05 %d max %.4f | kinks>2 %d >5 %d max %.2f", #pts, miss, side, sp3, sp5, mx, k2, k5, mk),
		{ n = #pts, miss = miss, side = side, sp3 = sp3, sp5 = sp5, maxd2 = mx, k2 = k2, k5 = k5, maxk = mk }
end

function S.reseat(oldRoots, newRoots, folders, skip)
	skip = skip or {}
	local op = RaycastParams.new(); op.FilterType = Enum.RaycastFilterType.Include; op.FilterDescendantsInstances = oldRoots
	local np = RaycastParams.new(); np.FilterType = Enum.RaycastFilterType.Include; np.FilterDescendantsInstances = newRoots
	local function units(root, u)
		for _, c in ipairs(root:GetChildren()) do
			if c:IsA("BasePart") then u[#u + 1] = c
			elseif c:IsA("Model") then
				local _, sz = c:GetBoundingBox()
				if sz.Magnitude < 60 and not c:FindFirstChildWhichIsA("Model") then u[#u + 1] = c else units(c, u) end
			elseif c:IsA("Folder") or c:IsA("Configuration") then units(c, u) end
		end
		return u
	end
	local moved, n = 0, 0
	for _, f in ipairs(folders) do
		if not skip[f.Name] then
			for i, u in ipairs(units(f, {})) do
				local cf, sz
				if u:IsA("BasePart") then cf, sz = u.CFrame, u.Size else cf, sz = u:GetBoundingBox() end
				local p = cf.Position; local bottom = p.Y - math.abs(cf.UpVector.Y) * sz.Y / 2
				local o = workspace:Raycast(Vector3.new(p.X, p.Y + 30, p.Z), Vector3.new(0, -80, 0), op)
				local nn = workspace:Raycast(Vector3.new(p.X, p.Y + 30, p.Z), Vector3.new(0, -80, 0), np)
				if o and nn then
					local h, d = bottom - o.Position.Y, nn.Position.Y - o.Position.Y
					if h > -1.5 and h < 4 and math.abs(d) > 0.002 then
						if u:IsA("BasePart") then u.CFrame = u.CFrame + Vector3.new(0, d, 0) else u:PivotTo(u:GetPivot() + Vector3.new(0, d, 0)) end
						moved += 1
					end
				end
				n += 1; if n % 3000 == 0 then task.wait() end
			end
		end
	end
	return moved
end

function S.install(folder)
	local road = workspace.RRC_Polish.Hitboxes.Road
	local bk = game.ServerStorage:FindFirstChild("SR6_OldRoadBackup") or Instance.new("Folder")
	bk.Name = "SR6_OldRoadBackup"; bk.Parent = game.ServerStorage
	for _, c in ipairs(road:GetChildren()) do c.Parent = bk; task.wait() end
	for _, c in ipairs(folder:GetChildren()) do c.Parent = road; task.wait() end
	folder:Destroy()
	return bk
end

return S
