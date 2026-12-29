"""UE Metal raster captures for the two native, editable environments."""
import unreal as u
import struct,os,json,time
from pathlib import Path
from allowed import D,SHOTS,read,RES
from workshop_levels import actors,H,worlds,info
from native import cameras,pose
import lighting,cast_view
ScenePlans={'modern':[(0,'street'),(0,'bazar'),(0,'hero'),(0,'inset31'),(1,'street'),(2,'night'),(2,'bazar')],
            'old':[(0,'river'),(0,'market'),(0,'front'),(0,'gi'),(1,'dusk'),(1,'waterfront'),(2,'river')]}
def capture(era,manifest):
    supplementary=os.environ.get('NILE_STAGE')=='capture_sphinx'
    out=D/('Records/Sphinx' if supplementary else 'Captures');out.mkdir(parents=True,exist_ok=True)
    R=u.RenderingLibrary
    world=worlds.get_editor_world()
    width,height=1920,1080
    for cmd in ['r.ScreenPercentage 100','r.MotionBlurQuality 0','r.DepthOfFieldQuality 0','r.AntiAliasingMethod 2','r.Tonemapper.Sharpen 0.35','r.SSR.Quality 3','r.Shadow.MaxResolution 2048','r.Shadow.CSM.MaxCascades 4','r.Streaming.FullyLoadUsedTextures 1']:
        u.SystemLibrary.execute_console_command(world,cmd)
    main='street' if era=='modern' else 'river'
    plans=ScenePlans[era][:]
    plans.insert(1,(0,main+'_shift'))
    depths={}
    samples=[(x,y) for y in range(12,216,24) for x in range(16,384,32)]
    depth_tex=R.create_render_target2d(world,384,216,u.TextureRenderTargetFormat.RTF_RGBA32F)
    assert depth_tex
    points=dict(cameras(era))
    if era=='old':points['front']=pose(read(RES/'Data/old/world.json')['release']['viewpoints']['front'])
    if supplementary:
        source=read(RES/'Data/old/world.json')['release']['viewpoints']
        tests=['lion','face','flank','front','west']
        points.update({k:pose(source[k]) for k in tests})
        plans=[(0,k) for k in tests]
    temp=actors.spawn_actor_from_class(u.SceneCapture2D,u.Vector(),u.Rotator(),transient=True)
    assert temp
    sensor=temp.get_component_by_class(u.SceneCaptureComponent2D)
    target=R.create_render_target2d(world,width,height,u.TextureRenderTargetFormat.RTF_RGBA8)
    assert target
    target.set_editor_property('target_gamma',2.2)
    sensor.set_editor_property('capture_every_frame',False)
    sensor.set_editor_property('capture_on_movement',False)
    sensor.set_editor_property('always_persist_rendering_state',True)
    sensor.set_editor_property('texture_target',target)
    sensor.set_editor_property('capture_source',u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    old_day=None
    pictures=[]
    try:
        for day,name in plans:
            if era=='modern':
                cast_view.select(name if name in ('hero','night') else 'street')
            if day!=old_day:
                lighting.apply(day)
                old_day=day
                H.wait_for_builds()
                H.refresh_sky(world)
            eye,rot,fov=points[name.removesuffix('_shift')]
            if name.endswith('_shift'):
                eye=eye+u.MathLibrary.get_right_vector(rot)*85.0
            temp.set_actor_location_and_rotation(eye,rot,False,True)
            sensor.set_editor_property('fov_angle',fov)
            H.fix_exposure(sensor,lighting.EXPOSURE[day])
            for i in range(5):
                sensor.capture_scene()
                H.wait_for_builds()
            dest=out/f'{era}_{day}_{name}.png'
            R.export_render_target(world,target,str(out),dest.name)
            assert dest.exists() and dest.stat().st_size>4000,dest
            with dest.open('rb') as f:
                h=f.read(24)
                assert h[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>2I',h[16:24])==(width,height),h
            meta=dict(shot=dest.name,gamma=2.2,format='RTF_RGBA8',source='Unreal Editor • SceneCapture2D',day=day,fov=fov,eye_cm=[eye.x,eye.y,eye.z],yaw=rot.yaw,pitch=rot.pitch,bytes=dest.stat().st_size,width=width,height=height)
            pictures.append(meta)
            if day==0 and name in (main,main+'_shift'):
                sensor.set_editor_property('capture_source',u.SceneCaptureSource.SCS_SCENE_DEPTH)
                sensor.set_editor_property('texture_target',depth_tex)
                sensor.capture_scene()
                H.wait_for_builds()
                raw=[round(float(R.read_render_target_raw_pixel(world,depth_tex,x,y,False).r),2) for x,y in samples]
                depths[name]=[z if 0.<z<5000000 else None for z in raw]
                sensor.set_editor_property('capture_source',u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
                sensor.set_editor_property('texture_target',target)
            info('CAPTURE',dest.name,dest.stat().st_size)
        manifest['captures']=pictures
        if supplementary:return
        manifest['depth_cm']=depths
        manifest['sample_grid']={'width':384,'height':216,'x_step':32,'y_step':24,'x_first':16,'y_first':12}
        valid=[(x,y) for x,y in zip(depths[main],depths[main+'_shift']) if x is not None and y is not None]
        manifest['depth_valid']=len(valid)
        change=sum(abs(x-y)>.8 for x,y in valid)
        manifest['depth_changed']=change
        assert change>=2,(era,depths)
    finally:
        if era=='modern':cast_view.select('street')
        actors.destroy_actor(temp)
        R.release_render_target2d(target);R.release_render_target2d(depth_tex)
        lighting.apply(0 if era=='modern' else 1)
