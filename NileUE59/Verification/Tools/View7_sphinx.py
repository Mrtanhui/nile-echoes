"""Use the source's unobstructed 'front' shot in the ancient map, preserving the stored 'king' camera until saved."""
from pathlib import Path
import json,runpy
import unreal as u
def show():
    tools=Path(__file__).resolve().parent
    s=u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if s.get_editor_world().get_path_name().split('.')[0]!='/Game/NileWorkshop/Maps/NileAncient':
        raise ValueError('请先打开 NileAncient')
    evidence=json.loads((tools.parent/'Records/Evidence.json').read_text(encoding='utf-8'))
    pose=next(x for x in evidence['old']['renders'] if x['shot']=='old_0_front.png')
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    all_actors=actors.get_all_level_actors()
    marker=next(o for o in all_actors if 'NileCamera_king' in [str(t) for t in o.get_editor_property('tags')])
    cam=marker.get_component_by_class(u.CameraComponent)
    eye=u.Vector(*pose['eye_cm'])
    rot=u.Rotator(roll=0.,pitch=pose['pitch'],yaw=pose['yaw'])
    with u.ScopedEditorTransaction('尼罗河回声 · 狮身人面像正面机位'):
        runpy.run_path(str(tools/'lighting.py'))['apply'](0,all_actors)
        marker.modify();cam.modify()
        marker.set_actor_location_and_rotation(eye,rot,False,True)
        cam.set_field_of_view(float(pose['fov']))
        s.set_level_viewport_camera_info(eye,rot)
        actors.set_selected_level_actors([marker])
    u.log('已使用石像正面机位，撤销可回到门楣下的原机位。')
if __name__=='__main__':show()
