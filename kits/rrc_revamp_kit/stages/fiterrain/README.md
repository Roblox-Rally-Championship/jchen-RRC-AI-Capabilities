# fiterrain — Finland ground replacement (2026-12-10)

Replaces the ground of the Finland overlay maps (Kaskisentie, Ouninpohja) with a new TIN; the road wedges stay as the
road hitboxes. Built from the Poland terrain2 pipeline.

Studio (module RRC_FI_Terrain.lua):  T.setup{stage=..., triFolders={workspace.TriangleTerrain}}
  T.dump()  T.dumpFill()  T.dumpExt()          -> road/ground/fill/ext road triangles to the kit server
Sandbox, in the stage folder (env FULL=1 BAND=100000 EXT=2.5 POLAND_DATA=./ POLAND_OUT=. ; Kaskisentie also
COLSTEP=12 COLBANDS=0,1.6,3.0,4.6,6.5,10,14 ROCKNY=0.72):
  build_mesh.py  heights.py  export.py  collision.py  col_fix.py  gap_wedges.py  collision.py  col_fix.py
  plan_veg.py (DENS)  edge_pts.py  props_plan.py <stage>  (needs path.txt from the PaceNote Path)
Upload ground_*/overlay_* + col/poland_col_a/b + colfix as Models, then in Studio:
  T.place(groundIds, overlayIds)  T.collision(colIds, fixId)  T.retire()  T.resettle()
  T.plant("veg_plan.txt","TIN")  T.props("props_plan.txt")  T.gates()

heights.py: Finnish roadside profile (shallow ditch most of the way, low bank only on slopes), despike (thin rock
blades) and desteep (cliffs/terraces -> rounded slopes, >12 studs from the road), EXT: TIN runs 2.5 studs under the
fill, 0.2 below it, so there is no crack at the seam.
