-- far villages: Masurian farmhouses (plaster cube houses, old cottages), red-brick barns, a white church with a red roof
-- list = { {x, y, z, yaw, kind}, ... }  kind: kostka | old | barn | church
-- uses MaterialVariants PL_Plaster / PL_ClayRoof / PL_GreyRoof / PL_Eternit made by pl_houses.lua
return function(url)
	local H = game:GetService("HttpService")
	local list = H:JSONDecode(H:GetAsync(url, true))
	local pol = workspace.RRC_Polish
	local F = pol:FindFirstChild("FarVillages") if F then F:Destroy() end
	F = Instance.new("Folder") F.Name = "FarVillages"
	local MS = game:GetService("MaterialService")
	local function hasMV(n) return MS:FindFirstChild(n) ~= nil end
	local rng = Random.new(31)
	local tones = { Color3.fromRGB(226, 214, 186), Color3.fromRGB(214, 212, 204), Color3.fromRGB(232, 220, 170), Color3.fromRGB(236, 232, 224), Color3.fromRGB(206, 190, 168) }
	local function P(parent, name, size, cf, mat, mvn, col, collide, cls)
		local p = Instance.new(cls or "Part") p.Name = name p.Size = size p.CFrame = cf p.Anchored = true
		p.CanCollide = collide or false p.CanTouch = false p.Material = mat
		if mvn and hasMV(mvn) then p.MaterialVariant = mvn end
		p.Color = col p.TopSurface = Enum.SurfaceType.Smooth p.BottomSurface = Enum.SurfaceType.Smooth p.Parent = parent return p
	end
	local function gableRoof(g, base, W, D, top, R, mat, mvn, col, wallMat, wallMV, wallCol)
		local ov = 1.6 local half = D / 2 + ov local rr = R * (half / (D / 2))
		local slopeLen = math.sqrt(half ^ 2 + rr ^ 2) local ang = math.atan2(rr, half)
		for s = -1, 1, 2 do
			local mid = base * CFrame.new(0, top - (rr - R) + rr / 2, s * half / 2)
			P(g, "Roof", Vector3.new(W + 2 * ov, 0.7, slopeLen + 0.4), mid * CFrame.Angles(s * ang, 0, 0) * CFrame.new(0, 0.35, 0), mat, mvn, col)
			for e = -1, 1, 2 do
				local wcf = base * CFrame.new(e * (W / 2 - 0.4), top + R / 2, s * D / 4) * (s == 1 and CFrame.Angles(0, math.pi, 0) or CFrame.new())
				P(g, "Gable", Vector3.new(0.8, R, D / 2), wcf, wallMat, wallMV, wallCol, false, "WedgePart")
			end
		end
		P(g, "Ridge", Vector3.new(W + 2 * ov, 0.6, 1.1), base * CFrame.new(0, top + R + 0.45, 0), mat, mvn, col:Lerp(Color3.new(0, 0, 0), 0.08))
	end
	local function windows(g, base, W, D, ys, n, z)
		for _, y in ipairs(ys) do
			for k = 1, n do
				local x = -W / 2 + W * (k - 0.5) / n
				for s = -1, 1, 2 do
					local cf = base * CFrame.new(x, y, s * (z + 0.15)) * (s == -1 and CFrame.Angles(0, math.pi, 0) or CFrame.new())
					P(g, "WindowFrame", Vector3.new(5, 6, 0.3), cf, Enum.Material.SmoothPlastic, nil, Color3.fromRGB(238, 238, 234))
					P(g, "Glass", Vector3.new(4.2, 5.2, 0.3), cf * CFrame.new(0, 0, 0.08), Enum.Material.Glass, nil, Color3.fromRGB(40, 52, 60))
				end
			end
		end
	end
	local clay = Color3.fromRGB(240, 226, 218)
	local n = { kostka = 0, old = 0, barn = 0, church = 0 }
	for i, h in ipairs(list) do
		local kind = h[5]
		local base = CFrame.new(h[1], h[2], h[3]) * CFrame.Angles(0, h[4], 0)
		local g = Instance.new("Model") g.Name = "PL_Far_" .. kind .. "_" .. i
		local plinth = 2.4
		if kind == "barn" then
			local W, D, Hh, R = 58 + rng:NextNumber(-6, 6), 30, 16, 11
			P(g, "Foundation", Vector3.new(W + 0.8, 8, D + 0.8), base * CFrame.new(0, -2.8, 0), Enum.Material.Concrete, nil, Color3.fromRGB(140, 138, 132), true)
			P(g, "Body", Vector3.new(W, Hh, D), base * CFrame.new(0, plinth + Hh / 2 - 1, 0), Enum.Material.Brick, nil, Color3.fromRGB(150, 76, 58), true)
			gableRoof(g, base, W, D, plinth + Hh - 1, R, rng:NextNumber() < 0.5 and Enum.Material.CorrodedMetal or Enum.Material.ClayRoofTiles,
				rng:NextNumber() < 0.5 and "PL_Eternit" or "PL_ClayRoof", rng:NextNumber() < 0.5 and Color3.fromRGB(178, 176, 170) or clay, Enum.Material.Brick, nil, Color3.fromRGB(150, 76, 58))
			for s = -1, 1, 2 do P(g, "Door", Vector3.new(12, 11, 0.5), base * CFrame.new(W * 0.15 * s, plinth + 4.5, D / 2 + 0.2), Enum.Material.WoodPlanks, nil, Color3.fromRGB(96, 70, 48)) end
			n.barn += 1
		elseif kind == "church" then
			local wall = Color3.fromRGB(238, 234, 222)
			P(g, "Foundation", Vector3.new(36, 8, 74), base * CFrame.new(0, -2.8, 0), Enum.Material.Cobblestone, nil, Color3.fromRGB(130, 126, 118), true)
			P(g, "Nave", Vector3.new(34, 26, 70), base * CFrame.new(0, plinth + 13, 0), Enum.Material.Plaster, "PL_Plaster", wall, true)
			-- roof along local Z: build with a rotated base
			gableRoof(g, base * CFrame.Angles(0, math.pi / 2, 0), 70, 34, plinth + 26, 15, Enum.Material.ClayRoofTiles, "PL_ClayRoof", clay, Enum.Material.Plaster, "PL_Plaster", wall)
			local tw = base * CFrame.new(0, 0, 35 + 8)
			P(g, "Tower", Vector3.new(17, 58, 17), tw * CFrame.new(0, plinth + 29, 0), Enum.Material.Plaster, "PL_Plaster", wall, true)
			for k = 0, 3 do
				local f = tw * CFrame.Angles(0, k * math.pi / 2, 0)
				P(g, "BelfryWindow", Vector3.new(4, 9, 0.4), f * CFrame.new(0, plinth + 48, 8.6), Enum.Material.SmoothPlastic, nil, Color3.fromRGB(40, 36, 34))
				-- pyramid spire from 4 wedges
				P(g, "Spire", Vector3.new(17.6, 22, 8.8), f * CFrame.new(0, plinth + 58 + 11, 4.4) * CFrame.Angles(0, math.pi, 0), Enum.Material.ClayRoofTiles, "PL_ClayRoof", clay, false, "WedgePart")
			end
			P(g, "Cross", Vector3.new(0.6, 6, 0.6), tw * CFrame.new(0, plinth + 58 + 25, 0), Enum.Material.Metal, nil, Color3.fromRGB(60, 60, 60))
			P(g, "CrossBar", Vector3.new(3, 0.6, 0.6), tw * CFrame.new(0, plinth + 58 + 26, 0), Enum.Material.Metal, nil, Color3.fromRGB(60, 60, 60))
			P(g, "Wall", Vector3.new(90, 5, 2), base * CFrame.new(0, 1.5, 52), Enum.Material.Slate, nil, Color3.fromRGB(128, 124, 116), true)
			n.church += 1
		else
			local W, D, Hh, R = 34, 30, 21, 7.5
			if kind == "old" then W, D, Hh, R = 46, 26, 11.5, 12.5 end
			W += rng:NextNumber(-3, 3)
			local tone = tones[rng:NextInteger(1, #tones)]
			P(g, "Foundation", Vector3.new(W + 0.8, plinth + 6, D + 0.8), base * CFrame.new(0, plinth / 2 - 3, 0), Enum.Material.Concrete, nil, Color3.fromRGB(150, 148, 142), true)
			P(g, "Body", Vector3.new(W, Hh, D), base * CFrame.new(0, plinth + Hh / 2, 0), Enum.Material.Plaster, "PL_Plaster", tone, true)
			local rm, rmv, rc = Enum.Material.ClayRoofTiles, "PL_ClayRoof", clay
			if kind == "kostka" and rng:NextNumber() < 0.6 then rm, rmv, rc = Enum.Material.RoofShingles, "PL_GreyRoof", Color3.fromRGB(205, 202, 198) end
			gableRoof(g, base, W, D, plinth + Hh, R, rm, rmv, rc, Enum.Material.Plaster, "PL_Plaster", tone)
			P(g, "Chimney", Vector3.new(2.6, R + 4, 2.6), base * CFrame.new(W * 0.22, plinth + Hh + R * 0.5 + 1.6, -D * 0.12), Enum.Material.Brick, nil, Color3.fromRGB(150, 74, 56))
			windows(g, base, W, D, kind == "kostka" and { plinth + 5.5, plinth + 15.5 } or { plinth + 5.5 }, kind == "kostka" and 3 or 4, D / 2)
			P(g, "Door", Vector3.new(4, 7.6, 0.4), base * CFrame.new(-W * 0.08, plinth + 3.8, D / 2 + 0.25), Enum.Material.Wood, nil, Color3.fromRGB(96, 64, 42))
			n[kind] += 1
		end
		for _, p in ipairs(g:GetDescendants()) do if p:IsA("BasePart") then p.CastShadow = (p.Name == "Body" or p.Name == "Nave" or p.Name == "Tower" or p.Name == "Roof") end end
		g.Parent = F
		if i % 25 == 0 then task.wait() end
	end
	F.Parent = pol
	return string.format("far villages: houses %d cottages %d barns %d churches %d", n.kostka, n.old, n.barn, n.church)
end
