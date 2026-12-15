-- RRC split markers (playbook 11): a stopwatch sign pair 2.5 studs outside each road edge at every RRC timing Sector brick.
-- Rebuilt from the stage's own Split sign (3 parts, decal 169163875), decal on both faces. Old pairs go to the backup.
return function(roadFolders)
	local SS = game:GetService("ServerStorage")
	local bk = SS:FindFirstChild("RRC_Revamp_Backup") or Instance.new("Folder", SS) bk.Name = "RRC_Revamp_Backup"
	local old = bk:FindFirstChild("OldSplitMarkers") or Instance.new("Folder", bk) old.Name = "OldSplitMarkers"
	local moved = 0
	for _, d in ipairs(workspace:GetDescendants()) do
		if d.Name == "Split" and d:IsA("Model") and d.Parent and d.Parent.Name ~= "ExampleProps" and d.Parent.Name ~= "Other" and d.Parent.Name ~= "RRC_SplitMarkers" and not d:IsDescendantOf(workspace:FindFirstChild("RRC_Polish") or workspace) then
			d:SetAttribute("OrigParent", d.Parent:GetFullName()) d.Parent = old moved += 1
		end
	end
	local out = workspace:FindFirstChild("RRC_SplitMarkers") if out then out:Destroy() end
	out = Instance.new("Folder") out.Name = "RRC_SplitMarkers"
	local rp = RaycastParams.new() rp.FilterType = Enum.RaycastFilterType.Include rp.FilterDescendantsInstances = roadFolders
	local gp = RaycastParams.new() gp.FilterType = Enum.RaycastFilterType.Exclude
	gp.FilterDescendantsInstances = { out, workspace:FindFirstChild("RRC Timing System"), workspace:FindFirstChild("Pace Note System"), workspace:FindFirstChild("PaceNote Path") }
	local function onRoad(p)
		local r = workspace:Raycast(p + Vector3.new(0, 25, 0), Vector3.new(0, -60, 0), rp)
		return r and r.Instance.Material ~= Enum.Material.Grass, r
	end
	local function sign(cf)
		local m = Instance.new("Model") m.Name = "Split"
		local function part(size, mat, col, rel)
			local p = Instance.new("Part") p.Anchored = true p.CanCollide = false p.CanQuery = false p.CanTouch = false p.CastShadow = false
			p.Size = size p.Material = mat p.Color = col p.CFrame = cf * rel p.Parent = m return p
		end
		local face = part(Vector3.new(2.991, 3.047, 0.05), Enum.Material.SmoothPlastic, Color3.fromHex("f8f8f8"), CFrame.new(0.22, -0.03, -0.01))
		for _, f in ipairs({ Enum.NormalId.Front, Enum.NormalId.Back }) do
			local dc = Instance.new("Decal") dc.Texture = "rbxassetid://169163875" dc.Face = f dc.Parent = face
		end
		part(Vector3.new(3.796, 3.772, 0.05), Enum.Material.Metal, Color3.fromHex("a3a2a5"), CFrame.new(0, -1.09, 0.02))
		part(Vector3.new(3.796, 3.772, 0.05), Enum.Material.Metal, Color3.fromHex("a3a2a5"), CFrame.new(0, 1.09, 0.02))
		m.PrimaryPart = face return m
	end
	local n, rep = 0, {}
	for _, b in ipairs(workspace["RRC Timing System"].Bricks:GetChildren()) do
		if b:IsA("BasePart") and b.Name:match("^Sector") then
			-- LookVector = travel direction; the decal side faces the approaching car
			local rv = b.CFrame.RightVector local fwd = b.CFrame.LookVector
			local c = b.Position local base = Vector3.new(c.X, c.Y, c.Z)
			for _, sgn in ipairs({ -1, 1 }) do
				local edge = nil
				for s = 0, 40, 0.5 do
					local p = base + rv * sgn * s
					if not onRoad(p) then edge = s break end
				end
				if edge then
					local p = base + rv * sgn * (edge + 2.5)
					local g = workspace:Raycast(p + Vector3.new(0, 25, 0), Vector3.new(0, -60, 0), gp)
					local y = (g and g.Position.Y or c.Y) + 2.0
					local pos = Vector3.new(p.X, y, p.Z)
					local m = sign(CFrame.lookAt(pos, pos - fwd)) m.Name = "Split" m:SetAttribute("Sector", b.Name) m.Parent = out n += 1
				end
			end
			table.insert(rep, b.Name)
		end
	end
	out.Parent = workspace
	return ("split markers: %d placed at %d sector bricks, %d old pairs/signs to backup"):format(n, #rep, moved)
end
