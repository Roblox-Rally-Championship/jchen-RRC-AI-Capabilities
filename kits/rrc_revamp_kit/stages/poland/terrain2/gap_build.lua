-- builds col/gap_tris.txt (from gap_wedges.py) as invisible wedge pairs in RRC_Polish.Terrain.Collision.GapWedges
return function(fsdir)
	local HS = game:GetService("HttpService")
	local col = workspace.RRC_Polish.Terrain.Collision
	local old = col:FindFirstChild("GapWedges") if old then old:Destroy() end
	local wf = Instance.new("Folder") wf.Name = "GapWedges"
	local TH = 0.5
	local function mk() local w = Instance.new("WedgePart") w.Anchored = true w.CanCollide = true w.CanQuery = true w.CanTouch = false w.CastShadow = false w.Transparency = 1 w.Material = Enum.Material.Grass w.Locked = true return w end
	local nw, batch = 0, Instance.new("Folder")
	for line in HS:GetAsync(fsdir .. "col/gap_tris.txt"):gmatch("[^\n]+") do
		local v = {} for x in line:gmatch("[^,]+") do v[#v + 1] = tonumber(x) end
		if #v == 9 then
			local a, b, c = Vector3.new(v[1], v[2], v[3]), Vector3.new(v[4], v[5], v[6]), Vector3.new(v[7], v[8], v[9])
			local ab, ac, bc = b - a, c - a, c - b
			local abd, acd, bcd = ab:Dot(ab), ac:Dot(ac), bc:Dot(bc)
			if abd > acd and abd > bcd then c, a = a, c elseif acd > bcd and acd > abd then a, b = b, a end
			ab, ac, bc = b - a, c - a, c - b
			local right = ac:Cross(ab).Unit local up = bc:Cross(right).Unit local back = bc.Unit
			local n = (b - a):Cross(c - a).Unit if n.Y < 0 then n = -n end
			local h = math.abs(ab:Dot(up))
			if h > 0.01 then
				local w1 = mk() w1.Size = Vector3.new(TH, h, math.abs(ab:Dot(back))) w1.CFrame = CFrame.fromMatrix((a + b) / 2 - n * TH / 2, right, up, back) w1.Parent = batch
				local w2 = mk() w2.Size = Vector3.new(TH, h, math.abs(ac:Dot(back))) w2.CFrame = CFrame.fromMatrix((a + c) / 2 - n * TH / 2, -right, up, -back) w2.Parent = batch
				nw += 1
			end
			if nw % 1000 == 0 then batch.Parent = wf batch = Instance.new("Folder") wf.Parent = col task.wait() end
		end
	end
	batch.Parent = wf wf.Parent = col
	return "gap wedge triangles " .. nw
end
