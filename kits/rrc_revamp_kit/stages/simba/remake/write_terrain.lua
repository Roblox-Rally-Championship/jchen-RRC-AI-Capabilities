-- Simba's Trail remake: write smooth terrain from tile bundles served by the kit file server.
-- bundle file: repeated [u32 len][tile bytes]; tile = <iiff ti tj hb C> + u16 heights (128x128, x-major, dm above hb, 65535 = none) + u8 materials
return function(bundles, statusKey, OFF)
	OFF = OFF or -2.0   -- measured: Studio puts the smooth surface about 2 studs above bottom + occupancy*4
	local H = game:GetService("HttpService")
	local T = workspace.Terrain
	local MAT = { [1] = Enum.Material.Grass, [2] = Enum.Material.LeafyGrass, [3] = Enum.Material.Ground, [4] = Enum.Material.Sand, [5] = Enum.Material.Rock, [6] = Enum.Material.Mud }
	local AIR = Enum.Material.Air
	local N = 128
	local done, vox = 0, 0
	for bi, name in ipairs(bundles) do
		local raw = H:GetAsync("http://127.0.0.1:8765/kit/stages/simba/remake/bundles/" .. name, true)
		local pos = 1
		while pos <= #raw do
			local len; len, pos = string.unpack("<I4", raw, pos)
			local tile = raw:sub(pos, pos + len - 1); pos += len
			local ti, tj, hb, C = string.unpack("<iiff", tile)
			local hoff = 17 local moff = hoff + N * N * 2
			local yb = math.floor((hb - 4) / 4) * 4
			local top = yb
			local hs, ms = table.create(N * N), table.create(N * N)
			for k = 0, N * N - 1 do
				local q = string.unpack("<I2", tile, hoff + k * 2)
				if q ~= 65535 then local h = hb + q / 10 + OFF hs[k + 1] = h if h > top then top = h end else hs[k + 1] = nil end
				ms[k + 1] = string.byte(tile, moff + k)
			end
			local ny = math.ceil((top + 6 - yb) / 4)
			local mats, occ = table.create(N), table.create(N)
			for x = 1, N do
				local mx, ox = table.create(ny), table.create(ny)
				for y = 1, ny do mx[y] = table.create(N, AIR) ox[y] = table.create(N, 0) end
				for z = 1, N do
					local k = (x - 1) + (z - 1) * N + 1
					local h = hs[k]
					if h then
						local mat = MAT[ms[k]] or Enum.Material.LeafyGrass
						for y = 1, ny do
							local o = (h - (yb + (y - 1) * 4)) / 4
							if o <= 0 then break end
							mx[y][z] = mat ox[y][z] = o > 1 and 1 or o
						end
					end
				end
				mats[x] = mx occ[x] = ox
			end
			local x0, z0 = ti * 512, tj * 512
			T:WriteVoxels(Region3.new(Vector3.new(x0, yb, z0), Vector3.new(x0 + 512, yb + ny * 4, z0 + 512)), 4, mats, occ)
			done += 1 vox += N * N * ny
			_G[statusKey] = ("bundle %d/%d tiles %d voxels %d"):format(bi, #bundles, done, vox)
			task.wait()
		end
	end
	_G[statusKey] = ("DONE tiles %d voxels %d"):format(done, vox)
end
