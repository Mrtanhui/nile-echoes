"""Compare Cycles' physical lens against the UE level authoring inputs.
Loads only the actual camera objects and projects test points using Blender's
own render matrix. This is a calibration check, separate from any gameplay test.
"""
from pathlib import Path
import json,math
import bpy
import numpy as np
A=Path(__file__).resolve().parents[1]
W,H=3840,2160
sysmeta=json.loads((A.parent/'Reports/TwoStars-map.json').read_text())
views=json.loads((A.parent/'Tools/reference_views.json').read_text())
shots=json.loads((A/'Checks/preflight.json').read_text())['shots']
assert sysmeta['ok'] and sysmeta['readback']['cameras']==4 and len(views)==4
def norm(a):return a/np.linalg.norm(a)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
report={'source':'Blender projection vs UE 5.9 authoring parameters, no live viewport pixels used','level':sysmeta['level'],'engine':sysmeta['engine'],'viewport':[W,H],'cameras':[]}
for i,ref in enumerate(views):
    key=ref['name']
    assert sysmeta['cameras'][i]==dict(index=i,**ref)
    original=json.loads((A/'Reference/Cameras'/f'{key}.json').read_text())
    assert all(ref[k]==original[k] for k in ('name','era','day','eye','target','fov'))
    with bpy.data.libraries.load(str(A/shots[key]['scene']),link=False) as (source,loaded):
        assert len(source.cameras)==1 and '镜头 · '+key in source.objects
        loaded.objects=['镜头 · '+key]
    cam=loaded.objects[0]
    s.collection.objects.link(cam);s.camera=cam
    bpy.context.view_layer.update()
    assert cam.type=='CAMERA' and cam.data.type=='PERSP' and cam.data.sensor_fit=='HORIZONTAL'
    assert cam.parent is None and not cam.constraints
    mat=cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(),x=W,y=H,scale_x=1.,scale_y=1.)
    view=np.linalg.inv(np.asarray(cam.matrix_world,dtype='f8'))
    projection=np.asarray(mat,dtype='f8')@view
    # UE stores camera coordinates in centimetres and has +Y to the right.
    # The incoming game and Blender use metres and opposite handedness.
    flip=np.array([100.,-100.,100.])
    eye=np.asarray(ref['eye'])*flip
    target=np.asarray(ref['target'])*flip
    forward=norm(target-eye)
    right=norm(np.cross([0.,0.,1.],forward))
    up=np.cross(forward,right)
    tan_h=math.tan(math.radians(ref['fov'])*.5)
    errors=[]
    depths=[.75,2.,8.,44.,200.]
    for m in depths:
        for v in np.linspace(-1,1,5):
            for u in np.linspace(-1,1,9):
                point=eye+100.*m*(forward+right*tan_h*u+up*tan_h*H/W*v)
                clip=projection@np.r_[point/flip,1.]
                assert clip[3]>0.
                ndc=clip[:2]/clip[3]
                error=np.linalg.norm((ndc-[u,v])*[W/2,H/2])
                errors.append(float(error))
    assert max(errors)<.025,(key,max(errors))
    report['cameras'].append(dict(index=i,name=key,era=ref['era'],day=ref['day'],fov=ref['fov'],camera=cam.name,projections=len(errors),
        depth_m=depths,max_pixel_error=max(errors),mean_pixel_error=float(np.mean(errors)),source_fields_identical=True))
    print(key,len(errors),max(errors),flush=True)
report['max_pixel_error']=max(q['max_pixel_error'] for q in report['cameras'])
report['total_test_points']=sum(q['projections'] for q in report['cameras'])
(A/'Checks/projection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
