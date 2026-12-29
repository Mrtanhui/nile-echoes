"""Work locally with UE-native maps. Snapshot cameras are recreated in centimetres with Y reflected."""
import unreal as u
import sys,os,time,math,gc,runpy
from pathlib import Path
from allowed import D,RES,SHOTS,read,dump
from workshop_levels import ROOT,LIB,H,worlds,actors,levels,info,path,mapname,collect
import lighting
import offsets
CAMERAS={
 'modern':['street','hero','night','bazar','inset31','gifts','port','above','king','gi'],
 'old':['river','waterfront','potter','market','inset31','port','above','king','gi','dusk']
}
EXTRA={'market':{'eye':[361.7,-235.8,3.46],'target':[374.8,-246,2.85],'fov':68},
       'dusk':{'eye':[386.4,-176.5,6.24],'target':[319.1,-76.5,2.84],'fov':54.43}}
TITLES={'street':'商业街','hero':'集市肖像','night':'照相馆街口','river':'栈桥与船桨','market':'古代集市','above':'高空地图',
        'bazar':'集市转角','waterfront':'河岸','dusk':'尼罗河与吉萨','king':'狮身人面像','gi':'胡夫金字塔','port':'两岸俯视','potter':'陶器作坊',
        'inset31':'店铺室内','gifts':'手工艺品店'}
LABELS={'Lead':'人物近景','Terrain':'地形','Adjust':'可回传的陈设','Details':'道具','Facades':'建筑','Gardens':'林木','Residents':'行人姿态','Signs':'招牌',
        'Streets':'道路','Traffic':'交通','Sphinx':'狮身人面像','Pyramids':'金字塔','River':'河面','Riverbanks':'飞鸟','Sailboats':'舟船','Blender':'新增布景'}
def to_cm(p):return u.Vector(float(p[0])*100,-float(p[1])*100,float(p[2])*100)
def pose(cam):
    a=to_cm(cam['eye']);b=to_cm(cam['target'])
    return a,u.MathLibrary.find_look_at_rotation(a,b),cam['fov'] if 'fov' in cam else math.degrees(2*math.atan(18./cam.get('lens',32)))
def cameras(era):
    w=read(RES/'Data'/era/'world.json')
    view=w['release']['viewpoints']
    for name in CAMERAS[era]:
        s=SHOTS/(name+'.json')
        cam=read(s) if s.exists() else EXTRA.get(name,view.get(name))
        if not cam or 'target' not in cam:raise ValueError((name,cam))
        yield name,pose(cam)

def actor(cls,label,folder,p=None,rot=None,tag=None):
    ob=actors.spawn_actor_from_class(cls,p or u.Vector(),rot or u.Rotator())
    assert ob,label
    ob.set_actor_label(label)
    ob.set_folder_path(folder)
    tags=['NileWorkshop']
    if tag:tags.append(tag)
    ob.set_editor_property('tags',tags)
    return ob
def camera_group(era):
    count=0
    for i,(name,(eye,r,fov)) in enumerate(cameras(era)):
        cam=actor(u.CameraActor,f'{i+1:02d}  {TITLES.get(name,name)}','00 机位',eye,r,'NileCamera_'+name)
        cc=cam.get_component_by_class(u.CameraComponent)
        cc.set_field_of_view(fov)
        cc.set_aspect_ratio(16/9)
        cc.set_editor_property('constrain_aspect_ratio',True)
        if i==0:worlds.set_level_viewport_camera_info(eye,r)
        count+=1
    return count

def mesh_group(era):
    data=read(D/'Records'/(era+'.json'))
    chunks=data['chunks']
    total=0
    for j,c in enumerate(chunks):
        mesh=LIB.load_asset(path(era,c))
        assert mesh,path(era,c)
        group=c['group'];oid=c['editable']
        title=c['label'] or LABELS[group]+' · '+str(len(c['instances']))+' 件'
        label=(f'ID {oid:04}   ' if oid>=0 else f'{j:03}  ')+title[:86]
        folder='01 可回传陈设' if oid>=0 else '03 街区与河岸/'+LABELS[group]
        a=actor(u.StaticMeshActor,label,folder,u.Vector(*c['pivot']),tag='NileOffset_'+era+'_'+str(oid) if oid>=0 else 'NileGeometry_'+str(j))
        if '卡里姆' in c['label']:
            a.set_editor_property('tags',['NileWorkshop','NileGeometry_'+str(j),'NileCast'])
        m=a.get_component_by_class(u.StaticMeshComponent)
        assert m.set_static_mesh(mesh),mesh
        m.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        m.set_cast_shadow(group not in ['River','Terrain'])
        total+=H.mesh_triangles(mesh)
        if j%70==0:info(era,'actor',j+1,'/',len(chunks))
    assert total>0
    return dict(assets=len(chunks),triangles=total,instances=data['instances'])

