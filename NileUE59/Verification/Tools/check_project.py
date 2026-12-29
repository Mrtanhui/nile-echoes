"""Read-only UE 5.9 audit. Only launch through check-project.sh, never on the user's live editor tab."""
import json,os,traceback,hashlib,math
from pathlib import Path
import unreal as ue

ROOT=Path(os.environ['NILE_PROJECT_AUDIT']).resolve()
CONTENT=ROOT.parent/'Game/Content'
RECORDS=ROOT/'Records'
OUT=RECORDS/'ProjectReadback.json'
RUNTIME='/Game/NileGame/Maps/TwoStars'
LEVELS=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS=ue.get_editor_subsystem(ue.EditorActorSubsystem)
EDITOR=ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
def read(path):return json.loads(path.read_text(encoding='utf-8'))
def tags(a):return [str(t) for t in a.get_editor_property('tags')]
def cm(p):return ue.Vector(p[0]*100.,-p[1]*100.,p[2]*100.)
def key(path):return path.split('/Game/',1)[1]+'.umap'
def hashes(names):return {key(n):hashlib.sha256((CONTENT/key(n)).read_bytes()).hexdigest() for n in names}
def load(path):
    ue.log('NILE READBACK opening '+path)
    assert LEVELS.load_level(path),path
    actual=EDITOR.get_editor_world().get_path_name().split('.')[0]
    assert actual==path,(path,actual)
    return list(ACTORS.get_all_level_actors())
def workshop(era,proof):
    expected=proof[era]['reopened']
    rows=read(RECORDS/(era+'.json'))['chunks']
    expected_meshes={r['asset']:r for r in rows}
    expected_ids=set(read(ROOT/'WorkshopAllowed.json')[era])
    subpath='/Game/NileWorkshop/Meshes/'+('Cairo' if era=='modern' else 'Giza')+'/'
    objects=load(expected['path'])
    seen=set();props=set();glass=set();paper=set();camera_names=set();counts={}
    triangles=0;maximum=0.;measured=0
    for obj in objects:
        labels=tags(obj)
        if 'NileWorkshop' not in labels:continue
        for label in labels:
            name=label.split('_')[0];counts[name]=counts.get(name,0)+1
        for label in labels:
            if label.startswith('NileCamera_'):
                assert isinstance(obj,ue.CameraActor)
                assert label not in camera_names
                camera_names.add(label)
        if not any(q.startswith(('NileGeometry_','NileOffset_')) for q in labels):continue
        comp=obj.get_component_by_class(ue.StaticMeshComponent)
        assert comp,obj.get_actor_label()
        mesh=comp.get_editor_property('static_mesh')
        assert mesh,obj.get_actor_label()
        name=mesh.get_name()
        assert name in expected_meshes and name not in seen,name
        assert mesh.get_path_name().split('.')[0]==subpath+name,name
        seen.add(name);row=expected_meshes[name]
        maximum=max(maximum,(obj.get_actor_location()-ue.Vector(*row['pivot'])).length())
        base=comp.get_material(0)
        assert base and base.get_name()==('M_NileWater' if row['group']=='River' else 'M_NileSurface'),name
        for i in range(1,comp.get_num_materials()):
            extra=comp.get_material(i)
            assert extra and extra.get_name() in ('M_NileGlass','M_NilePhoto'),name
            (glass if extra.get_name()=='M_NileGlass' else paper).add(name)
        if row['editable']>=0:
            index=row['editable']
            assert 'NileOffset_'+era+'_'+str(index) in labels,name
            assert index in expected_ids and index not in props,index
            props.add(index)
        if hasattr(mesh,'get_num_triangles'):
            n=mesh.get_num_triangles(0)
            if n>0:measured+=1;triangles+=n
    assert seen==set(expected_meshes) and props==expected_ids
    assert counts==expected['actors'],(counts,expected['actors'])
    assert maximum<.02,maximum
    assert glass==(set(read(RECORDS/'glass.json')) if era=='modern' else set())
    assert paper==(set(read(RECORDS/'photos.json')) if era=='modern' else set())
    if measured==len(seen):assert triangles==expected['triangles'],triangles
    return dict(meshes=len(seen),cameras=len(camera_names),offset_objects=len(props),material_groups=dict(glass=len(glass),photos=len(paper)),actor_tags=counts,max_pivot_error_cm=maximum,mesh_triangle_queries=measured,editor_triangles=triangles if measured==len(seen) else None)
def runtime():
    source=read(ROOT.parent/'Reports/TwoStars-map.json')
    assert source['ok'] and source['level']==RUNTIME
    objects=[o for o in load(RUNTIME) if 'Nile.Source' in tags(o)]
    lights=[o for o in objects if 'Nile.Glow' in tags(o)]
    arrivals=[o for o in objects if 'Nile.Arrival' in tags(o)]
    cameras=[o for o in objects if isinstance(o,ue.CameraActor)]
    assert len(arrivals)==1 and isinstance(arrivals[0],ue.PlayerStart)
    assert len(lights)==len(source['lights']) and len(cameras)==len(source['cameras'])
    assert len(objects)==source['readback']['source']
    delta=0.
    for rec in source['lights']:
        obj=next(o for o in lights if o.get_actor_label()==rec['label'])
        assert ('Nile.Modern' if rec['era'] else 'Nile.Ancient') in tags(obj)
        light=obj.get_component_by_class(ue.PointLightComponent)
        assert light and abs(light.get_editor_property('intensity')-rec['intensity'])<.01,rec['label']
        assert abs(light.get_editor_property('attenuation_radius')-rec['radius_m']*100)<.01,rec['label']
        delta=max(delta,(obj.get_actor_location()-cm(rec['position'])).length())
    for rec in source['cameras']:
        shot='Nile.Shot.'+str(rec['index'])
        matches=[o for o in cameras if shot in tags(o)]
        assert len(matches)==1,shot
        camera=matches[0].get_component_by_class(ue.CameraComponent)
        assert camera and abs(camera.get_editor_property('field_of_view')-rec['fov'])<.001,shot
        delta=max(delta,(matches[0].get_actor_location()-cm(rec['eye'])).length())
    assert delta<.02,delta
    return dict(source=len(objects),lights=len(lights),cameras=len(cameras),player_starts=len(arrivals),max_position_error_cm=delta)
result=dict(run=os.environ['NILE_AUDIT_RUN'],engine=ue.SystemLibrary.get_engine_version(),maps={},ok=False)
try:
    proof=read(RECORDS/'Evidence.json')
    names=[proof[e]['reopened']['path'] for e in ('modern','old')]+[RUNTIME]
    assert result['engine'].startswith('5.9.')
    result['maps_sha256']=hashes(names)
    for era in ('modern','old'):
        record=workshop(era,proof)
        result['maps'][proof[era]['reopened']['path']]=record
    result['maps'][RUNTIME]=runtime()
    for variant in ('SM_Cast_Noor','SM_Cast_Maya'):
        assert isinstance(ue.load_asset('/Game/NileWorkshop/Meshes/Cairo/'+variant),ue.StaticMesh),variant
    result['additional_poses']=2
    assert hashes(names)==result['maps_sha256']
    result['ok']=True
except BaseException:
    result['error']=traceback.format_exc()
    ue.log_error(result['error'])
finally:
    OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    ue.log('NILE READBACK '+str(result['ok']))
