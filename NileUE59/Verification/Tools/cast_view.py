"""Place one observed protagonist pose in the native environment; the game keeps all animations."""
from pathlib import Path
import json,unreal as u
D=Path(__file__).resolve().parent.parent
ROOT='/Game/NileWorkshop'
def select(shot,actors=None):
    models=json.loads((D/'Records/characters.json').read_text(encoding='utf-8'))
    if shot not in models:raise ValueError('未知人物机位')
    if actors is None:
        actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    subjects=[ob for ob in actors if 'NileCast' in [str(s) for s in ob.get_editor_property('tags')]]
    if len(subjects)!=1:raise ValueError('现代场景必须含有一个主角对象')
    row=models[shot];obj=subjects[0]
    m=u.load_asset(ROOT+'/Meshes/Cairo/'+row['asset']);assert m,row
    comp=obj.get_component_by_class(u.StaticMeshComponent)
    if m!=comp.get_editor_property('static_mesh'):
        obj.modify();comp.modify()
        assert comp.set_static_mesh(m)
        obj.set_actor_location(u.Vector(*row['pivot']),False,True)
        obj.set_actor_label('主角   '+row['label'])
    return row['asset']

def show(shot,day):
    import runpy
    scene=u.get_editor_subsystem(u.UnrealEditorSubsystem)
    target='NileAncient' if shot in ('river','dusk','market','waterfront') else 'NileModern'
    world=scene.get_editor_world()
    if world.get_path_name().split('.')[0]!=ROOT+'/Maps/'+target:
        raise ValueError('请在相应关卡运行此脚本，当前需要打开 '+target)
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    all_actors=actors.get_all_level_actors()
    marker=next(ob for ob in all_actors if 'NileCamera_'+shot in [str(t) for t in ob.get_editor_property('tags')])
    with u.ScopedEditorTransaction('尼罗河回声 · 镜头和环境'):
        if target=='NileModern':
            select(shot if shot in ('hero','night') else 'street',all_actors)
        lighting=runpy.run_path(str(Path(__file__).with_name('lighting.py')))
        lighting['apply'](day,all_actors)
        scene.set_level_viewport_camera_info(marker.get_actor_location(),marker.get_actor_rotation())
        actors.set_selected_level_actors([marker])
    u.log('已应用机位 '+marker.get_actor_label()+'，选中相机可检查原始视场角。')
if __name__=='__main__':show(NILE_SHOT,NILE_DAY)
