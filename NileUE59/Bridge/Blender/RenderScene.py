"""Nile Echoes — editable Cycles reconstructions.
A photographic job only references the shipped, fixed set of assets. No network or add-ons.
Use Blender 5.3 or 4.5 LTS in background with --factory-startup, --python-exit-code 1, -P and -- job.json.
"""
from pathlib import Path
from math import sin,cos,pi,tan,radians
import bpy,os,sys,json,math,time
sys.dont_write_bytecode=True
from mathutils import Matrix as M, Vector as V
import numpy as np
args=sys.argv[sys.argv.index('--')+1:]
jobmode=args and args[0].endswith('.json')
if jobmode:
    job=Path(args[0]).resolve();cfg=json.loads(job.read_text());resources=Path(__file__).resolve().parents[1]
    data=resources/'Data'
    out=job.parent
    if len(args)>1 and args[1]=='dev':
        resources=Path(os.environ['ROOT'])/'Content';data=Path(os.environ.get('RES',os.environ['BASE']))/'Data'
else:
    project=Path(os.environ['ROOT']);resources=project/'Content';data=Path(os.environ.get('RES',os.environ['BASE']))/'Data'
    out=project/'Reports/Cycles'
    cfg=dict(name=args[0] if args else 'quay',width=int(args[1]) if len(args)>1 else 1024,samples=int(args[2]) if len(args)>2 else 12)
out.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(resources/'Blender'))
from Fibres import equine,colourize,shoreline
roads=json.loads((resources/'Roads.json').read_text())['routes']
def pathshot(k,s,h,back,forward):
    p=np.array(roads[k]);a=p[s];d=p[s+2]-p[s-2];d/=np.linalg.norm(d)
    return ((a-d*back+[0,0,h]).tolist(),(a+d*forward+[0,0,1.28]).tolist())
def settings():
    mark=cfg['name']
    views={
        'quay':(0,0,[356,-232,3.63],[281,-170,9.75],65),
        'street':(1,1,[337.3,-232.6,3.89],[364,-230.2,4.54],69),
        'shop':(1,1,[367.77,-219.25,3.96],[368.27,-216.28,3.58],75),
        'oldtown':(0,0,[357.39,-238.68,3.39],[381,-242.6,3.75],69),
        'stable':(0,0,[251.5,-231.6,3.35],[246.9,-238.8,2.82],65),
        'bridge':(0,1,*pathshot(1,227,3.57,5,20),63),
        'dunes':(0,0,*pathshot(2,760,7.61,9,41),62),
        'causeway':(0,0,*pathshot(0,918,4.46,6,32),61),
        'khafre':(0,0,[-623,-178,66],[-670,21,110],69),
        'khufu':(0,1,[-496,219,78],[-344,434,106],70),
        'plateau':(0,1,[-772,-384,78],[-916,-299,83],59),
        'cover':(0,1,[413,-328,66],[-499,-68,34],47),
        'river':(0,0,[356.2,-199,1.12],[354,-185,.9],61),
        'stars':(0,2,[354.4,-204.59,.775],[354.48,-246,.38],38),
        'empty':(0,1,[357.91,-193.91,1.47],[354.9,-189,1.19],45),
        'portrait':(0,1,[357.91,-193.91,1.47],[354.9,-189,1.19],45),
        'close':(0,1,[356.51,-191.68,1.67],[354.9,-189,1.714],31),
        'home':(0,2,[355.22,-241.89,3.06],[354.56,-245.27,2.79],57),
        'aerial':(0,1,[215,-420,133],[-626,93,41],76),
        'banner':(0,1,[380,-110,33],[-561,-41,25],61),
    }
    # Photographic positions in the walkable map, also used by the in-game panorama viewer.
    special=[
        (1,1,(353.71,-230.61,3.93),(377.,-227.,3.93)),
        (0,0,(361.84,-221.00,3.28),(321,-210,3.28)),
        (0,1,(0,0,0),(0,0,0)),
        (0,0,(0,0,0),(0,0,0)),
        (0,1,(-766,-387,78),(-916,-299,78)),
        (0,0,(-612,-197,66),(-670,21,66)),
        (0,1,(-485,197,69),(-344,434,69)),
        (0,2,(354.4,-204.59,.775),(354.48,-246,.775))]
    for k,a in enumerate(special):
        if k in (2,3):
            p,q=pathshot(k-1,232 if k==2 else 745,2.36,0,5)
            q[2]=p[2];a=(0,a[1],p,q)
        views['pano'+str(k)]=(*a,80)
    if jobmode:return cfg['era'],cfg['day'],cfg['eye'],cfg['target'],cfg['fov']
    return views[mark]
panorama=cfg['name'].startswith('pano')
complete=bool(cfg.get('completeMap'))
gameSky=jobmode and (complete or cfg.get('gameSky') or cfg['name']=='Nile') and (resources/'Sky'/'West0.rgba16f').is_file()
era,day,eye,target,fov=settings();eye=V(eye);target=V(target)
which='modern' if era else 'old'
base=data/which
db=json.loads((base/'world.json').read_text())
meshes=db['meshes'];groups=db['groups'];objects=db['objects']
if cfg.get('revision') and cfg['revision']!=db.get('workshop',{}).get('revision'):
    raise ValueError('The game asset table changed after the shot. Re-export the camera and poses from the current build.')
vtype='3f4,4u1,2f2,u2,u1,u1';pt='3f2,2u1'
verts=np.memmap(base/'world.raw',mode='r',dtype=vtype)
indices=np.memmap(base/'faces.raw',mode='r',dtype='u4')
poses=np.memmap(base/'motion.raw',mode='r',dtype=pt)
extra=np.memmap(resources/('Cast.'+which+'.raw'),mode='r',dtype=pt)
packet='Driving' if era else 'Equipment'
gear=np.memmap(resources/(packet+'.raw'),mode='r',dtype=pt)
for objId,ofs in json.loads((resources/(packet+'.json')).read_text())['ids'].items():
    if objects[int(objId)].get('edited'):continue
    meshes[objects[int(objId)]['mesh']]['pose']=len(poses)+len(extra)+ofs
if not era:
    west=json.loads((resources/'West.json').read_text())
    west_start=len(meshes)
    westVerts=np.memmap(resources/'West.raw',mode='r',dtype=vtype)
    westIdx=np.memmap(resources/'West.idx',mode='r',dtype='u4')
    for part in west:
        meshes.append(dict(name=part['name'],kind='prop',lo=part['lo'],hi=part['hi'],begin=part['begin'],count=part['count'],west=True,ranges=[[part['start'],part['count']]]*3,ns=0,pose=-1))
        objects.append(dict(name=part['name'],group=-1,mesh=len(meshes)-1,coll='off',x=[1,0,0,0,0,1,0,0,0,0,1,0],ext=part['role']))
# Detail batches extend the base mesh table AFTER the west bank road pieces.
# They have their own index and vertex origins, even in the modern city.
district=resources/('Detail-'+which)
if jobmode and district.with_suffix('.json').is_file():
    meta=json.loads(district.with_suffix('.json').read_text())
    if meta['base']!=len(db['materials']):
        raise ValueError('District palette no longer matches the photographed world')
    districtVerts=np.memmap(district.with_suffix('.raw'),mode='r',dtype=vtype)
    districtIdx=np.memmap(district.with_suffix('.idx'),mode='r',dtype='u4')
    for n,values in enumerate(meta['materials']):
        db['materials'].append(dict(name=f'街区细部 · {n+1}',v=values))
    for part in meta['parts']:
        if part['begin']+part['count']>len(districtVerts) or part['start']+part['length']>len(districtIdx):
            raise ValueError('Invalid district mesh range')
        meshes.append(dict(name=part['title'],kind='green' if part['kind']==5 else 'prop',
                           lo=part['lo'],hi=part['hi'],begin=part['begin'],count=part['count'],
                           district=True,ranges=[[part['start'],part['length']]]*3,ns=0,pose=-1))
