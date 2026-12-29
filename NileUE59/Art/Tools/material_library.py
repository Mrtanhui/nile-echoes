"""Build or verify a portable Blender asset library from all 29 upgraded layers.
Only environmental materials have swatches. Character materials require their
original meshes' topology, so no flattened skin or garment UV layout is shown.
"""
from pathlib import Path
import argparse, hashlib, json, math, sys, time
import bpy
import numpy as np
from mathutils import Vector as V
sys.dont_write_bytecode=True
A=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(A/'Runtime'))
from NileSurface import Graph,connect
R=A.parents[1]/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources/Data'
OUT=A/'PBR/西岸与开罗 · 29 组材质.blend'
PROOF=A/'Preview/环境材质.png'
manifest=json.loads((A/'Runtime/manifest.json').read_text())
names={0:'岸滩砂砾',1:'碎石小径',2:'干涸河泥',3:'帆布',4:'木料',5:'码头旧木板',6:'棕榈树皮',7:'灰泥抹面',8:'风化岩壳',9:'白砂岩砌块',10:'夯土地面',11:'开罗沥青',12:'石板门阶',13:'混凝土墙',14:'红砖与灰浆',16:'锈铁',17:'旧砂岩',18:'裸岩',19:'风积沙',20:'大砌石',21:'老石板',42:'面部 42',43:'面部 43',46:'面部 46',47:'面部 47',48:'衣料 48',49:'衣料 49',50:'衣料 50',51:'衣料 51'}
parser=argparse.ArgumentParser()
parser.add_argument('--build',action='store_true')
parser.add_argument('--proof',action='store_true')
parser.add_argument('--width',type=int,default=2240)
parser.add_argument('--samples',type=int,default=18)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])

def hashfile(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''): h.update(block)
    return h.hexdigest()
def image(k,label,pixels,srgb):
    im=bpy.data.images.new('NE %02d • %s'%(k,label),width=1024,height=1024,alpha=True,float_buffer=False)
    im.colorspace_settings.name='sRGB' if srgb else 'Non-Color'
    im.alpha_mode='CHANNEL_PACKED'
    im.file_format='PNG'
    im.pixels.foreach_set((pixels.astype('f4')/255.).ravel())
    im.update()
    im['游戏图层']=int(k)
    im['原始散列']=hashlib.sha256(pixels).hexdigest()
    im.pack()
    return im
