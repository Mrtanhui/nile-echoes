"""Apply the captured pedal stroke to a live camera job, after assembling its scene.
This file is optional. A standard Photograph job keeps an asset-backed fallback.
No changes to shared render code, mesh indices, existing photographs or motion banks.
"""
import base64,json,runpy,sys
from pathlib import Path
sys.dont_write_bytecode=True
import bpy
import numpy as np
from bpy.app.handlers import persistent
from mathutils import Matrix

job=Path(sys.argv[sys.argv.index('--')+1])
data=json.loads(job.read_text())
frames=data.get('pedal',[])
@persistent
def replace_bikes(*_):
    if not frames:return
    changed=0
    for row,packed,bits in frames:
        original=data['items'][row]
        mat=np.asarray(original[1:13]).reshape(3,4)
        for ob in bpy.context.scene.objects:
            if ob.get('meshIndex',-1)!=original[0]:continue
            if np.max(np.abs(np.asarray(ob.matrix_world)[:3]-mat))>.001:continue
            poses=np.frombuffer(base64.b64decode(bits,validate=True),dtype='3f2,2u1')['f0']
            if len(ob.data.vertices)!=len(poses) or not np.isfinite(poses).all():
                raise ValueError('Invalid pedal pose')
            if ob.data.users>1:ob.data=ob.data.copy()
            ob.data.vertices.foreach_set('co',np.ascontiguousarray(poses,dtype='f4').reshape(-1))
            ob.data.update()
            ob.matrix_world=Matrix(np.vstack([np.asarray(packed).reshape(3,4),[0.,0.,0.,1.]]))
            ob['自行车实时姿势']=True
            changed+=1
            break
    print('LIVE PEDALS',changed,'/',len(frames),flush=True)
    frames.clear()
if frames:
    bpy.app.handlers.render_pre.append(replace_bikes)
    bpy.app.handlers.save_pre.append(replace_bikes)
runpy.run_path(str(Path(__file__).with_name('Photograph.py')),run_name='__main__')
