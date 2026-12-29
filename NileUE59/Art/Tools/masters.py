"""Nile Echoes • UE 5.9 scene look development and Cycles master output.
Uses the game's four captured cameras, its original Blender models, the runtime
atlas, and the same new environment and object library the game can load.
No reference frames or plate compositing are used.
"""
from pathlib import Path
import sys, json, math, hashlib, argparse, time, os
sys.dont_write_bytecode=True
import bpy, numpy as np
from mathutils import Vector as V
from math import sin,cos,pi,tau
A=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(A/'Runtime'),str(A/'Tools')]
from NileSurface import install_materials, Graph, connect
from cast import place_actor
SRC=A.parents[1]/'Nile-光影试玩-01'
ORIG=SRC/'Blender-写实试渲'
R=SRC/'试玩/尼罗河回声·光影试玩.app/Contents/Resources'
DIR=A/'Runtime'
STEMS=dict(street='01-开罗商业街',river='02-尼罗河与吉萨',hero='03-集市人物近景',night='04-照相馆夜街')
START=time.monotonic()
ap=argparse.ArgumentParser()
ap.add_argument('--key',required=True,choices=STEMS)
ap.add_argument('--stage',required=True,choices=['build','preview','verify','render','shift','reopen','focus'])
ap.add_argument('--name',default='study')
ap.add_argument('--cpu',action='store_true')
ap.add_argument('--width',type=int,default=896)
ap.add_argument('--samples',type=int,default=8)
ap.add_argument('--cycles-print-stats',action='store_true',help=argparse.SUPPRESS)
ap.add_argument('--face',action='store_true',help='Proof the portrait at native resolution, cropping in the renderer')
arg=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
key=arg.key
stem=STEMS[key]
dest=A/'Scenes'/(stem+'.blend')
capture=A/'Reference/Cameras'/(key+'.json')
original_capture=ORIG/'机位'/(key+'.json')
if arg.stage in ('build','preview') and capture.is_file():
    assert capture.read_bytes()==original_capture.read_bytes(), 'Source camera capture differs from this revision'
cfg=json.loads((capture if capture.is_file() else original_capture).read_text())
DAY=int(cfg['day'])
SUN=V([(.63,.474,.71),(-.946,.289,.17),(-.42,.59,.415)][DAY]).normalized()
def log(*v):print('NILE',key,*v,flush=True)
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def environment_pixels(raw):
    arr=np.memmap(raw,'<f2','r',shape=(1024,4096,4)).astype('f4')
    bright=np.max(arr[:,:,:3],axis=-1,keepdims=True)
    extra=np.maximum(0.,bright-1.83)
    arr[:,:,:3]*=(bright-extra+extra/(1.+.414*extra))/np.maximum(.0001,bright)
    return arr

