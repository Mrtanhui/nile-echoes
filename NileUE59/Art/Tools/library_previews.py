"""Assign Blender Asset Browser previews from the rendered environmental swatches.
Validates a separate staged .blend before replacing only this generated library.
The role-specific character materials retain their original UV bindings.
"""
from pathlib import Path
import bpy,numpy as np,json,hashlib,os,tempfile
from mathutils import Vector as V
from bpy_extras.object_utils import world_to_camera_view
A=Path(__file__).resolve().parents[1]
lib=A/'PBR/西岸与开罗 · 29 组材质.blend'
evidence=A/'Checks/library.json'
sheet=A/'Preview/环境材质.png'
report=json.loads(evidence.read_text())
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for d in iter(lambda:f.read(2**20),b''): h.update(d)
    return h.hexdigest()
assert report['proof_sha256']==digest(sheet) and report['blend_hash']==digest(lib)
bpy.ops.wm.open_mainfile(filepath=str(lib),load_ui=False,use_scripts=False)
s=bpy.context.scene
bpy.context.view_layer.update()
im=bpy.data.images.load(str(sheet),check_existing=False)
im.colorspace_settings.name='Non-Color'
w,h=im.size[:]
assert (w,h)==(2240,1160)
image=np.empty((h,w,4),'f4')
im.pixels.foreach_get(image.ravel())
bpy.data.images.remove(im,do_unlink=True)
expected={}
for obj in s.objects:
    if obj.type!='MESH' or not obj.data.materials:continue
    mat=obj.data.materials[0]
    if not mat.asset_data:continue
    k=int(mat['游戏图层'])
    assert 0<=k<=21
    uv=world_to_camera_view(s,s.camera,obj.matrix_world@V((0.,0.,.021)))
    x=int(round(uv.x*w));y=int(round(uv.y*h))
    crop=image[y-112:y+112,x-112:x+112]
    assert crop.shape==(224,224,4) and np.all(crop[:,:,3]>.999)
    pic=np.rint(crop*255).astype('u1')
    icon=np.rint(pic.reshape(32,7,32,7,4).mean((1,3))).astype('u1')
    pre=mat.preview_ensure()
    pre.is_image_custom=True;pre.is_icon_custom=True
    pre.image_size=(224,224);pre.icon_size=(32,32)
    pre.image_pixels=pic.view('<i4').ravel().tolist()
    pre.icon_pixels=icon.view('<i4').ravel().tolist()
    expected[k]=hashlib.sha256(pic).hexdigest()
assert len(expected)==21
prefs=bpy.context.preferences.filepaths
prefs.save_version=0;prefs.file_preview_type='NONE'
(A/'Logs/work').mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(prefix='swatches-',dir=str(A/'Logs/work')) as scratch:
    stage=Path(scratch)/lib.name
    bpy.ops.wm.save_as_mainfile(filepath=str(stage),compress=True,relative_remap=False)
    bpy.ops.wm.open_mainfile(filepath=str(stage),load_ui=False,use_scripts=False)
    mats=[m for m in bpy.data.materials if m.asset_data]
    assert len(mats)==29
    for m in mats:
        k=int(m['游戏图层'])
        if k not in expected:continue
        p=m.preview
        assert p.is_image_custom and list(p.image_size)==[224,224],m.name
        assert hashlib.sha256(np.asarray(p.image_pixels,dtype='<i4')).hexdigest()==expected[k],m.name
    textures=[im for im in bpy.data.images if '游戏图层' in im and im.users]
    assert len(textures)==58
    for im in textures:
        assert im.packed_file and im.alpha_mode=='CHANNEL_PACKED'
        a=np.empty((1024,1024,4),'f4')
        im.pixels.foreach_get(a.ravel())
        assert hashlib.sha256(np.rint(a*255.).astype('u1')).hexdigest()==im['原始散列'],im.name
    assert bpy.context.scene.render.filepath=='//../Preview/环境材质.png'
    assert digest(lib)==report['blend_hash']
    os.replace(stage,lib)
report.update(blend_hash=digest(lib),environment_previews=len(expected),preview_sha256=expected)
evidence.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('NILE ASSETS: 21 embedded previews, 29 materials, 58 packed images verified')
