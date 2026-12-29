"""Run via Blender -b file.blend --python-exit-code 1 -P check-camera.py."""
import json, math
from pathlib import Path
import bpy
import numpy as np
scene=bpy.context.scene
out=Path(bpy.data.filepath).parent
info=json.loads((out / 'Nile.json').read_text())
report=json.loads((out/'NileSurfaces.json').read_text())
assert scene.render.engine=='CYCLES'
assert (scene.render.resolution_x,scene.render.resolution_y)==(info['width'],info['height'])
assert scene.render.resolution_percentage==100
assert scene.cycles.samples==info['samples'] and scene.cycles.use_denoising
assert scene.render.image_settings.file_format=='PNG' and scene.render.image_settings.color_depth=='16'
if info.get('spareGPU'):
    assert scene.cycles.device=='CPU' and scene.render.threads_mode=='FIXED'
if info['width']>=3840 and info['samples']>=128:
    assert scene.cycles.adaptive_min_samples>=24 and scene.cycles.adaptive_threshold<=.01201
    assert scene.cycles.max_bounces>=7 and scene.cycles.glossy_bounces>=4
cam=scene.camera
assert cam and cam.data.dof.use_dof==bool(info.get('lensFocus'))
if info.get('lensFocus'):
    assert abs(cam.data.dof.focus_distance-info['lensFocus'])<1e-4
    assert abs(cam.data.dof.aperture_fstop-info['fstop'])<1e-4
    assert cam.data.dof.aperture_blades==8
    if info.get('studio'):
        assert all(any(ob.type=='LIGHT' and ob.name.startswith(prefix) and ob.data.type=='AREA' for ob in scene.objects)
                   for prefix in ('白纱','青布','后侧柔光'))
        fitted=[o for o in scene.objects if o.type=='MESH' and o.get('近景服饰与眼睛',0)]
        assert fitted and all('虹膜坐标' in o.data.attributes and '衣料原位' in o.data.attributes for o in fitted)
        assert all(any(m and m.name.startswith('虹膜 · ') for m in o.data.materials) for o in fitted)
        if int(info['era'])==1:
            for o in fitted:
                kinds=[m.type for m in o.modifiers]
                assert o.get('接缝控制点',0)>0 and kinds.index('WELD')<kinds.index('SUBSURF')
                seam=next(m for m in o.modifiers if m.type=='WELD')
                assert seam.show_render and seam.vertex_group in o.vertex_groups and seam.merge_threshold<.00003
        assert sum(len(ob.data.curves) for ob in scene.objects if ob.type=='CURVES' and ob.name.startswith('近景发丝'))>1000
assert np.max(np.abs(np.array(cam.location)-info['eye']))<.0001
assert abs(math.degrees(cam.data.angle)-info['fov'])<.002
forward=-np.asarray(cam.matrix_world)[:3,2]
ref=np.asarray(info['target'])-np.asarray(info['eye'])
assert np.dot(forward,ref/np.linalg.norm(ref))>.999999
images=[im for im in bpy.data.images if im.users and im.type not in ('COMPOSITING','RENDER_RESULT')]
unpacked=[im.name for im in images if not im.packed_file]
assert not unpacked,unpacked
assert any(im.name.startswith('天光 · 西岸') for im in images)
assert {im.get('NE index') for im in images if im.get('NE index') is not None}==set(report['layers'])
effects=[e.node_group for e in scene.compositor_effects if e.enable_for_render]
assert effects
graph=effects[0]
assert any(n.bl_idname=='CompositorNodeRLayers' and n.outputs['Image'].is_linked for n in graph.nodes)
assert any(n.bl_idname=='NodeGroupOutput' and n.inputs[0].is_linked for n in graph.nodes)
native=[entry for entry in info.get('lights',()) if len(entry)==8]
lamps=[ob for ob in scene.objects if ob.type=='LIGHT' and ob.name.startswith('UE · 补光')]
assert len(lamps)==len(native)
beam=[entry for entry in info.get('lights',()) if len(entry)==12]
sources=[ob for ob in scene.objects if ob.type=='LIGHT' and ob.name.startswith('行车灯 · ')]
assert len(beam)==len(sources)
for expected in beam:
    ob=min(sources,key=lambda light:np.linalg.norm(np.asarray(light.location)-expected[:3]))
    sources.remove(ob)
    assert ob.data.type=='SPOT' and np.allclose(ob.location,expected[:3],rtol=0,atol=1e-4)
    assert np.dot(-np.asarray(ob.matrix_world)[:3,2],np.asarray(expected[8:11])/np.linalg.norm(expected[8:11]))>.99999
for expected in native:
    ob=min(lamps,key=lambda light:np.linalg.norm(np.asarray(light.location)-expected[:3]))
    lamps.remove(ob)
    assert np.allclose(ob.location,expected[:3],rtol=0,atol=1e-4)
    assert math.isclose(ob.data.energy,expected[3],abs_tol=1e-4)
    assert np.allclose(ob.data.color,expected[4:7],atol=1e-5)
    assert ob.data.use_custom_distance and math.isclose(ob.data.cutoff_distance,expected[7],abs_tol=1e-4)
stats=dict(version=bpy.app.version_string,engine=scene.render.engine,objects=len(scene.objects),packed=len(images),
           dimensions=[scene.render.resolution_x,scene.render.resolution_y],device=scene.cycles.device,samples=scene.cycles.samples,
           depth=int(scene.render.image_settings.color_depth),denoise=bool(scene.cycles.use_denoising),
           threshold=round(scene.cycles.adaptive_threshold,6),bounces=scene.cycles.max_bounces,
           native_fixtures=len(native),vehicle_spots=len(beam),focus=info.get('lensFocus'),aperture=info.get('fstop'),
           hair_curves=sum(len(ob.data.curves) for ob in scene.objects if ob.type=='CURVES' and ob.name.startswith('近景发丝')),
           portrait_materials=sum(ob.get('近景服饰与眼睛',0) for ob in scene.objects),
           garment_seams=sum(ob.get('接缝控制点',0) for ob in scene.objects),
           min_samples=scene.cycles.adaptive_min_samples,glossy_bounces=scene.cycles.glossy_bounces,
           detail_layers=len(report['layers']),detail_materials=report['materials'],sites=[n.bl_idname for n in graph.nodes],
           fov=math.degrees(cam.data.angle),eye=list(cam.location),aim=forward.tolist(),compositor=graph.name,
           project_path=bpy.data.filepath,relative_output=scene.render.filepath)
print("NILE VERIFY",stats)
(out/'reopened.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