def pbr(row):
    k=row['index']
    base=np.memmap(R/'paint.raw',mode='r',offset=k*4194304,dtype='u1',shape=(1024,1024,4))
    raw=np.memmap(A/'Runtime'/row['file'],mode='r',dtype='u1',shape=(1024,1024,4))
    assert hashlib.sha256(raw).hexdigest()==row['sha256']
    m=bpy.data.materials.new('NE %02d · %s'%(k,names[k]))
    if not m.node_tree:m.use_nodes=True
    t=m.node_tree
    t.nodes.clear()
    g=Graph(t)
    uv=g.node('ShaderNodeTexCoord',-980,80,'原版 UV')
    al=g.node('ShaderNodeTexImage',-703,430,'原版固有色 · sRGB')
    al.image=image(k,'固有色',base,True)
    tex=g.node('ShaderNodeTexImage',-703,-3,'法线 XY · 粗糙度 · 遮蔽')
    tex.image=image(k,'表面细节',raw,False)
    for img in [al,tex]:
        img.width=249
        connect(t,uv.outputs['UV'],img.inputs[0])
    ch=g.node('ShaderNodeSeparateXYZ',-342,31,'B 通道 · 粗糙度')
    connect(t,tex.outputs['Color'],ch.inputs[0])
    normal=g.group('切线法线',-342,-195)
    normal.label='切线法线 · 由 XY 恢复 Z'
    connect(t,tex.outputs['Color'],normal.inputs['Encoded'])
    normal.inputs['Strength'].default_value={3:.58,5:.74,11:.75,12:.82}.get(k,.91)
    bs=g.node('ShaderNodeBsdfPrincipled',-20,390,'表面 · '+names[k])
    bs.width=265
    ao=g.node('ShaderNodeMixRGB',-342,436,'保留微凹遮蔽')
    ao.blend_type='MULTIPLY'
    ao.inputs[0].default_value=.24
    connect(t,al.outputs['Color'],ao.inputs[1])
    connect(t,tex.outputs['Alpha'],ao.inputs[2])
    connect(t,ao.outputs[0],bs.inputs['Base Color'])
    connect(t,ch.outputs['Z'],bs.inputs['Roughness'])
    connect(t,normal.outputs[0],bs.inputs['Normal'])
    if k in [3,48,49,50,51]:
        bs.inputs['Sheen Weight'].default_value=.18
        bs.inputs['Sheen Roughness'].default_value=.72
    if k in [42,43,46,47]:
        bs.inputs['Subsurface Weight'].default_value=.18
        bs.inputs['Subsurface Scale'].default_value=.0028
        bs.inputs['Subsurface Radius'].default_value=(1.,.47,.27)
    if k==16:bs.inputs['Metallic'].default_value=.16
    out=g.node('ShaderNodeOutputMaterial',360,420)
    connect(t,bs.outputs[0],out.inputs['Surface'])
    category='人物原版 UV' if k>=42 else '环境用材'
    m['游戏图层']=int(k)
    m['纹理名']=row['name']
    m['用途']=category
    m.asset_mark()
    m.use_fake_user=True
    m.asset_data.description=names[k]+'。'+('配合角色原始 UV。' if k>=42 else '平铺 UV。')+'固有色、切线法线、线性粗糙度与微凹遮蔽。'
    for label in ['尼罗河回声',category,'PBR',row['name']]:m.asset_data.tags.new(label)
    return m

def lamp(s,name,where,energy,col,width,height):
    data=bpy.data.lights.new(name,'AREA')
    data.energy=energy;data.shape='RECTANGLE';data.size=width;data.size_y=height;data.color=col
    o=bpy.data.objects.new(name,data)
    s.collection.objects.link(o);o.location=where
    o.rotation_euler=(-V(where)).to_track_quat('-Z','Y').to_euler()

