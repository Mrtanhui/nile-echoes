from pathlib import Path
import bpy,sys,json
sys.dont_write_bytecode=True
A=Path(__file__).resolve().parents[1]
B=A.parents[1]/'Nile-光影试玩-01'
R=B/'试玩/尼罗河回声·光影试玩.app/Contents/Resources'
sys.path.insert(0,str(A/'Runtime'))
from NileSurface import install_materials
src=next((B/'Blender-写实试渲/工程').glob('01*.blend'))
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
s=bpy.context.scene
r=install_materials(s,R/'Data',layers_dir=A/'Runtime')
print('PBR',r['materials'],r['layers'],r['projection'],r['uv'],r['ao'],flush=True)
r2=install_materials(s,R/'Data',layers_dir=A/'Runtime')
assert r['materials']>60 and r2['materials']==0 and r2['already']==r['materials']
s.render.resolution_x=640;s.render.resolution_y=360;s.cycles.device='CPU';s.cycles.samples=3;s.cycles.adaptive_min_samples=1
s.render.filepath=str(A/'Studies'/'street-pbr.png')
bpy.ops.render.render(write_still=True)
