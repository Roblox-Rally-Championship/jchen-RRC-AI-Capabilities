-- put props back from an old place version: each part's Y = oldY + (new support - old support) at its X/Z.
-- parts file lines: top|name|sx,sy,sz|rx,ry,rz|x,z|y|oldSupport  (from the pre-revamp version)
return function(fileUrl, supportFolders, skipTops)
	local HS = game:GetService("HttpService")
	local old = {}
	for line in HS:GetAsync(fileUrl):gmatch("[^\n]+") do
		local top, name, s, r, xz, y, sup = line:match("^(.-)|(.-)|(.-)|(.-)|(.-)|(.-)|(.-)$")
		if top and not skipTops[top] then
			local k = top .. "|" .. name .. "|" .. s .. "|" .. r .. "|" .. xz
			old[k] = old[k] or {}
			table.insert(old[k], { y = tonumber(y), sup = tonumber(sup) })
		end
	end
	for _, l in pairs(old) do table.sort(l, function(a, b) return a.y < b.y end) end
	local p = RaycastParams.new() p.FilterType = Enum.RaycastFilterType.Include p.FilterDescendantsInstances = supportFolders
	local cur = {}
	for _, top in ipairs(workspace:GetChildren()) do
		if not skipTops[top.Name] then
			local list = top:IsA("BasePart") and { top } or top:GetDescendants()
			for _, d in ipairs(list) do if d:IsA("BasePart") then
				local rx, ry, rz = d.CFrame:ToOrientation()
				local k = string.format("%s|%s|%.2f,%.2f,%.2f|%.1f,%.1f,%.1f|%.2f,%.2f", top.Name, d.Name, d.Size.X, d.Size.Y, d.Size.Z, math.deg(rx), math.deg(ry), math.deg(rz), d.Position.X, d.Position.Z)
				cur[k] = cur[k] or {} table.insert(cur[k], d)
			end end
		end
	end
	local moved, matched, unmatched, nosup = 0, 0, 0, 0
	local i = 0
	for k, parts in pairs(cur) do
		local o = old[k]
		if not o then unmatched += #parts else
			table.sort(parts, function(a, b) return a.Position.Y < b.Position.Y end)
			for j, d in ipairs(parts) do
				local e = o[math.min(j, #o)]
				matched += 1
				if e.sup then
					local r = workspace:Raycast(Vector3.new(d.Position.X, e.sup + 25, d.Position.Z), Vector3.new(0, -80, 0), p)
					local ny = r and (e.y + (r.Position.Y - e.sup)) or e.y
					if math.abs(ny - d.Position.Y) > 0.03 then d.CFrame = d.CFrame + Vector3.new(0, ny - d.Position.Y, 0) moved += 1 end
				else nosup += 1 end
			end
		end
		i += 1 if i % 500 == 0 then task.wait() end
	end
	return string.format("matched %d, moved %d, unmatched %d, no old support %d", matched, moved, unmatched, nosup)
end
