-- RRC_Revamp: one Studio module for revamping an existing RRC map (merges RRC_Revamp_v7, NE_Revamp and RRC_Systems).
--   overlay  (test stages, production maps): the original triangle parts stay where they are, still collide, and are only
--            made invisible; a textured mesh copy is laid exactly over them, plus fill terrain, far hills, road-end extensions
--   convert  (New England): the map becomes a mesh map; hitboxes are regenerated from it (road = the original road triangles)
-- Then: old scenery to ServerStorage, card vegetation with ONE trunk cylinder per tree, lighting, people, bales, fences,
-- buildings, the optimised PaceNote Path with speed zones, generated pace notes (only where the map has none) and timing.
-- Signs are never replaced: every location has its own sign types and the old map already has them.
--
-- Load:  local M = loadstring(game:GetService("HttpService"):GetAsync("http://127.0.0.1:8765/kit/RRC_Revamp.lua", true))()
-- Run:   print(M.dump("<map>"))                       -- writes stages/<map>/tris.txt + extra.txt on the PC
--        (on the PC: python run.py <map> all --tag t1, upload stages/<map>/<map>_t1.glb as a Model to group 5642821)
--        M.go("<map>", <terrain asset id>, "t1")      -- runs every step in a background thread; poll M.status()
local M = {}
M.VERSION = "rrc-revamp-kit-1"
M.BASE = "http://127.0.0.1:8765/kit/"
M.RRC = "http://127.0.0.1:8765/rrc/"     -- old rrc_stages folder (Preprod Init payload)
local AS = game:GetService("AssetService")
local SS = game:GetService("ServerStorage")
local MS = game:GetService("MaterialService")
local Http = game:GetService("HttpService")
local CHS = game:GetService("ChangeHistoryService")
local W = Color3.new(1, 1, 1)
local function C(r, g, b) return Color3.fromRGB(r, g, b) end

