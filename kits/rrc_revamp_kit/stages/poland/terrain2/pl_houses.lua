-- Polish village houses replacing classic "House (Lighting)" block houses. Two types:
--   kostka: two-storey cube house, plaster, low gable, grey tile or eternit roof
--   old:    single-storey cottage, plaster, steep gable, red clay tiles
-- Old models go to ServerStorage.RRC_Revamp_Backup.OldHouses. Body + plinth collide; trim does not.
return function(T, modelName)
	local MS = game:GetService("MaterialService")
	local function mv(name, base, c, n, spt)
		local v = MS:FindFirstChild(name) or Instance.new("MaterialVariant")
		v.Name = name v.BaseMaterial = base v.ColorMap = "rbxassetid://" .. c v.NormalMap = "rbxassetid://" .. n
		v.RoughnessMap = "rbxassetid://85902672635125" v.StudsPerTile = spt v.Parent = MS
	end
	mv("PL_Plaster", Enum.Material.Plaster, T.plaster[1], T.plaster[2], 10)
	mv("PL_ClayRoof", Enum.Material.ClayRoofTiles, T.clay[1], T.clay[2], 9)
	mv("PL_GreyRoof", Enum.Material.RoofShingles, T.grey[1], T.grey[2], 9)
	mv("PL_Eternit", Enum.Material.CorrodedMetal, T.eternit[1], T.eternit[2], 10)
	local SS = game:GetService("ServerStorage")
	local bk = SS:FindFirstChild("RRC_Revamp_Backup") or Instance.new("Folder", SS) bk.Name = "RRC_Revamp_Backup"
	local ob = bk:FindFirstChild("OldHouses") or Instance.new("Folder", bk) ob.Name = "OldHouses"
	local pol = workspace.RRC_Polish
	local HF = pol:FindFirstChild("Houses") or Instance.new("Folder", pol) HF.Name = "Houses"
	for _, m in ipairs(ob:GetChildren()) do if m.Name == modelName then m.Parent = workspace:FindFirstChild("Houses") or workspace end end
	for _, m in ipairs(HF:GetChildren()) do m:Destroy() end
	local nodes = {} for _, n in ipairs(workspace["PaceNote Path"]:GetChildren()) do if n:IsA("BasePart") then table.insert(nodes, n.Position) end end
	local gp = RaycastParams.new() gp.FilterType = Enum.RaycastFilterType.Include
	local inc = {} local t = pol.Terrain:FindFirstChild("Collision") if t then table.insert(inc, t) end
	for _, n in ipairs({ "TriangleTerrain", "Section 2" }) do local f = workspace:FindFirstChild(n) if f then table.insert(inc, f) end end
	gp.FilterDescendantsInstances = inc
	local rng = Random.new(12)
	local plasterTones = { Color3.fromRGB(226, 214, 186), Color3.fromRGB(214, 212, 204), Color3.fromRGB(232, 220, 170), Color3.fromRGB(236, 232, 224), Color3.fromRGB(206, 190, 168) }
	local function P(parent, name, size, cf, mat, mvn, col, collide, cls)
		local p = Instance.new(cls or "Part") p.Name = name p.Size = size p.CFrame = cf p.Anchored = true
		p.CanCollide = collide or false p.CanTouch = false p.Material = mat p.MaterialVariant = mvn or "" p.Color = col
		p.TopSurface = Enum.SurfaceType.Smooth p.BottomSurface = Enum.SurfaceType.Smooth p.Parent = parent return p
	end
	local function window(g, base, x, y, zFace, w, h, sideAxis)
		-- base: house CFrame; sideAxis "front"/"back"/"left"/"right"
		local cf
		if sideAxis == "front" then cf = base * CFrame.new(x, y, zFace)
		elseif sideAxis == "back" then cf = base * CFrame.new(x, y, -zFace) * CFrame.Angles(0, math.pi, 0)
		elseif sideAxis == "right" then cf = base * CFrame.new(zFace, y, x) * CFrame.Angles(0, math.pi / 2, 0)
		else cf = base * CFrame.new(-zFace, y, x) * CFrame.Angles(0, -math.pi / 2, 0) end
		P(g, "WindowFrame", Vector3.new(w + 0.8, h + 0.8, 0.3), cf * CFrame.new(0, 0, 0.12), Enum.Material.SmoothPlastic, nil, Color3.fromRGB(238, 238, 234))
		P(g, "Glass", Vector3.new(w, h, 0.3), cf * CFrame.new(0, 0, 0.2), Enum.Material.Glass, nil, Color3.fromRGB(40, 52, 60)).Reflectance = 0.15
		P(g, "Mullion", Vector3.new(0.25, h, 0.36), cf * CFrame.new(0, 0, 0.22), Enum.Material.SmoothPlastic, nil, Color3.fromRGB(238, 238, 234))
		P(g, "Transom", Vector3.new(w, 0.25, 0.36), cf * CFrame.new(0, h * 0.18, 0.22), Enum.Material.SmoothPlastic, nil, Color3.fromRGB(238, 238, 234))
		P(g, "Sill", Vector3.new(w + 1.2, 0.3, 0.9), cf * CFrame.new(0, -h / 2 - 0.45, 0.4), Enum.Material.Concrete, nil, Color3.fromRGB(170, 168, 162))
	end
	local function build(center, yaw, kind, idx)
		local g = Instance.new("Model") g.Name = (kind == "kostka" and "PL_KostkaHouse_" or "PL_OldHouse_") .. idx
		local W, D, H, R = 34, 30, 21, 7.5
		if kind == "old" then W, D, H, R = 46, 26, 11.5, 12.5 end
		W += rng:NextNumber(-2, 2) D += rng:NextNumber(-1.5, 1.5)
		local base = CFrame.new(center) * CFrame.Angles(0, yaw, 0)   -- local +Z = towards the road
		local tone = plasterTones[rng:NextInteger(1, #plasterTones)]
		local plinthH = 2.4
		P(g, "Foundation", Vector3.new(W + 0.8, plinthH + 4, D + 0.8), base * CFrame.new(0, plinthH / 2 - 2, 0), Enum.Material.Concrete, nil, Color3.fromRGB(150, 148, 142), true)
		P(g, "Body", Vector3.new(W, H, D), base * CFrame.new(0, plinthH + H / 2, 0), Enum.Material.Plaster, "PL_Plaster", tone, true)
		-- roof (gable, ridge along local X)
		local ov = 1.6
		local roofMV, roofMat, roofCol
		if kind == "old" then roofMV, roofMat, roofCol = "PL_ClayRoof", Enum.Material.ClayRoofTiles, Color3.fromRGB(240, 226, 218)
		elseif rng:NextNumber() < 0.5 then roofMV, roofMat, roofCol = "PL_GreyRoof", Enum.Material.RoofShingles, Color3.fromRGB(205, 202, 198)
		else roofMV, roofMat, roofCol = "PL_Eternit", Enum.Material.CorrodedMetal, Color3.fromRGB(178, 176, 170) end
		local top = plinthH + H
		local half = D / 2 + ov
		local rr = R * (half / (D / 2))
		local slopeLen = math.sqrt(half ^ 2 + rr ^ 2) local ang = math.atan2(rr, half)
		for s = -1, 1, 2 do
			local mid = base * CFrame.new(0, top - (rr - R) + rr / 2, s * half / 2)
			local slab = mid * CFrame.Angles(s * ang, 0, 0)
			P(g, "Roof", Vector3.new(W + 2 * ov, 0.7, slopeLen + 0.4), slab * CFrame.new(0, 0.35, 0), roofMat, roofMV, roofCol)
			-- gable triangles (plaster) at both ends
			for e = -1, 1, 2 do
				local wcf = base * CFrame.new(e * (W / 2 - 0.4), top + R / 2, s * D / 4) * (s == 1 and CFrame.Angles(0, math.pi, 0) or CFrame.new())   -- WedgePart: tall side at +Z, so face the tall side to the ridge
				P(g, "Gable", Vector3.new(0.8, R, D / 2), wcf, Enum.Material.Plaster, "PL_Plaster", tone, false, "WedgePart")
			end
			-- fascia board
			P(g, "Fascia", Vector3.new(W + 2 * ov, 0.6, 0.3), base * CFrame.new(0, top - (rr - R) - 0.2, s * (half + 0.05)), Enum.Material.Wood, nil, Color3.fromRGB(92, 70, 52))
		end
		P(g, "Ridge", Vector3.new(W + 2 * ov, 0.6, 1.1), base * CFrame.new(0, top + R + 0.45, 0), roofMat, roofMV, roofCol:Lerp(Color3.new(0,0,0), 0.08))
		-- chimney
		P(g, "Chimney", Vector3.new(2.6, R + 4, 2.6), base * CFrame.new(W * 0.22, top + R * 0.5 + 1.6, -D * 0.12), Enum.Material.Brick, nil, Color3.fromRGB(150, 74, 56))
		P(g, "ChimneyCap", Vector3.new(3.1, 0.5, 3.1), base * CFrame.new(W * 0.22, top + R + 3.85, -D * 0.12), Enum.Material.Concrete, nil, Color3.fromRGB(120, 118, 114))
		-- windows and door
		local zF = D / 2
		local rows = (kind == "kostka") and { plinthH + 5.5, plinthH + 15.5 } or { plinthH + 5.5 }
		local nf = (kind == "kostka") and 3 or 4
		for ri, y in ipairs(rows) do
			for k = 1, nf do
				local x = -W / 2 + W * (k - 0.5) / nf
				if not (ri == 1 and k == 2) then window(g, base, x, y, zF, 4.2, 5.2, "front") end
				window(g, base, x, y, zF, 4.2, 5.2, "back")
			end
			for k = 1, 2 do local x = -D / 2 + D * (k - 0.5) / 2 window(g, base, x, y, W / 2, 4.2, 5.2, "right") window(g, base, x, y, W / 2, 4.2, 5.2, "left") end
		end
		local dx = (kind == "kostka") and (-W / 2 + W * 1.5 / nf) or (-W / 2 + W * 2 / nf)
		P(g, "Door", Vector3.new(4, 7.6, 0.4), base * CFrame.new(dx, plinthH + 3.8, zF + 0.1), Enum.Material.Wood, nil, Color3.fromRGB(96, 64, 42))
		P(g, "DoorFrame", Vector3.new(4.8, 8.2, 0.3), base * CFrame.new(dx, plinthH + 4.1, zF + 0.02), Enum.Material.SmoothPlastic, nil, Color3.fromRGB(238, 238, 234))
		P(g, "Step", Vector3.new(6, 2.6, 3.2), base * CFrame.new(dx, plinthH - 1.2, zF + 1.6), Enum.Material.Concrete, nil, Color3.fromRGB(160, 158, 152), true)
		if kind == "kostka" then   -- small balcony above the door, typical of the 70s cube houses
			P(g, "Balcony", Vector3.new(9, 0.6, 3.4), base * CFrame.new(dx, plinthH + 11, zF + 1.7), Enum.Material.Concrete, nil, Color3.fromRGB(168, 166, 160))
			P(g, "BalconyRail", Vector3.new(9, 3, 0.25), base * CFrame.new(dx, plinthH + 12.7, zF + 3.3), Enum.Material.Metal, nil, Color3.fromRGB(70, 70, 70))
		end
		g.PrimaryPart = g.Body g.Parent = HF
		return g, math.max(W, D) / 2 + 4
	end
	local n = 0
	local list = {} for _, m in ipairs(workspace:GetDescendants()) do if m:IsA("Model") and m.Name == modelName and not m:IsDescendantOf(pol) then table.insert(list, m) end end
	for i, m in ipairs(list) do
		local mn, mx = Vector3.new(1e9, 1e9, 1e9), Vector3.new(-1e9, -1e9, -1e9)
		for _, p in ipairs(m:GetDescendants()) do if p:IsA("BasePart") and p.Material == Enum.Material.Concrete then mn = mn:Min(p.Position) mx = mx:Max(p.Position) end end
		local c = (mn + mx) / 2
		local best, bd = nil, 1e9 for _, q in ipairs(nodes) do local d = (Vector3.new(q.X, 0, q.Z) - Vector3.new(c.X, 0, c.Z)).Magnitude if d < bd then bd = d best = q end end
		m:SetAttribute("OrigParent", m.Parent:GetFullName()) m.Parent = ob
		local r = workspace:Raycast(Vector3.new(c.X, c.Y + 300, c.Z), Vector3.new(0, -700, 0), gp)
		local gy = r and r.Position.Y or mn.Y
		local to = Vector3.new(best.X - c.X, 0, best.Z - c.Z).Unit
		local yaw = math.atan2(to.X, to.Z)
		local kind = (i % 2 == 1) and "kostka" or "old"
		local g, rad = build(Vector3.new(c.X, gy, c.Z), yaw, kind, i)
		-- clear vegetation on the footprint
		local veg = pol:FindFirstChild("Vegetation") local tr = pol:FindFirstChild("TreeTrunks")
		for _, f in ipairs({ veg, tr }) do if f then for _, d in ipairs(f:GetDescendants()) do
			if d:IsA("BasePart") then local dd = (Vector3.new(d.Position.X, 0, d.Position.Z) - Vector3.new(c.X, 0, c.Z)).Magnitude if dd < rad + 3 then d:Destroy() end end end end end
		n += 1 task.wait()
	end
	return "houses replaced " .. n
end
