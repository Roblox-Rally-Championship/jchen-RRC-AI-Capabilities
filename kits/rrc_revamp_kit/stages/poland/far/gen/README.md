# Far landscape generator (Poland SS2 Baranowo / SS3 Lejno, 2026-12-10)
Sandbox scripts (python 3, numpy, scipy, trimesh, opencv). Paths inside point at the session sandbox
(/home/claude/data_<stage>/road_tris.txt, /mnt/user-data/uploads/.../<stage>_v5/ground_*.glb, seam/jump/trans GLBs) — change before reuse.
- far.py <stage> <outdir>   env EXT (5000), NEAR (700): far land TIN, lakes, fields, forest canopy, road network (network.py), trees list, houses list, GLBs with markers
- network.py: road ends at the map edge -> routed far roads -> villages (MST links), land flattened under roads, houses/barns/churches, avenue trees
- thin.py <stage>: thins fringe.json rows; clear.py <stage>: drops trees on far roads / in houses (keeps avenue rows 3/4)
- Studio: terrain2/place_far.lua (M.place(ids, reset), M.fringe(url)), terrain2/far_villages.lua (houses.json)