def lamp(label,p,color,radius,size,power,aim=None,area=False):
    tag='NileLight_Point_'+'_'.join(f'{max(.0,s):.3f}' for s in power)
    cls=u.RectLight if area else u.PointLight
    rt=lighting.target_rotation((aim[0],-aim[1],aim[2])) if aim else u.Rotator()
    obj=actor(cls,label,'02 灯光/橱窗与街灯',to_cm(p),rt,tag)
    light=obj.get_component_by_class(u.RectLightComponent if area else u.PointLightComponent)
    light.set_mobility(u.ComponentMobility.MOVABLE)
    light.set_intensity_units(u.LightUnits.LUMENS)
    light.set_light_color(lighting.color(color))
    light.set_attenuation_radius(radius*100.)
    light.set_cast_shadows(False)
    light.set_max_draw_distance(4900.)
    light.set_max_distance_fade_range(1050.)
    if area:
        light.set_source_width(max(5,size*84));light.set_source_height(max(7,size*47))
    else:light.set_source_radius(max(2.,min(22,size*62)))

def fixtures(era):
    w=read(RES/'Data'/era/'world.json')
    w_count=0
    for i,l in enumerate(w['workshop']['lights']):
        x,y,z=l['p']
        if not (304<x<401 and -273<y<-197):continue
        gain=1.21 if l['type']=='AREA' else 1.0
        power=[v*gain for v in l['power']]
        lamp(f'W{i:03d}  '+l['name'][:74],l['p'],l['clr'],l['radius'],l['size'],power,l.get('aim'),l['type']=='AREA')
        w_count+=1
    r_count=0
    for i,l in enumerate(w['release']['lights']):
        x,y,z=l['position']
        if not (288<x<420 and -289<y<-184):continue
        k=l['type']
        color=(1,.41,.15) if l['kelvin']<2500 else (1,.612,.296) if l['kelvin']<3300 else (1,.785,.568)
        gain=2.3 if k in ('street','porch') else 1.05 if k in ('shop-sign','store') else .74
        val=min(780.,gain*l['watts'])
        lamp(f'L{i:03d}  '+l.get('fixture',k)[:74],l['position'],color,l['radius'],.12,[val*.09,val*.64,val])
        r_count+=1
    return [w_count,r_count]

def environment(era):
    pos=to_cm((350,-232,10))
    def skyobj(cl,name,tag,p=pos,r=None):
        return actor(cl,name,'02 灯光/日月与空气',p,r,'NileLight_'+tag)
    sphere=skyobj(u.StaticMeshActor,'天幕 · Cycles 4096 × 1024','Dome',u.Vector())
    dome=sphere.get_component_by_class(u.StaticMeshComponent)
    dome.set_static_mesh(u.load_asset('/Engine/BasicShapes/Sphere'))
    dome.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    dome.set_cast_shadow(False)
    sphere.set_actor_scale3d(u.Vector(28000,28000,28000))
    sun=skyobj(u.DirectionalLight,'日月 · 直射','Sun')
    s=sun.get_component_by_class(u.DirectionalLightComponent)
    s.set_mobility(u.ComponentMobility.MOVABLE)
    s.set_dynamic_shadow_distance_movable_light(17000.)
    s.set_dynamic_shadow_cascades(4)
    s.set_light_source_angle(1.34)
    fill=skyobj(u.DirectionalLight,'天际漫射','Fill',to_cm((352,-232,10)),lighting.target_rotation((.51,-.683,-.395)))
    f=fill.get_component_by_class(u.DirectionalLightComponent)
    f.set_mobility(u.ComponentMobility.MOVABLE)
    f.set_cast_shadows(False)
    skylight=skyobj(u.SkyLight,'半球漫反射','Sky',to_cm((348,-231,19)))
    b=skylight.get_component_by_class(u.SkyLightComponent)
    b.set_mobility(u.ComponentMobility.MOVABLE)
    b.set_editor_property('sky_distance_threshold',310000.)
    b.set_cast_shadows(False)
    haze=skyobj(u.ExponentialHeightFog,'沙尘与远山','Fog',to_cm((350,-232,0)))
    h=haze.get_component_by_class(u.ExponentialHeightFogComponent)
    h.set_start_distance(900.)
    h.set_fog_height_falloff(.084)
    h.set_fog_max_opacity(.6)
    h.set_directional_inscattering_exponent(5.2)
    post=skyobj(u.PostProcessVolume,'曝光与视角','View')
    post.set_editor_property('unbound',True)
    lamps=fixtures(era)
    return {'lighting':lighting.apply(0 if era=='modern' else 1),'fixtures':lamps}

