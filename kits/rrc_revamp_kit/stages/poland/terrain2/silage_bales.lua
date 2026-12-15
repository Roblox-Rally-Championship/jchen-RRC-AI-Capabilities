-- Polish Hay Bale -> white silage-wrapped round bale with red tape at both shoulders (one mesh per bale, matched to
-- each old bale's Union position/orientation). Old parts stay as invisible hitboxes. Removes earlier straw RoundBales.
return function(meshAsset, colorId, normalId)
	local pol = workspace.RRC_Polish
	-- undo previous M.bales pass: delete straw bales, make every old bale visible again
	local old = pol:FindFirstChild("Bales") if old then old:Destroy() end
	for _, q in ipairs(workspace:GetDescendants()) do
		if q:IsA("BasePart") and q:GetAttribute("RRC_T") ~= nil and not q:IsDescendantOf(pol) then
			local m = q:FindFirstAncestorWhichIsA("Model")
			if m and m.Name:lower():find("bale") then q.Transparency = q:GetAttribute("RRC_T") q.CastShadow = true
				for _, k in ipairs(q:GetChildren()) do if k:IsA("Decal") or k:IsA("Texture") then k.Transparency = 0 end end end
		end
	end
	local root = game:GetObjects("rbxassetid://" .. meshAsset)[1]
	local tmpl = root:IsA("MeshPart") and root or root:FindFirstChildWhichIsA("MeshPart", true)
	local sa = Instance.new("SurfaceAppearance") sa.ColorMap = "rbxassetid://" .. colorId sa.NormalMap = "rbxassetid://" .. normalId
	sa.RoughnessMap = "rbxassetid://85902672635125" sa.Parent = tmpl
	tmpl.Anchored = true tmpl.CanCollide = false tmpl.CanQuery = false tmpl.CanTouch = false tmpl.Material = Enum.Material.Plastic
	tmpl.Color = Color3.new(1, 1, 1) tmpl.Name = "SilageBale"
	local base = tmpl.Size   -- mesh is 7.26 x 4.73 x 7.26 (axis = local Y)
	local out = Instance.new("Folder") out.Name = "Bales"
	local rng = Random.new(5)
	local n, models = 0, 0
	for _, d in ipairs(workspace:GetDescendants()) do
		if d:IsA("Model") and d.Name:lower():find("bale") and not d:IsDescendantOf(pol) and not (d.Parent and d.Parent:IsA("Model") and d.Parent.Name:lower():find("bale")) then
			local body = d:FindFirstChildWhichIsA("UnionOperation", true)
			if body and d.Name == "Polish Hay Bale" then
				local s = body.Size
				local axisLen = math.min(s.X, s.Y, s.Z) local dia = math.max(s.X, s.Y, s.Z)
				local cf = body.CFrame
				local axis = (s.X == axisLen) and cf.RightVector or ((s.Y == axisLen) and cf.UpVector or cf.LookVector)
				local any = math.abs(axis.Y) < 0.9 and Vector3.yAxis or Vector3.xAxis
				local xv = axis:Cross(any).Unit local zv = xv:Cross(axis).Unit
				local b = tmpl:Clone()
				b.Size = Vector3.new(base.X * dia / base.X, axisLen + 0.15, base.Z * dia / base.Z) * Vector3.new(1.03, 1, 1.03)
				b.CFrame = CFrame.fromMatrix(cf.Position, xv, axis, zv) * CFrame.Angles(0, rng:NextNumber(0, 6.28), 0)
				b.Parent = out n += 1
				for _, q in ipairs(d:GetDescendants()) do if q:IsA("BasePart") then
					if q:GetAttribute("RRC_T") == nil then q:SetAttribute("RRC_T", q.Transparency) end q.Transparency = 1 q.CastShadow = false end end
				models += 1
			end
		end
	end
	out.Parent = pol
	return ("silage bales %d (from %d Polish Hay Bale models)"):format(n, models)
end
