"""Author runtime lighting and photographic vantage points from the shipped playtest.
Run inside UE 5.9 with the new Nile project. Keeps the editable Workshop levels separate.
"""
import json, math, traceback
from pathlib import Path
import unreal as ue

root=Path(__file__).resolve().parents[1]
out=root/'Reports'/'TwoStars-map.json'
dest='/Game/NileGame/Maps/TwoStars'
shots=root/'Tools'/'reference_views.json'
meta=dict(level=dest,engine=ue.SystemLibrary.get_engine_version(),lights=[],cameras=[])
level=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
editor=ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
def position(p):
    return ue.Vector(p[0]*100,-p[1]*100,p[2]*100)
def add(cls,label,xyz,folder,tags,rotation=None):
    actor=actors.spawn_actor_from_class(cls,position(xyz),rotation or ue.Rotator())
    if actor is None: raise RuntimeError(label)
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.set_editor_property('tags',[ue.Name(t) for t in tags])
    return actor
# UE light intensities are in lumen. The game shader's energy convention is
# converted in UNileViewport. Keep emitters close to real objects, at the entrance
# side of lintels. There is no moving sunlight or AO in the baked cards.
points=[
 (1,"Lamp · Atelier",          (368.015,-221.20,4.39), (1.00,.436,.151), 4.65, 850),
 (1,"Display · Negatives",     (364.48,-222.04,3.92),  (.53,.793,1.00), 3.15, 430),
 (1,"Window · Street cafe",    (371.72,-221.20,3.83), (1.00,.48,.194), 4.25, 660),
 (1,"Barber · Blue glass",     (354.80,-221.33,4.11), (.165,.72,1.00), 3.65, 610),
 (1,"Tray · Brass and linen",  (354.60,-241.45,4.36), (1.00,.392,.153),3.54, 580),
 (1,"Bakery · Pots and bread", (385.35,-221.28,4.07), (1.00,.493,.183),4.30, 510),
 (1,"Garland · East corner",   (338.61,-224.33,4.89), (1.00,.55,.272), 5.10, 850),
 (1,"Garland · West corner",   (384.78,-239.37,4.90), (1.00,.45,.226), 4.85, 730),
 (0,"Wick · Mooring",          (360.86,-220.62,2.48), (1.00,.355,.088),4.24, 308),
 (0,"Wick · Launch",           (342.84,-223.06,2.42), (1.00,.341,.113),4.18, 260),
 (0,"Basket · Bakers",         (383.58,-244.54,3.22), (1.00,.428,.117),4.10, 487),
 (0,"Kiln · Old pots",         (392.26,-244.30,3.11), (1.00,.285,.096),4.52, 446),
 (0,"Oil · Registry",          (367.53,-244.65,3.31), (1.00,.503,.179),3.61, 398),
 (0,"Loom · Front",            (361.85,-244.57,3.19), (1.00,.393,.106),4.10, 386),
 (0,"Wick · Old house",        (354.63,-244.46,3.05), (1.00,.331,.118),4.04, 360),
]
try:
    if ue.EditorAssetLibrary.does_asset_exist(dest):
        if not level.load_level(dest):raise RuntimeError('Could not open existing map')
        old=[a for a in actors.get_all_level_actors() if 'Nile.Source' in map(str,a.get_editor_property('tags'))]
        if old:actors.destroy_actors(old)
    elif not level.new_level(dest):raise RuntimeError('new level failed')
    add(ue.PlayerStart,'The photographer · Arrival',(340.20,-230.27,2.34),'Journey',['Nile.Source','Nile.Arrival'])
    for era,label,p,c,radius,power in points:
        a=add(ue.PointLight,label,p,'Lighting/'+('Cairo' if era else 'West Bank'),
              ['Nile.Source','Nile.Glow','Nile.Modern' if era else 'Nile.Ancient'])
        l=a.get_component_by_class(ue.PointLightComponent)
        l.set_mobility(ue.ComponentMobility.MOVABLE)
        l.set_editor_property('intensity_units',ue.LightUnits.LUMENS)
        l.set_intensity(float(power))
        l.set_attenuation_radius(radius*100)
        l.set_light_color(ue.LinearColor(*c,1.0),True)
        l.set_cast_shadows(False)
        meta['lights'].append(dict(label=label,era=era,radius_m=radius,intensity=power,position=p,rgb=c))
    for i,item in enumerate(json.loads(shots.read_text())):
        eye=position(item['eye']);target=position(item['target'])
        aim=ue.MathLibrary.find_look_at_rotation(eye,target)
        a=add(ue.CameraActor,'Plate %02d · %s'%(i+1,item['name']),item['eye'],'Camera tests',
              ['Nile.Source',f'Nile.Shot.{i}'],aim)
        comp=a.get_component_by_class(ue.CameraComponent)
        comp.set_editor_property('field_of_view',float(item['fov']))
        comp.set_editor_property('aspect_ratio',16/9)
        comp.set_editor_property('constrain_aspect_ratio',False)
        meta['cameras'].append(dict(index=i,**item))
    ok=level.save_current_level()
    if not ok:raise RuntimeError('map not saved')
    if not level.load_level(dest):raise RuntimeError('readback failed')
    items=actors.get_all_level_actors()
    meta['reopened']=editor.get_editor_world().get_path_name()
    def find(t):return [a for a in items if t in map(str,a.get_editor_property('tags'))]
    meta['readback']={'lights':len(find('Nile.Glow')),'cameras':len([a for a in items if isinstance(a,ue.CameraActor)]),'source':len(find('Nile.Source'))}
    assert len(find('Nile.Glow'))==len(points)
    for i in range(4):
        assert len(find('Nile.Shot.%d'%i))==1
    meta['ok']=True
except Exception:
    meta['ok']=False
    meta['error']=traceback.format_exc()
    ue.log_error(meta['error'])
finally:
    out.write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
    ue.log("NILE LEVEL RESULT "+str(meta["ok"]))