def inspect(era):
    maps=actors.get_all_level_actors()
    offset_rows=list(offsets.collect(era))
    expected=read(D/'Records'/(era+'.json'))
    counts={}
    lookup={c['asset']:c for c in expected['chunks']}
    expected_views=dict(cameras(era))
    seen=set();triangles=0;max_mesh_jump=0.;max_cam_jump=0.
    frames=[];glass=[];paper=[]
    for a in maps:
        tags=[str(t) for t in a.get_editor_property('tags')]
        if 'NileWorkshop' not in tags:continue
        for tag in tags:
            k=tag.split('_')[0]
            counts[k]=counts.get(k,0)+1
        if any(t.startswith('NileCamera_') for t in tags):
            view=next(t.split('_',1)[1] for t in tags if t.startswith('NileCamera_'))
            eye,r,fov=expected_views[view]
            max_cam_jump=max(max_cam_jump,(a.get_actor_location()-eye).length())
            assert abs(a.get_component_by_class(u.CameraComponent).get_editor_property('field_of_view')-fov)<.001
            frames.append(view)
        if any(t.startswith(('NileOffset_','NileGeometry_')) for t in tags):
            c=a.get_component_by_class(u.StaticMeshComponent)
            m=c.get_editor_property('static_mesh')
            assert m and c.get_material(0),a.get_actor_label()
            key=m.get_name();row=lookup[key]
            max_mesh_jump=max(max_mesh_jump,(a.get_actor_location()-u.Vector(*row['pivot'])).length())
            assert key not in seen and c.get_material(0).get_name()==('M_NileWater' if row['group']=='River' else 'M_NileSurface')
            for i in range(1,c.get_num_materials()):
                extra=c.get_material(i).get_name()
                assert extra in ('M_NileGlass','M_NilePhoto'),(key,i,extra)
                (glass if extra=='M_NileGlass' else paper).append(key)
            seen.add(key)
            triangles+=H.mesh_triangles(m)
    assert seen==set(c['asset'] for c in expected['chunks']),(len(seen),len(expected['chunks']))
    if era=='modern':assert sorted(glass)==sorted(read(D/'Records/glass.json')),('glass',len(glass))
    if era=='modern':assert sorted(paper)==sorted(read(D/'Records/photos.json')),('paper',len(paper))
    assert counts['NileCamera']==len(CAMERAS[era]) and sorted(frames)==sorted(expected_views.keys())
    assert max_mesh_jump<.02 and max_cam_jump<.02,(max_mesh_jump,max_cam_jump)
    assert counts['NileOffset']==len(offsets.ALLOWED[era])
    assert offsets.build(era,offset_rows)=={'version':1,'objects':[]}
    assert triangles>expected['triangles']*.96,(triangles,expected['triangles'])
    return dict(path=mapname(era),actors=counts,triangles=triangles,meshes=len(seen),max_pivot_error_cm=max_mesh_jump,max_camera_error_cm=max_cam_jump,glass_groups=len(glass),paper_groups=len(paper))

def build_level(era):
    target=mapname(era)
    if LIB.does_asset_exist(target):
        assert levels.load_level(target),target
        marked=[ob for ob in actors.get_all_level_actors() if 'NileWorkshop' in list(map(str,ob.get_editor_property('tags')))]
        if marked:
            info('EXISTS, leaving asset untouched',target)
            return inspect(era)
    else:
        assert levels.new_level(target,False),target
    info('LEVEL',era)
    env=environment(era)
    n=camera_group(era)
    stats=mesh_group(era)
    env['lighting']=lighting.apply(0 if era=='modern' else 1)
    H.wait_for_builds()
    stats.update(env);stats.update(cameras=n)
    actors.set_selected_level_actors([])
    p,r,fov=next(cameras(era))[1]
    worlds.set_level_viewport_camera_info(p,r)
    assert levels.save_current_level(),target
    stats.update(inspect(era));return stats

