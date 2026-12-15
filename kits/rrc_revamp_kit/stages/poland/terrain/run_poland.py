"""One-command generation for the Poland Test Stage roadside terrain.
Inputs (from T.dump() in Studio, staged into POLAND_DATA): road_tris.txt, ground_tris.txt, extroad_tris.txt
Outputs (POLAND_OUT): poland_ground_g2a.glb, poland_ground_g2b.glb, poland_overlay_g2.glb,
                      col/plates_0..3.txt, col/poland_col_a.glb, col/poland_col_b.glb, col/poland_colfix.glb,
                      col/wedge_tris.txt, col/wedge_chunks.txt
Needs: pip install --break-system-packages shapely triangle trimesh scipy pillow
Run:   POLAND_DATA=<dir with *_tris.txt>/ POLAND_OUT=<out dir> python3 run_poland.py
"""
import subprocess, os, sys, shutil
here=os.path.dirname(os.path.abspath(__file__)); out=os.environ.setdefault('POLAND_OUT','/mnt/user-data/outputs/poland')
os.makedirs(out+'/col',exist_ok=True)
env=dict(os.environ, PYTHONHASHSEED='1')
def run(*a):
    print('>>',' '.join(a)); subprocess.run([sys.executable,*a],cwd=here,env=env,check=True)
run('build_mesh.py','pa700')   # TIN: road-distance rings, no quality flag (q runs out of memory)
run('heights.py')              # base = old ground, + bank/ditch/flat profile per road side
run('export.py')               # ground chunks A/B + overlay (soil band, verge)
for f in ['poland_ground_g2a.glb','poland_ground_g2b.glb','poland_overlay_g2.glb']:
    if os.path.exists(os.path.join(here,f)): shutil.copy(os.path.join(here,f),out)
run('collision.py')            # plates 0-14 studs + per-side collision meshes
run('col_fix.py')              # split chunks whose hull reaches the road
print('done ->',out)
