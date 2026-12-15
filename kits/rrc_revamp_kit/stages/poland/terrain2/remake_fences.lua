-- Remake fences, wire fences and tape lines from their own posts and rungs, with photo-scan materials.
-- The originals stay as invisible hitboxes (collision and layout unchanged, attribute RRC_T keeps the old transparency).
return function(T)
	local MS = game:GetService("MaterialService")
	local function mv(name, base, c, n, spt)
		local v = MS:FindFirstChild(name) or Instance.new("MaterialVariant")
		v.Name = name v.BaseMaterial = base v.ColorMap = "rbxassetid://" .. c v.NormalMap = "rbxassetid://" .. n
		v.RoughnessMap = "rbxassetid://85902672635125" v.StudsPerTile = spt v.Parent = MS
	end
	mv("PL_FenceWood", Enum.Material.Wood, T.wood[1], T.wood[2], 5)
	mv("PL_Rust", Enum.Material.CorrodedMetal, T.rust[1], T.rust[2], 4)
	mv("PL_Galv", Enum.Material.DiamondPlate, T.metal[1], T.metal[2], 8)
	mv("PL_StoneWall", Enum.Material.Slate, T.stone[1], T.stone[2], 9)
	local pol = workspace.RRC_Polish
	local out = pol:FindFirstChild("Fences") if out then out:Destroy() end
	out = Instance.new("Folder") out.Name = "Fences"
	local rng = Random.new(77)
	local woodTones = { Color3.fromRGB(176, 160, 140), Color3.fromRGB(160, 146, 128), Color3.fromRGB(186, 172, 150), Color3.fromRGB(150, 138, 122) }
	local function part(parent, name, size, cf, mvName, mat, col, shape)
		local p = Instance.new("Part") p.Name = name p.Size = size p.CFrame = cf p.Anchored = true
		p.CanCollide = false p.CanQuery = false p.CanTouch = false p.Material = mat p.MaterialVariant = mvName or ""
		p.Color = col p.TopSurface = Enum.SurfaceType.Smooth p.BottomSurface = Enum.SurfaceType.Smooth
		if shape then p.Shape = shape end p.Parent = parent return p
	end
	local function ends(p)   -- endpoints along the part's longest axis
		local s = p.Size local cf = p.CFrame
		if s.X >= s.Y and s.X >= s.Z then return cf * Vector3.new(-s.X / 2, 0, 0), cf * Vector3.new(s.X / 2, 0, 0), s.X, math.min(s.Y, s.Z)
		elseif s.Z >= s.Y then return cf * Vector3.new(0, 0, -s.Z / 2), cf * Vector3.new(0, 0, s.Z / 2), s.Z, math.min(s.X, s.Y)
		else return cf * Vector3.new(0, -s.Y / 2, 0), cf * Vector3.new(0, s.Y / 2, 0), s.Y, math.min(s.X, s.Z) end
	end
	local function hide(p) if p:GetAttribute("RRC_T") == nil then p:SetAttribute("RRC_T", p.Transparency) end p.Transparency = 1 p.CastShadow = false
		for _, k in ipairs(p:GetChildren()) do if k:IsA("Decal") or k:IsA("Texture") then k.Transparency = 1 end end end
	local stats = { fence = 0, tape = 0, posts = 0, rails = 0, wires = 0, tapes = 0 }
	local models = {}
	for _, d in ipairs(workspace:GetDescendants()) do
		if (d:IsA("Model") or d:IsA("Folder")) and not d:IsDescendantOf(pol) then
			local n = d.Name:lower() local par = d.Parent.Name:lower()
			if (n:find("fence") or n:find("tape")) and not (par:find("fence") or par:find("tape") or par:find("bale")) then table.insert(models, d) end
		end
	end
	for _, m in ipairs(models) do
		local isTape = m.Name:lower():find("tape") ~= nil
		local g = Instance.new("Model") g.Name = (isTape and "Tape_" or "Fence_") .. m.Name
		for _, p in ipairs(m:GetDescendants()) do
			if p:IsA("BasePart") and p.Transparency < 1 then
				local a, b, len, thick = ends(p)
				local vertical = math.abs((b - a).Unit.Y) > 0.8
				local isPost = vertical and (p.Name == "Post" or p.Name:match("^Pole") or (p:IsA("Part") and p.Shape == Enum.PartType.Cylinder))
				if isPost then
					local lo, hi = (a.Y < b.Y) and a or b, (a.Y < b.Y) and b or a
					local c = (lo + hi) / 2 local h = len + 0.25
					local tilt = CFrame.Angles(math.rad(rng:NextNumber(-1.5, 1.5)), rng:NextNumber(0, 6.28), math.rad(rng:NextNumber(-1.5, 1.5)))
					if isTape then
						part(g, "Stake", Vector3.new(h, 0.22, 0.22), CFrame.new(c) * tilt * CFrame.Angles(0, 0, math.pi / 2), "PL_Rust", Enum.Material.CorrodedMetal, Color3.fromRGB(140, 120, 104), Enum.PartType.Cylinder)
					else
						local dia = rng:NextNumber(0.55, 0.75)
						part(g, "Post", Vector3.new(h, dia, dia), CFrame.new(c) * tilt * CFrame.Angles(0, 0, math.pi / 2), "PL_FenceWood", Enum.Material.Wood, woodTones[rng:NextInteger(1, #woodTones)], Enum.PartType.Cylinder)
					end
					stats.posts += 1 hide(p)
				elseif len > 2 and not vertical then
					local dir = (b - a) local flat = Vector3.new(dir.X, 0, dir.Z) local side = flat.Magnitude > 0.01 and Vector3.new(-flat.Z, 0, flat.X).Unit or Vector3.xAxis
					if isTape then
						local sag = math.min(0.6, len * 0.015) local nseg = 6 local prev = a
						for k = 1, nseg do
							local t = k / nseg local q = a:Lerp(b, t) - Vector3.new(0, sag * 4 * t * (1 - t), 0)
							local seg = part(g, "Tape", Vector3.new(0.03, 0.32, (q - prev).Magnitude + 0.05), CFrame.lookAt((prev + q) / 2, q) * CFrame.Angles(0, 0, math.rad(rng:NextNumber(-6, 6))), nil, Enum.Material.SmoothPlastic, Color3.new(1, 1, 1))
							for _, face in ipairs({ Enum.NormalId.Left, Enum.NormalId.Right }) do
								local tx = Instance.new("Texture") tx.Texture = "rbxassetid://" .. T.tape tx.Face = face tx.StudsPerTileU = 2.6 tx.StudsPerTileV = 0.32 tx.Parent = seg
							end
							prev = q
						end
						stats.tapes += 1
					elseif p.Material == Enum.Material.DiamondPlate or p.Material == Enum.Material.Metal then
						local sag = math.min(0.25, len * 0.008) local prev = a
						for k = 1, 3 do
							local t = k / 3 local q = a:Lerp(b, t) - Vector3.new(0, sag * 4 * t * (1 - t), 0)
							part(g, "Wire", Vector3.new((q - prev).Magnitude + 0.05, 0.07, 0.07), CFrame.lookAt((prev + q) / 2, q) * CFrame.Angles(0, math.pi / 2, 0), "PL_Rust", Enum.Material.CorrodedMetal, Color3.fromRGB(88, 80, 74), Enum.PartType.Cylinder)
							prev = q
						end
						stats.wires += 1
					else
						local off = side * rng:NextNumber(-0.06, 0.06) + Vector3.new(0, rng:NextNumber(-0.06, 0.06), 0)
						local h = math.clamp(thick > 0.5 and thick or 0.55, 0.45, 1.0)
						part(g, "Rail", Vector3.new(0.3, h, len + 0.5), CFrame.lookAt((a + b) / 2 + off, b + off) * CFrame.Angles(0, 0, math.rad(rng:NextNumber(-3, 3))), "PL_FenceWood", Enum.Material.Wood, woodTones[rng:NextInteger(1, #woodTones)])
						stats.rails += 1
					end
					hide(p)
				end
			end
		end
		g.Parent = out
		if isTape then stats.tape += 1 else stats.fence += 1 end
		task.wait()
	end
	out.Parent = pol
	-- walls, guard rails, tarp frames: same parts, photo-scan materials
	local nw, ng = 0, 0
	for _, d in ipairs(workspace:GetDescendants()) do
		if d:IsA("BasePart") and not d:IsDescendantOf(pol) and d.Transparency < 1 then
			local pn = d.Parent and d.Parent.Name or ""
			if pn == "Wall" and d.Material == Enum.Material.Cobblestone then d:SetAttribute("RRC_OrigMat", d.Material.Name) d.Material = Enum.Material.Slate d.MaterialVariant = "PL_StoneWall" d.Color = Color3.fromRGB(200, 196, 188) nw += 1
			elseif (pn == "GuardRail" or pn == "Rail" or pn == "ClothWall") and d.Material == Enum.Material.Metal then d:SetAttribute("RRC_OrigMat", d.Material.Name) d.Material = Enum.Material.DiamondPlate d.MaterialVariant = "PL_Galv" d.Color = Color3.fromRGB(205, 208, 210) ng += 1 end
		end
	end
	return ("fences %d tapes %d | posts %d rails %d wires %d tape runs %d | stone wall parts %d | galvanised parts %d"):format(stats.fence, stats.tape, stats.posts, stats.rails, stats.wires, stats.tapes, nw, ng)
end
