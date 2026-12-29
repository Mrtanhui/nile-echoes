"""Portable .blend read-back, on the final player copies with embedded data scripts disabled."""
import sys,math,json,struct
from pathlib import Path
import bpy
root=Path(__file__).resolve().parents[1];release=root/'Delivery'
metadata=json.loads((root/'Art/Checks/output.json').read_text())['frames']
records={}
def check(master,image,ref,source,kind):
    key=master.relative_to(release).as_posix()
    assert master.is_file()
    bpy.ops.wm.open_mainfile(filepath=str(master),load_ui=False,use_scripts=False)
    sc=bpy.context.scene
    assert not list(bpy.data.libraries),key
    images=[im for im in bpy.data.images if im.users and im.type not in ('COMPOSITING','RENDER_RESULT')]
    assert images and not [im.name for im in images if not im.packed_file],key
    # Force access to the image metadata after moving to this new directory.
    assert all(img.size[0] and img.size[1] and img.packed_file.size>0 for img in images)
    check=dict(kind=kind,objects=len(sc.objects),textures=len(images),materials=len(bpy.data.materials))
    if kind=='library':
        assets={m.name for m in bpy.data.materials if m.asset_data}
        assert len(assets)==ref['asset_count'] and len(images)==ref['packed_images']
        assert set(ref['materials'].values())==assets
        check['available']=len(assets)
    else:
        with image.open('rb')as f:
            header=f.read(26)
        size=list(struct.unpack('>II',header[16:24]))
        assert header[:8]==b'\x89PNG\r\n\x1a\n' and header[24]==16
        assert sc.render.engine=='CYCLES' and sc.cycles.samples==source['samples']
        assert sc.render.resolution_percentage==100 and size==[sc.render.resolution_x,sc.render.resolution_y]
        assert sc.camera and sc.camera.data.type=='PERSP'
        assert sc.render.image_settings.file_format=='PNG' and sc.render.image_settings.color_depth=='16'
        coord=list(sc.camera.matrix_world.translation)
        assert math.dist(coord,ref['camera'])<1e-4 and abs(math.degrees(sc.camera.data.angle)-ref['fov'])<.002
        assert sc.render.filepath.startswith('//'),sc.render.filepath
        check.update(size=size,depth=header[24],engine=sc.render.engine,samples=sc.cycles.samples,
            eye=coord,focus=round(sc.camera.data.dof.focus_distance,4)if sc.camera.data.dof.use_dof else None,
            output=sc.render.filepath)
        if kind=='photo':
            assert len(images)==source['packed']
            if source['focus']:
                assert abs(sc.camera.data.dof.focus_distance-source['focus'])<1e-4
                subject=[o for o in sc.objects if o.get('近景服饰与眼睛',0)]
                assert subject and all(any(m.type=='SUBSURF' and m.render_levels>=1 for m in actor.modifiers)for actor in subject)
                assert sum(o['近景服饰与眼睛']for o in subject)==source['portrait_materials']
                assert sum(o.get('接缝控制点',0)for o in subject)==source['garment_seams']>0
                for ob in subject:
                    kinds=[m.type for m in ob.modifiers]
                    assert kinds.index('WELD')<kinds.index('SUBSURF')
        if kind=='fixed':
            assert size==[3840,2160]
    records[key]=check
    print('OK',key,kind,len(images),'embedded',flush=True)
for entry,shot in metadata.items():
    master=release/'Blender'/Path(shot['master']).name
    original=json.loads((root/('Art/Checks/'+entry+'-verify.json')).read_text())
    check(master,master.with_suffix('.png'),original,shot,'fixed')
library=json.loads((root/'Art/Checks/library.json').read_text())
check(release/'Blender/开罗与西岸-29组材质.blend',None,library,None,'library')
if '--art' not in sys.argv:
    photos=json.loads((root/'Reports/album.json').read_text())
    origins=json.loads((root/'Reports/album-media.json').read_text())
    for ident,shot in photos.items():
        project=release/'游戏相册'/shot['folder']/'Nile.blend'
        path=root/origins[project.relative_to(release).as_posix()]['source']
        ref=json.loads(path.with_name('reopened.json').read_text())
        check(project,project.with_name('原片.png'),dict(camera=ref['eye'],fov=ref['fov']),shot,'photo')
assert len(records)==(5 if '--art'in sys.argv else 9)
save='packed-gallery'if '--art'in sys.argv else 'packed-projects'
(root/'Reports'/(save+'.json')).write_text(json.dumps(dict(blender=bpy.app.version_string,count=len(records),projects=records),ensure_ascii=False,indent=2))
print('PASS',len(records),'relocated projects',bpy.app.version_string)