if jobmode and any(not 0<=int(entry[0])<len(meshes) for entry in cfg.get('items',())):
    raise ValueError('Photo refers to geometry not present in this game build')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.name=('尼罗河回声 · 开罗 · ' if era else '尼罗河回声 · 吉萨 · ')+cfg['name']
sc['Nile era']=which
sc['Nile camera']=json.dumps(dict(eye=list(eye),target=list(target),horizontal_fov=fov))
sc['Nile revision']=cfg.get('revision','')
sc.render.engine='CYCLES';sc.render.resolution_x=cfg['width'];sc.render.resolution_y=cfg.get('height',round(cfg['width']*9/16))
sc.render.resolution_percentage=100
if panorama:sc.render.resolution_y=cfg['width']//2
sc.render.image_settings.file_format='JPEG' if panorama else 'PNG';sc.render.image_settings.quality=97;sc.render.image_settings.color_mode='RGB'
sc.render.threads_mode='AUTO';sc.cycles.samples=cfg['samples'];sc.cycles.use_denoising=True
sc.cycles.seed=41
sc.render.use_persistent_data=False
sc.render.image_settings.color_depth='8' if panorama else '16'
sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.022;sc.cycles.max_bounces=5
sc.cycles.diffuse_bounces=2;sc.cycles.glossy_bounces=3;sc.cycles.transparent_max_bounces=10
sc.cycles.sample_clamp_indirect=4;sc.cycles.blur_glossy=1.0;sc.cycles.use_animated_seed=False
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
manifest=data.parent/(which+'-rooms.json')
allRooms=json.loads(manifest.read_text()) if manifest.is_file() else db['release']['interiors']
room=next((o for o in allRooms if abs(eye.x-o['threshold'][0])<o['width_m']*.493 and .01<(eye.y-o['threshold'][1])*o['direction'][1]<o['depth_m']+.1 and -.03<eye.z-o['threshold'][2]<2.94),None)
interiorView=room is not None
if room:
    axis=room['direction'][1]
    x0,y0,z0=room['threshold'];reach=max(.25,(eye.y-y0)*axis-.18)
    span=room['width_m']*.5 if era else 1.367
    lo=(x0-span-eye.x)/reach;hi=(x0+span-eye.x)/reach
    coneA=math.hypot(1.,lo);coneB=math.hypot(1.,hi)
    sc.view_layers[0].pass_alpha_threshold=0.001
