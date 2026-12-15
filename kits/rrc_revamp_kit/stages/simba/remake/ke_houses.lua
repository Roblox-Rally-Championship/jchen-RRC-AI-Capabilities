-- Kenya SS1 Simba's Trail: replace the old "House by Noa" models with buildings seen along the Safari Rally stages
-- (Naivasha / Rift Valley): mabati (corrugated iron) roofed houses with plastered or mud walls, roadside dukas with painted
-- fronts and a veranda, and Maasai manyattas (low loaf-shaped huts) inside a thorn-bush boma. Old houses -> backup.
return function()
	local SS = game:GetService("ServerStorage")
	local bk = SS:FindFirstChild("RRC_Revamp_Backup") or Instance.new("Folder", SS) bk.Name = "RRC_Revamp_Backup"
	local old = bk:FindFirstChild("OldHouses") or Instance.new("Folder", bk) old.Name = "OldHouses"
	local out = workspace:FindFirstChild("KE_Buildings") if out then out:Destroy() end
	out = Instance.new("Folder") out.Name = "KE_Buildings"
	local rng = Random.new(254)
	local path = {} for _, p in ipairs(workspace["PaceNote Path"]:GetChildren()) do if p:IsA("BasePart") then path[#path + 1] = p.Position end end
	local function nearestNode(pos) local b, bd = nil, 1e9 for i = 1, #path, 3 do local d = (Vector3.new(path[i].X, 0, path[i].Z) - Vector3.new(pos.X, 0, pos.Z)).Magnitude if d < bd then bd = d b = path[i] end end return b, bd end
	local tp = RaycastParams.new() tp.FilterType = Enum.RaycastFilterType.Include tp.FilterDescendantsInstances = {workspace.Terrain}
	local function ground(x, z) local r = workspace:Raycast(Vector3.new(x, 2000, z), Vector3.new(0, -4000, 0), tp) return r and r.Position.Y end
	local C = Color3.fromRGB
	local function P(m, name, size, cf, mat, col, collide, shape)
		local p = Instance.new(shape or "Part") p.Name = name p.Size = size p.CFrame = cf p.Material = mat p.Color = col
		p.Anchored = true p.CanCollide = collide and true or false p.TopSurface = Enum.SurfaceType.Smooth p.BottomSurface = Enum.SurfaceType.Smooth p.Parent = m return p
	end
	local WALLS = { {Enum.Material.Plaster, C(222, 208, 180)}, {Enum.Material.Plaster, C(196, 214, 206)}, {Enum.Material.Plaster, C(232, 196, 150)},
		{Enum.Material.Mud, C(150, 104, 70)}, {Enum.Material.Mud, C(168, 120, 82)}, {Enum.Material.Brick, C(170, 98, 70)} }
	local ROOFS = { {Enum.Material.CorrodedMetal, C(150, 92, 62)}, {Enum.Material.CorrodedMetal, C(132, 84, 60)}, {Enum.Material.DiamondPlate, C(176, 180, 182)},
		{Enum.Material.Metal, C(52, 108, 72)}, {Enum.Material.Metal, C(160, 44, 40)}, {Enum.Material.Metal, C(46, 74, 128)} }
	local DUKA = { C(70, 150, 60), C(200, 40, 40), C(240, 196, 40), C(40, 110, 190), C(230, 120, 40) }
	-- mono-pitch mabati roof (common on rural Kenyan houses): high at the back (+Z), low over the front door (-Z);
	-- a wedge under it closes the side triangles in the wall colour
	local function roof(m, base, w, d, rise, over, mat, col, wallMat, wallCol)
		P(m, "RoofWedge", Vector3.new(w, rise, d), base * CFrame.new(0, rise / 2, 0), wallMat, wallCol, false, "WedgePart")
		local slope = math.atan2(rise, d) local len = (d + over * 2) / math.cos(slope)
		P(m, "Roof", Vector3.new(w + over * 2, 0.3, len), base * CFrame.new(0, rise / 2 + 0.2, 0) * CFrame.Angles(-slope, 0, 0), mat, col, false)
	end
	local function house(cf)
		local m = Instance.new("Model") m.Name = "MabatiHouse"
		local w, d, h = rng:NextNumber(18, 28), rng:NextNumber(14, 20), rng:NextNumber(8.5, 10.5)
		local wl = WALLS[rng:NextInteger(1, #WALLS)] local rf = ROOFS[rng:NextInteger(1, #ROOFS)]
		P(m, "Foundation", Vector3.new(w + 1, 3, d + 1), cf * CFrame.new(0, -1, 0), Enum.Material.Concrete, C(150, 140, 128), true)
		local body = P(m, "Body", Vector3.new(w, h, d), cf * CFrame.new(0, h / 2 + 0.5, 0), wl[1], wl[2], true)
		local trim = rng:NextNumber() < 0.5 and C(60, 110, 170) or C(70, 120, 70)
		P(m, "Door", Vector3.new(4, 7, 0.4), cf * CFrame.new(rng:NextNumber(-w / 4, w / 4), 4, -d / 2 - 0.15), Enum.Material.Metal, trim, false)
		for _, x in ipairs({-w / 2 + 3.5, w / 2 - 3.5}) do
			P(m, "Window", Vector3.new(3.4, 3.2, 0.4), cf * CFrame.new(x, h * 0.6, -d / 2 - 0.15), Enum.Material.Glass, C(40, 48, 54), false)
			P(m, "WindowFrame", Vector3.new(3.9, 3.7, 0.3), cf * CFrame.new(x, h * 0.6, -d / 2 - 0.08), Enum.Material.Metal, trim, false)
		end
		P(m, "Plinth", Vector3.new(w + 0.2, 1.4, d + 0.2), cf * CFrame.new(0, 1.2, 0), Enum.Material.Plaster, wl[2]:Lerp(C(90, 60, 40), 0.45), false)
		roof(m, cf * CFrame.new(0, h + 0.5, 0), w, d, rng:NextNumber(1.6, 2.8), 1.4, rf[1], rf[2], wl[1], wl[2])
		if rng:NextNumber() < 0.45 then   -- rain water tank
			P(m, "WaterTank", Vector3.new(6, 5, 5), cf * CFrame.new(w / 2 + 3, 3, d / 4) * CFrame.Angles(0, 0, math.pi / 2), Enum.Material.Plastic, C(40, 40, 44), true, "Part").Shape = Enum.PartType.Cylinder
		end
		m.PrimaryPart = body return m
	end
	local function duka(cf)
		local m = Instance.new("Model") m.Name = "Duka"
		local w, d, h = rng:NextNumber(20, 30), 16, 10
		local col = DUKA[rng:NextInteger(1, #DUKA)]
		P(m, "Foundation", Vector3.new(w + 1, 3, d + 7), cf * CFrame.new(0, -1, -3), Enum.Material.Concrete, C(150, 140, 128), true)
		local body = P(m, "Body", Vector3.new(w, h, d), cf * CFrame.new(0, h / 2 + 0.5, 0), Enum.Material.Plaster, C(226, 216, 196), true)
		P(m, "PaintedFront", Vector3.new(w + 0.1, h - 1.5, 0.3), cf * CFrame.new(0, (h - 1.5) / 2 + 2, -d / 2 - 0.1), Enum.Material.Plaster, col, false)
		P(m, "Band", Vector3.new(w + 0.12, 1.6, 0.32), cf * CFrame.new(0, h - 1.2, -d / 2 - 0.12), Enum.Material.Plaster, C(240, 236, 226), false)
		P(m, "Shutter", Vector3.new(w * 0.5, 6, 0.4), cf * CFrame.new(-w * 0.12, 3.6, -d / 2 - 0.3), Enum.Material.DiamondPlate, C(70, 74, 78), false)
		P(m, "Door", Vector3.new(4, 7, 0.4), cf * CFrame.new(w * 0.3, 4, -d / 2 - 0.3), Enum.Material.Metal, C(46, 80, 140), false)
		local slope = math.rad(7)
		P(m, "Roof", Vector3.new(w + 2, 0.3, d + 9), cf * CFrame.new(0, h + 1.2, -2.5) * CFrame.Angles(slope, 0, 0), Enum.Material.CorrodedMetal, C(146, 96, 66), false)
		for _, x in ipairs({-w / 2 + 0.8, 0, w / 2 - 0.8}) do P(m, "Post", Vector3.new(0.6, h - 0.5, 0.6), cf * CFrame.new(x, (h - 0.5) / 2 + 0.5, -d / 2 - 6.5), Enum.Material.Wood, C(110, 80, 56), true) end
		m.PrimaryPart = body return m
	end
	local function manyatta(cf, parent)
		local m = Instance.new("Model") m.Name = "Manyatta"
		local n = rng:NextInteger(3, 5) local R = rng:NextNumber(26, 34)
		local first
		for i = 1, n do
			local a = (i / n) * math.pi * 2 + rng:NextNumber(-0.3, 0.3) local r = R * rng:NextNumber(0.45, 0.7)
			local x, z = math.cos(a) * r, math.sin(a) * r
			local hut = P(m, "Hut", Vector3.new(rng:NextNumber(13, 17), rng:NextNumber(6.5, 8), rng:NextNumber(9, 11)),
				cf * CFrame.new(x, 1.2, z) * CFrame.Angles(0, a + math.pi / 2, 0), Enum.Material.Mud, C(132, 104, 76), true, "Part")
			hut.Shape = Enum.PartType.Ball first = first or hut
			P(m, "HutDoor", Vector3.new(2.2, 3.6, 1.2), hut.CFrame * CFrame.new(0, 0, -hut.Size.Z / 2 + 0.2), Enum.Material.Wood, C(52, 40, 30), false)
		end
		m.PrimaryPart = first
		return m, R
	end
	local nOld, made = 0, {house = 0, duka = 0, manyatta = 0}
	local houses = workspace:FindFirstChild("Houses")
	local spots = {}
	for _, h in ipairs(houses and houses:GetChildren() or {}) do
		local ok, cf = pcall(function() return h:GetBoundingBox() end)
		if ok then spots[#spots + 1] = cf.Position end
		h:SetAttribute("OrigParent", "Workspace.Houses") h.Parent = old nOld += 1
	end
	if houses then houses.Parent = old end
	-- cluster size (village or lone house)
	local boma = {}
	for i, p in ipairs(spots) do
		local nb = 0 for j, q in ipairs(spots) do if i ~= j and (p - q).Magnitude < 160 then nb += 1 end end
		local node, dist = nearestNode(p)
		local y = ground(p.X, p.Z)
		if y and node then
			local face = CFrame.lookAt(Vector3.new(p.X, y, p.Z), Vector3.new(node.X, y, node.Z))
			local m
			if nb <= 1 and dist > 55 then m = manyatta(face) made.manyatta += 1
			elseif dist < 75 and rng:NextNumber() < 0.35 then m = duka(face) made.duka += 1
			else m = house(face) made.house += 1 end
			m:SetAttribute("FootprintR", m.Name == "Manyatta" and 40 or 22)
			m.Parent = out
		end
	end
	out.Parent = workspace
	return ("old houses moved to backup=%d; new: houses=%d dukas=%d manyattas=%d"):format(nOld, made.house, made.duka, made.manyatta)
end
