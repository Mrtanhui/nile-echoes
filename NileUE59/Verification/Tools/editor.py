"""Nile Echoes environment archive. Runs inside an isolated 5.9 editor process."""
import sys,os,json,traceback,time,gc,math
from pathlib import Path
import unreal as u
D=Path(os.environ['NILE_VERIFY_ROOT'])
sys.path.insert(0,str(D/'Tools'))
from allowed import RES,SHOTS,read,dump
ROOT='/Game/NileWorkshop'
LIB=u.EditorAssetLibrary
H=u.NileWorkshopHost
stage=os.environ['NILE_STAGE']
result=D/os.environ['NILE_RESULT']
worlds=u.get_editor_subsystem(u.UnrealEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
manifest={'engine':u.SystemLibrary.get_engine_version(),'stage':stage,'success':False}
def info(*args): u.log('NILE_WORKSHOP '+' '.join(map(str,args)))
def existing(path):
    return LIB.load_asset(path) if LIB.does_asset_exist(path) else None
def commit(asset):
    assert asset and LIB.save_loaded_asset(asset,False),asset
    return asset

def atlas():
    todo=[('T_NilePaint',RES/'Data/paint.raw',False),('T_NileDetail',D/'Intermediate/UE_detail.raw',True)]
    for n,src,linear in todo:
        path=ROOT+'/Textures/'+n
        if not existing(path):
            info('Converting',n)
            t=H.make_atlas(path,str(src),linear)
            assert t,path
            H.wait_for_builds();commit(t)
        info('OK',path)
    for day in range(3):
        path=ROOT+f'/Textures/T_West{day}'
        if not existing(path):
            src=D.parent/'Art/Runtime/Sky'/f'West{day}.rgba16f'
            t=H.make_dome(path,str(src));assert t,path
            H.wait_for_builds();commit(t)
        info('OK',path)

try:
    info('START',stage,manifest['engine'])
    if stage=='probe':
        for n in ['NileWorkshopHost','CustomMaterialOutputType','MaterialSamplerType','MaterialShadingModel','MaterialExpressionCameraVectorWS','SceneCaptureSource','TextureRenderTargetFormat','PostProcessSettings','AutoExposureMethod','LightUnits','EditorLevelLibrary','LevelEditorSubsystem','EditorActorSubsystem','MaterialExpressionVertexColor','SkyLightComponent','MaterialProperty','CustomInput','MaterialExpressionCustom','MaterialExpressionTextureObject','MaterialExpressionTextureCoordinate','EditorAssetLibrary','EditorLoadingAndSavingUtils']:
            t=getattr(u,n,None);manifest[n]=[a for a in dir(t) if not a.startswith('_')]
        tmp=u.CustomInput();tmp.set_editor_property('input_name','Test')
        manifest['custom_input']=str(tmp)
    if stage in ['probe','atlas','build','assets']:atlas()
    if stage in ('studio','paper'):
        import photos
        if stage=='studio':
            from materials import surface
            surface()
            photos.album(manifest)
        photos.assign(manifest)
    if stage=='glass':
        glass=LIB.load_asset(ROOT+'/Materials/M_NileGlass');assert glass
        from workshop_levels import collect
        glass_groups=read(D/'Records/glass.json')
        manifest['glass']={}
        for i,name in enumerate(glass_groups):
            m=LIB.load_asset(ROOT+'/Meshes/Cairo/'+name);assert m
            H.wait_for_builds()
            faces=H.separate_glass(m,glass)
            assert faces>=0,(name,faces)
            if faces:
                H.wait_for_builds()
                commit(m)
            manifest['glass'][name]=faces
            del m
            if i%12==0:
                info('GLASS',i+1,'/',len(glass_groups))
                collect()
        collect()
    if stage not in ['probe','atlas','glass','studio','paper']:
        from materials import generate as generate_materials
        if stage in ('build','materials') or (stage=='assets' and any(not LIB.does_asset_exist(ROOT+'/Materials/'+m) for m in ('M_NileSurface','M_NileWater','M_West0','M_West1','M_West2'))):generate_materials()
        if stage!='materials':
            from workshop_levels import run
            run(stage,manifest)
    H.wait_for_builds();manifest['success']=True
except BaseException:
    manifest['error']=traceback.format_exc();u.log_error('NILE_ERROR '+manifest['error'])
finally:
    dump(result,manifest)
    info('END',stage,manifest['success'])