sc.view_settings.exposure=[-.42,-.04,1.48][day]+cfg.get('exposure',0)+(([.45,.36,.32] if era else [.84,.736,.72])[day] if (cfg.get('room',False) or interiorView) else 0)
try:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='METAL';prefs.refresh_devices()
    if cfg.get('spareGPU'):
        import os
        sc.cycles.device='CPU'
        sc.render.threads_mode='FIXED'
        sc.render.threads=max(1,min(8,(os.cpu_count() or 4)//2))
        if hasattr(sc.cycles,'denoising_use_gpu'):sc.cycles.denoising_use_gpu=False
        print("CYCLES background CPU threads",sc.render.threads,flush=True)
    elif any(d.type=='METAL' for d in prefs.devices):
        for d in prefs.devices:d.use=(d.type=='METAL')
        sc.cycles.device='GPU'
        print("CYCLES device",[(d.type,d.name,d.use) for d in prefs.devices],flush=True)
except Exception as ex:print('CPU selection',ex)
camdata=bpy.data.cameras.new('35 mm · 西岸')
cam=bpy.data.objects.new('镜头 · '+cfg['name'],camdata);sc.collection.objects.link(cam);sc.camera=cam
cam.location=eye;cam.rotation_euler=(target-eye).to_track_quat('-Z','Y').to_euler()
camdata.clip_end=6400;camdata.clip_start=.034;camdata.angle=math.radians(fov);camdata.sensor_fit='HORIZONTAL'
if panorama:
    camdata.type='PANO';camdata.panorama_type='EQUIRECTANGULAR'
    sc.cycles.adaptive_threshold=.031
if cfg.get('publication'):
    sc.cycles.adaptive_threshold=.0235 if panorama else .0165
    sc.cycles.adaptive_min_samples=min(12,cfg['samples'])
    sc.cycles.diffuse_bounces=3
    sc.cycles.max_bounces=6
    if panorama and cfg['width']>=6144:
        sc.cycles.use_auto_tile=True
        sc.cycles.tile_size=2048
# The optional 4K still preset budgets more rays for detailed materials and
# glass. Smaller and legacy exports retain their existing sampling settings.
if not panorama and cfg['width']>=3840 and cfg['samples']>=128:
    sc.cycles.adaptive_threshold=.012
    sc.cycles.adaptive_min_samples=24
    sc.cycles.diffuse_bounces=3
    sc.cycles.max_bounces=7
    sc.cycles.glossy_bounces=4
forward=(target-eye).normalized();right=forward.cross(V((0,0,1))).normalized();up=right.cross(forward)
def light(key,kind,p,watts,clr,size,aim=(0,0,-1)):
    d=bpy.data.lights.new(key,kind);d.energy=watts;d.color=clr
    if kind=='SUN':d.angle=size
    elif kind=='AREA':d.shape='DISK';d.size=size
    else:d.shadow_soft_size=size
    ob=bpy.data.objects.new(key,d);sc.collection.objects.link(ob)
    ob.rotation_euler=V(aim).to_track_quat('-Z','Y').to_euler();ob.location=p
    return ob
sun=V([(.43,.68,.66),(-.98,.275,.237),(-.27,.54,.58)][day]).normalized()
if gameSky:sun=V([(.63,.474,.71),(-.946,.289,.17),(-.42,.59,.415)][day]).normalized()
light('太阳' if day<2 else '月光','SUN',eye+sun*300,[6.32,5.41,.11][day],[(1,.896,.764),(1,.535,.227),(.47,.68,1)][day],[.025,.039,.064][day],-sun)
sc.world=bpy.data.worlds.new('河谷大气');sc.world.use_nodes=True
tree=sc.world.node_tree;nodes=tree.nodes;link=tree.links.new
bg=nodes.get('Background');bg.inputs[1].default_value=[.85,.685,.087][day]
tex=nodes.new('ShaderNodeTexCoord');sep=nodes.new('ShaderNodeSeparateXYZ');link(tex.outputs['Generated'],sep.inputs[0])
r=nodes.new('ShaderNodeValToRGB')
def ramp(node,steps):
    e=node.color_ramp.elements
    e.remove(e[1]);e[0].position=steps[0][0];e[0].color=(*steps[0][1],1)
    for pos,c in steps[1:]:e.new(pos).color=(*c,1)
    node.color_ramp.interpolation='EASE'
ramp(r,[[(0,(1.81,2.14,2.36)),(.16,(.44,1.04,1.92)),(.47,(.132,.451,1.21)),(1,(.109,.369,.916))],
        [(0,(2.71,1.46,.797)),(.24,(.429,.392,.614)),(.72,(.061,.198,.457))],
        [(0,(.47,.581,1.09)),(.26,(.091,.159,.438)),(.68,(.018,.072,.219))]][day])
link(sep.outputs['Z'],r.inputs[0])
dot=nodes.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT';dot.inputs[1].default_value=sun;link(tex.outputs[0],dot.inputs[0])
power=nodes.new('ShaderNodeMath');power.operation='POWER';power.inputs[1].default_value=212;link(dot.outputs['Value'],power.inputs[0])
glow=nodes.new('ShaderNodeMixRGB');glow.blend_type='ADD';glow.inputs[2].default_value=[(10,8,5,1),(6.1,2.75,.716,1),(3,4,7,1)][day]
link(power.outputs[0],glow.inputs[0]);link(r.outputs[0],glow.inputs[1]);disk=nodes.new('ShaderNodeMath');disk.operation='GREATER_THAN';disk.inputs[1].default_value=.999956
link(dot.outputs['Value'],disk.inputs[0])
rim=nodes.new('ShaderNodeMixRGB');rim.blend_type='ADD';rim.inputs[2].default_value=[(240,204,134,1),(215,106,27,1),(28,31,42,1)][day]
link(disk.outputs[0],rim.inputs[0]);link(glow.outputs[0],rim.inputs[1]);link(rim.outputs[0],bg.inputs[0])
# The linear upper hemisphere was baked by Blender/skies.py. Reuse it in user photos.
probe=None
if gameSky:
    name='West%d.rgba16f'%day
    rgb=np.memmap(resources/'Sky'/name,mode='r',dtype='<f2',shape=(1024,4096,4)).astype('f4')
    peak=rgb[:,:,:3].max(axis=-1,keepdims=True);diff=np.maximum(0.,peak-1.83)
    rgb[:,:,:3]*=(peak-diff+diff/(1.+.414*diff))/np.maximum(.0001,peak)
    probe=bpy.data.images.new('天光 · 西岸 '+str(day),width=4096,height=1024,alpha=True,float_buffer=True)
    probe.colorspace_settings.name='Non-Color';probe.file_format='OPEN_EXR'
    probe.pixels.foreach_set(rgb.ravel());probe.update()
    del rgb,peak,diff
    def calc(op,a,b=0):
        node=nodes.new('ShaderNodeMath');node.operation=op
        link(a,node.inputs[0])
        if hasattr(b,'node'):link(b,node.inputs[1])
        else:node.inputs[1].default_value=b
        return node.outputs[0]
    az=calc('ARCTAN2',sep.outputs['X'],sep.outputs['Y'])
    pair=nodes.new('ShaderNodeCombineXYZ')
    link(calc('ADD',calc('MULTIPLY',az,1/(2*pi)),.5),pair.inputs[0])
    h=calc('MAXIMUM',sep.outputs['Z'],0.)
    link(calc('MULTIPLY',calc('ARCSINE',h),2/pi),pair.inputs[1])
    sky=nodes.new('ShaderNodeTexImage');sky.image=probe;sky.extension='EXTEND'
    link(pair.outputs[0],sky.inputs['Vector'])
    tint=nodes.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY';tint.inputs[0].default_value=1
    link(sky.outputs[0],tint.inputs[1]);tint.inputs[2].default_value=[(.775,.827,.839,1),(.936,.91,.894,1),(4.16,4.49,4.34,1)][day]
    fade=nodes.new('ShaderNodeMapRange');fade.inputs['From Min'].default_value=.003;fade.inputs['From Max'].default_value=.126
    fade.inputs['To Max'].default_value=.936;fade.interpolation_type='SMOOTHSTEP'
    lightmix=nodes.new('ShaderNodeMixRGB');link(h,fade.inputs[0]);link(fade.outputs[0],lightmix.inputs[0])
    link(r.outputs[0],lightmix.inputs[1]);link(tint.outputs[0],lightmix.inputs[2]);link(lightmix.outputs[0],glow.inputs[1])
# Grounded practical fixtures for the shops and the riverside.
for li in db['release']['lights']:
    p=V(li['position'])
    if not complete and (p-eye).length>85:continue
    if day==0 and (p-eye).length>14:continue
    warm=(1.,.407,.148) if li['kelvin']<2700 else (1,.718,.412)
    light(li['type'],'POINT',p,li['watts']*(.34 if day==2 else .12),warm,max(.06,min(.35,li['radius']*.058)))
for fixture in db.get('workshop',{}).get('lights',[]):
    p=V(fixture['p'])
    if not complete and (p-eye).length>56+fixture['radius']:continue
    power=fixture['power'][day]
    if power>.001:light(fixture['name'],fixture['type'],p,power,fixture['clr'],fixture['size'],fixture['aim'])
for lamp in cfg.get('lights',[]):
    if len(lamp)==12:
        import math
        fixture=light('行车灯 · 近光' if lamp[11]>.8 else '行车灯 · 车尾','SPOT',lamp[:3],lamp[3],tuple(lamp[4:7]),.1,lamp[8:11])
        fixture.data.spot_size=2*math.acos(lamp[11])
        fixture.data.spot_blend=.73
        fixture.data.use_custom_distance=True
        fixture.data.cutoff_distance=lamp[7]
    elif len(lamp)==8:
        fixture=light('UE · 补光','POINT',lamp[:3],lamp[3],tuple(lamp[4:7]),.23)
        fixture.data.use_custom_distance=True
        fixture.data.cutoff_distance=lamp[7]
    else:light('灯','POINT',lamp[:3],lamp[3],(1,.339,.085),.159)
if cfg["name"] in ['home','stars','pano7']:
    light('蓝夜','AREA',(355.7,-234.53,8.92),531,(.343,.513,.93),12,(-.18,-.83,-1.3))
if cfg["name"] in ["shop","gallery","studio"] or (gameSky and era and (complete or (eye-V((368.1,-218.,4.))).length<12.)):
    light("暗房门口","AREA",(367.89,-219.14,4.61),109,(1,.706,.53),1.9,(0,1,-.4))
if day==2 and not era:
    light("莲娜","POINT",(354.21,-244.57,3.18),29 if cfg['name']=='home' else 189,(1,.328,.072),.121)
    if gameSky:light("灯箱 · 相框","AREA",(369.61,-217.79,4.93),35,(1,.823,.684),1.89,(-1.44,2.28,-.93))
if cfg["name"]=='gallery':
    camdata.dof.use_dof=True;camdata.dof.focus_distance=(eye-V((368.113,-215.518,4.121))).length
    camdata.dof.aperture_fstop=5.23
if cfg["name"] in ['river','portrait','empty','close']:
    light("河面的回光","AREA",(357.02,-190.53,3.526),113,(1,.854,.689),2.49,(-2,1.6,-1.71))
    light("后侧反射","AREA",(353.2,-190,1.65),32,(.44,.744,1),3.52,(2,1,.2))
    camdata.dof.use_dof=True;camdata.dof.focus_distance=(target-eye).length;camdata.dof.aperture_fstop=3.8
if cfg.get('studio') and not panorama:
    aimpoint=eye+forward*cfg['lensFocus']
    for token,p,watts,color,size in [
        ('白纱',eye-right*1.184+up*.91,103,(1.,.857,.696),1.315),
        ('青布',eye+right*.76-up*.133,41,(.632,.816,1.),1.24),
        ('后侧柔光',aimpoint+forward*.54-right*.835+up*.74,91,(1.,.69,.423),.86)]:
        light(token,'AREA',p,watts,color,size,aimpoint-p)
    # Studio lighting must not undo the tighter 4K noise budget.
    sc.cycles.adaptive_threshold=min(sc.cycles.adaptive_threshold,.013)
    sc.cycles.max_bounces=7
    sc.view_settings.exposure-=.258
if cfg.get('lensFocus') and not panorama:
    camdata.dof.use_dof=True;camdata.dof.focus_distance=cfg['lensFocus']
    camdata.dof.aperture_fstop=cfg.get('fstop',4.2)
    camdata.dof.aperture_blades=8
pics={};materials={};cache={};collections={}
if probe is not None:pics['dome']=probe
underwater=eye.z<-.04 and not era
if cfg['name'] in ['potter','scribe','weaver','baker','lenna','family','foreman','voyage','layla']:
    # Window bounce and a rim from the courtyard, matched to each chosen shot.
    distance={'potter':1.91,'scribe':2.07,'baker':1.73,'lenna':1.59,'weaver':1.82,'family':2.12,'foreman':2.46,'voyage':7.4,'layla':1.94}[cfg['name']]
    subject=eye+distance*forward
    if cfg['name'] not in ['foreman','voyage']:
        light("门边日光","AREA",eye+right*.89+V((0,0,.69)),33 if day==2 else 88,(1,.549,.296) if day==2 else (1,.835,.673),1.2,subject-eye-right*.89-V((0,0,.49)))
        light("墙面反光","AREA",eye-right*.97+V((0,0,.38)),11 if day==2 else 19,(.43,.72,1),1.35,subject-eye+right*.97-V((0,0,.31)))
    if cfg['name']=='family':
        light("灯下家书","POINT",(354.22,-247.08,2.965),4,(1,.46,.18),.11)
    if cfg['name']=='foreman':
        light("阳光反射板","AREA",eye+up*.84,145,(1,.847,.709),2.96,forward)
    camdata.dof.use_dof=True;camdata.dof.focus_distance=distance;camdata.dof.aperture_fstop=4.7 if cfg['name']!='voyage' else 3.1
if underwater:
    sc.cycles.volume_bounces=1
    fog=bpy.data.materials.new('河底 · 悬沙');fog.use_nodes=True
    nt=fog.node_tree;nt.nodes.remove(nt.nodes['Principled BSDF'])
    vol=nt.nodes.new('ShaderNodeVolumePrincipled');vol.inputs['Color'].default_value=(.088,.561,.586,1)
    vol.inputs['Density'].default_value=.106;vol.inputs['Anisotropy'].default_value=.39
    nt.links.new(vol.outputs[0],nt.nodes['Material Output'].inputs['Volume'])
    bpy.ops.mesh.primitive_cube_add(location=(eye.x,eye.y,-1.61),scale=(29,29,1.6))
    bpy.context.object.data.materials.append(fog)
    light("水下透光","AREA",eye+forward*1.88+V((0,0,.359)),44,(.14,.71,.83),2.48,(.1,.15,-1))
    sc.view_settings.exposure-=.31
    if cfg['name']=='shipwreck':
        camdata.dof.use_dof=True;camdata.dof.focus_distance=3.87;camdata.dof.aperture_fstop=3.55
        # Trapped air rises from the hull in little groups.
        rng=np.random.default_rng(1962)
        foam=bpy.data.materials.new('气泡 · 水下折射');foam.use_nodes=True
        glass=foam.node_tree.nodes['Principled BSDF']
        glass.inputs['Base Color'].default_value=(.32,.65,.68,1)
        glass.inputs['IOR'].default_value=1./1.333;glass.inputs['Roughness'].default_value=.059
        glass.inputs['Transmission Weight'].default_value=.89
        for x,y in [(385.10,-179.53),(386.41,-178.89),(385.74,-180.09)]:
            for i in range(10):
                z=-1.83+rng.random()*1.63
                radius=rng.uniform(.004,.025)
                bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=radius,location=(x+rng.normal()*.089+.12*sin(z*6),y+rng.normal()*.13,z))
                drop=bpy.context.object;drop.name="船骨 · 气泡";drop.data.materials.append(foam)
                drop.scale.z=.79+.21*rng.random()
                for face in drop.data.polygons:face.use_smooth=True
        light("封蜡罐 · 船头反光","AREA",(385.2,-180.17,-.95),41,(1,.81,.536),1.05,(.52,1.,-.62))
        light("船骨 · 青","AREA",(386.53,-176.55,-.266),76,(.21,.713,.76),2.69,(-.22,-.7,-1.))
layers=json.loads((data/'atlas.json').read_text())['layers']
def image_for(i):
    if i in pics:return pics[i]
    if i>=100:
        raw=np.memmap((resources/'Prints.rgba') if i==102 else base/('sheet0%d.rgba'%(i-100)),mode='r',dtype='u1',shape=(1066,1600,4))
    else:raw=np.memmap(data/'paint.raw',mode='r',dtype='u1',offset=4194304*i,shape=(1024,1024,4))
    img=bpy.data.images.new(layers[i] if i<100 else '相片'+str(i),width=raw.shape[1],height=raw.shape[0],alpha=True)
    img.colorspace_settings.name='sRGB';img.alpha_mode='CHANNEL_PACKED'
    buffer=raw.astype('f4')/255
    if i==102:
        buffer[:,:,:3]=np.maximum((buffer[:,:,:3]+.055)/1.055,0)**2.4
    img.pixels.foreach_set(buffer.reshape(-1));img.update()
    pics[i]=img
    return img
def material(i,water=False):
    key=(i,water)
    if key in materials:return materials[key]
    src=db['materials'][int(i)];v=src['v'];bits=int(v[10]);layer=int(v[8])
    m=bpy.data.materials.new(src['name']);m.use_nodes=True;tree=m.node_tree
    n=tree.nodes.new;l=tree.links.new;bs=tree.nodes.get('Principled BSDF')
    clr=np.array(v[:3])*.565+np.array(v[4:7])*.435
    rough=min(1,max(.08,v[3]));metal=min(1,max(0,v[7]))
    if bits&8388608 and int(v[11])==9:layer=100+int(v[13]);clr[:]=1
    bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
    bs.inputs['Base Color'].default_value=(*clr,1)
    if water:
        bs.inputs['Base Color'].default_value=(.011,.152,.20,1)
        bs.inputs['Roughness'].default_value=.122;bs.inputs['Metallic'].default_value=.333
        bs.inputs['IOR'].default_value=1.333
        bs.inputs['Transmission Weight'].default_value=.272
        bs.inputs['Coat Weight'].default_value=.45
        if underwater:
            bs.inputs['Metallic'].default_value=0;bs.inputs['Transmission Weight'].default_value=.95
            bs.inputs['Base Color'].default_value=(.33,.859,.91,1)
        cr=n('ShaderNodeTexCoord');no=n('ShaderNodeTexNoise');no.inputs['Scale'].default_value=1.36
        no.inputs['Detail'].default_value=3.75;no.inputs['Roughness'].default_value=.534
        mult=n('ShaderNodeVectorMath');mult.operation='MULTIPLY';mult.inputs[1].default_value=(.62,1.78,.3)
        l(cr.outputs['Object'],mult.inputs[0]);l(mult.outputs[0],no.inputs['Vector'])
        bump=n('ShaderNodeBump');bump.inputs['Strength'].default_value=.39;bump.inputs['Distance'].default_value=.026
        l(no.outputs['Fac'],bump.inputs['Height']);l(bump.outputs[0],bs.inputs['Normal'])
    elif layer>=0:
        tx=n('ShaderNodeTexImage');tx.image=image_for(layer)
        if not bits&1 and layer<100:
            co=n('ShaderNodeTexCoord');vf=n('ShaderNodeVectorMath');vf.operation='SCALE';vf.inputs['Scale'].default_value=1/max(.02,v[9])
            tx.projection='BOX';tx.projection_blend=.13
            l(co.outputs['Object'],vf.inputs[0]);l(vf.outputs['Vector'],tx.inputs['Vector'])
        mix=n('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.97
        factor=1.14 if layer<36 else 1.02
        if bits&8192:factor=1.79
        if bits&2:factor=1.82
        if bits&1024:factor=1.23
        mix.inputs[1].default_value=(*(clr*factor),1)
        l(tx.outputs['Color'],mix.inputs[2]);l(mix.outputs[0],bs.inputs['Base Color'])
        if bits&2048:
            # Shared UV sheet has a separate mask for the blouse and denim.
            # Applying the shirt tint all over the sheet stains the trousers.
            cm=n('ShaderNodeVertexColor');cm.layer_name='衣片'
            dye=n('ShaderNodeMixRGB');dye.blend_type='MULTIPLY'
            dye.inputs[1].default_value=(*clr,1);dye.inputs[0].default_value=v[15]*.76
            gain=n('ShaderNodeVectorMath');gain.operation='MULTIPLY';gain.inputs[1].default_value=(4.21,3.72,3.61)
            l(tx.outputs['Color'],gain.inputs[0]);l(gain.outputs[0],dye.inputs[2])
            pair=n('ShaderNodeMixRGB');l(cm.outputs[0],pair.inputs[0])
            l(tx.outputs['Color'],pair.inputs[1]);l(dye.outputs[0],pair.inputs[2]);l(pair.outputs[0],bs.inputs['Base Color'])
        if bits&32:l(tx.outputs['Alpha'],bs.inputs['Alpha'])
        if layer<36:
            bump=n('ShaderNodeBump');bump.inputs['Strength'].default_value=.27
            bump.inputs['Distance'].default_value=min(.047,.0128*max(.025,v[9]))
            l(tx.outputs[0],bump.inputs['Height']);l(bump.outputs[0],bs.inputs['Normal'])
        if bits&16:
            bs.inputs['Subsurface Weight'].default_value=.157
            bs.inputs['Subsurface Scale'].default_value=.0068
            bs.inputs['Subsurface Radius'].default_value=(1.,.493,.318)
            bs.inputs['Specular IOR Level'].default_value=.269
            bs.inputs['Roughness'].default_value=.617
            # Tinted lips, temples and jaw use the skinned bind mesh instead of world axes.
            surface=mix.outputs[0]
            if src['name'].startswith('面庞 · '):
                mark=n('ShaderNodeVertexColor');mark.layer_name='肤色'
                tint=n('ShaderNodeMixRGB');tint.blend_type='MULTIPLY';tint.inputs[0].default_value=1.
                l(surface,tint.inputs[1]);l(mark.outputs[0],tint.inputs[2]);surface=tint.outputs[0]
            coord=n('ShaderNodeTexCoord');n1=n('ShaderNodeTexNoise');n2=n('ShaderNodeTexNoise')
            for no,a,detail in [(n1,41,2.8),(n2,846,2.6)]:
                no.inputs['Scale'].default_value=a;no.inputs['Detail'].default_value=detail
                no.inputs['Roughness'].default_value=.659;l(coord.outputs['Object'],no.inputs[0])
            nuance=n('ShaderNodeValToRGB');colors=nuance.color_ramp.elements
            colors[0].color=(.806,.687,.619,1);colors[1].color=(1.217,1.281,1.337,1)
            l(n1.outputs['Fac'],nuance.inputs[0])
            paint=n('ShaderNodeMixRGB');paint.blend_type='MULTIPLY';paint.inputs[0].default_value=.698
            l(surface,paint.inputs[1]);l(nuance.outputs[0],paint.inputs[2]);l(paint.outputs[0],bs.inputs['Base Color'])
            bump=n('ShaderNodeBump');bump.inputs['Strength'].default_value=.244;bump.inputs['Distance'].default_value=.00041
            l(n2.outputs['Fac'],bump.inputs['Height']);l(bump.outputs[0],bs.inputs['Normal'])
            rg=n('ShaderNodeMapRange');rg.inputs[3].default_value=.492;rg.inputs[4].default_value=.748
            l(n2.outputs['Fac'],rg.inputs[0]);l(rg.outputs[0],bs.inputs['Roughness'])
    elif bits&8388608 and int(v[11]) in (11,12):
        equine(bs,clr,int(v[11]))
    elif bits&8388608:
        # World metre scale, adjustable even in the packed .blend. The same
        # material families drive the Metal weave, grain, slip and patina.
        tag=int(v[11]);wood=tag in (1,2);fabric=tag in (3,6);glaze=tag==4
        vec=n('ShaderNodeTexCoord');matrix=n('ShaderNodeVectorMath');matrix.operation='MULTIPLY'
        matrix.inputs[1].default_value=(3.,52.,71.) if tag==1 else (64.,60.,3.) if wood else (18.,18.,20.) if fabric else (6.,6.,6.)
        l(vec.outputs['Object'],matrix.inputs[0])
        gr=n('ShaderNodeTexNoise');gr.inputs['Scale'].default_value=1.7 if wood else 1.2
        gr.inputs['Detail'].default_value=4;gr.inputs['Roughness'].default_value=.681;gr.inputs['Distortion'].default_value=.345 if wood else .084
        l(matrix.outputs[0],gr.inputs[0])
        tint=n('ShaderNodeValToRGB');p=tint.color_ramp
        k=.45 if wood else .125 if glaze else .265
        p.elements[0].position=.276;p.elements[0].color=(*(clr*(1.-k)),1)
        p.elements[1].position=.732;p.elements[1].color=(*(clr*(1.+k)),1)
        l(gr.outputs[0],tint.inputs[0]);l(tint.outputs[0],bs.inputs['Base Color'])
        micro=n('ShaderNodeTexNoise');micro.inputs['Detail'].default_value=2.2
        micro.inputs['Scale'].default_value=353 if fabric else 125 if glaze else 226 if tag==7 else 85
        l(vec.outputs['Object'],micro.inputs[0])
        grain=n('ShaderNodeMixRGB');grain.inputs[0].default_value=.38 if wood else .69
        l(gr.outputs[0],grain.inputs[1]);l(micro.outputs[0],grain.inputs[2])
        bm=n('ShaderNodeBump');bm.inputs['Strength'].default_value=.234 if glaze else .452
        bm.inputs['Distance'].default_value=.00038 if glaze else .0024 if wood else .0011 if fabric else .0026
        l(grain.outputs[0],bm.inputs['Height']);l(bm.outputs[0],bs.inputs['Normal'])
        if tag==3:bs.inputs['Sheen Weight'].default_value=.217
        if glaze:
            bs.inputs['Coat Weight'].default_value=.32;bs.inputs['Coat Roughness'].default_value=.177
    # Unify the two clay tables in the source package. Some surfaces have a
    # painted texture, others carry two fired colours and a frequency instead.
    if not water and not bits&(1|16|32|512|8388608) and (bits&65536 or layer in (2,4,5,6,7,8) or (layer<0 and rough>.57 and metal<.13)):
        nm=src['name'].casefold()
        wood=any(k in nm for k in ('wood','acacia','cedar','reed','palm')) or layer in (4,5,6)
        stone=layer in (2,7,8)
        coord=n('ShaderNodeTexCoord')
        rescale=n('ShaderNodeVectorMath');rescale.operation='MULTIPLY'
        rescale.inputs[1].default_value=(.37,3.7,5.3) if wood else (1.,1.,1.)
        l(coord.outputs['Object'],rescale.inputs[0])
        patch=n('ShaderNodeTexNoise');patch.inputs['Scale'].default_value=4.3 if wood else 1.92 if stone else max(2,min(v[13]*.534,23))
        patch.inputs['Detail'].default_value=5;patch.inputs['Roughness'].default_value=.716;patch.inputs['Distortion'].default_value=.26
        l(rescale.outputs[0],patch.inputs[0])
        dust=n('ShaderNodeTexNoise');dust.inputs['Scale'].default_value=66 if stone else 136
        dust.inputs['Detail'].default_value=3.68;dust.inputs['Roughness'].default_value=.62
        l(rescale.outputs[0],dust.inputs[0])
        edge=n('ShaderNodeMixRGB');edge.inputs[0].default_value=.345
        l(patch.outputs[0],edge.inputs[1]);l(dust.outputs[0],edge.inputs[2])
        swatch=n('ShaderNodeValToRGB');ramp0=swatch.color_ramp
        amount=.389 if stone else .32
        ramp0.elements[0].position=.28;ramp0.elements[0].color=(1.-amount,1.-amount*1.066,1.-amount*1.129,1)
        ramp0.elements[1].position=.712;ramp0.elements[1].color=(1.+amount,1.+amount*1.054,1.+amount*1.213,1)
        l(edge.outputs[0],swatch.inputs[0])
        aged=n('ShaderNodeMixRGB');aged.blend_type='MULTIPLY';aged.inputs[0].default_value=1.
        srcColor=bs.inputs['Base Color']
        if srcColor.links:l(srcColor.links[0].from_socket,aged.inputs[1])
        else:aged.inputs[1].default_value=srcColor.default_value
        l(swatch.outputs[0],aged.inputs[2]);l(aged.outputs[0],srcColor)
        bm=n('ShaderNodeBump');bm.inputs['Strength'].default_value=.44;bm.inputs['Distance'].default_value=.007 if stone else .0035 if wood else .00182
        if bs.inputs['Normal'].links:l(bs.inputs['Normal'].links[0].from_socket,bm.inputs['Normal'])
        l(dust.outputs[0],bm.inputs['Height']);l(bm.outputs[0],bs.inputs['Normal'])
    if not era and (bits&8192 or i in (344,345,346)):
        from Leeward import sediments
        sediments(n,l,bs,bool(bits&8192),i==346)
    if underwater and not water and not bits&32:
        # Light patterns use world coordinates shared by the hull, riverbed and pottery.
        pos=n('ShaderNodeNewGeometry')
        vec=n('ShaderNodeVectorMath');vec.operation='MULTIPLY';vec.inputs[1].default_value=(1.32,1.99,.183)
        l(pos.outputs['Position'],vec.inputs[0])
        turb=n('ShaderNodeTexNoise');turb.inputs['Scale'].default_value=1.376;turb.inputs['Detail'].default_value=2.34
        l(vec.outputs[0],turb.inputs[0])
        bend=n('ShaderNodeVectorMath');bend.operation='ADD'
        l(vec.outputs[0],bend.inputs[0]);l(turb.outputs['Color'],bend.inputs[1])
        rays=n('ShaderNodeTexVoronoi');rays.feature='DISTANCE_TO_EDGE';rays.inputs['Scale'].default_value=1.448
        l(bend.outputs[0],rays.inputs[0])
        pattern=n('ShaderNodeValToRGB');cp=pattern.color_ramp
        cp.elements[0].color=(1.36,2.48,2.18,1);cp.elements[1].color=(.62,.846,.839,1)
        cp.elements[1].position=.075;cp.interpolation='EASE'
        l(rays.outputs[0],pattern.inputs[0])
        mask=n('ShaderNodeMixRGB');mask.blend_type='MULTIPLY';mask.inputs[0].default_value=.71
        surf=bs.inputs['Base Color']
        if surf.links:l(surf.links[0].from_socket,mask.inputs[1])
        else:mask.inputs[1].default_value=surf.default_value
        l(pattern.outputs[0],mask.inputs[2]);l(mask.outputs[0],surf)
    if not era and i in (0,345,346):shoreline(bs,i)
    if bits&32 and any(q in src['name'].lower() for q in ['hair','eyebrow','eyelash']):
        cut=n('ShaderNodeMath');cut.operation='GREATER_THAN';cut.inputs[1].default_value=.38
        if layer>=0:
            l(tx.outputs['Alpha'],cut.inputs[0]);l(cut.outputs[0],bs.inputs['Alpha'])
        bs.inputs['Roughness'].default_value=.77
        bs.inputs['Specular IOR Level'].default_value=.11
    if any(t in src['name'] for t in ['瞳孔','巩膜','虹膜']):
        bs.inputs['Specular IOR Level'].default_value=.103
        bs.inputs['Roughness'].default_value=.448
    if bits&512:
        # Cabinet panes have two faces and no optical thickness. Keep a
        # straight transmitted ray with a small angle dependent reflection.
        thin=n('ShaderNodeBsdfTransparent');thin.inputs[0].default_value=(.969,.989,.995,1)
        bs.inputs['Transmission Weight'].default_value=.0
        bs.inputs['Roughness'].default_value=.105;bs.inputs['Metallic'].default_value=.918
        bs.inputs['Base Color'].default_value=(.723,.845,.891,1)
        face=n('ShaderNodeLayerWeight')
        glint=n('ShaderNodeMath');glint.operation='POWER';glint.inputs[1].default_value=3.2
        l(face.outputs['Facing'],glint.inputs[0])
        factor=n('ShaderNodeMapRange');factor.inputs[3].default_value=.025
        factor.inputs[4].default_value=.29;l(glint.outputs[0],factor.inputs[0])
        pane=n('ShaderNodeMixShader');l(factor.outputs[0],pane.inputs[0])
        l(thin.outputs[0],pane.inputs[1]);l(bs.outputs[0],pane.inputs[2])
        l(pane.outputs[0],tree.nodes.get('Material Output').inputs['Surface'])
    if bits&16384:
        bs.inputs['Emission Color'].default_value=(*clr,1);bs.inputs['Emission Strength'].default_value=[.52,1.62,4.8][day]
    m.diffuse_color=(*np.clip(clr,0.,1.),1)
    materials[key]=m
    return m
def matrix(a):
    return M([a[:4],a[4:8],a[8:12],[0,0,0,1]])
def mat(p,yaw=0):
    return M.Translation(V(p))@M.Rotation(yaw,4,'Z')
def unpack(start,n):
    if start>=len(poses)+len(extra):
        k=start-len(poses)-len(extra);return gear['f0'][k:k+n].astype('f4')
    if start>=len(poses):return extra['f0'][start-len(poses):start-len(poses)+n].astype('f4')
    return poses['f0'][start:start+n].astype('f4')
def basicJobs():
    for i,obj in enumerate(objects):
        if obj['group']!=-1 or 'runtime only' in obj['coll']:continue
        if obj.get('ext','fixed')!='fixed':continue
        if any(key in obj['name'] for key in ('road_wheels','road_cart','Pair · bay','riding template','pack baskets')):continue
        yield obj['mesh'],matrix(obj['x']),None
    for i,g in enumerate(groups):
        m=matrix(g['matrix'])
        if g['mode']=='actor' and (eye-m.translation).length<3.25:continue
        if not era and 257>m.translation.x>240 and m.translation.y< -233.6 and g['mode']=='actor':continue
        if cfg['name'] in ['stars','pano7'] and i==26:continue
        if 'sequence' in args and cfg['name']=='stars' and i in [37,73,74,76,79,80]:continue
        if not era:
            if i==19:m.translation.y+=34.2
            if i==23:m.translation.y+=48.6
            if i==36:m=mat((355,-189,.003),.64)
        for j in g['parts']:
            ob=objects[j];b=meshes[ob['mesh']];pose=None
            if b['ns']>0:pose=(b.get('idle',b['pose']),)*2+(0.,)
            yield ob['mesh'],m@matrix(ob['x']),pose
    if not era:
        for j in [1757,1758,1759,1760]:
            ob=objects[j];b=meshes[ob['mesh']]
            m=mat((248.31,-238.71,1.754),pi-.02) if j!=1760 else mat((253.28,-236.36,1.756),pi)@M.Translation((-2.55,-.55,0))
            pose=(b['pose']+(58 if b.get('herd') else 30)*b['count'],)*2+(0.,) if j>1758 else None
            yield ob['mesh'],m@matrix(ob['x']),pose
        if cfg['name']=='home' or ('sequence' in args and cfg['name']=='stars'):
            info=json.loads((resources/'Cast.old.json').read_text())
            for j in groups[8]['parts']:
                ob=objects[j];b=meshes[ob['mesh']]
                pose=(len(poses)+info[str(j)]+11*b['count'],)*2+(0.,)
                yield ob['mesh'],mat((354.82,-244.94,1.806),3.13)@M.Scale(.715,4),pose
        for j in ([] if cfg['name']=='empty' else groups[7]['parts']):
            ob=objects[j];b=meshes[ob['mesh']]
            pose=(b['pose']+b['count']*6,)*2+(0.,) if b['ns'] else None
            yield ob['mesh'],mat((355,-189,.385),.659)@matrix(ob['x']),pose
    if cfg['name']=='shop':
        for j in groups[1]['parts']:
            ob=objects[j];b=meshes[ob['mesh']]
            if 'grocery bag' in ob['name']:continue
            pose=(b.get('idle',b['pose']),)*2+(0.,) if b['ns'] else None
            yield ob['mesh'],mat((368.84,-217.59,2.442),-.397)@matrix(ob['x']),pose
def jobs():
    if not jobmode:yield from basicJobs()
    else:
        for item in cfg['items']:
            yield int(item[0]),matrix(item[1:13]),item[13:] if len(item)>13 else None
def render_cluster(mid,m,shape):
    info=meshes[mid];center=m@((V(info['lo'])+V(info['hi']))*.5)
    rad=(V(info['hi'])-V(info['lo'])).length*.53*max(m.to_scale())
    if shape:rad+=.36
    delta=center-eye;dist=delta.length;depth=delta.dot(forward)
    viewX=tan(radians(fov)*.5)
    viewY=viewX*sc.render.resolution_y/sc.render.resolution_x
    border=1.57*rad
    wide=abs(delta.dot(right))-max(depth,0)*viewX
    high=abs(delta.dot(up))-max(depth,0)*viewY
    # Retain all local shadow casters and everything visible through the
    # sill or side windows. Distant objects behind the room cannot contribute.
    if room and not complete and dist-rad>28. and rad<78.:
        ahead=-delta.y*axis
        margin=rad+9.
        if ahead< -margin or delta.x<lo*ahead-margin*coneA or delta.x>hi*ahead+margin*coneB:return
        if dist-rad>85 and rad<4.8 and info['kind'] in ('prop','actor'):return
    if not complete and not panorama and dist-rad>24 and (max(wide,high)>border+13 or depth< -rad-8):return
    if panorama and info['kind']=='prop' and rad<1.7 and dist>113:return
    if not complete and (dist-rad>1600 or (rad/max(1,dist)<.0014 and dist>58)):return
    if not complete and info['kind']=='actor' and dist>95:return
    how=0 if dist-rad<42 else 1 if dist-rad<132 else 2
    if info['kind'] in ('land','river','pyramid','sphinx'):how=1 if dist-rad>=290 else 0
    if complete:how=0
    start,num=info['ranges'][how]
    if num==0:start,num=info['ranges'][0]
    key=(mid,start,tuple(shape) if shape else None)
    if key not in cache:
        vstart=info['begin'];size=info['count']
        west=info.get('west',False)
        if info.get('district'):
            v=districtVerts[vstart:vstart+size]
            ids=districtIdx[start:start+num].astype('i4')
        else:
            v=(westVerts if west else verts)[vstart:vstart+size]
            ids=(westIdx if west else indices)[start:start+num].astype('i4')
        if not num:return
        if shape is not None:
            p=unpack(int(shape[0]),size)
            if shape[2]>0:p=p*(1-shape[2])+unpack(int(shape[1]),size)*shape[2]
            if len(shape)==5:
                p=p*(1.-shape[4])+unpack(int(shape[3]),size)*shape[4]
            elif len(shape)==6:
                walk=unpack(int(shape[3]),size)*(1-shape[5])+unpack(int(shape[4]),size)*shape[5]
                w=np.clip((p[:,2:3]-.739)/.34,0,1)
                p=walk+(p-walk)*w*w*(3-2*w)
            # In photographs preserve open eyes. A preview can inspect the same
            # displacement bank used for conversational expressions in Metal.
            if 'expression' in info and cfg.get('proofFace'):
                i,k,n=info['expression']
                close,speak=cfg['proofFace']
                amt=np.r_[np.full(k,close),np.full(n-k,speak)][:,None]
                p=p.copy()
                p[i:i+n]+=amt*(p[i+n:i+2*n]-p[i:i+n])
        else:p=v['f0']
        if not np.all(np.isfinite(p)):raise ValueError(info['name'])
        perFace=v['f3'][ids[::3]]
        mids,slots=np.unique(perFace,return_inverse=True)
        me=bpy.data.meshes.new(info['name'][:57])
        me.vertices.add(size)
        me.vertices.foreach_set('co',np.ascontiguousarray(p,dtype='f4').reshape(-1))
        me.loops.add(num);me.loops.foreach_set('vertex_index',ids)
        me.polygons.add(num//3);me.polygons.foreach_set('loop_start',np.arange(0,num,3,dtype='i4'))
        me.update(calc_edges=True)
        for j in mids:me.materials.append(material(int(j),info['kind']=='river'))
        if len(mids)>1:me.polygons.foreach_set('material_index',slots.reshape(-1).astype('i4'))
        if (info.get('edition') and not info.get('sourceShell')) or info['kind'] in ('actor','land','river','tyre','auto','boat','green'):
            me.polygons.foreach_set('use_smooth',np.ones(num//3,dtype=np.bool_))
        if info.get('edition')=='herd':colourize(me,v,db['materials'])
        if info.get('edition') and info['kind']=='actor':
            attr=me.color_attributes.new(name='肤色',domain='POINT',type='FLOAT_COLOR')
            shade=v['f4'].astype('f4')/128.-1
            h=np.ones((size,4),'f4')
            h[:,:3]+=np.maximum(shade[:,None],0)*[.19,-.388,-.267]
            h[:,:3]+=np.minimum(shade[:,None],0)*[.782,.704,.653]
            attr.data.foreach_set('color',h.ravel())
        if any(int(db['materials'][int(j)]['v'][10])&2048 for j in mids):
            attr=me.color_attributes.new(name='衣片',domain='POINT',type='FLOAT_COLOR')
            tone=np.clip((v['f5'].astype('f4')/255.-.542)/.057,0,1)
            a=np.ones((size,4),'f4');a[:,:3]=(tone*tone*(3.-2.*tone))[:,None]
            attr.data.foreach_set('color',a.ravel())
        if any((int(db['materials'][int(j)]['v'][10])&1 or db['materials'][int(j)]['v'][11]==9) for j in mids):
            layer=me.uv_layers.new();layer.data.foreach_set('uv',np.ascontiguousarray(v['f2'][ids],dtype='f4').reshape(-1))
        me.update()
        cache[key]=me
    ob=bpy.data.objects.new(info['name'][:57],cache[key]);ob.matrix_world=m;ob['meshIndex']=mid
    cat='街区细部' if info.get('district') else '西岸新路' if info.get('west') else info['kind']
    if cat not in collections:
        collections[cat]=bpy.data.collections.new(cat)
        sc.collection.children.link(collections[cat])
    collections[cat].objects.link(ob)
    if info['kind']=='bird':ob.visible_shadow=False
    if info['kind']=='river':ob.visible_shadow=False
def atmosphere():
    # Blender 5.3 exposes compositor effects and node socket controls.
    # The live photo always starts from real render layers, mist and depth.
    sc.view_layers[0].use_pass_mist=True;sc.view_layers[0].use_pass_z=True
    modern=bpy.app.version>=(5,0,0)
    if modern:
        tree=bpy.data.node_groups.new('两岸 · 空气透视与灯光','CompositorNodeTree')
        tree.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
        if hasattr(sc,'compositor_effects'):
            effect=sc.compositor_effects.new('两岸 · 空气透视与灯光');effect.node_group=tree
        else:sc.compositing_node_group=tree
    else:
        sc.use_nodes=True;tree=sc.node_tree;tree.nodes.clear()
    n=tree.nodes.new;l=tree.links.new
    fog=sc.world.mist_settings;fog.start=6;fog.depth=[2930.,2190.,875.][day];fog.falloff='LINEAR'
    if underwater:fog.start=1.16;fog.depth=12.
    raw=n('CompositorNodeRLayers');raw.location=(-960,180)
    mix=n('ShaderNodeMixRGB' if modern else 'CompositorNodeMixRGB');mix.location=(-50,170)
    mix.inputs[2].default_value=[(1.175,1.364,1.49,1),(1.179,.721,.474,1),(.028,.046,.097,1)][day]
    if underwater:mix.inputs[2].default_value=(.003,.121,.147,1)
    def blur(src,radius):
        soft=n('CompositorNodeBlur');soft.location=(-302,-80)
        if soft.inputs.get('Size'):
            soft.inputs['Size'].default_value=(radius,radius)
            if soft.inputs.get('Type'):soft.inputs['Type'].default_value='Gaussian'
        else:
            soft.filter_type='GAUSS';soft.size_x=radius;soft.size_y=radius
        l(src,soft.inputs[0]);l(soft.outputs[0],mix.inputs[0])
    if underwater:
        blur(raw.outputs['Mist'],5)
    elif room:
        mix.inputs[0].default_value=0.
    else:
        math_node='ShaderNodeMath' if modern else 'CompositorNodeMath'
        mask=n(math_node);mask.location=(-728,-100);mask.operation='LESS_THAN';mask.inputs[1].default_value=6300.
        l(raw.outputs['Depth'],mask.inputs[0])
        adjust=n(math_node);adjust.location=(-528,-100);adjust.operation='MULTIPLY'
        l(mask.outputs[0],adjust.inputs[0]);l(raw.outputs['Mist'],adjust.inputs[1])
        blur(adjust.outputs[0],6)
    l(raw.outputs['Image'],mix.inputs[1])
    glare=n('CompositorNodeGlare');glare.location=(192,180)
    if glare.inputs.get('Type'):
        glare.inputs['Type'].default_value='Fog Glow'
        glare.inputs['Quality'].default_value='High'
    else:
        glare.glare_type='FOG_GLOW';glare.quality='HIGH'
    if glare.inputs.get('Threshold'):glare.inputs['Threshold'].default_value=2.41
    if glare.inputs.get('Strength'):glare.inputs['Strength'].default_value=.235
    l(mix.outputs[0],glare.inputs[0])
    finish=n('NodeGroupOutput' if modern else 'CompositorNodeComposite');finish.location=(472,180)
    l(glare.outputs[0],finish.inputs[0])
def pack():
    # Include the sky probe, render-time detail maps and story prints as well.
    for im in bpy.data.images:
        if im.type in {'RENDER_RESULT','COMPOSITING'} or not im.users or im.packed_file:continue
        im.pack()
        if not im.packed_file:raise RuntimeError('Texture could not be packed: '+im.name)
    scene=(out/(cfg['name']+'.blend')).resolve()
    original=sc.render.filepath
    sc.render.filepath='//'+Path(original).name
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                v=area.spaces.active
                v.overlay.show_overlays=False;v.region_3d.view_perspective='CAMERA'
                v.region_3d.view_camera_zoom=1;v.clip_end=6400
    bpy.ops.wm.save_as_mainfile(filepath=str(scene),compress=True,relative_remap=False)
    sc.render.filepath=original
def assemble():
    tic=time.time()
    for j in jobs():render_cluster(*j)
    if era and (eye-V((368.1,-215.5,4.12))).length<55:
        key='portrait' if cfg.get('printed',False) else 'empty'
        folder=resources/'Cinema'
        file=folder/(key+'.png')
        if not file.exists():file=out/(key+'.png')
        if file.exists():
            printmat=bpy.data.materials.new('相馆 · '+key);printmat.use_nodes=True
            nt=printmat.node_tree;texture=nt.nodes.new('ShaderNodeTexImage')
            texture.image=bpy.data.images.load(str(file));pics['story']=texture.image
            stock=nt.nodes.get('Principled BSDF')
            nt.links.new(texture.outputs[0],stock.inputs['Base Color']);stock.inputs['Roughness'].default_value=.468
            nt.links.new(texture.outputs[0],stock.inputs['Emission Color']);stock.inputs['Emission Strength'].default_value=.219
            bpy.ops.mesh.primitive_plane_add(size=2.,location=(368.113,-215.518,4.121),rotation=(pi/2,0,0))
            paper=bpy.context.object;paper.scale=(.27,.168,1.)
            paper.name='父亲留下的相框';paper.data.materials.append(printmat)
        # Optional live-camera print, independent of the father's back-wall frame.
        pair=cfg.get('souvenir',-1)
        slot=db.get('workshop',{}).get('infill',{}).get('printSlot03')
        if slot and pair in range(4) and (folder/f'together{pair}.png').is_file():
            mat37=bpy.data.materials.new('相馆 · 第三十七张');mat37.use_nodes=True
            nt=mat37.node_tree;image=nt.nodes.new('ShaderNodeTexImage')
            image.image=bpy.data.images.load(str(folder/f'together{pair}.png'));pics['pair']=image.image
            ink=nt.nodes.get('Principled BSDF')
            nt.links.new(image.outputs[0],ink.inputs['Base Color']);ink.inputs['Roughness'].default_value=.38
            # The frame and mat already belong to the room. Add only the print,
            # 0.5 mm over the linen surface and tucked behind its brass corners.
            normal=V(slot['normal'])
            origin=V(slot['center'])-.007*normal
            width,height=slot['size']
            basis=M((slot['right'],slot['up'],slot['normal'])).transposed().to_4x4()
            bpy.ops.mesh.primitive_plane_add(size=2.)
            pairPhoto=bpy.context.object;pairPhoto.name=mat37.name
            pairPhoto.matrix_world=M.Translation(origin)@basis
            pairPhoto.scale=(.5*width,.5*height,1);pairPhoto.data.materials.append(mat37)
    if cfg['name'] in ('stars','home','pano7'):
        close_lamp=cfg['name']=='home' or 'sequence' in args
        bpy.ops.mesh.primitive_uv_sphere_add(segments=18,ring_count=8,radius=.033 if close_lamp else .116, location=(354.21,-244.57,3.08 if close_lamp else 3.896))
        flame=bpy.context.object
        flame.scale.z=1.53;flame.name='灯芯'
        ma=bpy.data.materials.new("油灯的火焰");ma.use_nodes=True
        b=ma.node_tree.nodes.get("Principled BSDF")
        b.inputs['Emission Color'].default_value=(1,.35,.056,1);b.inputs['Emission Strength'].default_value=40
        flame.data.materials.append(ma)
        for i,part in enumerate(west):
            if part['role']=='lamp':render_cluster(west_start+i,mat((354.21,-244.57,2.89)),None)
        bpy.ops.mesh.primitive_cube_add(location=(354.21,-244.78,2.854),scale=(.211,.33,.036))
        bpy.context.object.data.materials.append(material(356))
    print("SCENE",which,cfg['name'],len(cache),"unique meshes",len(sc.objects),"objects",len(materials),"materials",sum(len(me.polygons) for me in cache.values()),"faces",round(time.time()-tic,2),"s",flush=True)
    if jobmode:
        from NileSurface import install_materials
        report=install_materials(sc,data,pack=bool(cfg.get('saveBlend',False)))
        (out/'NileSurfaces.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print("NILE ATLAS",len(report['layers']),"layers",report['materials'],"materials",report['ao'],"with AO",flush=True)
    atmosphere()
    sc.render.filepath=str((out/(cfg['name']+('.jpg' if panorama else '.png'))).resolve())
    return tic
def run():
    tic=assemble()
    if (jobmode and cfg.get('saveBlend',False)) or 'blend' in args:pack()
    bpy.ops.render.render(write_still=True)
    print('CYCLES OK',cfg['name'],sc.render.filepath,round(time.time()-tic,2),'s',flush=True)
if __name__=='__main__':run()
