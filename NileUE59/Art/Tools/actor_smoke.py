from pathlib import Path
import bpy,sys,json
sys.dont_write_bytecode=True
A=Path(__file__).resolve().parents[1]
B=A.parents[1]/'Nile-光影试玩-01'
R=B/'试玩/尼罗河回声·光影试玩.app/Contents/Resources'
sys.path.insert(0,str(A/'Tools'))
from cast import place_actor
src=next((B/'Blender-写实试渲/工程').glob('03*.blend'))
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
s=bpy.context.scene
r=place_actor(s,json.loads((B/'Blender-写实试渲/机位/hero.json').read_text()),2241)
print('ACTOR',r,flush=True)
s.camera.data.dof.use_dof=False
s.render.resolution_x=768;s.render.resolution_y=432;s.cycles.device='CPU';s.cycles.samples=5;s.cycles.adaptive_min_samples=2
s.render.filepath=str(A/'Studies'/'hero-cast.png')
bpy.ops.render.render(write_still=True)
