"""Run registered camera and lighting commands on a new, non-saving editor session."""
import os,runpy,json,sys,traceback,math
from pathlib import Path
import unreal as u
tools=Path(__file__).resolve().parent
dest=Path(os.environ['NILE_VIEW_DIR'])
which=os.environ['NILE_VIEW_ERA']
assert which in ('NileModern','NileAncient')
entry=runpy.run_path(str(tools/'Menu.py'))
test={'map':which,'engine':u.SystemLibrary.get_engine_version(),'ok':False,'views':[],'lights':[]}
def run(action):
    src=entry['menu_source'](action)
    exec(compile(src,'nile-workshop-menu','exec'),{})
def tags(o):return [str(x)for x in o.get_editor_property('tags')]
try:
    a=u.get_editor_subsystem(u.EditorActorSubsystem)
    editor=u.get_editor_subsystem(u.UnrealEditorSubsystem)
    test['registered']=entry['install']()
    assert test['registered']==len(entry['ACTIONS'])
    run(which)
    assert editor.get_editor_world().get_path_name().split('.')[0]=='/Game/NileWorkshop/Maps/'+which
    items=list(a.get_all_level_actors())
    sun=next(q for q in items if any(t.startswith('NileLight_Sun') for t in tags(q))).get_component_by_class(u.DirectionalLightComponent)
    dome=next(q for q in items if any(t.startswith('NileLight_Dome') for t in tags(q))).get_component_by_class(u.StaticMeshComponent)
    power=runpy.run_path(str(tools/'lighting.py'))['POWER']
    def light(day):
        reading=float(sun.get_editor_property('intensity'))
        assert abs(reading-power[day])<.001,reading
        mat=dome.get_material(0).get_name()
        assert mat=='M_West'+str(day),mat
        return [round(reading,3),mat]
    if which=='NileModern':
        shots=[('View1_street',0),('View2_hero',0),('View3_night',2)]
        models=json.loads((tools.parent/'Records/characters.json').read_text())
        model=next(o for o in items if 'NileCast' in tags(o)).get_component_by_class(u.StaticMeshComponent)
    else:
        shots=[('View4_river',0),('View5_market',0),('View6_dusk',1),('View7_sphinx',0)]
    for name,day in shots:
        run(name)
        selected=list(a.get_selected_level_actors())
        assert len(selected)==1,name
        marker=selected[0]
        shot=name.split('_')[1]
        expected='king' if shot=='sphinx'else shot
        assert 'NileCamera_'+expected in tags(marker),(name,tags(marker))
        cam=marker.get_component_by_class(u.CameraComponent)
        pos=marker.get_actor_location();xyz=[float(v)for v in (pos.x,pos.y,pos.z)]
        rot=marker.get_actor_rotation()
        fov=float(cam.get_editor_property('field_of_view'))
        result=dict(action=name,camera=expected,light=light(day),eye_cm=xyz,angle=fov)
        if which=='NileModern':
            mesh=model.get_editor_property('static_mesh').get_name()
            assert models[shot]['asset']==mesh
            result['character']=mesh
        if shot=='sphinx':
            refs=json.loads((tools.parent/'Records/Evidence.json').read_text())['old']['renders']
            ref=next(r for r in refs if r['shot']=='old_0_front.png')
            result['cm_error']=math.dist(xyz,ref['eye_cm'])
            assert result['cm_error']<.02 and abs(fov-ref['fov'])<.0001
            for current,wanted in ((rot.pitch,ref['pitch']),(rot.yaw,ref['yaw'])):
                assert abs((float(current)-wanted+180)%360-180)<.0001
        test['views'].append(result)
    for name,day in [('Night',2),('Day',0),('GoldenHour',1)]:
        run(name);test['lights'].append([name,light(day)])
    test['ok']=True
except BaseException:
    test['error']=traceback.format_exc()
    u.log_error(test['error'])
finally:
    (dest/(which+'.json')).write_text(json.dumps(test,indent=2,ensure_ascii=False))
    u.log('NILE TEST VIEWS '+which+' '+str(test['ok']))
# A fresh editor process closes without saving level or content assets.