def swatch(s,k,j,ma,foil):
    center=((j%7-3)*1.165,(1-j//7)*1.354,.0)
    name='NE %02d · '%k+names[k]
    # A very shallow bowed face reveals the response under grazing light.
    m=bpy.data.meshes.new(name)
    verts=[];faces=[];uvs=[]
    count=23
    for y in range(count+1):
        for x in range(count+1):
            u=x/count;v=y/count
            z=.021*math.sin(u*math.pi)*math.sin(v*math.pi)
            verts.append((u-.5,v-.5,z))
            uvs.append((u,v))
    for y in range(count):
        for x in range(count):
            a=y*(count+1)+x
            faces.append((a,a+1,a+count+2,a+count+1))
    m.from_pydata(verts,[],faces)
    m.materials.append(ma)
    layer=m.uv_layers.new(name='UVMap')
    for loop in m.loops:layer.data[loop.index].uv=uvs[loop.vertex_index]
    m.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    m.update()
    o=bpy.data.objects.new(name,m);s.collection.objects.link(o);o.location=center
    thick=o.modifiers.new('样片厚度','SOLIDIFY');thick.thickness=.062
    bevel=o.modifiers.new('磨边','BEVEL');bevel.width=.014;bevel.segments=3;bevel.limit_method='ANGLE'
    text=bpy.data.curves.new('编号 %02d'%k,'FONT')
    text.body='%02d'%k;text.size=.139;text.align_x='CENTER';text.align_y='CENTER'
    text.materials.append(foil)
    label=bpy.data.objects.new(text.name,text);s.collection.objects.link(label)
    label.location=V(center)+V((0.,-.646,-.062))
def plain(name,color):
    mat=bpy.data.materials.new(name)
    if not mat.node_tree:mat.use_nodes=True
    n=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    n.inputs['Base Color'].default_value=(*color,1.)
    n.inputs['Roughness'].default_value=.77
    return mat

if args.build:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    s=bpy.context.scene
    s.name='环境样片 • 编号对应游戏纹理图集'
    s['说明']='环境样片 21 组。其余 8 组为人物原版 UV，位于资产浏览器。'
    s.world=bpy.data.worlds.new('深蓝工作台')
    if not s.world.node_tree:s.world.use_nodes=True
    sky=next(n for n in s.world.node_tree.nodes if n.type=='BACKGROUND')
    sky.inputs[0].default_value=(.71,.814,.992,1.)
    sky.inputs[1].default_value=.258
    s.render.engine='CYCLES'
    s.render.resolution_x=2240;s.render.resolution_y=1160;s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.color_depth='8'
    s.render.filepath='//../Preview/环境材质.png'
    s.cycles.device='CPU';s.cycles.samples=18;s.cycles.max_bounces=4
    s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE'
    s.cycles.seed=54430
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
    bpy.ops.mesh.primitive_plane_add(size=18,location=(0,0,-.067))
    stage=bpy.context.object;stage.name='工作台'
    stage.data.materials.append(plain('深青灰',(.015,.026,.032)))
    foil=plain('黄铜字',(.92,.644,.217))
    materials={}
    for row in manifest['layers']:
        k=row['index']
        materials[k]=pbr(row)
    for i,k in enumerate(k for k in materials if k<42):
        swatch(s,k,i,materials[k],foil)
    lamp(s,'左侧低角度暖光',(-5.9,2.48,4.3),730.,(1.,.89,.75),3.,4.)
    lamp(s,'右侧天光',(4.2,2.83,6.43),565.,(.723,.854,1.),4.75,5.4)
    lamp(s,'顶光',(0.,-1.,7.79),617.,(1.,.96,.88),7.25,3.1)
    c=bpy.data.cameras.new('样片总览')
    c.type='ORTHO';c.ortho_scale=8.34
    camera=bpy.data.objects.new(c.name,c);s.collection.objects.link(camera);s.camera=camera
    camera.location=(0.,-2.73,13.)
    camera.rotation_euler=(V((0.,-.088,0.))-camera.location).to_track_quat('-Z','Y').to_euler()
    bpy.context.view_layer.update()
    for screen in bpy.data.screens:
        for ar in screen.areas:
            if ar.type=='VIEW_3D':
                view=ar.spaces.active
                view.region_3d.view_perspective='CAMERA';view.overlay.show_overlays=False
                view.shading.type='SOLID';view.shading.color_type='TEXTURE'
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT),compress=True,relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(OUT),load_ui=False,use_scripts=False)
s=bpy.context.scene
assets=sorted([m for m in bpy.data.materials if m.asset_data],key=lambda m:m['游戏图层'])
assert len(assets)==29
packed=[im for im in bpy.data.images if im.users and '游戏图层' in im]
assert len(packed)==58
for im in packed:
    a=np.empty((1024,1024,4),'f4')
    im.pixels.foreach_get(a.ravel())
    assert im.packed_file and im.alpha_mode=='CHANNEL_PACKED'
    assert hashlib.sha256(np.rint(a*255).astype('u1')).hexdigest()==im['原始散列'], im.name
assert not [lib for lib in bpy.data.libraries if lib.users_id]
for m in assets:
    bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    assert all(bs.inputs[k].is_linked for k in ('Roughness','Base Color','Normal'))
info={'blender':bpy.app.version_string,'asset_count':len(assets),'packed_images':len(packed),
      'materials':{m['游戏图层']:m.name for m in assets},'blend_hash':hashfile(OUT)}
if args.proof:
    PROOF.parent.mkdir(exist_ok=True)
    s.render.filepath=str(PROOF)
    s.render.resolution_x=args.width;s.render.resolution_y=round(args.width*1160/2240)
    s.cycles.samples=args.samples
    start=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    info.update(proof_sha256=hashfile(PROOF),seconds=round(time.perf_counter()-start,3))
(A/'Checks/library.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')
print('NILE ASSETS',len(assets),'PACKED',len(packed),'OK',flush=True)