def environment(s):
    """Use the same .rgba16f upper hemisphere as the live game."""
    raw=DIR/'Sky'/('West%d.rgba16f'%DAY)
    arr=environment_pixels(raw)
    probe=bpy.data.images.new('共用天光 • 西岸 %d'%DAY,width=4096,height=1024,alpha=True,float_buffer=True)
    probe.file_format='OPEN_EXR'
    probe.colorspace_settings.name='Non-Color'
    probe.pixels.foreach_set(arr.ravel())
    probe.update()
    probe['NE source']=raw.name
    probe['NE source hash']=digest(raw)
    probe.pack()
    del arr
    # Match the game's upper-hemisphere sampler. The lower hemisphere uses
    # diffuse sand/stone bounce rather than a repeated image at the horizon.
    t=s.world.node_tree
    t.nodes.clear();g=Graph(t)
    direction=g.node('ShaderNodeTexCoord',-1472,93,'环境方向').outputs['Generated']
    sep=g.node('ShaderNodeSeparateXYZ',-1236,56)
    connect(t,direction,sep.inputs[0])
    az=g.math('ARCTAN2',sep.outputs[0],sep.outputs[1],-1020,345)
    h=g.math('MAXIMUM',sep.outputs[2],0.,-1017,34)
    x=g.math('ADD',g.math('MULTIPLY',az,1/tau,-784,362),.5,-553,343)
    y=g.math('MULTIPLY',g.math('ARCSINE',h,0.,-784,76),2/pi,-544,95)
    uv=g.xyz(x,y,0.,-300,301)
    texture=g.node('ShaderNodeTexImage',-51,308,'日夜环境 • 4096 × 1024')
    texture.image=probe
    texture.extension='EXTEND'
    connect(t,uv,texture.inputs['Vector'])
    below=(.043,.035,.033,1.) if DAY==2 else (.536,.394,.265,1.)
    alpha=g.node('ShaderNodeMapRange',26,-115,'地平线')
    alpha.interpolation_type='SMOOTHSTEP'
    alpha.inputs[1].default_value=-.109
    alpha.inputs[2].default_value=.013
    connect(t,sep.outputs[2],alpha.inputs[0])
    horizon=g.node('ShaderNodeMixRGB',375,215,'地面反弹')
    connect(t,alpha.outputs[0],horizon.inputs[0]);connect(t,below,horizon.inputs[1]);connect(t,texture.outputs[0],horizon.inputs[2])
    tint=g.node('ShaderNodeMixRGB',609,217,'胶片白平衡')
    tint.blend_type='MULTIPLY'
    tint.inputs[0].default_value=1.
    connect(t,horizon.outputs[0],tint.inputs[1])
    tint.inputs[2].default_value=(.89,.95,1.06,1.) if DAY==2 else (1.12,1.004,.894,1.)
    bg=g.node('ShaderNodeBackground',882,199,'环境补光')
    bg.inputs[1].default_value={'street':.755,'hero':.672,'river':.688,'night':1.308}[key]
    connect(t,tint.outputs[0],bg.inputs[0])
    wo=g.node('ShaderNodeOutputWorld',1141,173)
    connect(t,bg.outputs[0],wo.inputs['Surface'])
    sun=next(o for o in s.objects if o.type=='LIGHT' and o.data.type=='SUN')
    sun.rotation_euler=(-SUN).to_track_quat('-Z','Y').to_euler()
    sun.data.energy={'street':8.65,'hero':7.24,'river':10.42,'night':.147}[key]
    sun.data.color=(.426,.647,1.) if DAY==2 else (1.,.821,.641)
    sun.data.angle=math.radians(.92 if key=='river' else 1.07)
    # Only the physical sun light contributes a disc. No painted specular hotspots.
    s.world.mist_settings.start={'street':17.,'hero':12.,'night':16.,'river':54.}[key]
    s.world.mist_settings.depth={'street':1090.,'hero':1680.,'night':719.,'river':4650.}[key]
    s.world['NE environment']=raw.name
    s.world['NE sun']=list(SUN)
    s.world['NE origin']=digest(raw)
    if key=='hero':
        # The new water-side sky already contributes a broad fill. The older
        # studio bounce cards need less power to preserve cheek and lip relief.
        for lamp,energy in [('浅墙反射',148.),('天空补光',45.),('发梢逆光',198.),('衣领回光',12.)]:
            s.objects['人像 | '+lamp].data.energy=energy

def attach_district(s):
    collname='NE • 古代西岸' if key=='river' else 'NE • 开罗'
    lib=A/'Skydome/灯影与纸莎草 · 材质道具.blend'
    with bpy.data.libraries.load(str(lib),link=False) as (source,copy):
        assert collname in source.collections
        copy.collections=[collname]
    col=copy.collections[0]
    col.hide_render=False;col.hide_viewport=False
    s.collection.children.link(col)
    if key=='night':
        # The earlier shot added proxy brackets and unattached petals.
        # Replace those with the actual library, keeping the physical bulbs.
        for o in list(s.objects):
            if o.name.startswith(('灯座','支架','八角风灯','风灯顶盖','风灯骨架','九重葛 | 橱窗')):
                o.hide_render=True;o.hide_set(True)
    for ob in col.objects:
        for m in ob.data.materials:
            bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            if m.get('Nile surface',[])[13] and DAY==0:
                bs.inputs['Emission Strength'].default_value=.2775
    return [ob.name for ob in col.objects]

def area(s,name,pos,look,power,c,size):
    obj=bpy.data.objects.new(name,bpy.data.lights.new(name,'AREA'))
    s.collection.objects.link(obj)
    obj.location=pos;obj.rotation_euler=(V(look)-V(pos)).to_track_quat('-Z','Y').to_euler()
    obj.data.energy=power;obj.data.color=c
    obj.data.shape='RECTANGLE';obj.data.size=size[0];obj.data.size_y=size[1]
    return obj