def roundtrip(era,doc):
    snapshot=list(offsets.collect(era))
    sample=offsets.ALLOWED[era][3]
    a=next(ob for ob in actors.get_all_level_actors() if f'NileOffset_{era}_{sample}' in list(map(str,ob.get_editor_property('tags'))))
    p=a.get_actor_location()
    original=offsets.build(era,snapshot)
    outfile=D/'Records'/'Scratch'/'Workshop.json'
    if outfile.exists() and era=='modern':
        outfile.write_text('{"version":1,"objects":[]}',encoding='utf-8')
    try:
        delta=u.Vector(12.,17.,8.)
        a.set_actor_location(p+delta,False,True)
        x=offsets.write(era,outfile)
        sample_row=next(v for v in x['objects'] if v['era']==offsets.ERA[era] and v['id']==sample)
        assert sample_row['offset']==[.12,-.17,.08],sample_row
        if era=='old': assert len(x['objects'])==2,x
        doc[era]['offset_test']=dict(ue_cm=[12,17,8],meter_row=sample_row,merged=len(x['objects']))
    finally:a.set_actor_location(p,False,True)
    assert original==offsets.build(era,list(offsets.collect(era)))
    doc[era]['offset_restored']=True
    preview=runpy.run_path(str(D/'Tools'/'ReadGame.py'))['preview']
    try:
        assert preview(outfile)==1
        expected=offsets.build(era,list(offsets.collect(era)))
        assert expected['objects']==[sample_row]
        try:preview(outfile)
        except ValueError:pass
        else:raise RuntimeError('Modified position was overwritten')
        doc[era]['preview_and_guard']=True
    finally:a.set_actor_location(p,False,True)
    assert original==offsets.build(era,list(offsets.collect(era)))

def test_views(era,doc):
    entries=runpy.run_path(str(D/'Tools'/'Menu.py'))
    report=doc[era]
    report['menu_entries']=entries['install']()
    names=['View2_hero','View3_night','View1_street'] if era=='modern' else ['View5_market','View6_dusk','View4_river']
    poses=dict(cameras(era))
    report['presets']={}
    for item in names:
        shot=item.split('_')[1]
        entries['command'](item)
        selected=actors.get_selected_level_actors()
        assert len(selected)==1 and 'NileCamera_'+shot in list(map(str,selected[0].get_editor_property('tags')))
        expected,rot,fov=poses[shot]
        actual=selected[0].get_actor_location()
        field=selected[0].get_component_by_class(u.CameraComponent).get_editor_property('field_of_view')
        assert (expected-actual).length()<.02 and abs(field-fov)<.001
        report['presets'][item]=dict(eye=[actual.x,actual.y,actual.z],fov=field)
        if era=='modern':
            subject=next(a for a in actors.get_all_level_actors() if 'NileCast' in list(map(str,a.get_editor_property('tags'))))
            mesh=subject.get_component_by_class(u.StaticMeshComponent).get_editor_property('static_mesh')
            assert mesh.get_name()==read(D/'Records/characters.json')[shot]['asset']
            report['presets'][item]['subject']=mesh.get_name()
    for time_of_day in ['Night','Day','GoldenHour' if era=='old' else 'Day']:
        entries['command'](time_of_day)
    actors.set_selected_level_actors([])
    inspect(era)
    info('VIEWS',era,'OK')

def process(stage,manifest):
    maps=manifest.setdefault('maps',{})
    eras=('modern','old')
    if stage in ('modern','old'):eras=[stage]
    if stage.startswith('capture_'):eras=['old' if stage=='capture_sphinx' else stage.split('_')[1]]
    for era in eras:
        if stage in ['build_level','modern','old','build']:
            maps[era]=build_level(era)
        else:
            assert levels.load_level(mapname(era)),era
            collect()
            maps[era]=inspect(era)
            if stage in ['test_export','verify']:
                roundtrip(era,maps)
                if stage=='verify':test_views(era,maps)
                assert levels.save_current_level()
            if stage.startswith('capture'):
                from capture import capture
                capture(era,maps[era])
        info('MAP',era,maps[era].get('meshes'),maps[era].get('triangles'))