-- ================================================================ maps (keep in step with rrk/maps.py)
local MAPS = {
	argentina = {mode = "overlay", look = "argentina", publish = "save", old = { move = {"Vegetation"}, inside = { MiscTerrain = {"Mountains"} } }},
	finland = {mode = "overlay", look = "finland", publish = "save", splits = 8, old = { move = {"Trees", "BUSHES", "Vegetation", "MiscTerrain"} }},
	-- Finland SS5 Kaskisentie (production: save only). Fictional; Central Finland lake country. The old mesh trees sat in nine folders
	-- all named CrashHitboxRRA plus two named Folder; they are renamed OldTrees_<n> before the backup (2026-12-10).
	kaskisentie = {mode = "overlay", look = "kaskisentie", publish = "save", splits = 8, old = { move = {"OldTrees_1", "OldTrees_2", "OldTrees_3", "OldTrees_4", "OldTrees_5", "OldTrees_6", "OldTrees_7", "OldTrees_8", "OldTrees_9", "OldTrees_10", "BigTrees2"} }},
	kenya = {mode = "overlay", look = "kenya", publish = "save", old = { move = {"Trees"}, treesIn = {"Folder"} }},
	turkey = {mode = "overlay", look = "turkey", publish = "save", old = { move = {"Vegetation"}, treesIn = {"Props"} }},
	deutschland = {mode = "overlay", look = "deutschland", publish = "save", loop = true, old = { move = {"Vegetation", "MiscTerrain", "HardGrass", "treeSample", "GreenGrass"} }},
	montecarlo = {mode = "overlay", look = "montecarlo", publish = "save", extraHide = {"Roads"}, old = { move = {"Forest", "Forest2", "TestForest"} }},
	poland = {mode = "overlay", look = "poland", publish = "save", old = { move = {"Vegetation", "MiscTerrain"} }},
	wales = {mode = "overlay", look = "wales", publish = "save", second = true, old = { move = {"Forest", "Tree"} }},
	panzerplatte = {mode = "overlay", look = "deutschland", publish = "save", old = { move = {} }},   -- production: save only
	-- Rally Poland SS2 / SS3 (production, save only): own terrain from stages/poland/terrain2, kit adds road mesh + systems
	baranowo = {mode = "overlay", look = "poland", publish = "save", splits = 10, old = { move = {} }},
	lejno = {mode = "overlay", look = "poland", publish = "save", splits = 8, old = { move = {} }},
	-- production: save only. Fictional stage set in the farmland south of Baumholder; new road sections generated (gen_* in stages/mosel)
	mosel = {mode = "overlay", look = "mosel", publish = "save", old = { move = {"GeneratedTrees", "Vegetation", "MiscTerrain", "Hill", "Rock"} }},
	-- production: save only. Old cattails ("sausage plant", the owner's stand-in for the tall paja tussocks) are replaced 1:1 by M.cattails
	elcondor = {mode = "overlay", look = "elcondor", publish = "save", old = { move = {"Cattails", "Grass", "Forest", "TestForest"}, unnamed = {"GreenGrass", "YellowGrass", "Cattail"} }},
	-- production: save only. Fictional stage, look = Córdoba rally hills (Calamuchita / Traslasierra), owner 2026-12-06
	paso = {mode = "overlay", look = "paso", publish = "save", splits = 8, old = { move = {"GeneratedTrees", "Grass"} }},
	-- Kenya SS1 Simba's Trail (production: save only). Old acacias in Trees/Tree + loose Tree/Tree2 models; roadside rock unions stay (hazards)
	simba = {mode = "overlay", look = "simba", publish = "save", splits = 14, old = { move = {"Trees", "Tree", "Tree2"} }},
	ne_shakedown = {mode = "convert", look = "autumn", light = "sunny", publish = "publish", keepPath = true, old = { move = {} }},
	ne_ss1 = {mode = "convert", look = "autumn", light = "hancock", publish = "publish", old = { move = {} }},
	ne_ss2 = {mode = "convert", look = "autumn", light = "overcast", publish = "publish", old = { move = {"Grass", "Tree", "Flower Bush Grass", "Pine1", "Pine2", "Pine3", "Pine4", "Pine5"} }},
	ne_ss3 = {mode = "convert", look = "autumn", light = "golden", publish = "publish", old = { move = {"Vegetation", "Flower Bush Grass", "Tree", "Grass", "Decid Tree 6", "Noob", "Pine1", "Pine2", "Pine5"} }},
	ne_ss5 = {mode = "convert", look = "summer", light = "summer", publish = "publish", water = "yard", old = { move = {"Vegetation", "Trees", "Bushes"} }},
	ne_ss6 = {mode = "convert", look = "summer", light = "summer", publish = "publish", old = { move = {"Tree", "Oak Tree", "Mall Bush", "Flower Bush Grass", "Grass", "Realistic Tree", "DecalForest", "Noob"} }},
}
M.MAPS = MAPS
local function mapcfg(key) local c = MAPS[key] assert(c, "unknown map " .. tostring(key) .. " (add it to MAPS here and in rrk/maps.py)") return c end

-- ================================================================ assets (all owned by group 5642821)
local TEX = {  -- colour, normal, roughness (photo scans; Poly Haven CC0 unless noted)
	withered = {86650581876839, 139279338439128}, dryrocks = {77201381433045, 136242932733323}, rocky = {133311086161039, 101727529297070},
	aerialrock = {124425343479605, 121262119713443}, snow = {79020886456110, 120489625274719}, rockface = {79440462960970, 93780274453132},
	laterite = {81579872696545, 81986914457187},
	grass = {89217039789495, 130307227109377, 140416569777284}, forest = {122597103541513, 102472955783346, 91589313165966},
	mudleaves = {103686281601243, 105524925578306, 80388282019204}, asphalt = {118916147293943, 92294502518387, 72388095045603},
	asphaltold = {108585905922322, 125200362452852, 123653511586307}, asphaltworn = {78838182493187, 124307591195293, 91753780789551},
	concrete = {76474529822544, 112708577253491, 126497057536334}, stonewall = {113816173973574, 123817160964118, 113845540140734},
	nefloor = {70516216911677, 75980437990896},
	canopy = {136732131283219, 94947537875581, 94347523660239},
	plcobble = {85810218289606, 140289607609884},   -- Poly Haven cobblestone_05 (granite setts, Polish village streets)
	plcrack = {81191166514929, 85608137294038},     -- Poly Haven asphalt_02 (cracked village asphalt)   -- DOP20 orthophoto forest canopy (Panzerplatte RRC_Polish.Canopy)
}
local BASEMAT = { withered = "LeafyGrass", dryrocks = "Ground", rocky = "Ground", aerialrock = "Rock", snow = "Snow", rockface = "Rock", laterite = "Ground",
	grass = "Grass", forest = "LeafyGrass", mudleaves = "Mud", asphalt = "Asphalt", asphaltold = "Asphalt", asphaltworn = "Asphalt", concrete = "Concrete", stonewall = "Cobblestone", nefloor = "LeafyGrass", canopy = "LeafyGrass", plcobble = "Cobblestone", plcrack = "Asphalt" }
local ROAD = { rut = 97735888941512, rut_tan = 136097602052120, rut_n = 107188178389346, plain = 85395261291980, plain_tan = 120623573691511, plain_n = 80825820764800 }
local CANOPY = {95963640173973, 116477456485287, 113246657462368, 91199147693405}
local CARDMESH = "rbxassetid://133803184069167"
local MATTE = 85902672635125
-- card kinds: name, width/height, min height, max height, image
local K = {
	pine_a = {"ScotsPineA", 0.5, 58, 84, 89675315683443}, pine_b = {"ScotsPineB", 0.5, 56, 80, 72145845816082}, hbirch = {"Birch", 0.51, 46, 66, 106535051685417},
	hspruce = {"SpruceF", 0.5, 50, 74, 110377608724349}, hbush = {"Bush", 1.0, 9, 16, 138232101456713},
	maple = {"Maple", 0.8, 50, 74, 109513476849895}, birch = {"BirchG", 0.545, 54, 78, 121244086038778}, oak = {"Oak", 0.853, 48, 70, 112879467960191}, beech = {"Beech", 0.8, 46, 66, 117650665616184},
	wpine = {"Pine", 0.5, 80, 112, 75689563523182}, spruce = {"Spruce", 0.417, 68, 98, 122317402919341}, fir = {"FirYoung", 0.625, 26, 44, 130445067551221}, snag = {"Snag", 0.6, 34, 52, 110493006474296},
	bush = {"BushGreen", 2, 7, 11, 133177321982796}, bush_dry = {"BushDry", 2, 6, 10, 112549357233760}, fern = {"Fern", 2.67, 3.2, 4.8, 122402589429163},
	grass_strip = {"GrassStrip", 3.1, 3.0, 4.4, 106494425904645}, grass_tall = {"GrassTall", 1.82, 4.2, 5.8, 100459453771061},
	grass_dry = {"GrassDry", 2.4, 3.0, 4.4, 102057259079133}, grass_tall_dry = {"GrassTallDry", 1.8, 4.2, 6.2, 110913682582859},
	straw_strip = {"StrawStrip", 3.0, 3.2, 4.6, 81719380760706}, straw_tuft = {"StrawTuft", 1.33, 4.4, 6.6, 101504055122511},
	acacia_a = {"AcaciaA", 0.938, 34, 52, 88579461683966}, acacia_b = {"AcaciaB", 1.128, 30, 46, 117089128737287}, acacia_dry = {"AcaciaDry", 0.788, 28, 44, 82818595613303},
	-- New England autumn cards (the photo-tree impostors in ServerStorage.RRC_AutumnTreeLib are placed by their own script)
	maple_red = {"MapleRed", 0.8, 52, 78, 111034489195657}, maple_orange = {"MapleOrange", 0.8, 50, 76, 124037315561704}, maple_gold = {"MapleGold", 0.8, 52, 80, 94786512224466},
	birch_yellow = {"BirchYellow", 0.545, 58, 82, 109746818744045}, oak_russet = {"OakRusset", 0.853, 50, 70, 135852214723459},
	ne_pine = {"WhitePine", 0.5, 88, 118, 75689563523182}, ne_spruce = {"Spruce", 0.417, 72, 100, 122317402919341}, ne_fir = {"FirYoung", 0.625, 28, 46, 130445067551221},
	bush_autumn = {"BushAutumn", 2, 7, 11, 112549357233760}, goldenrod = {"Goldenrod", 2.67, 3.6, 5.4, 101312015733115},
	-- El Condor (Sierras Grandes de Cordoba): paja tussock grass, molle shrubs low down, tabaquillo (Polylepis) groves in the rocky part
	paja = {"Paja", 1.33, 3.6, 6.2, 101504055122511}, paja_big = {"PajaBig", 1.33, 5.6, 8.2, 101504055122511},
	molle = {"Molle", 1.3, 14, 22, 133177321982796}, tabaquillo = {"Tabaquillo", 1.15, 14, 23, 133177321982796},
	-- Central Finland (2026-12-10): rendered in Blender from stages/fitrees/fitrees.py after the owner asked for real research.
	-- Scots pine: bare grey lower trunk turning orange, crown only at the top. Norway spruce: dark, dense, drooping. Silver birch:
	-- white trunk, black marks, loose light crown. Brush: birch/alder/willow saplings at the road edge (Street View Ouninpohjantie).
	fi_pine_a = {"ScotsPine", 0.374, 66, 82, 115822047517708}, fi_pine_b = {"ScotsPine", 0.44, 70, 86, 108411112856687}, fi_pine_c = {"ScotsPine", 0.411, 56, 70, 71376669960834},
	fi_spruce_a = {"NorwaySpruce", 0.406, 60, 78, 119116225173264}, fi_spruce_b = {"NorwaySpruce", 0.345, 68, 88, 85974852708573}, fi_spruce_young = {"SpruceYoung", 0.426, 16, 30, 95007186792807},
	fi_birch_a = {"SilverBirch", 0.428, 46, 62, 85352823011315}, fi_birch_b = {"SilverBirch", 0.54, 40, 54, 130490191083108},
	fi_brush_a = {"RoadsideBrush", 0.814, 10, 16, 121350584726894}, fi_brush_b = {"RoadsideBrush", 1.134, 8, 13, 94378037074358},
}
-- no trunk for these (drive-through)
local NOTRUNK = { bush = true, hbush = true, bush_dry = true, bush_autumn = true, fern = true, goldenrod = true, grass_strip = true, grass_tall = true,
	grass_dry = true, grass_tall_dry = true, straw_strip = true, straw_tuft = true, paja = true, paja_big = true, fi_brush_a = true, fi_brush_b = true }

-- ================================================================ looks
-- overlay ground: per original material key ("G_<Material>_<hex>") -> {texture, tint, studs}; "*" is the default; fill/far for new terrain.
-- veg: trees = {{kind, weight, tint?}}, per = studs^2 of ground per tree at density 1, open = share of ground left open,
--      patch = {th, trees} a second tree mix where math.noise > th (conifer stands), under / verge likewise, farPer for hills.
local LOOKS = {
	-- El Condor, Rally Argentina (Traslasierra / Pampa de Achala, about 2,000 m): a dry grassy valley first, then granite
	-- "lunar" rock. Autumn (April-May) colours: straw-gold tussocks, grey granite, brown gravel road. Photo-checked 2026-12-05.
	elcondor = { road = {rut = ROAD.rut_tan, plain = ROAD.plain_tan, tint = C(200, 178, 152)},
		ground = { ["*"] = {"dryrocks", C(206, 198, 186)}, ["G_Grass_7f8e64"] = {"withered", C(178, 170, 132)}, ["G_Slate_6c584b"] = {"dryrocks", C(206, 198, 186)},
			-- texture variants in large patches (build: ground_variants), so the rock does not repeat like a blanket
			-- arid Cordoba (teammate: the aerialrock scan read as mossy): dryrocks scan everywhere; same scan in every patch (other scans read as triangle patches); only tile size, UV rotation and a light tint change
			["G_Slate_69665c#a"] = {"dryrocks", C(206, 198, 186)}, ["G_Slate_69665c#b"] = {"dryrocks", C(198, 188, 174)},
			["G_Slate_69665c#c"] = {"dryrocks", C(206, 198, 186)}, ["G_Slate_69665c#d"] = {"dryrocks", C(212, 204, 194)},
			["G_Grass_7f8e64#a"] = {"withered", C(178, 170, 132)}, ["G_Grass_7f8e64#b"] = {"withered", C(172, 166, 130)} },
		-- steep faces use the same scan as the ground next to them: a lone steep triangle in another texture reads as a triangle
		steep = { ["*"] = {"dryrocks", C(206, 198, 186)}, ["G_Grass_7f8e64"] = {"withered", C(178, 170, 132)}, ["G_Slate_6c584b"] = {"dryrocks", C(206, 198, 186)},
			-- texture variants in large patches (build: ground_variants), so the rock does not repeat like a blanket
			-- arid Cordoba (teammate: the aerialrock scan read as mossy): dryrocks scan everywhere; same scan in every patch (other scans read as triangle patches); only tile size, UV rotation and a light tint change
			["G_Slate_69665c#a"] = {"dryrocks", C(206, 198, 186)}, ["G_Slate_69665c#b"] = {"dryrocks", C(198, 188, 174)},
			["G_Slate_69665c#c"] = {"dryrocks", C(206, 198, 186)}, ["G_Slate_69665c#d"] = {"dryrocks", C(212, 204, 194)},
			["G_Grass_7f8e64#a"] = {"withered", C(178, 170, 132)}, ["G_Grass_7f8e64#b"] = {"withered", C(172, 166, 130)} },
		fill = {"dryrocks", C(204, 196, 184)}, far = {"dryrocks", C(196, 190, 182)}, light = "sierra",
		fillAt = function(p) if p.X > 600 or p.Z > -5000 then return {"withered", C(168, 160, 124)} end end,
		veg = { trees = {{"molle", 4, C(112, 124, 86)}, {"tabaquillo", 1, C(128, 122, 92)}}, per = 16000, open = 0.55,
			patch = {th = 0.3, trees = {{"tabaquillo", 5, C(128, 122, 92)}, {"molle", 1, C(112, 124, 86)}}},
			under = {{"paja", 7, C(226, 208, 160)}, {"straw_strip", 2, C(214, 198, 156)}, {"paja_big", 1, C(220, 200, 150)}}, underPer = 240,
			verge = {{"straw_strip", 3, C(214, 198, 156)}, {"paja", 3, C(226, 208, 160)}}, vergePer = 110, farPer = 1e9,
			underMul = { ["G_Slate_69665c"] = 0.45, ["G_Slate_6c584b"] = 0.45 }, treeMul = { ["G_Slate_69665c"] = 0.6 },
			boulderMul = { ["G_Grass_7f8e64"] = 0.35 },
			boulders = {per = 1500, smin = 0.5, smax = 3.4, spec = {"dryrocks", C(206, 196, 182)}} } },
	-- road tint: pale beige-grey sandy gravel (Street View Ouninpohjantie, Aug 2022; Rally Finland photos)
	finland = { road = {rut = ROAD.rut_tan, plain = ROAD.plain_tan, tint = C(214, 204, 188)}, dens = 0.5,
		ground = { ["*"] = {"forest", C(176, 196, 150)},
			["G_Grass_7f8e64#a"] = {"forest", C(176, 196, 150)}, ["G_Grass_7f8e64#b"] = {"forest", C(170, 190, 144)},
			["G_Grass_7f8e64#c"] = {"forest", C(180, 198, 154)}, ["G_Grass_7f8e64#d"] = {"forest", C(172, 192, 148)},
			-- grey Slate faces of the old maps are road cuttings and rock ribs: Finnish granite (rock-face scan), 2026-12-10
			["G_Slate_a1a5a2"] = {"aerialrock", C(196, 196, 190)}, ["G_Slate_a3a2a5"] = {"aerialrock", C(196, 196, 190)} },
		steep = { ["*"] = {"forest", C(176, 196, 150)}, ["G_Slate_a1a5a2"] = {"aerialrock", C(196, 196, 190)}, ["G_Slate_a3a2a5"] = {"aerialrock", C(196, 196, 190)} },
		fill = {"forest", C(170, 190, 146)}, far = {"forest", C(96, 124, 88)}, light = "nordic",
		-- mix from Finnish forest statistics (southern Finland: pine ~45 %, spruce ~40 %, birch ~15 %); spruce-dominated stands in patches;
		-- birch/alder brush and young spruce underneath and at the road edge (Street View Ouninpohjantie, Aug 2022). No fir: not native.
		veg = { trees = {{"fi_pine_a", 15}, {"fi_pine_b", 15}, {"fi_pine_c", 15}, {"fi_spruce_a", 20}, {"fi_spruce_b", 20}, {"fi_birch_a", 9}, {"fi_birch_b", 6}}, per = 520, open = 0.22,
			patch = {th = 0.25, trees = {{"fi_spruce_a", 5}, {"fi_spruce_b", 5}, {"fi_birch_a", 1}, {"fi_pine_b", 1}}},
			under = {{"fi_spruce_young", 3}, {"fi_brush_a", 3}, {"fi_brush_b", 2}, {"fern", 2}, {"grass_tall", 1}}, underPer = 700,
			verge = {{"grass_strip", 5}, {"grass_tall", 3}, {"fi_brush_a", 1.2}, {"fi_brush_b", 1}, {"fern", 1}}, vergePer = 95, farPer = 1500 } },
	kenya = { road = {rut = ROAD.rut_tan, plain = ROAD.plain_tan, tint = C(226, 164, 120)},
		ground = { ["*"] = {"withered", C(226, 206, 150)} }, fill = {"withered", C(220, 200, 146)}, far = {"withered", C(198, 184, 140)}, light = "savannah",
		veg = { trees = {{"acacia_a", 4}, {"acacia_b", 4}, {"acacia_dry", 1.5}, {"bush", 2, C(160, 130, 86)}}, per = 4200, open = 0.45,
			under = {{"straw_tuft", 6}, {"straw_strip", 3}, {"bush", 0.6, C(160, 130, 86)}}, underPer = 360,
			verge = {{"straw_strip", 3}, {"straw_tuft", 3}}, vergePer = 110, farPer = 9000 } },
	-- Kenya SS1 Simba's Trail (fictional, Safari Rally / Naivasha, Great Rift Valley; photo-checked 2026-12-10): pale ochre
	-- fesh-fesh gravel, golden dry grass with green tinges, umbrella / whistling-thorn acacias in loose groves, dark volcanic boulders.
	simba = { road = {rut = ROAD.rut_tan, plain = ROAD.plain_tan, tint = C(222, 176, 136)},
		ground = { ["*"] = {"withered", C(226, 206, 150)},
			["G_Grass_7a725a#a"] = {"withered", C(226, 206, 150)}, ["G_Grass_7a725a#b"] = {"withered", C(224, 205, 149)},
			["G_Grass_7a725a#c"] = {"withered", C(224, 205, 149)}, ["G_Grass_7a725a#d"] = {"withered", C(224, 205, 149)} },
		fill = {"withered", C(224, 205, 149)}, far = {"withered", C(206, 192, 144)}, light = "savannah",
		veg = { trees = {{"acacia_a", 4}, {"acacia_b", 4}, {"acacia_dry", 1.5}, {"bush", 2, C(160, 130, 86)}}, per = 5200, open = 0.5,
			patch = {th = 0.35, trees = {{"acacia_b", 4}, {"acacia_a", 2}, {"bush", 3, C(150, 128, 84)}}},
			under = {{"straw_tuft", 6}, {"straw_strip", 3}, {"grass_tall_dry", 2}, {"bush", 0.6, C(160, 130, 86)}}, underPer = 1100,
			verge = {{"straw_strip", 3}, {"straw_tuft", 3}, {"grass_dry", 1}}, vergePer = 120, farPer = 14000,
			boulders = {per = 9000, smin = 0.5, smax = 2.6, spec = {"rockface", C(120, 108, 100)}} } },
	turkey = { road = {rut = ROAD.rut_tan, plain = ROAD.plain_tan, tint = C(232, 214, 190)},
		ground = { ["*"] = {"dryrocks", C(226, 200, 170)} }, steep = { ["*"] = {"rockface", C(230, 214, 194)} }, fill = {"dryrocks", C(220, 196, 168)}, far = {"aerialrock", C(206, 190, 164), 240}, light = "aegean",
		veg = { trees = {{"pine_a", 4, C(196, 214, 160)}, {"pine_b", 4, C(196, 214, 160)}, {"wpine", 1, C(190, 208, 156)}, {"oak", 1.5, C(170, 184, 140)}}, per = 900, open = 0.3,
			under = {{"bush", 4, C(150, 150, 100)}, {"bush", 2, C(170, 140, 96)}, {"straw_tuft", 3}}, underPer = 620,
			verge = {{"straw_strip", 3}, {"straw_tuft", 2}, {"bush", 0.5, C(160, 140, 96)}}, vergePer = 150, farPer = 2400,
			boulders = {per = 16000, smin = 0.5, smax = 2.2, spec = {"rockface", C(226, 212, 194), 36}} } },
	deutschland = { road = {rut = ROAD.rut, plain = ROAD.plain, tint = C(200, 196, 190)},
		tarmac = { ["*"] = {"asphaltworn", W}, Slate = {"concrete", C(214, 210, 200)}, Brick = {"asphaltold", C(206, 200, 194)}, Concrete = {"asphaltworn", W} },
		ground = { ["*"] = {"grass", C(170, 200, 130)}, ["G_Grass_27462d"] = {"grass", C(150, 186, 118)}, ["G_Grass_bc9b5d"] = {"withered", C(204, 198, 152)}, ["G_Grass_7f8e64"] = {"grass", C(176, 198, 136)} },
		fill = {"grass", C(166, 196, 128)}, far = {"grass", C(120, 150, 100)}, openKeys = { ["G_Grass_bc9b5d"] = true, ["G_Grass_7f8e64"] = true }, light = "saar",
		veg = { trees = {{"oak", 4}, {"beech", 3}, {"maple", 3}, {"birch", 1}, {"hspruce", 1}}, per = 1100, open = 0.55,
			under = {{"bush", 4}, {"hbush", 2}, {"grass_tall", 3}}, underPer = 900, verge = {{"grass_strip", 5}, {"grass_tall", 3}}, vergePer = 100, farPer = 2600,
			crop = {key = "G_Grass_bc9b5d", kinds = {{"straw_tuft", 1, C(255, 232, 150)}}, per = 70} } },
	-- Mosel Mütze (fictional, set in the farmland south of Baumholder, August): strip fields of wheat, stubble, maize and
	-- ploughed soil, meadows, beech/oak/spruce woods, narrow tarmac farm lanes, gravel field tracks
	mosel = { road = {rut = ROAD.rut, plain = ROAD.plain, tint = C(204, 198, 188)},
		tarmac = { ["*"] = {"asphaltold", C(206, 200, 194)} },   -- asphaltworn has one long crack that lines up into an endless line on straight roads
		ground = { ["*"] = {"grass", C(170, 200, 130)}, ["G_Grass_7f8e64"] = {"grass", C(170, 200, 130)}, ["G_Grass_e3c2a8"] = {"withered", C(228, 210, 150)},
			["G_Pebble_6c584b"] = {"mudleaves", C(172, 150, 128)},
			["G_meadow#0"] = {"grass", C(170, 200, 130)}, ["G_meadow#1"] = {"grass", C(164, 196, 124)},
			["G_pasture#0"] = {"grass", C(184, 202, 132)}, ["G_pasture#1"] = {"grass", C(178, 198, 128)},
			["G_village#0"] = {"grass", C(160, 196, 124)}, ["G_village#1"] = {"grass", C(156, 190, 120)},
			["G_wheat#0"] = {"withered", C(238, 222, 162)}, ["G_wheat#1"] = {"withered", C(232, 216, 156)},
			["G_stubble#0"] = {"withered", C(240, 234, 206)}, ["G_stubble#1"] = {"withered", C(234, 228, 200)},
			["G_maize#0"] = {"grass", C(128, 164, 92)}, ["G_maize#1"] = {"grass", C(122, 158, 88)},
			["G_plough#0"] = {"mudleaves", C(176, 144, 118)}, ["G_plough#1"] = {"mudleaves", C(168, 138, 112)},
			["G_forest#0"] = {"forest", C(160, 178, 128)}, ["G_forest#1"] = {"forest", C(154, 172, 124)},
			["G_canopy#0"] = {"canopy", C(226, 238, 222)}, ["G_canopy#1"] = {"canopy", C(220, 234, 216)} },
		fill = {"grass", C(170, 200, 130)}, far = {"grass", C(150, 180, 115)}, light = "saar",
		veg = { trees = {{"beech", 4}, {"oak", 3}, {"maple", 2}, {"birch", 1}, {"hspruce", 2}, {"spruce", 1}}, per = 1100, open = 0.55,
			under = {{"bush", 4}, {"grass_tall", 3}}, underPer = 900, verge = {{"grass_strip", 5}, {"grass_tall", 3}}, vergePer = 100, farPer = 2600 } },
	montecarlo = { road = {rut = ROAD.rut, plain = ROAD.plain, tint = C(200, 200, 204)},
		tarmac = { ["*"] = {"asphaltworn", C(168, 170, 178)}, Ice = {"snow", C(206, 222, 240)} },
		steep = { ["*"] = {"rockface", C(190, 190, 196)}, ["G_Brick_a3a2a5"] = {"stonewall", C(200, 200, 200)} },
		ground = { ["*"] = {"snow", C(240, 244, 250)}, ["G_Slate_9fa1ac"] = {"rockface", C(190, 190, 196)}, ["G_Brick_a3a2a5"] = {"stonewall", C(200, 200, 200)},
			["G_Grass_d3be96"] = {"withered", C(204, 198, 180)}, ["G_Grass_b9c4b1"] = {"snow", C(230, 236, 240)}, ["G_Grass_e2d89c"] = {"withered", C(204, 198, 180)}, ["G_Grass_7c5c46"] = {"mudleaves", C(190, 180, 170)} },
		fill = {"snow", C(236, 240, 248)}, far = {"aerialrock", C(214, 218, 226), 260}, light = "alpine",
		veg = { trees = {{"wpine", 3, C(190, 204, 204)}, {"spruce", 4, C(186, 200, 204)}, {"fir", 3, C(196, 210, 214)}, {"snag", 1.5}, {"pine_a", 1, C(190, 204, 200)}}, per = 900, open = 0.35,
			under = {{"fir", 2, C(200, 214, 218)}, {"bush", 2, C(150, 140, 130)}}, underPer = 2600, verge = {{"straw_strip", 1, C(226, 222, 212)}}, vergePer = 900, farPer = 2600 } },
	poland = { road = {rut = ROAD.rut_tan, plain = ROAD.plain_tan, tint = C(226, 204, 168)},
		tarmac = { Slate = {"plcrack", C(196, 194, 190)}, Concrete = {"asphalt", W}, Cobblestone = {"plcobble", C(214, 210, 204)}, ["*"] = {"asphaltworn", W} },
		ground = { ["*"] = {"grass", C(178, 204, 134)} }, fill = {"grass", C(172, 198, 130)}, far = {"grass", C(124, 152, 100)}, light = "mazury",
		veg = { trees = {{"hbirch", 4}, {"birch", 3}, {"pine_a", 3}, {"pine_b", 2}, {"oak", 2}, {"hspruce", 1}}, per = 1500, open = 0.6,
			under = {{"grass_tall", 6}, {"hbush", 2}, {"bush", 2}}, underPer = 520, verge = {{"grass_strip", 4}, {"grass_tall", 4}}, vergePer = 90, farPer = 3200 } },
	wales = { road = {rut = ROAD.rut, plain = ROAD.plain, tint = C(170, 162, 154)}, dens = 0.5, tarmac = { ["*"] = {"asphaltold", C(196, 196, 200)} },
		ground = { ["*"] = {"forest", C(150, 172, 126)} }, fill = {"forest", C(146, 168, 122)}, far = {"forest", C(88, 110, 86)}, light = "wales",
		veg = { trees = {{"spruce", 6}, {"hspruce", 4}, {"fir", 3}, {"wpine", 1}, {"snag", 0.6}, {"hbirch", 0.6}}, per = 430, open = 0.28,
			under = {{"fern", 5, C(190, 170, 110)}, {"straw_tuft", 3, C(206, 206, 150)}, {"bush", 1}}, underPer = 520,
			verge = {{"grass_strip", 4, C(190, 200, 150)}, {"fern", 2, C(190, 170, 110)}, {"straw_tuft", 2, C(206, 206, 150)}}, vergePer = 95, farPer = 1300 } },
	-- New England (convert maps): weights are the old NE_Revamp tree() odds
	autumn = { road = {rut = ROAD.rut, plain = ROAD.plain, tint = W}, ground = C(190, 164, 118), far = "canopy", farCol = W, light = "sunny",
		veg = { trees = {{"maple_red", 8}, {"maple_orange", 34}, {"maple_gold", 10}, {"birch_yellow", 12}, {"oak_russet", 14}, {"beech", 6}, {"ne_pine", 6}, {"ne_spruce", 5}, {"ne_fir", 3}, {"snag", 2}},
			patch = {th = 0.22, trees = {{"ne_spruce", 38}, {"ne_pine", 30}, {"ne_fir", 14}, {"birch_yellow", 10}, {"maple_gold", 8}}}, per = 620, open = -1,
			under = {{"bush_autumn", 45}, {"bush", 25}, {"fern", 17, C(150, 128, 84)}, {"goldenrod", 13, C(150, 128, 84)}}, underPer = 900,
			verge = {{"grass_strip", 55, C(150, 128, 84)}, {"goldenrod", 33, C(150, 128, 84)}, {"fern", 12, C(150, 128, 84)}}, vergePer = 95, farPer = 1500 } },
	summer = { road = {rut = ROAD.rut_tan, plain = ROAD.plain_tan, tint = W}, ground = C(186, 206, 146), far = "floor", farCol = C(96, 128, 84), light = "summer",
		veg = { trees = {{"maple", 30}, {"birch", 18}, {"oak", 16}, {"beech", 12}, {"ne_pine", 10}, {"ne_spruce", 8}, {"ne_fir", 4}, {"snag", 2}},
			patch = {th = 0.22, trees = {{"ne_spruce", 38}, {"ne_pine", 30}, {"ne_fir", 14}, {"birch", 10}, {"maple", 8}}}, per = 620, open = -1,
			under = {{"bush_autumn", 5}, {"bush", 65}, {"fern", 17}, {"grass_tall", 13}}, underPer = 900,
			verge = {{"grass_strip", 55}, {"grass_tall", 25}, {"fern", 12}, {"goldenrod", 8}}, vergePer = 95, farPer = 1500 } },
}
-- Argentina Test Stage (2026-12-05): the owner wants it to be the rocky mountain area of El Condor, so it takes El Condor's
-- arid look as it is (dryrocks patches, paja, molle, tabaquillo, granite boulders), without El Condor's position-based fill.
do local t = {} for k, v in pairs(LOOKS.elcondor) do if k ~= "fillAt" then t[k] = v end end LOOKS.argentina = t end
-- Paso de los Andes (fictional, owner 2026-12-06: Cordoba rally hills, Calamuchita / Traslasierra sierras, late April).
-- Lower and greener than El Condor: gold-green grass slopes, grey granite outcrops, scattered dark molle / espinillo
-- (Vachellia caven) woods, paja tussocks, red-brown rutted gravel. Same ground keys as El Condor (same original builder).
do
	local G1, G2 = C(178, 192, 122), C(170, 188, 116)     -- green Calamuchita pasture, a touch of autumn gold (photo-checked 2026-12-06)
	local R1, R2, R3 = C(204, 194, 180), C(196, 184, 168), C(210, 202, 190)  -- granite, warm
	local g = { ["*"] = {"dryrocks", R1}, ["G_Grass_7f8e64"] = {"grass", G1}, ["G_Slate_6c584b"] = {"dryrocks", R1},
		["G_Slate_69665c#a"] = {"dryrocks", R1}, ["G_Slate_69665c#b"] = {"dryrocks", R2}, ["G_Slate_69665c#c"] = {"dryrocks", R1}, ["G_Slate_69665c#d"] = {"dryrocks", R3},
		["G_Grass_7f8e64#a"] = {"grass", G1}, ["G_Grass_7f8e64#b"] = {"grass", G2} }
	LOOKS.paso = { road = {rut = ROAD.rut_tan, plain = ROAD.plain_tan, tint = C(214, 176, 148)}, ground = g, steep = g,
		-- fill matches the old ground it joins (rock), so the old edge does not show as a hard line (owner 2026-12-06)
		fill = {"dryrocks", C(204, 194, 180)}, far = {"dryrocks", C(192, 184, 172)}, light = "sierra",
		-- owner 2026-12-06: the end of the stage (route 28.5 km to finish, z < -5150) is the grassy part; route 27-28.5 km mixes.
		-- Fill there turns from gold to green pasture so the rocky -> grassy change reads in the backdrop too.
		fillAt = function(p)
			if p.X < 900 and p.Z < -5150 then return {"grass", C(170, 186, 116)} end
		end,
		veg = { trees = {{"molle", 6, C(98, 116, 76)}, {"tabaquillo", 1, C(124, 120, 88)}}, per = 6500, open = 0.42,
			patch = {th = 0.25, trees = {{"molle", 4, C(92, 110, 72)}, {"tabaquillo", 1, C(118, 116, 84)}}},
			under = {{"paja", 6, C(214, 204, 150)}, {"straw_strip", 2, C(204, 196, 148)}, {"bush", 2, C(120, 124, 84)}, {"paja_big", 1, C(210, 198, 146)}}, underPer = 260,
			verge = {{"straw_strip", 3, C(204, 196, 148)}, {"paja", 3, C(214, 204, 150)}}, vergePer = 110, farPer = 9000,
			underMul = { ["G_Slate_69665c"] = 0.5, ["G_Slate_6c584b"] = 0.5, ["G_Grass_7f8e64"] = 1.3 }, treeMul = { ["G_Slate_69665c"] = 0.55, ["G_Grass_7f8e64"] = 1.8 },
			boulderMul = { ["G_Grass_7f8e64"] = 0.15 },
			-- green pasture: tall green grass and yellow tussock tufts on the grass ground only
			crop = {key = "G_Grass_7f8e64", kinds = {{"grass_tall", 3, C(150, 176, 100)}, {"grass_strip", 3, C(162, 184, 108)}, {"straw_tuft", 1, C(214, 206, 140)}}, per = 85},
			boulders = {per = 1800, smin = 0.5, smax = 3.2, spec = {"dryrocks", C(204, 194, 180)}} } }
end
-- Finland SS5 Kaskisentie: Central Finland summer forest road (same look as Ouninpohja: Scots pine, spruce, birch, tan gravel)
do local t = {} for k, v in pairs(LOOKS.finland) do t[k] = v end t.dens = 0.55 LOOKS.kaskisentie = t end
M.LOOKS = LOOKS

-- ================================================================ helpers
local function root()
	local r = workspace:FindFirstChild("RRC_Polish")
	if not r then r = Instance.new("Folder") r.Name = "RRC_Polish" r.Parent = workspace end
	return r
end
local function fresh(parent, name)
	local o = parent:FindFirstChild(name) if o then o:Destroy() end
	local f = Instance.new("Folder") f.Name = name f.Parent = parent return f
end
local function backupFolder(name)
	local b = SS:FindFirstChild("RRC_Revamp_Backup")
	if not b then b = Instance.new("Folder") b.Name = "RRC_Revamp_Backup" b.Parent = SS end
	local f = b:FindFirstChild(name)
	if not f then f = Instance.new("Folder") f.Name = name f.Parent = b end
	return f
end
local function get(url)
	local last
	for _ = 1, 5 do local ok, res = pcall(function() return Http:GetAsync(url, true) end) if ok then return res end last = res task.wait(1.5) end
	error(last)
end
local function post(url, body) return Http:PostAsync(url, body, Enum.HttpContentType.TextPlain) end
local function json(path) return Http:JSONDecode(get(M.BASE .. path)) end
local function editable(p)
	local last
	for _ = 1, 4 do local ok, em = pcall(function() return AS:CreateEditableMeshAsync(p.MeshContent) end) if ok and em then return em end last = em task.wait(2) end
	error(last)
end
local function meshScale(p) local ms = p.MeshSize return Vector3.new(ms.X > 1e-4 and p.Size.X / ms.X or 1, ms.Y > 1e-4 and p.Size.Y / ms.Y or 1, ms.Z > 1e-4 and p.Size.Z / ms.Z or 1) end
-- an original stage triangle (wedge) that is not part of a model or of the kit's own folders
local WEDGE_MAX = { overlay = 2.01, convert = 1.01 }
local function isTri(d, pol, mode)
	return d:IsA("WedgePart") and d.Size.X <= WEDGE_MAX[mode or "overlay"] and not d:FindFirstAncestorOfClass("Model") and not (pol and d:IsDescendantOf(pol))
end
local function origTris(mode)
	local pol = workspace:FindFirstChild("RRC_Polish") local out = {}
	for _, d in ipairs(workspace:GetDescendants()) do if isTri(d, pol, mode) and math.abs(d.Position.Y) < 5000 then out[#out + 1] = d end end
	return out
end
local function paint(d, spec)
	-- SurfaceAppearance, not a MaterialVariant: only a SurfaceAppearance follows the mesh's own (box-mapped) UVs.
	local t = TEX[spec[1]]
	d.Material = Enum.Material[BASEMAT[spec[1]]] d.MaterialVariant = "" d.Color = W
	local sa = d:FindFirstChildOfClass("SurfaceAppearance")
	if not sa then sa = Instance.new("SurfaceAppearance") sa.Parent = d end
	sa.ColorMap = "rbxassetid://" .. t[1] sa.NormalMap = "rbxassetid://" .. t[2] sa.RoughnessMap = "rbxassetid://" .. (t[3] or MATTE)
	sa.Color = spec[2] or W
end
local function roadSA(d, colorMap, normalMap, tint)
	d.Material = Enum.Material.Pebble d.MaterialVariant = "" d.Color = W
	local sa = d:FindFirstChildOfClass("SurfaceAppearance") if not sa then sa = Instance.new("SurfaceAppearance") sa.Parent = d end
	sa.ColorMap = "rbxassetid://" .. colorMap sa.NormalMap = "rbxassetid://" .. normalMap sa.RoughnessMap = "rbxassetid://" .. MATTE sa.Color = tint or W
end
local function neVariants()
	local function mv(name, c, n, r, m, spt)
		local v = MS:FindFirstChild(name, true)
		if not v then v = Instance.new("MaterialVariant") v.Name = name v.BaseMaterial = Enum.Material.LeafyGrass v.Parent = MS end
		v.ColorMap = "rbxassetid://" .. c v.NormalMap = "rbxassetid://" .. n
		v.RoughnessMap = r and ("rbxassetid://" .. r) or "" v.MetalnessMap = m and ("rbxassetid://" .. m) or "" v.StudsPerTile = spt
	end
	mv("NE_ForestFloor", TEX.nefloor[1], TEX.nefloor[2], nil, nil, 40)
	mv("NE_ForestCanopy", CANOPY[1], CANOPY[2], CANOPY[3], CANOPY[4], 260)
end

-- ================================================================ 1. dump (both modes write the same text format)
-- tris.txt: "<Material>_<hex>_<top folder> x1 y1 z1 x2 y2 z2 x3 y3 z3" per wedge;  extra.txt: timing bricks, notes, bales, cones, signs
function M.dump(key, extraFolders)
	local cfg = mapcfg(key)
	extraFolders = extraFolders or cfg.extraHide or {}
	local url = M.BASE .. "stages/" .. key .. "/"
	local function f(v) return string.format("%.3f", v) end
	local lines, n, first = {}, 0, true
	for _, d in ipairs(origTris(cfg.mode)) do
		local cf, s = d.CFrame, d.Size local rv = cf.RightVector
		local off = rv * ((rv.Y >= 0 and 1 or -1) * s.X / 2)
		local a = cf:PointToWorldSpace(Vector3.new(0, -s.Y / 2, -s.Z / 2)) + off
		local b = cf:PointToWorldSpace(Vector3.new(0, -s.Y / 2, s.Z / 2)) + off
		local c = cf:PointToWorldSpace(Vector3.new(0, s.Y / 2, s.Z / 2)) + off
		local top = d while top.Parent ~= workspace do top = top.Parent end
		lines[#lines + 1] = table.concat({d.Material.Name .. "_" .. d.Color:ToHex() .. "_" .. top.Name:gsub("%s", ""), f(a.X), f(a.Y), f(a.Z), f(b.X), f(b.Y), f(b.Z), f(c.X), f(c.Y), f(c.Z)}, " ")
		n += 1
		if #lines >= 3000 then post(url .. "tris.txt" .. (first and "" or "?append=1"), table.concat(lines, "\n") .. "\n") first = false lines = {} task.wait() end
	end
	for _, fname in ipairs(extraFolders) do   -- road made of block parts (Monte Carlo "Roads"): their top faces as two triangles
		local fo = workspace:FindFirstChild(fname)
		for _, d in ipairs(fo and fo:GetDescendants() or {}) do
			if d:IsA("Part") and d.Shape == Enum.PartType.Block and d.CanCollide and not d:FindFirstAncestorOfClass("Model") then
				local cf, s = d.CFrame, d.Size
				local axes = {cf.RightVector, cf.UpVector, cf.LookVector} local sz = {s.X, s.Y, s.Z} local bi, bv = 1, 0
				for i = 1, 3 do if math.abs(axes[i].Y) > bv then bv = math.abs(axes[i].Y) bi = i end end
				if bv > 0.5 then
					local up = axes[bi] * (axes[bi].Y > 0 and 1 or -1) local u = axes[bi % 3 + 1] local v = axes[(bi + 1) % 3 + 1]
					local hu, hv = sz[bi % 3 + 1] / 2, sz[(bi + 1) % 3 + 1] / 2
					local c0 = cf.Position + up * sz[bi] / 2
					local q = {c0 - u * hu - v * hv, c0 + u * hu - v * hv, c0 + u * hu + v * hv, c0 - u * hu + v * hv}
					local k = d.Material.Name .. "_" .. d.Color:ToHex() .. "_" .. fname:gsub("%s", "") .. "Part"
					for _, t in ipairs({{1, 2, 3}, {1, 3, 4}}) do
						local a, b, c = q[t[1]], q[t[2]], q[t[3]]
						lines[#lines + 1] = table.concat({k, f(a.X), f(a.Y), f(a.Z), f(b.X), f(b.Y), f(b.Z), f(c.X), f(c.Y), f(c.Z)}, " ") n += 1
					end
				end
			end
		end
	end
	post(url .. "tris.txt" .. (first and "" or "?append=1"), table.concat(lines, "\n") .. "\n")
	local aux = {}
	local function rect(p) local cf, s = p.CFrame, p.Size local t = {}
		for _, q in ipairs({{-1, -1}, {1, -1}, {1, 1}, {-1, 1}}) do local w = cf:PointToWorldSpace(Vector3.new(q[1] * s.X / 2, 0, q[2] * s.Z / 2)) t[#t + 1] = f(w.X) .. "," .. f(w.Z) end
		return table.concat(t, " ") end
	for _, ts in ipairs(workspace:GetChildren()) do if ts.Name == "Wes_Timing_System_3" then
		for _, p in ipairs(ts:GetChildren()) do if p:IsA("BasePart") then aux[#aux + 1] = "T " .. p.Name .. " " .. f(p.Position.X) .. " " .. f(p.Position.Y) .. " " .. f(p.Position.Z) .. " | " .. rect(p) .. " | " .. f(p.Size.X) .. "," .. f(p.Size.Y) .. "," .. f(p.Size.Z) end end end end
	local pn = workspace:FindFirstChild("Pace Note System")
	if pn then for _, p in ipairs(pn:GetChildren()) do if p:IsA("BasePart") then aux[#aux + 1] = "N " .. p.Name .. " " .. f(p.Position.X) .. " " .. f(p.Position.Y) .. " " .. f(p.Position.Z) end end end
	local pol = workspace:FindFirstChild("RRC_Polish")
	for _, d in ipairs(workspace:GetDescendants()) do
		if (d:IsA("Model") or d:IsA("BasePart")) and not (pol and d:IsDescendantOf(pol)) then
			local nm = d.Name:lower()
			local kind = (nm:find("bale") or nm:find("bail")) and "B" or (nm:find("cone") or nm == "tape" or nm:find("chicane")) and "O" or (nm:find("arrow") or nm:find("sign")) and "A" or (nm:find("split") or nm:find("finish") or nm:find("countdown")) and "S" or (d:IsA("SpawnLocation") and "P") or nil
			if kind and not (d.Parent and d.Parent:IsA("Model") and d.Parent.Name:lower() == nm) and not (pn and d:IsDescendantOf(pn)) then
				local ok, cf, sz = pcall(function() if d:IsA("Model") then return d:GetBoundingBox() else return d.CFrame, d.Size end end)
				if ok and cf then aux[#aux + 1] = kind .. " " .. d.Name:gsub("%s", "_") .. " " .. f(cf.Position.X) .. " " .. f(cf.Position.Y) .. " " .. f(cf.Position.Z) .. " | " .. f(sz.X) .. "," .. f(sz.Y) .. "," .. f(sz.Z) .. " | " .. f(cf.LookVector.X) .. "," .. f(cf.LookVector.Z) end
			end
		end
	end
	post(url .. "extra.txt", table.concat(aux, "\n") .. "\n")
	return key .. " (" .. cfg.mode .. ") tris=" .. n .. " extra=" .. #aux
end

-- ================================================================ 2. terrain import
function M.paintLayer(d, L, layer, okey, cfg)
	if cfg.mode == "convert" then
		if layer == "RoadCol" or layer == "RoadColT" then d.Transparency = 1
		elseif layer == "RoadTarmac" then d.Material = Enum.Material.Asphalt d.Color = C(74, 74, 78)
		elseif layer == "Water" then
			if cfg.water == "yard" then roadSA(d, L.road.plain, ROAD.plain_n, C(200, 200, 204))
			else d.Material = Enum.Material.SmoothPlastic d.Color = C(46, 72, 84) d.Reflectance = 0.35 end
		elseif layer == "Road" then roadSA(d, L.road.rut, ROAD.rut_n, L.road.tint)
		elseif layer == "RoadPlain" then roadSA(d, L.road.plain, ROAD.plain_n, L.road.tint)
		elseif layer == "FarHills" then d.Material = Enum.Material.LeafyGrass d.MaterialVariant = L.far == "canopy" and "NE_ForestCanopy" or "NE_ForestFloor" d.Color = L.farCol
		else d.Material = Enum.Material.LeafyGrass d.MaterialVariant = "NE_ForestFloor" d.Color = L.ground end
		return
	end
	if layer == "Road" or layer == "RoadPlain" or layer == "ExtRoad" then
		local rut = layer ~= "RoadPlain"
		roadSA(d, rut and L.road.rut or L.road.plain, rut and ROAD.rut_n or ROAD.plain_n, L.road.tint)
	elseif layer == "Tarmac" or layer == "ExtTarmac" then
		local tm = L.tarmac or { ["*"] = {"asphaltworn", W} } local matName = okey and okey:match("^R_(%a+)_") or "*"
		paint(d, tm[matName] or tm["*"])
	elseif layer == "PatchP" or layer == "ShellP" then roadSA(d, L.road.plain, ROAD.plain_n, L.road.tint)   -- hole patches inside the road (seam/patch build)
	elseif layer == "SkirtG" or layer == "PatchG" or layer == "ShellG" then paint(d, L.ground["G_Grass_7f8e64"] or L.ground["*"])
	elseif layer == "SkirtR" or layer == "PatchR" or layer == "ShellR" then paint(d, L.ground["*"])
	elseif layer == "Ground" then paint(d, L.ground[okey] or L.ground["*"])
	elseif layer == "Steep" then paint(d, (L.steep and (L.steep[okey] or L.steep["*"])) or L.ground[okey] or L.ground["*"])
	elseif layer == "FarHills" then paint(d, (L.fillAt and L.fillAt(d.Position)) or (okey and L.ground[okey]) or L.far)
	else paint(d, (L.fillAt and L.fillAt(d.Position)) or (okey and L.ground[okey]) or L.fill) end   -- FillNear, FillMid, FillFar
end
function M.repaint(key)
	local cfg = mapcfg(key) local L = LOOKS[cfg.look] local n = 0
	if cfg.mode == "convert" then neVariants() end
	for _, d in ipairs(root().MapMeshes:GetDescendants()) do
		if d:IsA("MeshPart") then M.paintLayer(d, L, d:GetAttribute("Layer") or d.Parent.Name, d:GetAttribute("Key"), cfg) n += 1 end
	end
	return "repainted " .. n
end
function M.place(key, assetId, tag)
	local cfg = mapcfg(key) local L = LOOKS[cfg.look] assert(L, "no look " .. tostring(cfg.look))
	local mt = json("stages/" .. key .. "/meta_" .. (tag or "t1") .. ".json")
	if cfg.mode == "convert" then neVariants() end
	local imp = workspace:FindFirstChild("RRC_Terrain_Import") or workspace:FindFirstChild("NE_Terrain_Import")
	if not imp and assetId then
		local m = game:GetService("InsertService"):LoadAsset(assetId) m.Name = "RRC_Terrain_Import" m.Parent = workspace imp = m
	end
	assert(imp, "no terrain import")
	local mk = {}
	for _, d in ipairs(imp:GetDescendants()) do if d:IsA("MeshPart") and d.Name:sub(1, 6) == "Marker" then mk[d.Name:sub(1, 7)] = d.Position end end
	assert(mk.MarkerA and mk.MarkerB and mk.MarkerC, "markers missing")
	-- the importer moves, rotates and may scale the model; solve it back from the three markers
	local o = mk.MarkerA local x = (mk.MarkerB - o).Unit local z = (mk.MarkerC - o).Unit local y = z:Cross(x)
	local scale = (mk.MarkerB - o).Magnitude / 500
	local Minv = CFrame.fromMatrix(o, x, y, z):Inverse()
	local r = root() local mm = fresh(r, "MapMeshes") local folders = {}
	local function folder(n) if not folders[n] then local f = Instance.new("Folder") f.Name = n f.Parent = mm folders[n] = f end return folders[n] end
	local n = 0
	for _, d in ipairs(imp:GetDescendants()) do
		if d:IsA("MeshPart") and d.Name:sub(1, 6) ~= "Marker" then
			local layer, idx = d.Name:match("^(%a+)(%d*)_")
			if layer then
				local cf = Minv * d.CFrame
				d.Anchored = true d.CanCollide = false d.CanTouch = false d.CanQuery = false d.CastShadow = false
				d.Size = d.Size / scale d.CFrame = CFrame.new(cf.Position / scale) * cf.Rotation d.Color = W
				local okey = (idx ~= "" and mt.keys) and mt.keys[idx] or nil
				d:SetAttribute("Key", okey) d:SetAttribute("Layer", layer)
				if layer:sub(1, 7) == "Boulder" then
					d.Position = Vector3.new(0, -500, 0) d.Name = layer
					local kit = SS:FindFirstChild("RRC_Kit") if not kit then kit = Instance.new("Folder") kit.Name = "RRC_Kit" kit.Parent = SS end
					local old = kit:FindFirstChild(layer) if old then old:Destroy() end
					d.Parent = kit
				else
					M.paintLayer(d, L, layer, okey, cfg) d.Parent = folder(layer) n += 1
				end
			end
		end
	end
	imp:Destroy()
	r:SetAttribute("Stage", key) r:SetAttribute("Mode", cfg.mode) r:SetAttribute("Revamp", M.VERSION) r:SetAttribute("TerrainTag", tag or "t1")
	return ("terrain parts=%d scale=%.4f mode=%s"):format(n, scale, cfg.mode)
end

-- ================================================================ 3. surface: hide (overlay) / hitboxes / checks
function M.hide(key, show)
	local cfg = mapcfg(key) local n, m = 0, 0
	local function set(d)
		if show then local t = d:GetAttribute("RRC_T") if t ~= nil then d.Transparency = t d:SetAttribute("RRC_T", nil) end
		elseif d:GetAttribute("RRC_T") == nil then d:SetAttribute("RRC_T", d.Transparency) d.Transparency = 1 end
	end
	for _, d in ipairs(origTris("overlay")) do set(d) n += 1 if n % 2000 == 0 then task.wait() end end
	for _, fname in ipairs(cfg.extraHide or {}) do
		local fo = workspace:FindFirstChild(fname)
		for _, d in ipairs(fo and fo:GetDescendants() or {}) do
			if d:IsA("Part") and not d:FindFirstAncestorOfClass("Model") then set(d) m += 1 elseif d:IsA("Texture") or d:IsA("Decal") then set(d) end
		end
	end
	return ("original triangles %s: %d (+%d extra road parts)"):format(show and "shown" or "hidden", n, m)
end
-- overlay: collision only for NEW ground (fill near the stage, road extensions). convert: every layer from the new mesh,
-- the road from RoadCol (the original road triangles, so the road keeps its collision count and its exact shape).
function M.hitboxes(key)
	local cfg = mapcfg(key) local r = root() local HB = fresh(r, "Hitboxes") local T = 0.5 local total = 0
	local function wedge(a, d, c, mat, col, parent)
		local z = d - a local y = c - d local lz, ly = z.Magnitude, y.Magnitude
		if lz < 0.05 or ly < 0.05 then return end
		z = z / lz y = y / ly local x = y:Cross(z)
		local w = Instance.new("WedgePart")
		w.Name = "TrianglePart" w.Anchored = true w.Size = Vector3.new(T, ly, lz)
		w.CFrame = CFrame.fromMatrix((a + c) / 2 + x * ((x.Y > 0 and -1 or 1) * T / 2), x, y, z)
		w.Material = mat w.Color = col w.Transparency = 1 w.CastShadow = false
		w.TopSurface = Enum.SurfaceType.Smooth w.BottomSurface = Enum.SurfaceType.Smooth
		w.Parent = parent total += 1
	end
	local plan
	if cfg.mode == "overlay" then
		plan = { {"ExtRoad", "ExtRoad", Enum.Material.Pebble}, {"ExtTarmac", "ExtTarmac", Enum.Material.Concrete}, {"FillNear", "FillNear", Enum.Material.Grass} }
	else
		local rc = r.MapMeshes:FindFirstChild("RoadCol")
		plan = (rc and #rc:GetChildren() > 0) and { {"RoadCol", "Road", Enum.Material.Pebble}, {"RoadColT", "Road", Enum.Material.Asphalt}, {"Ground", "Ground", Enum.Material.Grass}, {"Water", "Water", Enum.Material.Slate} }
			or { {"Road", "Road", Enum.Material.Pebble}, {"RoadPlain", "Road", Enum.Material.Pebble}, {"Ground", "Ground", Enum.Material.Grass} }
	end
	for _, pl in ipairs(plan) do
		local src = r.MapMeshes:FindFirstChild(pl[1])
		local lf = HB:FindFirstChild(pl[2]) if not lf then lf = Instance.new("Folder") lf.Name = pl[2] lf.Parent = HB end
		local col = pl[3] == Enum.Material.Grass and C(62, 81, 61) or C(124, 92, 70)
		for _, p in ipairs(src and src:GetChildren() or {}) do
			local em = editable(p) local sc = meshScale(p) local cf = p.CFrame
			local cont = Instance.new("Folder") cont.Name = p.Name
			for _, fc in ipairs(em:GetFaces()) do
				local vs = em:GetFaceVertices(fc) local P = {}
				for i = 1, 3 do P[i] = cf:PointToWorldSpace(em:GetPosition(vs[i]) * sc) end
				local l = {(P[2] - P[3]).Magnitude, (P[3] - P[1]).Magnitude, (P[1] - P[2]).Magnitude}
				local k = 1 if l[2] > l[k] then k = 2 end if l[3] > l[k] then k = 3 end
				local Cc = P[k] local A = P[k % 3 + 1] local B = P[(k + 1) % 3 + 1]
				local ab = B - A local D = A + ab * ((Cc - A):Dot(ab) / ab:Dot(ab))
				wedge(A, D, Cc, pl[3], col, cont) wedge(B, D, Cc, pl[3], col, cont)
			end
			em:Destroy() cont.Parent = lf task.wait()
		end
	end
	return cfg.mode .. " hitbox wedges=" .. total
end
local function hbParams()
	local p = RaycastParams.new() p.FilterType = Enum.RaycastFilterType.Include
	local hb = root():FindFirstChild("Hitboxes")
	if hb then p.FilterDescendantsInstances = {hb} else   -- maps with their own terrain (Poland): original triangles + terrain collision
		local l = {} for _, n in ipairs({"TriangleTerrain", "Section 2"}) do local f = workspace:FindFirstChild(n) if f then l[#l + 1] = f end end
		local t = root():FindFirstChild("Terrain") if t and t:FindFirstChild("Collision") then l[#l + 1] = t.Collision end
		p.FilterDescendantsInstances = l end
	return p
end
local function groundFn()
	local hb = hbParams()
	return function(x, z) local r = workspace:Raycast(Vector3.new(x, 1500, z), Vector3.new(0, -3000, 0), hb) if r then local mt = r.Instance.Material
			if mt == Enum.Material.Slate then return nil end
			return r.Position, (mt == Enum.Material.Pebble or mt == Enum.Material.Asphalt or mt == Enum.Material.Concrete) end end
end
-- the parts a car drives on: original road triangles (overlay) or the road hitboxes (convert), plus road extensions
local function roadParts(key)
	local cfg = mapcfg(key) local r = root() local roads = {}
	local hb = r:FindFirstChild("Hitboxes")
	if cfg.mode == "convert" then if hb and hb:FindFirstChild("Road") then roads[#roads + 1] = hb.Road end
	else
		local mt = json("stages/" .. key .. "/meta_" .. (r:GetAttribute("TerrainTag") or "t1") .. ".json")
		local roadKeys = {} for _, k in pairs(mt.keys or {}) do local m, h = k:match("^R_(%a+)_(%x+)") if m then roadKeys[m .. "_" .. h] = true end end
		for _, d in ipairs(origTris("overlay")) do if roadKeys[d.Material.Name .. "_" .. d.Color:ToHex()] then roads[#roads + 1] = d end end
		for _, fname in ipairs(cfg.extraHide or {}) do local fo = workspace:FindFirstChild(fname) if fo then roads[#roads + 1] = fo end end
	end
	if hb then for _, n in ipairs({"ExtRoad", "ExtTarmac"}) do local f = hb:FindFirstChild(n) if f then roads[#roads + 1] = f end end end
	return roads
end
-- overlay check: the original triangles still collide and are hidden; no overlay mesh collides or answers rays
function M.check(key)
	local olds = origTris("overlay") local r = root()
	local hidden, coll = 0, 0
	for _, d in ipairs(olds) do if d.Transparency >= 1 then hidden += 1 end if d.CanCollide then coll += 1 end end
	local pm = 0 for _, d in ipairs(r.MapMeshes:GetDescendants()) do if d:IsA("MeshPart") and (d.CanCollide or d.CanQuery) then pm += 1 end end
	return ("original triangles %d (hidden %d, still colliding %d); overlay meshes colliding or answering rays: %d"):format(#olds, hidden, coll, pm)
end
-- convert check: new hitboxes against the original triangles at 1,500 random spots (before the originals are backed up)
function M.compare()
	local olds = origTris("convert") local hb = hbParams()
	if #olds == 0 then return "no original triangles left to compare against" end
	local po = RaycastParams.new() po.FilterType = Enum.RaycastFilterType.Include po.FilterDescendantsInstances = olds
	local rng = Random.new(5) local rd, gd, miss = {}, {}, 0
	local function isRoad(d) local m = d.Material return not (m == Enum.Material.Grass or m == Enum.Material.LeafyGrass or m == Enum.Material.Slate) end
	for _ = 1, 1500 do
		local w = olds[rng:NextInteger(1, #olds)] local p = w.Position
		local o = Vector3.new(p.X + rng:NextNumber(-2, 2), 1500, p.Z + rng:NextNumber(-2, 2))
		local a = workspace:Raycast(o, Vector3.new(0, -3000, 0), po) local b = workspace:Raycast(o, Vector3.new(0, -3000, 0), hb)
		if a and not b then miss += 1 elseif a and b then table.insert(isRoad(a.Instance) and rd or gd, math.abs(b.Position.Y - a.Position.Y)) end
	end
	local function st(t) if #t == 0 then return "n=0" end table.sort(t) local s = 0 for _, v in ipairs(t) do s += v end
		return ("n=%d mean=%.2f p95=%.2f max=%.2f"):format(#t, s / #t, t[math.ceil(#t * 0.95)], t[#t]) end
	return "road " .. st(rd) .. " | ground " .. st(gd) .. " | missNew=" .. miss
end

-- ================================================================ 4. backup of the old scenery
local SKIP = {Wes_Timing_System_3 = true, Cutscenes = true, CameraSystem = true, Nodes = true, NodeFolder = true, ["Pace Note System"] = true, RRC_Polish = true, Camera = true, Terrain = true, Baseplate = true}
function M.backup(key)
	local cfg = mapcfg(key) local old = cfg.old or {} local os = backupFolder("OldScenery") local k = 0
	local function take(c, tag) c:SetAttribute("OrigParent", tag) c.Parent = os k += 1 if k % 200 == 0 then task.wait() end end
	local out = {}
	if cfg.mode == "convert" then
		-- props stay, re-seated on the new ground; the original triangles go to the backup (they are no longer the hitboxes)
		local olds = origTris("convert") local hb = hbParams() local r = root()
		local po = RaycastParams.new() po.FilterType = Enum.RaycastFilterType.Include po.FilterDescendantsInstances = olds
		local sc = {} for _, n in ipairs(old.move or {}) do sc[n] = true end
		local spots = fresh(r, "SpectatorSpots") local acc = {}
		for _, d in ipairs(olds) do local pn = d.Parent.Name:lower()
			if pn:find("jump") or pn:find("crest") then local a = acc[d.Parent] or {Vector3.zero, 0} acc[d.Parent] = a a[1] += d.Position a[2] += 1 end end
		for _, a in pairs(acc) do local v = Instance.new("Vector3Value") v.Name = "Jump" v.Value = a[1] / a[2] v.Parent = spots end
		local moved = 0
		local function snap(m)
			local piv
			if m:IsA("Model") then local ok, cf = pcall(function() return m:GetBoundingBox() end) if ok then piv = cf.Position end
			elseif m:IsA("BasePart") then piv = m.Position end
			if not piv then return end
			local o = Vector3.new(piv.X, 1500, piv.Z)
			local a = workspace:Raycast(o, Vector3.new(0, -3000, 0), po) local b = workspace:Raycast(o, Vector3.new(0, -3000, 0), hb)
			if a and b then local dlt = b.Position.Y - a.Position.Y
				if math.abs(dlt) > 0.15 then if m:IsA("Model") then m:PivotTo(m:GetPivot() + Vector3.new(0, dlt, 0)) else m.Position += Vector3.new(0, dlt, 0) end moved += 1 end end
		end
		local function walk(parent, depth)
			for _, c in ipairs(parent:GetChildren()) do
				if not SKIP[c.Name] and not sc[c.Name] and not c:IsA("SpawnLocation") then
					if c:IsA("Folder") then if depth < 4 then walk(c, depth + 1) end
					elseif c:IsA("Model") or (c:IsA("BasePart") and not isTri(c, r, "convert")) then snap(c) end
				end
			end
		end
		walk(workspace, 0)
		local tri = backupFolder("OldTriangles") local n = 0
		for _, d in ipairs(olds) do d:SetAttribute("OrigParent", d.Parent:GetFullName()) d.Parent = tri n += 1 if n % 1500 == 0 then task.wait() end end
		out[#out + 1] = ("props re-seated=%d, original triangles backed up=%d, jump spots=%d"):format(moved, n, #spots:GetChildren())
	end
	for _, n in ipairs(old.move or {}) do for _, c in ipairs(workspace:GetChildren()) do if c.Name == n and not c:IsA("Terrain") then take(c, "Workspace") end end end
	for parentName, names in pairs(old.inside or {}) do
		local p = workspace:FindFirstChild(parentName)
		for _, n in ipairs(names) do local c = p and p:FindFirstChild(n) if c then take(c, "Workspace." .. parentName) end end
	end
	for _, nm in ipairs(old.unnamed or {}) do   -- loose old plants inside workspace folders that are just called "Folder"
		for _, f in ipairs(workspace:GetChildren()) do
			if f:IsA("Folder") and f.Name == "Folder" then for _, c in ipairs(f:GetChildren()) do if c.Name == nm then take(c, "Workspace.Folder") end end end
		end
	end
	for _, fn in ipairs(old.treesIn or {}) do
		for _, f in ipairs(workspace:GetChildren()) do
			if f.Name == fn then for _, c in ipairs(f:GetChildren()) do if c:IsA("Model") and c.Name:lower():find("tree") then take(c, "Workspace." .. fn) end end end
		end
	end
	out[#out + 1] = "old scenery moved to ServerStorage.RRC_Revamp_Backup.OldScenery: " .. k
	return table.concat(out, "; ")
end

-- ================================================================ 5. vegetation + ONE trunk cylinder per tree
-- Owner rule (2026-12-05): exactly one cylinder per tree. Upright, from 2 studs below the ground to 16 above it,
-- diameter = tree height x 0.025 (1.2..3.2), only within TRUNK_REACH studs of the road, invisible, no queries / touches / shadow.
M.TRUNK_REACH = 110
local function trunkFolder()
	local VG = root():FindFirstChild("Vegetation") or Instance.new("Folder")
	VG.Name = "Vegetation" VG.Parent = root()
	local f = VG:FindFirstChild("TreeHitboxes") if not f then f = Instance.new("Folder") f.Name = "TreeHitboxes" f.Parent = VG end
	return f
end
local function makeTrunk(pos, h, parent)
	local d = math.clamp(h * 0.025, 1.2, 3.2)
	local c = Instance.new("Part") c.Name = "TrunkHitbox" c.Shape = Enum.PartType.Cylinder c.Size = Vector3.new(18, d, d)
	c.CFrame = CFrame.new(pos + Vector3.new(0, 7, 0)) * CFrame.Angles(0, 0, math.pi / 2)
	c.Anchored = true c.CanCollide = true c.CanQuery = false c.CanTouch = false c.CastShadow = false c.Massless = true c.Locked = true c.Transparency = 1
	c.Material = Enum.Material.Wood c.Parent = parent
	return c
end
local function nearRoadFn(key)
	local op = OverlapParams.new() op.FilterType = Enum.RaycastFilterType.Include op.FilterDescendantsInstances = roadParts(key) op.MaxParts = 1
	local rp = RaycastParams.new() rp.FilterType = Enum.RaycastFilterType.Include rp.FilterDescendantsInstances = op.FilterDescendantsInstances
	return function(pos, rad) return #workspace:GetPartBoundsInRadius(pos, rad, op) > 0 end, rp
end
-- rebuild the trunk cylinders for every tree already in RRC_Polish.Vegetation (photo trees, cards), to the one rule
local SMALL = { Bush = true, BushGreen = true, BushDry = true, BushAutumn = true, Fern = true, Goldenrod = true, GrassStrip = true, GrassTall = true,
	GrassDry = true, GrassTallDry = true, StrawStrip = true, StrawTuft = true, Paja = true, PajaBig = true }
function M.trunks(key)
	local r = root() local VG = r:FindFirstChild("Vegetation") assert(VG, "no RRC_Polish.Vegetation")
	local old = 0
	for _, f in ipairs({VG:FindFirstChild("TreeHitboxes"), r:FindFirstChild("Hitboxes") and r.Hitboxes:FindFirstChild("Trees")}) do if f then old += #f:GetChildren() f:Destroy() end end
	local nearRoad, rp = nearRoadFn(key)
	-- "on the road" by rays straight down (part bounding boxes of long road wedges would cover the verge)
	local function onRoadRay(pos, rad)
		for _, o in ipairs({Vector3.zero, Vector3.new(rad, 0, 0), Vector3.new(-rad, 0, 0), Vector3.new(0, 0, rad), Vector3.new(0, 0, -rad)}) do
			if workspace:Raycast(pos + o + Vector3.new(0, 60, 0), Vector3.new(0, -120, 0), rp) then return true end end
		return false
	end
	local TF = trunkFolder() local seen, n, skipped = {}, 0, 0
	for _, fname in ipairs({"Trees", "Undergrowth"}) do
		local f = VG:FindFirstChild(fname)
		for _, d in ipairs(f and f:GetDescendants() or {}) do
			if d:IsA("BasePart") and not SMALL[d.Name] and d.Size.Y >= 16 then
				local h = d.Size.Y local base = d.Position - Vector3.new(0, h * 0.47, 0)
				if d:GetAttribute("NEA") then   -- photo-tree impostor: pivot is the mesh centre; find the ground under it
					local g = workspace:Raycast(d.Position + Vector3.new(0, 20, 0), Vector3.new(0, -(h + 60), 0), hbParams())
					base = g and g.Position or (d.Position - Vector3.new(0, h * 0.5, 0))
				end
				local kx = math.floor(base.X + 0.5) .. ":" .. math.floor(base.Z + 0.5)
				if not seen[kx] then seen[kx] = true
					if nearRoad(base, M.TRUNK_REACH) and not onRoadRay(base, math.clamp(h * 0.0125, 0.6, 1.6) + 0.6) then makeTrunk(base, h, TF) n += 1 else skipped += 1 end
				end
				if (n + skipped) % 2000 == 0 then task.wait() end
			end
		end
	end
	return ("trunk cylinders=%d (old trunk parts removed=%d, trees beyond %d studs or on the road=%d)"):format(n, old, M.TRUNK_REACH, skipped)
end
local cardT
local function card()
	if cardT then return cardT end
	local p = AS:CreateMeshPartAsync(Content.fromUri(CARDMESH))
	p.Anchored = true p.CanCollide = false p.CanTouch = false p.CanQuery = false p.CastShadow = false
	cardT = p return p
end
local function pick(rng, list)
	local tot = 0 for _, e in ipairs(list) do tot += e[2] end
	local q = rng:NextNumber() * tot
	for _, e in ipairs(list) do q -= e[2] if q <= 0 then return e end end
	return list[#list]
end
function M.scatter(key, dens)
	local cfg = mapcfg(key) local L = LOOKS[cfg.look] local Vg = L.veg local r = root()
	dens = dens or L.dens or 1
	local VG = fresh(r, "Vegetation")
	local F = {} for _, n in ipairs({"Trees", "Undergrowth", "RoadsideGrass", "HillTrees", "Crop", "Boulders"}) do F[n] = fresh(VG, n) end
	local TF = trunkFolder()
	local hbOld = r:FindFirstChild("Hitboxes") and r.Hitboxes:FindFirstChild("Trees") if hbOld then hbOld:Destroy() end
	local rng = Random.new(20261119) local count, trunks, nb = 0, 0, 0 local tmpl = card()
	local nearRoad, rp = nearRoadFn(key)
	local function onRoad(pos, rad)
		if workspace:Raycast(pos + Vector3.new(0, 60, 0), Vector3.new(0, -120, 0), rp) then return true end
		if rad then for _, o in ipairs({Vector3.new(rad, 0, 0), Vector3.new(-rad, 0, 0), Vector3.new(0, 0, rad), Vector3.new(0, 0, -rad)}) do
			if workspace:Raycast(pos + o + Vector3.new(0, 60, 0), Vector3.new(0, -120, 0), rp) then return true end end end
		return false
	end
	local function place(e, pos, folder, mul, nrm, solid)
		local k = K[e[1]] local h = rng:NextNumber(k[3], k[4]) * (mul or 1) local w = h * k[2]
		local p = tmpl:Clone() p.Name = k[1] p.Size = Vector3.new(w, h, w)
		local a = rng:NextNumber(0, math.pi * 2)
		if nrm and nrm.Y < 0.985 then
			-- low plants lean with the slope and sit into it, so a card never shows a flat bottom edge on a bank
			local up = (nrm + Vector3.new(0, 1.1, 0)).Unit local r0 = Vector3.new(math.cos(a), 0, math.sin(a))
			local right = (r0 - up * r0:Dot(up)).Unit local slope = math.sqrt(math.max(0, 1 - nrm.Y * nrm.Y)) / math.max(nrm.Y, 0.2)
			p.CFrame = CFrame.fromMatrix(pos + up * (h * 0.47 - math.min(h * 0.3, w * 0.22 * slope)), right, up)
		else
			p.CFrame = CFrame.new(pos + Vector3.new(0, h * 0.47, 0)) * CFrame.Angles(0, a, 0)
		end
		if solid and not NOTRUNK[e[1]] and h >= 16 and nearRoad(pos, M.TRUNK_REACH) then makeTrunk(pos, h, TF) trunks += 1 end
		local sa = Instance.new("SurfaceAppearance") sa.ColorMap = "rbxassetid://" .. k[5] sa.RoughnessMap = "rbxassetid://" .. MATTE sa.AlphaMode = Enum.AlphaMode.Transparency
		if e[3] then sa.Color = e[3] end
		sa.Parent = p p.Parent = folder count += 1
	end
	local function poisson(x) local n = math.floor(x) if rng:NextNumber() < x - n then n += 1 end return n end
	local function bary() local a, b = rng:NextNumber(), rng:NextNumber() if a + b > 1 then a, b = 1 - a, 1 - b end return a, b, 1 - a - b end
	local function wooded(x, z) return (math.noise(x / 520, z / 520, 7.3) + 0.5 * math.noise(x / 170, z / 170, 2.1)) * 0.5 + 0.5 > Vg.open * 0.9 end
	local function treeKind(x, z) if Vg.patch and math.noise(x / 420, z / 420, 3.7) > Vg.patch.th then return pick(rng, Vg.patch.trees) end return pick(rng, Vg.trees) end
	local function doMesh(p, solidHere)
		local em = editable(p) local sc = meshScale(p) local cf = p.CFrame
		local key2 = p:GetAttribute("Key")
		if key2 then key2 = key2:gsub("#.*$", "") end   -- texture-patch variants (#a, #b) share their base key's vegetation rules
		local openGround = L.openKeys and key2 and L.openKeys[key2]
		local crop = Vg.crop and key2 == Vg.crop.key
		local uM = (Vg.underMul and key2 and Vg.underMul[key2]) or 1
		local tM = (Vg.treeMul and key2 and Vg.treeMul[key2]) or 1
		local bM = (Vg.boulderMul and key2 and Vg.boulderMul[key2]) or 1
		local tf, uf, gf, cfo, bfo = Instance.new("Folder"), Instance.new("Folder"), Instance.new("Folder"), Instance.new("Folder"), Instance.new("Folder")
		for _, f in ipairs({tf, uf, gf, cfo, bfo}) do f.Name = p.Name end
		for _, fc in ipairs(em:GetFaces()) do
			local vs = em:GetFaceVertices(fc) local cs = em:GetFaceColors(fc) local P, TV, FW = {}, {}, {}
			for i = 1, 3 do
				P[i] = cf:PointToWorldSpace(em:GetPosition(vs[i]) * sc) local c = em:GetColor(cs[i])
				TV[i] = math.clamp((c.R / math.max(c.B, 0.01) - 1) / 0.6, 0, 1)                              -- verge (near the road edge)
				FW[i] = (TV[i] < 0.02) and math.clamp((1 - c.G / math.max(c.R, 0.01)) / 0.15, 0, 1) or 0       -- far from the road
			end
			local cr = (P[2] - P[1]):Cross(P[3] - P[1]) local area = cr.Magnitude / 2
			local nrm = area > 0 and cr.Unit or Vector3.yAxis if nrm.Y < 0 then nrm = -nrm end
			local steep = nrm.Y < 0.72
			local function sample() local a, b, c = bary() return P[1] * a + P[2] * b + P[3] * c, TV[1] * a + TV[2] * b + TV[3] * c, FW[1] * a + FW[2] * b + FW[3] * c end
			if Vg.boulders and nrm.Y > 0.5 then
				for _ = 1, poisson(area / Vg.boulders.per * dens * bM) do local pos, tv = sample()
					if tv < 0.02 and not onRoad(pos, 12) then
						local kit = SS:FindFirstChild("RRC_Kit") local t = kit and kit:FindFirstChild(({"BoulderA", "BoulderB", "BoulderC"})[rng:NextInteger(1, 3)])
						if t then
							local sc2 = rng:NextNumber(Vg.boulders.smin, Vg.boulders.smax) ^ 1.6 / (Vg.boulders.smax ^ 0.6)
							local b = t:Clone() b.Size = t.Size * sc2 b.Name = "Boulder" b.CanCollide = true b.CanQuery = true b.CastShadow = true
							b.CFrame = CFrame.new(pos + Vector3.new(0, b.Size.Y * 0.28, 0)) * CFrame.Angles(0, rng:NextNumber(0, math.pi * 2), 0)
							paint(b, Vg.boulders.spec) b.Parent = bfo nb += 1
						end
					end
				end
			end
			if not steep and not openGround then
				for _ = 1, poisson(area / Vg.per * dens * tM) do local pos, tv, fw = sample()
					if tv < 0.02 and rng:NextNumber() > fw * 0.9 and wooded(pos.X, pos.Z) and not onRoad(pos, 9) then place(treeKind(pos.X, pos.Z), pos, tf, nil, nil, solidHere) end end
			end
			if not steep then
				for _ = 1, poisson(area / Vg.underPer * dens * uM) do local pos, tv, fw = sample()
					if tv < 0.3 and rng:NextNumber() > fw * 0.96 and not onRoad(pos, 4) then place(pick(rng, Vg.under), pos, uf, nil, nrm) end end
			end
			for _ = 1, poisson(area / Vg.vergePer) do local pos, tv = sample()
				if tv > 0.3 and tv < 0.97 and not onRoad(pos, 2.5) then place(pick(rng, Vg.verge), pos, gf, nil, nrm) end end
			if crop and not steep then
				for _ = 1, poisson(area / Vg.crop.per * dens) do local pos, tv = sample() if tv < 0.25 and not onRoad(pos, 4) then place(pick(rng, Vg.crop.kinds), pos, cfo, nil, nrm) end end
			end
		end
		em:Destroy() tf.Parent = F.Trees uf.Parent = F.Undergrowth gf.Parent = F.RoadsideGrass cfo.Parent = F.Crop bfo.Parent = F.Boulders task.wait()
	end
	-- ground layers (trunks only where there is ground to drive on), then hill layers (no trunks)
	local GROUND = { Ground = true, Steep = true, FillNear = true, FillMid = false }
	for _, f in ipairs(r.MapMeshes:GetChildren()) do
		if GROUND[f.Name] ~= nil then for _, p in ipairs(f:GetChildren()) do doMesh(p, GROUND[f.Name]) end end
	end
	local hb = r:FindFirstChild("Hitboxes") and hbParams()
	for _, fname in ipairs({"FillFar", "FarHills", "Hills"}) do
		local f = r.MapMeshes:FindFirstChild(fname)
		if f and not (fname == "FarHills" and cfg.mode == "convert") then
			for _, p in ipairs(f:GetChildren()) do
				local em = editable(p) local sc = meshScale(p) local cf = p.CFrame
				local tf = Instance.new("Folder") tf.Name = p.Name
				for _, fc in ipairs(em:GetFaces()) do
					local vs = em:GetFaceVertices(fc) local P = {} for i = 1, 3 do P[i] = cf:PointToWorldSpace(em:GetPosition(vs[i]) * sc) end
					local area = (P[2] - P[1]):Cross(P[3] - P[1]).Magnitude / 2
					for _ = 1, poisson(area / Vg.farPer * dens * (fname == "FarHills" and 0.5 or 1)) do local a, b, c = bary() local pos = P[1] * a + P[2] * b + P[3] * c
						if wooded(pos.X, pos.Z) and not (fname == "Hills" and hb and workspace:Raycast(pos + Vector3.new(0, 600, 0), Vector3.new(0, -1200, 0), hb)) then
							local e = treeKind(pos.X, pos.Z) place(e, pos, tf, fname == "Hills" and 1.15 or 1.2) end end
				end
				em:Destroy() tf.Parent = F.HillTrees task.wait()
			end
		end
	end
	return ("cards=%d, trunk cylinders=%d (one per tree within %d studs of the road), boulders=%d"):format(count, trunks, M.TRUNK_REACH, nb)
end

-- El Condor: the owner used cattails ("sausage plant") for the tall plants he could not name. Those are paja tussocks
-- (pajonal of the Pampa de Achala). Every old cattail in the backup becomes one tall tussock card at the same X/Z.
function M.cattails(key, kind, tint)
	kind = kind or "paja_big" tint = tint or C(220, 200, 150)
	local os = SS:FindFirstChild("RRC_Revamp_Backup") and SS.RRC_Revamp_Backup:FindFirstChild("OldScenery") assert(os, "back up first")
	local VG = root():FindFirstChild("Vegetation") or Instance.new("Folder") VG.Name = "Vegetation" VG.Parent = root()
	local f = VG:FindFirstChild("PajaTussocks") if f then f:Destroy() end f = Instance.new("Folder") f.Name = "PajaTussocks"
	local rp = RaycastParams.new() rp.FilterType = Enum.RaycastFilterType.Include rp.FilterDescendantsInstances = origTris("overlay")
	local nearRoad, rr = nearRoadFn(key)
	local rng = Random.new(4417) local k = K[kind] local tmpl = card() local n, skip = 0, 0
	for _, d in ipairs(os:GetDescendants()) do
		if d:IsA("BasePart") and d.Name == "Cattail" then
			local g = workspace:Raycast(d.Position + Vector3.new(0, 40, 0), Vector3.new(0, -120, 0), rp)
			if g and not workspace:Raycast(g.Position + Vector3.new(0, 30, 0), Vector3.new(0, -60, 0), rr) then
				local h = rng:NextNumber(k[3], k[4]) local w = h * k[2]
				local p = tmpl:Clone() p.Name = k[1] p.Size = Vector3.new(w, h, w)
				p.CFrame = CFrame.new(g.Position + Vector3.new(0, h * 0.47 - 0.6, 0)) * CFrame.Angles(0, rng:NextNumber(0, math.pi * 2), 0)
				local sa = Instance.new("SurfaceAppearance") sa.ColorMap = "rbxassetid://" .. k[5] sa.RoughnessMap = "rbxassetid://" .. MATTE
				sa.AlphaMode = Enum.AlphaMode.Transparency sa.Color = tint sa.Parent = p p.Parent = f n += 1
			else skip += 1 end
		end
	end
	f.Parent = VG
	return ("cattails replaced by %s: %d (skipped, no ground or on the road: %d)"):format(k[1], n, skip)
end

-- ================================================================ 6. lighting
local LIGHT = {
	sierra   = {clock = 10.2, lat = 31, bright = 2.8, amb = C(146, 150, 158), dens = 0.33, haze = 1.6, col = C(206, 212, 220), decay = C(186, 192, 202), tint = C(252, 250, 244), sat = -0.02},
	nordic   = {clock = 14.2, lat = 62, bright = 2.7, amb = C(132, 138, 144), dens = 0.30, haze = 1.0, col = C(204, 214, 220), decay = C(188, 198, 204), tint = C(255, 251, 242), sat = 0.03},
	savannah = {clock = 16.1, lat = 1,  bright = 3.1, amb = C(144, 132, 116), dens = 0.29, haze = 1.4, col = C(236, 206, 164), decay = C(214, 178, 136), tint = C(255, 240, 214), sat = 0.06},
	aegean   = {clock = 12.6, lat = 37, bright = 3.3, amb = C(150, 146, 138), dens = 0.30, haze = 1.4, col = C(222, 220, 208), decay = C(204, 198, 182), tint = C(255, 248, 232), sat = 0.03},
	saar     = {clock = 13.4, lat = 49, bright = 2.5, amb = C(138, 142, 146), dens = 0.32, haze = 1.3, col = C(208, 214, 218), decay = C(192, 198, 202), tint = C(252, 250, 244), sat = 0.02},
	alpine   = {clock = 9.4,  lat = 44, bright = 2.6, amb = C(132, 144, 164), dens = 0.34, haze = 1.5, col = C(206, 218, 236), decay = C(186, 200, 224), tint = C(236, 244, 255), sat = -0.06},
	mazury   = {clock = 14.8, lat = 54, bright = 2.8, amb = C(136, 140, 142), dens = 0.30, haze = 1.1, col = C(208, 214, 216), decay = C(194, 200, 200), tint = C(255, 250, 238), sat = 0.04},
	wales    = {clock = 11.2, lat = 52, bright = 1.5, amb = C(146, 152, 156), dens = 0.44, haze = 2.6, col = C(202, 208, 212), decay = C(186, 192, 196), tint = C(238, 244, 248), sat = -0.10},
	sunny    = {clock = 15.3, lat = 38, bright = 2.8, amb = C(128, 132, 140), dens = 0.33, haze = 1.1, col = C(214, 206, 192), decay = C(196, 184, 170), tint = C(255, 247, 236), sat = 0.04},
	overcast = {clock = 11.5, lat = 38, bright = 1.5, amb = C(150, 154, 160), dens = 0.42, haze = 2.4, col = C(206, 210, 214), decay = C(190, 194, 198), tint = C(240, 244, 250), sat = -0.08},
	hancock  = {clock = 16.4, lat = 38, bright = 2.9, amb = C(118, 112, 116), dens = 0.34, haze = 1.5, col = C(226, 204, 172), decay = C(206, 180, 150), tint = C(255, 240, 220), sat = 0.06},
	golden   = {clock = 17.4, lat = 38, bright = 2.6, amb = C(120, 112, 120), dens = 0.36, haze = 1.8, col = C(232, 200, 160), decay = C(214, 176, 140), tint = C(255, 238, 214), sat = 0.08},
	summer   = {clock = 13.2, lat = 38, bright = 3.0, amb = C(134, 140, 146), dens = 0.30, haze = 0.9, col = C(206, 216, 222), decay = C(190, 200, 206), tint = C(255, 252, 244), sat = 0.02},
}
M.LIGHT = LIGHT
function M.lighting(key, preset)
	local cfg = mapcfg(key) preset = preset or cfg.light or LOOKS[cfg.look].light
	local p = LIGHT[preset] assert(p, "no lighting preset " .. tostring(preset)) local L = game:GetService("Lighting")
	L.ClockTime = p.clock L.GeographicLatitude = p.lat L.Brightness = p.bright L.OutdoorAmbient = p.amb
	local A = L:FindFirstChildOfClass("Atmosphere") if not A then A = Instance.new("Atmosphere") A.Parent = L end
	A.Density = p.dens A.Offset = 0.35 A.Color = p.col A.Decay = p.decay A.Glare = 0.2 A.Haze = p.haze
	local cc = L:FindFirstChild("RRC_Grade") or L:FindFirstChild("NE_Grade")
	if not cc then cc = Instance.new("ColorCorrectionEffect") cc.Parent = L end
	cc.Name = "RRC_Grade" cc.Saturation = p.sat cc.Contrast = 0.06 cc.TintColor = p.tint
	local dof = L:FindFirstChildOfClass("DepthOfFieldEffect") if dof then dof.Enabled = false end
	return "lighting=" .. preset
end

-- ================================================================ 7. people, bales, fences, machines, buildings (from NE_Revamp)
-- Spectator decals: rendered R6 avatars, the Wales method. Clothing must fit the stage's conditions (no coats in summer).
local FANS_COOL = {WalesBluePolo = 104669178714334, WalesDarkBlueShirt = 101035151680142, WalesWhiteShirt = 79924655948952, FanBlueShirt = 81238688188730, FanGreenPolo = 126299836204972,
	FanCameraStriped = 98853766897134, WalesCameraBlueShirt = 99135967513174, WalesCameraStriped = 85379015525805, FanKidRed = 82783831530431, FanOrangeHorn = 77618040224241,
	FanPinkLongHair = 132518815353395, FanYellowBucketHat = 111574942219793}
local FANS_WARM = {WalesRedTeeShorts = 126405871278848, WalesBlackTeeShorts = 117378152750743, FanWhiteTee = 136242167404789, FanTankTop = 72784082103419}
for k, v in pairs(FANS_COOL) do FANS_WARM[k] = v end
local MARS = {MarshalOrangeVest = 107983977349542, MarshalYellowVestFlag = 94747494534107, WalesMarshalYellowVest = 123592864057812}
function M.spectators(key, nspots, warm)
	local r = root() local SP = fresh(r, "Spectators") local ground = groundFn() local rng = Random.new(77)
	local cfg = mapcfg(key) if warm == nil then warm = cfg.look == "summer" end
	local FANS = warm and FANS_WARM or FANS_COOL
	local fn = {} for k in pairs(FANS) do fn[#fn + 1] = k end table.sort(fn)
	local mn = {} for k in pairs(MARS) do mn[#mn + 1] = k end table.sort(mn)
	local function person(name, id, pos, look2, folder, scale)
		local h = 7.61 * (scale or 1) local w = 6.09 * (scale or 1)
		local p = Instance.new("Part") p.Name = name p.Size = Vector3.new(w, h, 0.05) p.Anchored = true p.CanCollide = false p.CanTouch = false p.CanQuery = false p.CastShadow = false p.Transparency = 1
		local c = pos + Vector3.new(0, h / 2 - 0.15, 0) p.CFrame = CFrame.lookAt(c, c + Vector3.new(look2.X, 0, look2.Z).Unit)
		for _, face in ipairs({Enum.NormalId.Front, Enum.NormalId.Back}) do local d = Instance.new("Decal") d.Texture = "rbxassetid://" .. id d.Face = face d.Parent = p end
		p.Parent = folder
	end
	local spots = {}
	local sf = r:FindFirstChild("SpectatorSpots") if sf then for _, v in ipairs(sf:GetChildren()) do spots[#spots + 1] = {"Jump", v.Value, 9} end end
	for _, d in ipairs(workspace:GetDescendants()) do
		if d:IsA("Model") and not d:IsDescendantOf(r) then local n = d.Name:lower()
			if n:find("start") or n:find("finish") or n:find("split") then local ok, cf = pcall(function() return d:GetBoundingBox() end) if ok then spots[#spots + 1] = {d.Name, cf.Position, 7} end end end
	end
	local roads = {} for _, rp in ipairs(roadParts(key)) do if rp:IsA("BasePart") then roads[#roads + 1] = rp else for _, d in ipairs(rp:GetDescendants()) do if d:IsA("BasePart") then roads[#roads + 1] = d end end end end
	local tries = 0
	while #spots < (nspots or 14) and tries < 400 and #roads > 0 do tries += 1
		local w = roads[rng:NextInteger(1, #roads)] local ok = true
		for _, s in ipairs(spots) do if (s[2] - w.Position).Magnitude < 450 then ok = false break end end
		if ok then spots[#spots + 1] = {"Roadside", w.Position, 5} end
	end
	local total, mars = 0, 0
	for i, s in ipairs(spots) do
		local f = Instance.new("Folder") f.Name = s[1] local rows = 0
		for _ = 1, 200 do
			if rows >= s[3] then break end
			local ang = rng:NextNumber(0, math.pi * 2) local rad = rng:NextNumber(10, 95)
			local x, z = s[2].X + math.cos(ang) * rad, s[2].Z + math.sin(ang) * rad
			local g, isR = ground(x, z)
			if g and not isR then
				local ok, best, bd = true, nil, nil
				for k = 0, 11 do local a = k / 12 * math.pi * 2 local dx, dz = math.cos(a), math.sin(a)
					local _, r1 = ground(x + dx * 9, z + dz * 9) if r1 ~= false then ok = false break end
					for _, rr in ipairs({15, 21, 27}) do local _, r2 = ground(x + dx * rr, z + dz * rr) if r2 and (not bd or rr < bd) then bd = rr best = Vector3.new(dx, 0, dz) end end end
				if ok and best then
					local side = Vector3.new(-best.Z, 0, best.X) local n = rng:NextInteger(3, 7) local placed = {}
					for j = 1, n do
						local off = (j - (n + 1) / 2) * rng:NextNumber(4.2, 5.2)
						local px, pz = x + side.X * off + best.X * rng:NextNumber(-1.2, 1.2), z + side.Z * off + best.Z * rng:NextNumber(-1.2, 1.2)
						local gp, rd = ground(px, pz)
						if gp and not rd then local nm = fn[rng:NextInteger(1, #fn)]
							person(nm, FANS[nm], gp, best + side * rng:NextNumber(-0.25, 0.25), f, nm == "FanKidRed" and 0.8 or rng:NextNumber(0.95, 1.05)) total += 1 placed[#placed + 1] = gp end
					end
					if #placed >= 2 then
						rows += 1
						if rows <= 2 then local m = placed[1] + best * (bd - 9) + side * rng:NextNumber(-6, 6) local gm, rd = ground(m.X, m.Z)
							if gm and not rd then local nm = mn[rng:NextInteger(1, #mn)] person(nm, MARS[nm], gm, best, f, 1) mars += 1 end end
					end
				end
			end
		end
		f.Parent = SP if i % 3 == 0 then task.wait() end
	end
	return ("spots=%d spectators=%d marshals=%d (%s clothing)"):format(#spots, total, mars, warm and "summer" or "cool-weather")
end
local function clearAround(pos, rad)
	local r = root() local n = 0
	for _, name in ipairs({"Vegetation", "Spectators"}) do local fld = r:FindFirstChild(name)
		if fld then for _, d in ipairs(fld:GetDescendants()) do if d:IsA("BasePart") then
			local lim = rad + ((d.Size.Y > 25) and 16 or 0) local dx, dz = d.Position.X - pos.X, d.Position.Z - pos.Z
			if dx * dx + dz * dz < lim * lim then d:Destroy() n += 1 end end end end end
	return n
end
-- round bales with red/white tape wrapped round each bale and drooping between them (replaces primitive bales)
function M.bales(opts)
	opts = opts or {}   -- opts.keepHitbox: old bales stay as invisible hitboxes, new bales are visual only (chicanes drive the same)
	local r = root() local BF = fresh(r, "Bales") local ground = groundFn() local ob = backupFolder("OldBales") local rng = Random.new(9)
	local tmpl = AS:CreateMeshPartAsync(Content.fromUri("rbxassetid://127652211269347"))
	tmpl.Name = "RoundBale" tmpl.Anchored = true tmpl.Material = Enum.Material.Fabric tmpl.Size = Vector3.new(5.46, 4.4, 5.46)
	local sa = Instance.new("SurfaceAppearance") sa.ColorMap = "rbxassetid://109486627215182" sa.Parent = tmpl
	local function strip(parent, p1, p2, u, name)
		local len = (p2 - p1).Magnitude if len < 0.02 then return u end
		local t = Instance.new("Part") t.Name = name t.Anchored = true t.CanCollide = false t.CanTouch = false t.CanQuery = false t.CastShadow = false t.Material = Enum.Material.SmoothPlastic t.Color = C(238, 236, 230)
		t.Size = Vector3.new(0.04, 0.5, len + 0.03) t.CFrame = CFrame.lookAt((p1 + p2) / 2, p2)
		for _, face in ipairs({Enum.NormalId.Left, Enum.NormalId.Right}) do local x = Instance.new("Texture") x.Texture = "rbxassetid://110724180752058" x.Face = face x.StudsPerTileU = 2 x.StudsPerTileV = 0.5 x.OffsetStudsU = u % 2 x.Parent = t end
		t.Parent = parent return u + len
	end
	local groups = {}
	for _, d in ipairs(workspace:GetDescendants()) do
		if d:IsA("Model") and d.Name:lower():find("bale") and not d:IsDescendantOf(r) and not (d.Parent:IsA("Model") and d.Parent.Name:lower():find("bale")) then groups[#groups + 1] = d end end
	local nb = 0
	for _, m in ipairs(groups) do
		local pts = {}
		for _, u in ipairs(m:GetDescendants()) do if u:IsA("UnionOperation") or (u:IsA("MeshPart") and u.Size.Magnitude > 5) then pts[#pts + 1] = u.Position end end
		if #pts == 0 then local ok, cf = pcall(function() return m:GetBoundingBox() end) if ok then pts[1] = cf.Position end end
		local g = Instance.new("Model") g.Name = #pts > 1 and "BaleChicane" or "Bale" local bl = {}
		if #pts > 1 then local dd = pts[#pts] - pts[1] table.sort(pts, function(a, b) return a:Dot(dd) < b:Dot(dd) end) end
		for _, p in ipairs(pts) do local gp = ground(p.X, p.Z)
			if gp then local b = tmpl:Clone() b.CFrame = CFrame.new(gp + Vector3.new(0, 2.12, 0)) * CFrame.Angles(0, rng:NextNumber(0, 6.28), 0) b.Parent = g bl[#bl + 1] = b nb += 1 clearAround(gp, 4) end end
		if #bl > 1 then
			local wh = {}
			for i, b in ipairs(bl) do
				local R = 2.78 local h = rng:NextNumber(0.2, 0.9) wh[i] = h local tilt = math.rad(rng:NextNumber(-4, 4)) local ph = rng:NextNumber(0, 6.28) local u = rng:NextNumber(0, 2)
				local function pt(k) local a = k / 22 * math.pi * 2 return b.Position + Vector3.new(math.cos(a) * R, h + math.sin(a + ph) * R * math.tan(tilt) + 0.06 * math.sin(a * 3 + ph), math.sin(a) * R) end
				for k = 0, 21 do u = strip(g, pt(k), pt(k + 1), u, "TapeWrap") end
				local a = rng:NextNumber(0, 6.28) local base = b.Position + Vector3.new(math.cos(a) * R, h, math.sin(a) * R)
				strip(g, base, base + Vector3.new(math.cos(a) * 0.5, -rng:NextNumber(1, 1.8), math.sin(a) * 0.5), 0, "TapeTail")
			end
			for i = 1, #bl - 1 do local A, B = bl[i], bl[i + 1]
				local fl = Vector3.new(B.Position.X - A.Position.X, 0, B.Position.Z - A.Position.Z)
				if fl.Magnitude > 0.5 and fl.Magnitude < 60 then fl = fl.Unit local side = Vector3.new(-fl.Z, 0, fl.X)
					for sgn = -1, 1, 2 do local p1 = A.Position + side * (sgn * 2.79) + Vector3.new(0, wh[i], 0) local p2 = B.Position + side * (sgn * 2.79) + Vector3.new(0, wh[i + 1], 0)
						local sag = (p2 - p1).Magnitude * rng:NextNumber(0.07, 0.13) local u, prev = 0, p1
						for k = 1, 10 do local t = k / 10 local p = p1:Lerp(p2, t) - Vector3.new(0, sag * 4 * t * (1 - t), 0) + side * (sgn * 0.25 * math.sin(t * math.pi)) u = strip(g, prev, p, u, "TapeRun") prev = p end end end end
		end
		if #bl > 0 then g.PrimaryPart = bl[1] g.Parent = BF end
		if opts.keepHitbox then
			for _, b in ipairs(bl) do b.CanCollide = false b.CanQuery = false b.CanTouch = false end
			for _, q in ipairs(m:GetDescendants()) do if q:IsA("BasePart") then if q:GetAttribute("RRC_T") == nil then q:SetAttribute("RRC_T", q.Transparency) end q.Transparency = 1 q.CastShadow = false
				for _, k in ipairs(q:GetChildren()) do if k:IsA("Decal") or k:IsA("Texture") then k.Transparency = 1 end end end end
		else m.Parent = ob end
	end
	return "bales=" .. nb .. " groups=" .. #groups
end
-- weathered three-rail post-and-rail fences in place of brick-plugin fences (models with Pole0..PoleN)
function M.fences()
	local r = root() local FF = fresh(r, "Fences") local ob = backupFolder("OldFences") local rng = Random.new(41) local hb = hbParams()
	local function gy(x, z, fallback) local h = workspace:Raycast(Vector3.new(x, 1500, z), Vector3.new(0, -3000, 0), hb) return h and h.Position.Y or fallback end
	local tones = {C(112, 92, 72), C(126, 104, 80), C(98, 84, 70), C(134, 116, 94)}
	local function piece(parent, name, size, cf, collide)
		local p = Instance.new("Part") p.Name = name p.Size = size p.CFrame = cf p.Anchored = true p.CanCollide = collide p.CanTouch = false
		p.Material = Enum.Material.Wood p.Color = tones[rng:NextInteger(1, #tones)] p.TopSurface = Enum.SurfaceType.Smooth p.BottomSurface = Enum.SurfaceType.Smooth p.Parent = parent return p
	end
	local models = {}
	for _, d in ipairs(workspace:GetDescendants()) do if d:IsA("Model") and d.Name:lower():find("fence") and not d:IsDescendantOf(r) and d:FindFirstChild("Pole0") then models[#models + 1] = d end end
	local posts, rails = 0, 0
	for _, m in ipairs(models) do
		local poles = {}
		for _, c in ipairs(m:GetChildren()) do local n = tonumber(c.Name:match("^Pole(%d+)$")) if n and c:IsA("BasePart") then poles[#poles + 1] = {n, c.Position - Vector3.new(0, c.Size.Y / 2, 0)} end end
		table.sort(poles, function(a, b) return a[1] < b[1] end)
		local g = Instance.new("Model") g.Name = "RailFence" local pts = {}
		for i = 1, #poles do
			local a = poles[i][2]
			if i == 1 then pts[#pts + 1] = a else
				local b0 = poles[i - 1][2] local d = (a - b0).Magnitude
				if d < 80 then local n = math.max(1, math.floor(d / 9.5 + 0.5)) for k = 1, n do pts[#pts + 1] = b0:Lerp(a, k / n) end
				else pts[#pts + 1] = false pts[#pts + 1] = a end
			end
		end
		local tops = {}
		for i, p in ipairs(pts) do
			if p then
				local y = gy(p.X, p.Z, p.Y) local h = rng:NextNumber(4.5, 5.1) local w = rng:NextNumber(0.5, 0.65)
				local cf = CFrame.new(p.X, y + h / 2 - 0.5, p.Z) * CFrame.Angles(math.rad(rng:NextNumber(-3, 3)), rng:NextNumber(0, 6.28), math.rad(rng:NextNumber(-3, 3)))
				piece(g, "Post", Vector3.new(w, h + 1, w), cf, true) posts += 1 tops[i] = Vector3.new(p.X, y, p.Z)
			end
		end
		for i = 1, #pts - 1 do
			local a, b = tops[i], tops[i + 1]
			if a and b then
				for k, hgt in ipairs({1.25, 2.55, 3.85}) do
					if rng:NextNumber() > 0.04 then
						local p1 = a + Vector3.new(0, hgt + rng:NextNumber(-0.12, 0.12), 0) local p2 = b + Vector3.new(0, hgt + rng:NextNumber(-0.12, 0.12), 0)
						local side = (k % 2 == 0) and 0.12 or -0.12
						local dir = p2 - p1 local flat = Vector3.new(dir.X, 0, dir.Z).Unit local off = Vector3.new(-flat.Z, 0, flat.X) * side
						piece(g, "Rail", Vector3.new(0.22, rng:NextNumber(0.42, 0.56), dir.Magnitude + 0.9), CFrame.lookAt((p1 + p2) / 2 + off, p2 + off) * CFrame.Angles(0, 0, math.rad(rng:NextNumber(-4, 4))), k == 2) rails += 1
					end
				end
			end
		end
		g.Parent = FF m.Parent = ob task.wait()
	end
	return ("fences=%d posts=%d rails=%d"):format(#models, posts, rails)
end
-- blocky part-built excavators -> one textured mesh, parked just off the road
function M.machines()
	local r = root() local MF = fresh(r, "Machines") local ob = backupFolder("OldMachines") local ground = groundFn()
	local mp = AS:CreateMeshPartAsync(Content.fromUri("rbxassetid://100931033636375"))
	mp.TextureID = "rbxassetid://73951381956525" mp.Anchored = true mp.Name = "Excavator" mp.Size = mp.Size * (15.7 / mp.Size.Y)
	local list = {} for _, d in ipairs(workspace:GetDescendants()) do if d:IsA("Model") and d.Name:find("Excavator") and not d:IsDescendantOf(r) then list[#list + 1] = d end end
	local placed = 0
	for _, e in ipairs(list) do
		local ok, cf = pcall(function() return e:GetBoundingBox() end)
		if ok then
			local best
			for ring = 0, 80, 6 do for k = 0, (ring == 0 and 0 or 15) do local a = k / 16 * math.pi * 2 local x, z = cf.X + math.cos(a) * ring, cf.Z + math.sin(a) * ring
				local good, y = true, nil
				for _, o in ipairs({{0, 0}, {8, 8}, {-8, 8}, {8, -8}, {-8, -8}}) do local g, isR = ground(x + o[1], z + o[2]) if not g or isR then good = false break end y = math.max(y or -1e9, g.Y) end
				if good then best = Vector3.new(x, y, z) break end end if best then break end end
			if best then local c = mp:Clone() c.CFrame = CFrame.new(best.X, best.Y + c.Size.Y / 2 - 0.2, best.Z) * CFrame.Angles(0, placed * 2.1 + 0.6, 0) c.Parent = MF placed += 1 clearAround(best, 13) end
		end
		e.Parent = ob
	end
	return "excavators=" .. placed
end
-- regional building kits replacing the classic Roblox houses ("House" models). Only the New England kit exists so far;
-- for another region, look up real photos of houses on that rally's stages first and add a kit here.
local BKIT = {
	newengland = {
		spec = {
			farmhouse = {L = 36.3, W = 25.1, H = 18.5, pitch = 38, long = 116517174406068, ends = 110212450427236, tile = 115653646456047, wall = C(232, 230, 222), roof = C(62, 62, 66), roofMat = Enum.Material.Slate, trim = C(246, 246, 242)},
			barn = {L = 42.9, W = 29.7, H = 16.5, pitch = 40, long = 136889927352593, ends = 88098664065454, tile = 96307068380015, wall = C(138, 38, 30), roof = C(150, 152, 156), roofMat = Enum.Material.Metal, trim = C(246, 246, 242)},
			camp = {L = 26.4, W = 19.8, H = 8.9, pitch = 30, long = 119560285695778, ends = 124112430017684, tile = 85614180347062, wall = C(104, 74, 50), roof = C(44, 84, 60), roofMat = Enum.Material.Metal, trim = C(44, 78, 56)},
		},
		plan = {{{"farmhouse", "Farmhouse_White"}, {"barn", "Barn_Red"}}, {{"camp", "WoodsCamp"}}, {{"farmhouse", "Farmhouse_Cream", C(255, 240, 196)}, {"barn", "Barn_Red"}}},
	},
	-- Central Finland (2026-12-10): punamulta (Falu red) board houses with white corner boards and window frames, some ochre
	-- and white ones; dark sheet-metal roofs; a small red sauna / aitta by the house; grey weathered hay barns in the fields.
	-- Wall images are drawn (board-and-batten, 6-pane windows), uploaded to group 5642821; source jpgs in stages/fihouse.
	finland = {
		spec = {
			house_red = {L = 34, W = 22, H = 13, pitch = 33, long = 103065934548728, ends = 95466024163382, tile = 97596917383681, wall = C(128, 44, 34), roof = C(52, 54, 58), roofMat = Enum.Material.Metal, trim = C(240, 240, 236)},
			house_ochre = {L = 34, W = 22, H = 13, pitch = 33, long = 83145353152824, ends = 74370081190888, tile = 107655752088482, wall = C(196, 150, 70), roof = C(120, 52, 40), roofMat = Enum.Material.Metal, trim = C(240, 240, 236)},
			house_white = {L = 34, W = 22, H = 13, pitch = 33, long = 121131139100789, ends = 82296431718820, tile = 94589814427293, wall = C(226, 222, 210), roof = C(44, 46, 50), roofMat = Enum.Material.Metal, trim = C(240, 240, 236)},
			sauna = {L = 16, W = 12, H = 8, pitch = 24, long = 137924477018174, ends = 97596917383681, tile = 97596917383681, wall = C(128, 44, 34), roof = C(46, 48, 52), roofMat = Enum.Material.Metal, trim = C(240, 240, 236)},
			-- Street View, Ouninpohjantie (Aug 2022): outbuildings are punamulta red boards with white trim and grey corrugated metal roofs
			fibarn = {L = 40, W = 24, H = 12, pitch = 35, long = 97596917383681, ends = 97596917383681, tile = 97596917383681, wall = C(128, 44, 34), roof = C(150, 152, 156), roofMat = Enum.Material.Metal, trim = C(236, 234, 228)},
		},
		kind = { house_red = "fihouse", house_ochre = "fihouse", house_white = "fihouse", sauna = "sauna", fibarn = "fibarn" },
		plan = {{{"house_red", "Talo_Red"}, {"sauna", "Sauna"}}, {{"house_ochre", "Talo_Ochre"}, {"fibarn", "Lato"}}, {{"house_red", "Talo_Red"}, {"fibarn", "Lato"}},
			{{"house_white", "Talo_White"}, {"sauna", "Sauna"}}, {{"house_red", "Talo_Red"}, {"sauna", "Sauna"}, {"fibarn", "Lato"}}},
	},
}
local SPm = Enum.Material.SmoothPlastic
local function P(model, name, size, cf, mat, col, collide, class)
	local p = Instance.new(class or "Part") p.Name = name p.Size = size p.CFrame = cf p.Anchored = true p.Material = mat p.Color = col p.CanCollide = collide or false
	p.TopSurface = Enum.SurfaceType.Smooth p.BottomSurface = Enum.SurfaceType.Smooth p.Parent = model return p
end
local function tex(p, id, face, u, v, tint) local t = Instance.new("Texture") t.Texture = "rbxassetid://" .. id t.Face = face t.StudsPerTileU = u t.StudsPerTileV = v if tint then t.Color3 = tint end t.Parent = p end
function M.building(s, kind, name, base, yaw, tint, parent)
	local m = Instance.new("Model") m.Name = name
	local O = CFrame.new(base) * CFrame.Angles(0, yaw, 0) local L, Wd, H = s.L, s.W, s.H local p = math.rad(s.pitch) local gh = (Wd / 2) * math.tan(p) local fy = 0.9
	P(m, "Foundation", Vector3.new(L + 0.9, 6, Wd + 0.9), O * CFrame.new(0, fy - 3, 0), Enum.Material.Slate, C(118, 114, 108), true)
	local body = P(m, "Body", Vector3.new(L, H, Wd), O * CFrame.new(0, fy + H / 2, 0), SPm, s.wall, true)
	tex(body, s.long, Enum.NormalId.Front, L, H, tint) tex(body, s.long, Enum.NormalId.Back, L, H, tint) tex(body, s.ends, Enum.NormalId.Left, Wd, H, tint) tex(body, s.ends, Enum.NormalId.Right, Wd, H, tint)
	local top = fy + H
	local gf = P(m, "GableF", Vector3.new(L, gh, Wd / 2), O * CFrame.new(0, top + gh / 2, -Wd / 4), SPm, s.wall, false, "WedgePart")
	local gb = P(m, "GableB", Vector3.new(L, gh, Wd / 2), O * CFrame.new(0, top + gh / 2, Wd / 4) * CFrame.Angles(0, math.pi, 0), SPm, s.wall, false, "WedgePart")
	for _, g in ipairs({gf, gb}) do tex(g, s.tile, Enum.NormalId.Left, 13.2, 13.2, tint) tex(g, s.tile, Enum.NormalId.Right, 13.2, 13.2, tint) end
	local slope = (Wd / 2) / math.cos(p) + 2.2
	for sgn = -1, 1, 2 do
		local dir = Vector3.new(0, -math.sin(p), sgn * math.cos(p)) local c = Vector3.new(0, top + gh + 0.35, 0) + dir * (slope / 2)
		P(m, sgn < 0 and "RoofF" or "RoofB", Vector3.new(L + 3.4, 0.6, slope), O * CFrame.new(c) * CFrame.Angles(sgn * p, 0, 0), s.roofMat, s.roof, false)
		for sx = -1, 1, 2 do P(m, "Barge", Vector3.new(0.35, 1, slope), O * CFrame.new(c + Vector3.new(sx * (L / 2 + 1.75), -0.2, 0)) * CFrame.Angles(sgn * p, 0, 0), SPm, s.trim, false) end
	end
	P(m, "Ridge", Vector3.new(L + 3.4, 0.5, 1.3), O * CFrame.new(0, top + gh + 0.55, 0), s.roofMat, s.roof, false)
	for sx = -1, 1, 2 do for sz = -1, 1, 2 do P(m, "CornerBoard", Vector3.new(0.8, H, 0.8), O * CFrame.new(sx * L / 2, fy + H / 2, sz * Wd / 2), SPm, s.trim, false) end end
	if kind == "farmhouse" then
		P(m, "Chimney", Vector3.new(3.2, gh + 7, 3.2), O * CFrame.new(L * 0.22, top + (gh + 7) / 2 - 1, 1), Enum.Material.Brick, C(128, 70, 58), false)
		local dx = L / 2 - (7.3 / 11) * L
		P(m, "PorchDeck", Vector3.new(13, 0.9, 6), O * CFrame.new(dx, fy - 0.45, -Wd / 2 - 3), Enum.Material.WoodPlanks, C(150, 146, 138), true)
		P(m, "PorchSteps", Vector3.new(6, 0.5, 2.4), O * CFrame.new(dx, 0.2, -Wd / 2 - 7), Enum.Material.WoodPlanks, C(150, 146, 138), true)
		P(m, "PorchRoof", Vector3.new(14, 0.4, 7), O * CFrame.new(dx, fy + 9.6, -Wd / 2 - 3.2) * CFrame.Angles(math.rad(-10), 0, 0), s.roofMat, s.roof, false)
		for _, ox in ipairs({-6, 6}) do P(m, "PorchPost", Vector3.new(0.6, 9, 0.6), O * CFrame.new(dx + ox, fy + 4.5, -Wd / 2 - 5.6), SPm, s.trim, false) end
	elseif kind == "camp" then
		P(m, "Chimney", Vector3.new(4, H + gh + 5, 3), O * CFrame.new(L / 2 + 1.3, fy + (H + gh + 5) / 2 - 1, 0), Enum.Material.Cobblestone, C(132, 128, 122), false)
		P(m, "PorchDeck", Vector3.new(L, 0.8, 6.5), O * CFrame.new(0, fy - 0.4, -Wd / 2 - 3.25), Enum.Material.WoodPlanks, C(120, 96, 72), true)
		P(m, "PorchRoof", Vector3.new(L + 2, 0.4, 8), O * CFrame.new(0, fy + H - 0.6, -Wd / 2 - 3.4) * CFrame.Angles(math.rad(-12), 0, 0), s.roofMat, s.roof, false)
		for _, ox in ipairs({-L / 2 + 0.6, -L / 6, L / 6, L / 2 - 0.6}) do P(m, "PorchPost", Vector3.new(0.6, H - 1.6, 0.6), O * CFrame.new(ox, fy + (H - 1.6) / 2, -Wd / 2 - 6), Enum.Material.Wood, C(96, 70, 48), false) end
	elseif kind == "fihouse" then
		P(m, "Chimney", Vector3.new(3, gh + 6, 3), O * CFrame.new(-L * 0.12, top + (gh + 6) / 2 - 1, 1.5), Enum.Material.Plaster, C(226, 224, 218), false)
		P(m, "ChimneyCap", Vector3.new(3.8, 0.5, 3.8), O * CFrame.new(-L * 0.12, top + gh + 5.2, 1.5), Enum.Material.Metal, C(50, 52, 56), false)
		P(m, "Door", Vector3.new(4.2, 8, 0.3), O * CFrame.new(L * 0.05, fy + 4, -Wd / 2 - 0.16), Enum.Material.WoodPlanks, s.wall:Lerp(Color3.new(0, 0, 0), 0.25), false)
		P(m, "DoorFrame", Vector3.new(5.4, 8.8, 0.2), O * CFrame.new(L * 0.05, fy + 4.4, -Wd / 2 - 0.08), SPm, s.trim, false)
		P(m, "Steps", Vector3.new(7, 1.2, 4), O * CFrame.new(L * 0.05, 0.6, -Wd / 2 - 2), Enum.Material.Concrete, C(150, 148, 144), true)
		P(m, "DoorRoof", Vector3.new(7, 0.4, 3.6), O * CFrame.new(L * 0.05, fy + 9.6, -Wd / 2 - 1.6) * CFrame.Angles(math.rad(-14), 0, 0), s.roofMat, s.roof, false)
		P(m, "Plinth", Vector3.new(L + 0.4, 1.2, Wd + 0.4), O * CFrame.new(0, fy + 0.4, 0), Enum.Material.Concrete, C(132, 130, 126), false)
	elseif kind == "sauna" then
		P(m, "Chimney", Vector3.new(1.6, gh + 5, 1.6), O * CFrame.new(L * 0.3, top + (gh + 5) / 2 - 1, 1), Enum.Material.Metal, C(40, 40, 42), false)
		P(m, "Plinth", Vector3.new(L + 0.4, 1, Wd + 0.4), O * CFrame.new(0, fy + 0.3, 0), Enum.Material.Cobblestone, C(120, 118, 112), false)
	elseif kind == "fibarn" then
		P(m, "BarnDoor", Vector3.new(10, 9, 0.3), O * CFrame.new(0, fy + 4.5, -Wd / 2 - 0.16), Enum.Material.WoodPlanks, C(96, 90, 82), false)
	else
		P(m, "Cupola", Vector3.new(4.5, 4.5, 4.5), O * CFrame.new(0, top + gh + 2.6, 0), SPm, s.trim, false)
		P(m, "CupolaRoof", Vector3.new(6, 0.6, 6), O * CFrame.new(0, top + gh + 5.1, 0), s.roofMat, s.roof, false)
	end
	m.PrimaryPart = body m.Parent = parent
	return m, math.max(L, Wd) / 2
end
function M.buildings(kitName)
	local kit = BKIT[kitName or "newengland"] assert(kit, "no building kit " .. tostring(kitName) .. ": look up real photos of that region's houses and add one")
	local r = root() local BF = fresh(r, "Buildings") local ground = groundFn() local ob = backupFolder("OldBuildings") local log = {}
	local sites = {}
	for _, d in ipairs(workspace:GetDescendants()) do
		if d:IsA("Model") and d.Name:find("House") and not d:IsDescendantOf(r) then local ok, cf = pcall(function() return d:GetBoundingBox() end) if ok then sites[#sites + 1] = {d, cf.Position} end end end
	local placed = {}   -- 2026-12-10: buildings keep apart (an Ouninpohja barn was clipping into its house)
	local function seat(c, rad)
		for ring = 0, 140, 10 do for k = 0, (ring == 0 and 0 or 15) do
			local a = k / 16 * math.pi * 2 local x, z = c.X + math.cos(a) * ring, c.Z + math.sin(a) * ring local hi, ok = nil, true
			for _, q in ipairs(placed) do if (Vector2.new(x, z) - Vector2.new(q[1].X, q[1].Z)).Magnitude < q[2] + rad + 6 then ok = false break end end
			if not ok then continue end
			for _, o in ipairs({{0, 0}, {rad, rad}, {-rad, rad}, {rad, -rad}, {-rad, -rad}}) do local g, isR = ground(x + o[1], z + o[2]) if not g or isR then ok = false break end if not hi or g.Y > hi then hi = g.Y end end
			if ok then return Vector3.new(x, hi, z) end end end
	end
	local function roadDir(pos) local best, bd
		for k = 0, 35 do local a = k / 36 * math.pi * 2 local d = Vector3.new(math.cos(a), 0, math.sin(a))
			for rr = 14, 200, 5 do local _, isR = ground(pos.X + d.X * rr, pos.Z + d.Z * rr) if isR then if not bd or rr < bd then bd = rr best = d end break end end end
		return best or Vector3.new(0, 0, -1) end
	for i, s in ipairs(sites) do
		local pl = kit.plan[(i - 1) % #kit.plan + 1] local prev
		for j, b in ipairs(pl) do
			local want = j == 1 and s[2] or (prev + Vector3.new(58, 0, 20))
			local spec_ = kit.spec[b[1]] local need = math.sqrt((spec_.L / 2) ^ 2 + (spec_.W / 2) ^ 2) + 2
			local at = seat(want, need)
			if at then local d = roadDir(at) local yaw = math.atan2(-d.X, -d.Z) + math.pi + ((b[1] == "barn" or b[1] == "fibarn") and math.pi / 2 or 0)
				local _, rad = M.building(kit.spec[b[1]], (kit.kind and kit.kind[b[1]]) or b[1], b[2], at, yaw, b[3], BF) clearAround(at, rad + 8) placed[#placed + 1] = {at, need} prev = at log[#log + 1] = b[2] else prev = want end
		end
		s[1].Parent = ob
	end
	return "buildings: " .. table.concat(log, ", ")
end
-- separate buildings that overlap (placed before the spacing rule): later ones move away from earlier ones and re-seat on the ground
function M.unclash()
	local BF = root():FindFirstChild("Buildings") if not BF then return "no buildings" end
	local ground = groundFn() local list, moved = {}, 0
	for _, m in ipairs(BF:GetChildren()) do if m:IsA("Model") then local cf, sz = m:GetBoundingBox() list[#list + 1] = {m, cf.Position, math.sqrt((sz.X / 2) ^ 2 + (sz.Z / 2) ^ 2)} end end
	for i = 2, #list do
		local a = list[i]
		for _ = 1, 30 do
			local hit
			for j = 1, i - 1 do local b = list[j] local d = Vector2.new(a[2].X - b[2].X, a[2].Z - b[2].Z) if d.Magnitude < a[3] + b[3] + 4 then hit = {b, d} break end end
			if not hit then break end
			local dir = hit[2].Magnitude > 0.1 and hit[2].Unit or Vector2.new(1, 0)
			local nx, nz = a[2].X + dir.X * 8, a[2].Z + dir.Y * 8 local g, isR = ground(nx, nz)
			if not g or isR then nx, nz = a[2].X - dir.Y * 8, a[2].Z + dir.X * 8 g, isR = ground(nx, nz) end
			if not g or isR then break end
			local g0 = ground(a[2].X, a[2].Z) local dy = g0 and (g.Y - g0.Y) or 0
			a[1]:PivotTo(a[1]:GetPivot() + Vector3.new(nx - a[2].X, dy, nz - a[2].Z)) a[2] = Vector3.new(nx, a[2].Y + dy, nz) moved += 1
		end
	end
	return "buildings nudged apart: " .. moved .. " steps"
end
-- move scenery onto a changed ground surface (after a terrain rebuild of a convert map)
function M.resnap(oldHB)
	local r = root() local pn = hbParams()
	local po = RaycastParams.new() po.FilterType = Enum.RaycastFilterType.Include po.FilterDescendantsInstances = {oldHB}
	local function delta(p)
		local o = Vector3.new(p.X, 1500, p.Z)
		local a = workspace:Raycast(o, Vector3.new(0, -3000, 0), po) local b = workspace:Raycast(o, Vector3.new(0, -3000, 0), pn)
		if a and b then return b.Position.Y - a.Position.Y end
	end
	local n, big = 0, 0
	local function parts(folder)
		if not folder then return end
		local k = 0
		for _, d in ipairs(folder:GetDescendants()) do
			if d:IsA("BasePart") then local dl = delta(d.Position)
				if dl and math.abs(dl) > 0.03 then d.CFrame += Vector3.new(0, dl, 0) n += 1 big = math.max(big, math.abs(dl)) end
				k += 1 if k % 4000 == 0 then task.wait() end end
		end
	end
	local function models(folder)
		if not folder then return end
		for _, m in ipairs(folder:GetChildren()) do
			if m:IsA("Model") then local ok, cf = pcall(function() return m:GetBoundingBox() end)
				if ok then local dl = delta(cf.Position) if dl and math.abs(dl) > 0.03 then m:PivotTo(m:GetPivot() + Vector3.new(0, dl, 0)) n += 1 big = math.max(big, math.abs(dl)) end end end
		end
	end
	local V = r:FindFirstChild("Vegetation")
	if V then for _, n_ in ipairs({"Trees", "Undergrowth", "RoadsideGrass", "TreeHitboxes"}) do parts(V:FindFirstChild(n_)) end end
	parts(r:FindFirstChild("Spectators")) parts(r:FindFirstChild("Fences"))
	models(r:FindFirstChild("Bales")) models(r:FindFirstChild("Buildings")) models(r:FindFirstChild("Machines"))
	return ("resnapped=%d largest=%.2f"):format(n, big)
end
function M.rebuild(key, assetId, tag)   -- convert maps: swap in a rebuilt terrain, regenerate hitboxes, carry the scenery across
	local r = root() local old = r:FindFirstChild("Hitboxes") if old then old.Name = "HitboxesOld" end
	local out = {M.place(key, assetId, tag), M.hitboxes(key)}
	if old then out[#out + 1] = M.resnap(old) old:Destroy() end
	return table.concat(out, "\n")
end

-- ================================================================ 8. systems: Init, PaceNote Path, speed zones, pace notes, timing
local SZ = game:GetService("SerializationService")
local ES = game:GetService("EncodingService")
local SSS = game:GetService("ServerScriptService")
local function loadB64(name, parts)
	local t = {} for i = 1, parts do t[i] = get(M.RRC .. ("pipeline/%s_%02d.b64"):format(name, i)) end
	return SZ:DeserializeInstancesAsync(ES:Base64Decode(buffer.fromstring(table.concat(t))))
end
-- Preprod Init (unreleased features off via flags) for production/test stages. Payload predates the Call Script streaming fix:
-- re-apply that fix after an install (callout-brick-hiding-streaming-fix.md).
function M.preprod()
	local out = {}
	local old = SSS:FindFirstChild("Preprod Init") if old then old:Destroy() out[#out + 1] = "replaced existing Preprod Init" end
	local inst = loadB64("preprod_init", 3)[1] assert(inst and inst.Name == "Preprod Init", "preprod init payload wrong")
	inst.Enabled = true inst.Parent = SSS
	for _, s in ipairs(SSS:GetChildren()) do
		if s:IsA("Script") and s ~= inst and (s.Name == "Init" or s.Name == "Beta Init") then s.Enabled = false out[#out + 1] = s.Name .. " disabled" end
	end
	local sps = game:GetService("StarterPlayer").StarterPlayerScripts
	local o = sps:FindFirstChild("RacingLineAssist") if o then o:Destroy() end
	local rla = loadB64("racinglineassist", 1)[1] rla.Parent = sps
	out[#out + 1] = ("Preprod Init installed (%d descendants), RacingLineAssist %d chars"):format(#inst:GetDescendants(), #rla.Source)
	return table.concat(out, "; ")
end
-- hand-made notes must never change: name + position of every non-generated brick
function M.fingerprint(store)
	local pn = workspace:FindFirstChild("Pace Note System") local t = {}
	for _, p in ipairs(pn and pn:GetChildren() or {}) do
		if p:IsA("BasePart") and p:GetAttribute("Auto") == nil then t[#t + 1] = ("%s@%.1f,%.1f,%.1f"):format(p.Name, p.Position.X, p.Position.Y, p.Position.Z) end
	end
	table.sort(t)
	local fp = #t .. ":" .. string.format("%08x", (function(s) local h = 5381 for i = 1, #s do h = (h * 33 + s:byte(i)) % 4294967296 end return h end)(table.concat(t, "|")))
	local was = workspace:GetAttribute("RRC_NotesFingerprint")
	if store and not was then workspace:SetAttribute("RRC_NotesFingerprint", fp) end
	return fp, was
end
local function makePath(name, data, trimEnd)
	local old = workspace:FindFirstChild(name) if old then old.Parent = backupFolder("Old " .. name) end
	local f = Instance.new("Folder") f.Name = name
	f:SetAttribute("VMax", 180) f:SetAttribute("BrakeDec", 45) f:SetAttribute("Accel", 30) f:SetAttribute("LatGrip", 55)
	local nodes = data.nodes local n = #nodes
	if trimEnd and trimEnd > 0 then
		local acc = 0
		while n > 2 do local a, b = nodes[n], nodes[n - 1] acc += (Vector3.new(a[1], a[2], a[3]) - Vector3.new(b[1], b[2], b[3])).Magnitude n -= 1 if acc >= trimEnd then break end end
	end
	for i = 1, n do
		local p = Instance.new("Part") p.Name = tostring(i) p.Shape = Enum.PartType.Ball p.Size = Vector3.new(2, 2, 2)
		p.Anchored = true p.CanCollide = false p.CanTouch = false p.CanQuery = false p.CastShadow = false p.Transparency = 1
		p.Position = Vector3.new(nodes[i][1], nodes[i][2], nodes[i][3]) p.Parent = f
	end
	f:SetAttribute("Generator", M.VERSION)
	f.Parent = workspace
	return ("%s: %d nodes (racing line, %s)"):format(name, n, M.VERSION)
end
local function makeZones(pathName, data)
	local PF = workspace:FindFirstChild(pathName) assert(PF, "no " .. pathName)
	local zf = PF:FindFirstChild("SpeedZones") or Instance.new("Folder") zf.Name = "SpeedZones" zf.Parent = PF
	local removed = 0 for _, c in ipairs(zf:GetChildren()) do if c:GetAttribute("Auto") then c:Destroy() removed += 1 end end
	local LBL = { [55] = "1st", [85] = "2nd", [115] = "3rd", [145] = "4th", [170] = "5th" }
	for _, z in ipairs(data.zones) do
		local c = Instance.new("Configuration") c.Name = "Zone"
		c:SetAttribute("StartPos", Vector3.new(z.p0[1], z.p0[2], z.p0[3])) c:SetAttribute("EndPos", Vector3.new(z.p1[1], z.p1[2], z.p1[3]))
		c:SetAttribute("MaxKmh", z.kmh) c:SetAttribute("Label", LBL[z.kmh] or tostring(z.kmh)) c:SetAttribute("Auto", true) c.Parent = zf
	end
	return ("speed zones: %d (%d generated ones replaced)"):format(#data.zones, removed)
end
local NOTE_COL = { ["1"] = "d9534f", ["2"] = "f0934e", ["3"] = "f8d96d", ["4"] = "ffffcc", ["5"] = "8aab85", ["6"] = "7f8e64", H = "c0392b", S = "c0392b", B = "c0392b" }
local function makeNotes(data, tag)
	if not data.notes or #data.notes == 0 then return "no notes generated (hand-made notes untouched)" end
	local pn = workspace:FindFirstChild("Pace Note System")
	if not pn then pn = Instance.new("Folder") pn.Name = "Pace Note System" pn.Parent = workspace end
	local removed = 0
	for _, c in ipairs(pn:GetChildren()) do if c:GetAttribute("Auto") == tag then c:Destroy() removed += 1 end end
	for _, b in ipairs(data.notes) do
		local p = Instance.new("Part")
		p.Name = b.name p.Size = Vector3.new(1, 15, 40) p.Anchored = true p.CanCollide = false p.CanTouch = true p.CanQuery = true p.CastShadow = false
		p.Material = Enum.Material.Plastic p.Transparency = 0.5 p.Color = Color3.fromHex(NOTE_COL[b.name:sub(1, 1)] or "9fb4c8")
		local pos = Vector3.new(b.pos[1], b.pos[2] + 7, b.pos[3]) local dir = Vector3.new(b.dir[1], 0, b.dir[2])
		p.CFrame = CFrame.lookAt(pos, pos + Vector3.new(-dir.Z, 0, dir.X))
		local cv = Instance.new("BoolValue") cv.Name = "CVal" cv.Value = b.caution == true cv.Parent = p
		local dv = Instance.new("BoolValue") dv.Name = "DCVal" dv.Value = b.dontcut == true dv.Parent = p
		p:SetAttribute("Auto", tag) p:SetAttribute("NoteId", b.note) p:SetAttribute("Note", b.text)
		p.Parent = pn
	end
	return ("pace notes: %d bricks placed (%d earlier generated ones replaced)"):format(#data.notes, removed)
end
local function buildTiming(sysName, splits)
	local init = SSS:FindFirstChild("Preprod Init") or SSS:FindFirstChild("Beta Init") assert(init, "no Preprod Init / Beta Init")
	local B = require(init.ServerStorage.TimingSystemStageBuilder:Clone())
	local rep = B.build({ SystemName = sysName, Splits = splits })   -- playbook 11: at least 8 even splits on revamped maps
	local cfg = workspace:FindFirstChild("RRC Timing System")
	if cfg then local km = cfg:GetAttribute("StageLengthKm") cfg:SetAttribute("MeasuredLengthKm", km) cfg:SetAttribute("StageLengthKm", math.round(km * 50) / 100) end -- distances are halved
	return rep
end
-- path + zones + notes (+ Preprod Init and timing for overlay maps). opts: {init = false, timing = false}
function M.systems(key, opts)
	opts = opts or {} local cfg = mapcfg(key) local out = {}
	local function step(name, f) local ok, res = pcall(f) out[#out + 1] = (ok and "" or "FAILED ") .. name .. ": " .. tostring(res) return ok end
	local fp0 = M.fingerprint(true)
	local data = json("stages/" .. key .. "/sys.json")
	local dataB = cfg.second and json("stages/" .. key .. "/sys_b.json") or nil
	if opts.init ~= false and cfg.mode == "overlay" then step("preprod", M.preprod) end
	if dataB then
		local wes = workspace:FindFirstChild("Wes_Timing_System_3") local wesKeep = wes and wes:Clone()
		step("path B", function() return makePath("PaceNote Path", dataB, 0) end)
		step("zones B", function() return makeZones("PaceNote Path", dataB) end)
		step("notes B", function() return makeNotes(dataB, "B") end)
		if opts.timing ~= false then step("timing B", function() return buildTiming(dataB.system) end) end
		local tcfg = workspace:FindFirstChild("RRC Timing System") if tcfg then tcfg.Name = "RRC Timing System B" end
		local pb = workspace:FindFirstChild("PaceNote Path") if pb then local o = workspace:FindFirstChild("PaceNote Path B") if o then o:Destroy() end pb.Name = "PaceNote Path B" end
		if wesKeep then wesKeep.Parent = workspace end
	end
	if cfg.keepPath then out[#out + 1] = "path: kept (the owner's own PaceNote Path)"
	else step("path", function() return makePath("PaceNote Path", data, data.loop and 40 or 0) end) end
	step("zones", function() return makeZones("PaceNote Path", data) end)
	step("notes", function() return makeNotes(data, "A") end)
	if opts.timing ~= false and cfg.mode == "overlay" then step("timing", function() return buildTiming(data.system, cfg.splits) end) end
	local fp1, was = M.fingerprint(false)
	out[#out + 1] = (fp1 == (was or fp0)) and ("hand-made notes unchanged (" .. fp1 .. ")") or ("WARNING hand-made notes changed: " .. tostring(was or fp0) .. " -> " .. fp1)
	workspace:SetAttribute("RRC_Systems", M.VERSION .. " " .. key)
	CHS:SetWaypoint("RRC systems " .. key)
	return table.concat(out, "\n")
end

-- ================================================================ 9. everything, in order
function M.convert(key, assetId, tag, dens)
	local cfg = mapcfg(key) local out = {}
	local function step(name, f) local ok, res = pcall(f) out[#out + 1] = (ok and "" or "FAILED ") .. name .. ": " .. tostring(res) M._status = table.concat(out, "\n") return ok end
	if not step("terrain", function() return M.place(key, assetId, tag) end) then return table.concat(out, "\n") end
	if cfg.mode == "overlay" then
		step("hide", function() return M.hide(key) end)
		step("hitboxes", function() return M.hitboxes(key) end)
		step("backup", function() return M.backup(key) end)
	else
		step("hitboxes", function() return M.hitboxes(key) end)
		step("compare", M.compare)
		step("backup", function() return M.backup(key) end)
	end
	step("lighting", function() return M.lighting(key) end)
	step("scatter", function() return M.scatter(key, dens) end)
	if cfg.mode == "convert" then
		step("spectators", function() return M.spectators(key, 16) end)
		step("bales", M.bales) step("fences", M.fences) step("machines", M.machines)
		step("buildings", function() return M.buildings("newengland") end)
	else
		step("check", function() return M.check(key) end)
	end
	step("systems", function() return M.systems(key) end)
	CHS:SetWaypoint("RRC revamp " .. key)
	out[#out + 1] = (cfg.publish == "save") and "DONE. Save only, never publish (production map)." or "DONE. Test place: save and publish."
	return table.concat(out, "\n")
end
-- background run for long jobs (a single tool call times out after about 80 s): M.go(...) then poll M.status()
function M.go(key, assetId, tag, dens)
	M._status = "running" workspace:SetAttribute("RRC_RevampStatus", "running")
	task.spawn(function()
		local ok, res = pcall(M.convert, key, assetId, tag, dens)
		M._status = ok and res or ("FAILED: " .. tostring(res)) workspace:SetAttribute("RRC_RevampStatus", ok and "done" or "failed")
	end)
	return "started " .. key .. "; poll M.status()"
end
function M.status() return tostring(M._status or "idle") end
-- ================================================================ generated maps: extra imports and planted vegetation
-- M.placeExtra(key, assetId, metaFile): like M.place, but adds the import's meshes to MapMeshes without clearing it
-- (a big generated terrain comes as several uploads). metaFile = "meta_g.json" (keys index -> key).
function M.placeExtra(key, assetId, metaFile)
	local cfg = mapcfg(key) local L = LOOKS[cfg.look]
	local mt = json("stages/" .. key .. "/" .. metaFile)
	local m = game:GetService("InsertService"):LoadAsset(assetId) m.Parent = workspace
	local mk = {}
	for _, d in ipairs(m:GetDescendants()) do if d:IsA("MeshPart") and d.Name:sub(1, 6) == "Marker" then mk[d.Name:sub(1, 7)] = d.Position end end
	assert(mk.MarkerA and mk.MarkerB and mk.MarkerC, "markers missing")
	local o = mk.MarkerA local x = (mk.MarkerB - o).Unit local z = (mk.MarkerC - o).Unit local y = z:Cross(x)
	local scale = (mk.MarkerB - o).Magnitude / 500
	local Minv = CFrame.fromMatrix(o, x, y, z):Inverse()
	local r = root() local mm = r:FindFirstChild("MapMeshes") or Instance.new("Folder") mm.Name = "MapMeshes" mm.Parent = r
	local n = 0
	for _, d in ipairs(m:GetDescendants()) do
		if d:IsA("MeshPart") and d.Name:sub(1, 6) ~= "Marker" then
			local layer, idx = d.Name:match("^(%a+)(%d*)_")
			if layer then
				local cf = Minv * d.CFrame
				d.Anchored = true d.CanCollide = false d.CanTouch = false d.CanQuery = false d.CastShadow = false
				d.Size = d.Size / scale d.CFrame = CFrame.new(cf.Position / scale) * cf.Rotation d.Color = W
				local okey = (idx ~= "" and mt.keys) and mt.keys[idx] or nil
				d:SetAttribute("Key", okey) d:SetAttribute("Layer", layer) d:SetAttribute("Gen", metaFile)
				M.paintLayer(d, L, layer, okey, cfg)
				local f = mm:FindFirstChild(layer) if not f then f = Instance.new("Folder") f.Name = layer f.Parent = mm end
				d.Parent = f n += 1
				if n % 300 == 0 then task.wait() end
			end
		end
	end
	m:Destroy()
	return ("extra terrain parts=%d scale=%.4f"):format(n, scale)
end
-- M.plant(key, planFile): cards from a plan made in Python ("kind x y z hscale yaw" per line); y = ground height.
-- Trees within M.TRUNK_REACH of the road get exactly one trunk cylinder. Folder per plan file.
function M.plant(key, planFile, folderName)
	local r = root() local VG = r:FindFirstChild("Vegetation") or Instance.new("Folder") VG.Name = "Vegetation" VG.Parent = r
	local out = VG:FindFirstChild(folderName) if out then out:Destroy() end
	out = Instance.new("Folder") out.Name = folderName
	local TF = trunkFolder() local tmpl = card() local nearRoad = nearRoadFn(key)
	local txt = get(M.BASE .. "stages/" .. key .. "/" .. planFile)
	local n, trunks = 0, 0 local chunk = Instance.new("Folder") chunk.Name = "c0"
	for line in txt:gmatch("[^\n]+") do
		local tk = string.split(line, " ")
		local kind, x, y, z, hs, yaw, sh, tint = tk[1], tk[2], tk[3], tk[4], tk[5], tk[6], tk[7], tk[8]
		local k = K[kind]
		if k then
			x, y, z, hs, yaw = tonumber(x), tonumber(y), tonumber(z), tonumber(hs), tonumber(yaw)
			local h = (k[3] + (k[4] - k[3]) * hs) local w = h * k[2]
			local p = tmpl:Clone() p.Name = k[1] p.Size = Vector3.new(w, h, w)
			local sink = NOTRUNK[kind] and 0.6 or 0.9
			p.CFrame = CFrame.new(x, y + h * 0.47 - sink, z) * CFrame.Angles(0, yaw, 0)
			p.CastShadow = sh == "s"
			local sa = Instance.new("SurfaceAppearance") sa.ColorMap = "rbxassetid://" .. k[5] sa.RoughnessMap = "rbxassetid://" .. MATTE sa.AlphaMode = Enum.AlphaMode.Transparency
			if tint and tint ~= "" then local c3 = string.split(tint, ",") sa.Color = Color3.fromRGB(tonumber(c3[1]), tonumber(c3[2]), tonumber(c3[3])) end
			sa.Parent = p p.Parent = chunk n += 1
			if not NOTRUNK[kind] and h >= 16 and nearRoad(Vector3.new(x, y, z), M.TRUNK_REACH) then makeTrunk(Vector3.new(x, y, z), h, TF) trunks += 1 end
			if n % 1500 == 0 then chunk.Parent = out chunk = Instance.new("Folder") chunk.Name = "c" .. n task.wait() end
		end
	end
	chunk.Parent = out out.Parent = VG
	return ("%s: cards=%d trunks=%d"):format(folderName, n, trunks)
end
return M