def setval(t,bs,k,v):
    if k not in bs.inputs:return
    q=bs.inputs[k]
    if hasattr(v,'node'):
        connect(t,v,q)
    else:
        for link in list(q.links):t.links.remove(link)
        q.default_value=v
def socket_value(q):return q.links[0].from_socket if q.is_linked else q.default_value
def matgraph(ma):
    t=ma.node_tree
    x=min(q.location.x for q in t.nodes)
    y=min(q.location.y for q in t.nodes)-450.
    return t,Graph(t,x,y)
def roughness(g,position,sc,low,high,label):
    n=g.node('ShaderNodeTexNoise',258,45,label)
    n.inputs['Scale'].default_value=sc;n.inputs['Detail'].default_value=4.
    n.inputs['Roughness'].default_value=.568
    connect(g.t,position,n.inputs[0])
    u=g.node('ShaderNodeMapRange',531,64,label)
    u.interpolation_type='SMOOTHSTEP'
    for k,v in enumerate([.268,.731,low,high]):
        u.inputs[k+1].default_value=v
    connect(g.t,n.outputs[0],u.inputs[0]);return u.outputs[0]
def finish_cars(s):
    specs={'paint':0,'glass':0,'tyre':0,'metal':0}
    for ma in bpy.data.materials:
        if not ma.node_tree:continue
        t,g=matgraph(ma)
        bs=next((n for n in t.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if not bs:continue
        tag=ma.name.lower().split('•')[-1].split('·')[-1].strip()
        if tag in {'buswhite','taxiwhite','silver','cabgreen','carteal','cargreen','slateblue','carblack','delta blue green pearl','enamel ivory','pomegranate lacquer','midnight indigo'}:
            pos=g.node('ShaderNodeTexCoord',-34,32,'车身空间').outputs['Object']
            rough=roughness(g,pos,158.,.052,.139,'清漆橘皮')
            setval(t,bs,'Coat Weight',.762)
            setval(t,bs,'Coat IOR',1.495)
            setval(t,bs,'Coat Roughness',rough)
            setval(t,bs,'Metallic',.165 if tag in {'buswhite','taxiwhite','enamel ivory'} else .49)
            specs['paint']+=1
        elif tag in {'windscreen glass','window glass','glass','skyglass','window'}:
            pos=g.node('ShaderNodeTexCoord',-32,37).outputs['Object']
            setval(t,bs,'Roughness',roughness(g,pos,1.57,.022,.066,'内外玻璃细痕'))
            setval(t,bs,'IOR',1.48)
            specs['glass']+=1
        elif tag in {'road compound','tyre sidewall','dust on tyre walls','rubber','gaskets'}:
            setval(t,bs,'Specular IOR Level',.276)
            setval(t,bs,'Roughness',.692)
            specs['tyre']+=1
        elif tag in {'bright moulding','rim chrome','machined face','wheel brightwork','brushed trim','satin aluminium'}:
            setval(t,bs,'Metallic',.84)
            setval(t,bs,'Roughness',.274)
            setval(t,bs,'Anisotropic IOR Level',.367)
            specs['metal']+=1
    if key=='street':
        area(s,'街口 | 树影间的车窗长光',(341.04,-225.75,6.02),(342.11,-227.41,3.24),91.,(1.,.901,.779),(4.7,.42))
    if key=='hero':
        area(s,'集市 | 白布柔光',(341.81,-229.86,4.15),(340.35,-230.185,3.722),39.,(1.,.878,.753),(.444,.715))
        area(s,'集市 | 橱窗轮廓',(339.32,-230.96,4.35),(340.31,-230.21,3.71),78.,(1.,.638,.367),(.33,1.39))
        for ma in bpy.data.materials:
            if not ma.name.startswith('玛雅'):continue
            if not ma.node_tree:continue
            t=ma.node_tree
            bs=next((n for n in t.nodes if n.type=='BSDF_PRINCIPLED'),None)
            if not bs:continue
            if '面庞' in ma.name:
                setval(t,bs,'Specular IOR Level',.345)
                setval(t,bs,'Subsurface Weight',.242)
            if '虹膜' in ma.name or '巩膜' in ma.name:
                setval(t,bs,'Coat Roughness',.034)
                setval(t,bs,'Coat Weight',.73)
        for lamp in s.objects:
            if lamp.type=='LIGHT' and '人像 |' in lamp.name:
                lamp.data.energy*=.74
    if key=='night':
        # Lower the cool studio while retaining the warmer café spill. Secondary
        # bounce reaches the foreground without lighting the whole courtyard.
        area(s,'室外 | 街角月光',(364.92,-228.76,7.43),(368.235,-224.42,2.508),101.,(.316,.522,1.),(3.33,2.73))
        area(s,'门楣 | 冷白灯反射',(367.89,-220.874,4.71),(368.,-223.35,2.401),21.,(.442,.855,.958),(3.24,.297))
        for o in s.objects:
            if o.type!='LIGHT':continue
            if o.name.startswith('暖色壁灯'):o.data.energy*=.88
            if o.name.startswith('相馆 |'):o.data.color=(.602,.857,1.)
            if o.name.startswith('夜行 |'):o.data.energy*=.73
    return specs
def finish_river(s):
    water=next(o for o in s.objects if o.get('meshIndex')==364)
    mat=water.data.materials[0]
    t,g=matgraph(mat);b=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    setval(t,b,'Metallic',0.)
    setval(t,b,'IOR',1.333)
    setval(t,b,'Transmission Weight',.111)
    setval(t,b,'Coat Weight',.416)
    setval(t,b,'Coat Roughness',.041)
    # Preserve the original long waves. Rebalance directional ripples toward
    # the edges so tree trunks and sail seams remain readable in reflections.
    for n in list(t.nodes):
        if n.type!='BUMP':continue
        n.inputs['Strength'].default_value*=.726
    vertices=water.data.vertices
    coords=np.empty((len(vertices),3),'f4')
    vertices.foreach_get('co',coords.ravel())
    x,y,z=coords.T
    z*=.782
    # Add a tapered, stationary wash around each moored hull. No long speed
    # wake is drawn behind a ship that was stationary in the captured frame.
    hulls=[]
    for obj in s.objects:
        if obj.get('meshIndex') not in (99,101,103,114,118,125,133,135,137,883):continue
        if obj.type!='MESH':continue
        a=np.empty(len(obj.data.vertices)*3,dtype='f4')
        obj.data.vertices.foreach_get('co',a)
        a=a.reshape(-1,3)
        a=a@np.array(obj.matrix_world.to_3x3()).T+np.array(obj.matrix_world.translation)
        a=a[np.abs(a[:,2])<.4,:2]
        if len(a)<19:continue
        center=np.median(a,axis=0)
        # Estimate a waterline ellipse from the true local hull coordinates.
        vals,basis=np.linalg.eigh(np.cov((a-center).T))
        width,length=np.percentile(np.abs((a-center)@basis),96,axis=0)
        if not (.04<width<5 and length>1.):continue
        region=((x-center[0])**2+(y-center[1])**2)<(length+3.)**2
        local=(coords[region,:2]-center)@basis
        dist=(np.sqrt((local[:,0]/width)**2+(local[:,1]/length)**2)-1.)*width
        z[region]+=(.021*np.exp(-np.abs(dist)*1.247)*np.cos(14.1*dist+.22*local[:,1])).astype('f4')
        hulls.append(obj.name)
    vertices.foreach_set('co',coords.ravel())
    water.data.update()
    for ma in bpy.data.materials:
        if not ma.node_tree or 'linen_sail' not in ma.name:continue
        t,g=matgraph(ma)
        sail=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
        setval(t,sail,'Sheen Weight',.193)
        setval(t,sail,'Sheen Roughness',.83)
    # Lightly warm the rough limestone courses and preserve their seams.
    for ma in bpy.data.materials:
        if not ma.node_tree or '石灰岩' not in ma.name:continue
        b=next((n for n in ma.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if b and not b.inputs['Base Color'].is_linked:
            c=b.inputs['Base Color'].default_value
            c[0]*=1.04;c[1]*=.967;c[2]*=.847
    return dict(water_mesh=water.name,verts=len(vertices),hulls=hulls,max_height=float(z.max()),min_height=float(z.min()))

def effects_group(s):
    if hasattr(s,'compositor_effects'):
        groups=[v.node_group for v in s.compositor_effects if v.node_group]
        assert len(groups)==1, 'Unexpected compositor configuration'
        return groups[0]
    return s.compositing_node_group

def compositor(s):
    # Retain depth-falloff from the source scene, with shine only on highlights.
    comp=effects_group(s)
    if not comp:return
    for n in comp.nodes:
        if n.type=='GLARE':
            n.inputs['Threshold'].default_value=2.73 if key=='night' else 3.78
            n.inputs['Strength'].default_value=.144 if key=='night' else .067
            n.label='只扩散高光'
        if n.type=='BLUR':n.label='只平滑雾层'
        assert n.type!='IMAGE'
def master_config(s):
    p=s.render
    c=s.cycles
    p.engine='CYCLES';c.device='GPU'
    p.resolution_x=3840;p.resolution_y=2160;p.resolution_percentage=100
    p.pixel_aspect_x=p.pixel_aspect_y=1.
    p.image_settings.file_format='PNG';p.image_settings.color_mode='RGB'
    p.image_settings.color_depth='16';p.image_settings.compression=26
    p.use_border=False;p.use_sequencer=False;p.use_stamp=False;p.use_persistent_data=False
    p.film_transparent=False;p.use_motion_blur=False;p.use_file_extension=True
    p.filepath='//../Frames/'+stem+'.png'
    c.samples={'street':144,'river':160,'hero':192,'night':192}[key]
    c.use_adaptive_sampling=True
    c.adaptive_min_samples=14
    c.adaptive_threshold={'street':.014,'river':.013,'hero':.012,'night':.014}[key]
    c.max_bounces=8;c.diffuse_bounces=4;c.glossy_bounces=4;c.transmission_bounces=6
    c.transparent_max_bounces=20;c.volume_bounces=1
    c.blur_glossy=.44;c.sample_clamp_indirect=6.;c.seed=91573+list(STEMS).index(key)
    c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_input_passes='RGB_ALBEDO_NORMAL'
    if hasattr(c,'denoising_prefilter'):c.denoising_prefilter='ACCURATE'
    if hasattr(c,'use_animated_seed'):c.use_animated_seed=False
    c.use_auto_tile=True
    c.tile_size=2048
    if hasattr(c,'pixel_filter_type'):c.pixel_filter_type='BLACKMAN_HARRIS'
    if hasattr(c,'filter_width'):c.filter_width=1.29
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure={'street':-.176,'hero':-.205,'night':.676,'river':-.269}[key]
    dof=s.camera.data.dof
    dof.use_dof=key=='hero'
    dof.focus_object=None
    dof.aperture_fstop=4.8 if key=='hero' else 8.
    p.fps=60;p.fps_base=1.
    for layer in s.view_layers:
        if hasattr(layer,'samples'):layer.samples=0
        layer.cycles.use_denoising=True
    bpy.context.preferences.filepaths.save_version=0

def build():
    source=ORIG/'工程'/(stem+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    s.name='尼罗河回声 • '+stem
    s['版本说明']='UE 5.9 同机位离线美术。光影试玩 01 的相机和姿态，游戏用图集与天空，Cycles 静帧。'
    s['游戏截图机位']=json.dumps([cfg['eye'],cfg['target'],cfg['fov']],ensure_ascii=False)
    master_config(s)
    environment(s)
    props=attach_district(s)
    actor=None
    if key!='river':
        actor=place_actor(s,cfg,dict(street=2238,hero=2241,night=2239)[key])
        s['角色信息']=json.dumps(actor,ensure_ascii=False)
        log('actor',actor)
        axis=s.camera.matrix_world.to_quaternion()@V((0,0,-1))
        s.camera.data.dof.focus_distance=(V(actor['eye'])-s.camera.location).dot(axis)
    mats=install_materials(s,R/'Data',layers_dir=DIR)
    log('textures',mats['materials'],mats['layers'])
    change=finish_river(s) if key=='river' else finish_cars(s)
    compositor(s)
    # Put controls and provenance in the project so a reopened file is legible
    # even if it has been moved away from the source tree.
    for screen in bpy.data.screens:
        for ar in screen.areas:
            if ar.type=='VIEW_3D':
                sp=ar.spaces.active
                sp.overlay.show_overlays=False
                sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=3.7
                sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
                sp.clip_end=7400.
    for im in bpy.data.images:
        if not im.users or im.type in ('RENDER_RESULT','COMPOSITING') or im.packed_file:continue
        im.pack()
        assert im.packed_file,im.name
    assert len(props)==6
    bpy.context.view_layer.update()
    return s,dict(source=str(source),props=props,actor=actor,materials=mats,adjustments=change)

def check(s,thorough=False):
    c=s.camera
    measured=(c.matrix_world.to_quaternion()@V((0,0,-1))).normalized()
    desired=(V(cfg['target'])-V(cfg['eye'])).normalized()
    err=[(c.matrix_world.translation-V(cfg['eye'])).length,(measured-desired).length,abs(math.degrees(c.data.angle)-cfg['fov'])]
    assert max(err)<.00003,(err,c.location,c.data.lens)
    assert c.data.dof.use_dof==(key=='hero') and c.data.sensor_fit=='HORIZONTAL'
    if key=='hero':
        near_eye=V(json.loads(s['角色信息'])['eye'])
        assert abs(c.data.dof.focus_distance-(near_eye-c.location).dot(measured))<.0001
    assert not c.data.shift_x and not c.data.shift_y
    sun=next(o for o in s.objects if o.type=='LIGHT' and o.data.type=='SUN')
    direct=(sun.matrix_world.to_quaternion()@V((0,0,1))).normalized()
    assert (direct-SUN).length<.00002
    missing=[im.name for im in bpy.data.images if im.users and im.type not in ('RENDER_RESULT','COMPOSITING') and not im.packed_file]
    assert not missing,missing
    linked_ids=[(lib.name,len(lib.users_id)) for lib in bpy.data.libraries if lib.users_id]
    assert not linked_ids,linked_ids
    verified=[];images=[i for i in bpy.data.images if i.users and 'NE index' in i]
    assert len(images)>5
    if thorough:
        for im in images:
            assert list(im.size)==[1024,1024] and im.colorspace_settings.name=='Non-Color'
            assert im.alpha_mode=='CHANNEL_PACKED'
            sub=np.empty((1024,1024,4),'f4');im.pixels.foreach_get(sub.ravel())
            assert np.isfinite(sub).all()
            raw=np.rint(sub*255).astype('u1')
            assert hashlib.sha256(raw).hexdigest()==im['NE hash'],im.name
            verified.append(int(im['NE index']))
    comp=effects_group(s)
    assert not any(n.type=='IMAGE' for n in comp.nodes)
    sky=next(n.image for n in s.world.node_tree.nodes if n.type=='TEX_IMAGE')
    assert sky.packed_file and sky['NE source hash']==s.world['NE origin']
    assert list(sky.size)==[4096,1024]
    if thorough:
        raw=DIR/'Sky'/('West%d.rgba16f'%DAY)
        assert sky.is_float and digest(raw)==sky['NE source hash']
        expected=environment_pixels(raw)
        raster=np.empty_like(expected)
        sky.pixels.foreach_get(raster.ravel())
        assert np.isfinite(raster).all()
        # Blender may store 16-bit EXR pixels when packing generated images.
        # Test decoded values with half-float tolerance after the actual re-open.
        deviation=np.max(np.abs(raster-expected)/np.maximum(.01,expected))
        log('sky relative difference',float(deviation))
        assert deviation<.0013, float(deviation)
        del expected,raster
    linked=0
    for m in bpy.data.materials:
        if not m.get('NE detail'):continue
        bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        if not (bs.inputs['Normal'].is_linked and bs.inputs['Roughness'].is_linked):continue
        linked+=1
    if key=='street':assert 11 in [i['NE index'] for i in images]
    if key=='night':assert 12 in [i['NE index'] for i in images]
    if key=='hero':assert 43 in [i['NE index'] for i in images]
    if key=='river':assert 3 in [i['NE index'] for i in images]
    actor=json.loads(s.get('角色信息','null'))
    return dict(shot=key,scene=s.name,source_day=DAY,blender=bpy.app.version_string,source_revision=cfg.get('revision'),size=[s.render.resolution_x,s.render.resolution_y],camera=list(c.location),direction=list(measured),fov=math.degrees(c.data.angle),errors=err,dof=c.data.dof.use_dof,sky=sky['NE source'],sky_hash=sky['NE source hash'],sun=list(direct),sun_energy=sun.data.energy,exposure=s.view_settings.exposure,actor=actor,materials_linked=linked,packed=sum(1 for i in bpy.data.images if i.packed_file),missing=missing,linked_libraries=linked_ids,verified_layers=sorted(verified),compositor=[n.type for n in comp.nodes],scene_objects=len(s.objects),render=s.render.engine,denoiser=s.cycles.denoiser,max_samples=s.cycles.samples,min_samples=s.cycles.adaptive_min_samples,threshold=s.cycles.adaptive_threshold,transform=s.view_settings.view_transform)
def device(s):
    if arg.cpu:
        s.cycles.device='CPU'
        return ['CPU']
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='METAL';pref.refresh_devices()
    for d in pref.devices:d.use=d.type=='METAL'
    found=[d.name for d in pref.devices if d.use and d.type=='METAL']
    if not found:raise RuntimeError('Requested Metal GPU not visible. For a CPU proof pass --cpu.')
    s.cycles.device='GPU'
    return found

def write(data,file):
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    log('evidence',str(file))
if arg.stage in ('build','preview'):
    s,change=build()
else:
    bpy.ops.wm.open_mainfile(filepath=str(dest),load_ui=False,use_scripts=False)
    s=bpy.context.scene;change={}
    bpy.context.view_layer.update()
evidence=check(s,thorough=arg.stage in ('verify','render'))
evidence.update(focus_m=s.camera.data.dof.focus_distance, fstop=s.camera.data.dof.aperture_fstop)
if arg.stage=='build':
    assert dest.parent.resolve()==(A/'Scenes').resolve()
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
    evidence.update(seconds=round(time.monotonic()-START,3),changes=change,scene_sha256=digest(dest))
    write(evidence,A/'Checks'/(key+'-build.json'))
elif arg.stage=='verify':
    evidence.update(scene_sha256=digest(dest),seconds=round(time.monotonic()-START,3))
    write(evidence,A/'Checks'/(key+'-verify.json'))
else:
    evidence.update(devices=device(s))
    if arg.stage=='render':
        path=A/'Frames'/(stem+'.png')
        proof=A/'Checks'/(key+'-render.json')
        evidence.update(scene_sha256=digest(dest))
    else:
        assert arg.name.replace('-','').replace('_','').isalnum()
        path=A/'Studies'/(key+'-'+arg.name+'.png')
        proof=A/'Checks'/(key+'-'+arg.name+'.json')
        assert arg.width%16==0 and arg.width>0
        s.render.resolution_x=arg.width;s.render.resolution_y=arg.width*9//16
        s.cycles.samples=arg.samples;s.cycles.adaptive_min_samples=max(2,min(7,arg.samples//3))
        s.cycles.adaptive_threshold=.045
        s.render.image_settings.color_depth='8'
        if arg.stage=='shift':
            s.camera.location+=s.camera.matrix_world.to_quaternion()@V((.27 if key=='hero' else .73,0.,0.))
        if arg.stage=='focus' and evidence['actor']:
            s.camera.data.dof.use_dof=True
            s.camera.data.dof.aperture_fstop=7.1
        if arg.face:
            assert key=='hero' and arg.width==3840
            p=s.render
            p.use_border=True;p.use_crop_to_border=True
            p.border_min_x=.375;p.border_max_x=.625
            p.border_min_y=.375;p.border_max_y=.875
            evidence['border']=[p.border_min_x,p.border_max_x,p.border_min_y,p.border_max_y]
    s.render.filepath=str(path)
    evidence.update(stage=arg.stage,render_size=[s.render.resolution_x,s.render.resolution_y],rendered_camera=list(s.camera.location),rendered_samples=s.cycles.samples,rendered_dof=s.camera.data.dof.use_dof)
    log('RENDER',path,evidence['devices'],s.render.resolution_x,s.cycles.samples)
    stamp=time.monotonic()
    bpy.ops.render.render(write_still=True)
    render_sec=time.monotonic()-stamp
    with path.open('rb') as src:hdr=src.read(32)
    assert hdr[:8]==b'\x89PNG\r\n\x1a\n' and hdr[25]==2 and hdr[24]==int(s.render.image_settings.color_depth)
    dims=[int.from_bytes(hdr[16:20],'big'),int.from_bytes(hdr[20:24],'big')]
    assert dims==([960,1080] if 'border' in evidence else [s.render.resolution_x,s.render.resolution_y])
    evidence['png_size']=dims
    evidence.update(seconds=round(render_sec,3),total_seconds=round(time.monotonic()-START,3),bit_depth=hdr[24],frame=path.name,sha256=digest(path),bytes=path.stat().st_size)
    write(evidence,proof)
    log('DONE',evidence['seconds'],path.name)
