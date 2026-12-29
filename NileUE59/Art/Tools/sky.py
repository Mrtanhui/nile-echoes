"""Render an upper-hemisphere HDR atlas for both Cycles and the live renderer.
The game adds its own sun/moon/stars. These three worlds omit discs and stars.
Run with Blender 5.3's --background --factory-startup --disable-autoexec.
"""
from pathlib import Path
import bpy, json, hashlib, math, time, sys, argparse
import numpy as np
from mathutils import Vector
A=Path(__file__).resolve().parents[1]
R=A.parents[1]/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources'
SRC=A.parents[1]/'NileEchoes31/Blender/西岸天光.blend'
args=argparse.ArgumentParser()
args.add_argument('--samples',type=int,default=10)
args.add_argument('--width',type=int,default=4096)
args.add_argument('--build',action='store_true')
args=args.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
W=args.width
H=W//4
assert H*4==W and W>=512 and W<=4096 and args.samples>0
OUT=A/'Runtime'/'Sky' if W==4096 else A/'Studies'/f'sky_{W}'
OUT.mkdir(exist_ok=True,parents=True)
EXR=A/'Skydome'
EXR.mkdir(exist_ok=True,parents=True)
dst=EXR/'西岸天光 · 古今同穹.blend'
sundir=[(.63,.474,.71),(-.946,.289,.17),(-.42,.59,.415)]
if args.build:
    bpy.ops.wm.open_mainfile(filepath=str(SRC),load_ui=False,use_scripts=False)
    bpy.context.preferences.filepaths.save_version=0
    s=bpy.context.scene
    s.name='古今同穹 • 日光，日落，夜航'
    s['相机投影']='上半天空，宽 360° × 高 90°，地平线在第 0 行，中心向北'
    s['用途']='程序在游戏内叠加太阳盘、星点、月亮。这里仅渲染环境光与云层。'
    s.render.engine='CYCLES'
    s.cycles.device='CPU'
    s.cycles.samples=args.samples
    s.cycles.seed=6183
    s.render.resolution_x=W
    s.render.resolution_y=H
    s.render.resolution_percentage=100
    s.render.image_settings.file_format='OPEN_EXR'
    s.render.image_settings.color_mode='RGB'
    s.render.image_settings.color_depth='16'
    s.render.image_settings.exr_codec='ZIP'
    s.render.filepath='//Sky-'
    tree=s.world.node_tree
    n=tree.nodes
    def link(x,i):
        if hasattr(x,'node'):tree.links.new(x,i)
        else:i.default_value=x
    def node(t,x,y,title):
        o=n.new(t);o.location=(x,y);o.label=title
        return o
    def keyed(v,values):
        for j,p in enumerate(values):
            v.default_value=p;v.keyframe_insert(data_path='default_value',frame=j+1)
    sky=n['Sky Texture']
    assert not sky.sun_disc
    sky.label='单次散射 • 与游戏主光重合'
    sky.altitude=38
    sky.air_density=1.04
    sky.ozone_density=1.13
    for k,amt in enumerate([1.51,2.38,1.18]):
        s.frame_set(k+1)
        sky.aerosol_density=amt
        sky.keyframe_insert(data_path='aerosol_density',frame=k+1)
    # The source has two broad layers. Pull finer cirrus into the high bank and
    # reserve the horizon for the runtime aerial perspective blend.
    n['Vector Math.003'].inputs[1].default_value=(.62,1.55,1.)
    n['Vector Math.006'].inputs[1].default_value=(.65,3.41,1.)
    n['Noise Texture.001'].inputs['Scale'].default_value=1.91
    n['Noise Texture.001'].inputs['Roughness'].default_value=.557
    n['Noise Texture.002'].inputs['Scale'].default_value=2.96
    n['Noise Texture.002'].inputs['Distortion'].default_value=.162
    n['Noise Texture.002'].inputs['Detail'].default_value=5.7
    n['Math.002'].inputs[1].default_value=.64
    n['Math.003'].inputs[1].default_value=.36
    for series,values in [('Color Ramp.003',[(.47,.0),(.555,.25),(.672,.95)]),('Color Ramp.004',[(.015,0),(.112,1),(.405,.79),(1,.032)])]:
        for e,(x,val) in zip(n[series].color_ramp.elements,values):
            e.position=x;e.color=(val,val,val,1)
    # Scene-linear radiance. Warmer illuminated cloud rims and slightly
    # desaturated shaded bases retain depth behind distant palms at sunset.
    keyed(n['RGB'].outputs[0],[(3.12,3.34,3.57,1),(3.76,1.92,.97,1),(.067,.086,.155,1)])
    keyed(n['RGB.001'].outputs[0],[(1.19,1.52,1.89,1),(.67,.397,.451,1),(.024,.043,.083,1)])
    keyed(n['Value'].outputs[0],[.53,.54,.52])
    n['RGB'].label='云边散射'
    n['RGB.001'].label='背阴云底'
    n['Noise Texture.001'].label='中层层积云'
    n['Noise Texture.002'].label='高空风切'
    n['Color Ramp.003'].label='有雾空隙'
    n['Color Ramp.004'].label='地平线渐隐'
    # Angular falloff follows the game light rather than image-space axes.
    sun=node('ShaderNodeCombineXYZ',-1150,-2450,'太阳与月亮 • 环境方向')
    for i in range(3):keyed(sun.inputs[i],[Vector(v).normalized()[i] for v in sundir])
    dp=node('ShaderNodeVectorMath',-870,-2450,'散射角')
    dp.operation='DOT_PRODUCT'
    link(sun.outputs[0],dp.inputs[0]);link(n['Texture Coordinate'].outputs['Generated'],dp.inputs[1])
    scale=node('ShaderNodeMath',-612,-2450,'高度相关的散射')
    scale.operation='MAXIMUM';link(dp.outputs['Value'],scale.inputs[0]);link(0.,scale.inputs[1])
    scatter=node('ShaderNodeMath',-386,-2450,'前向散射')
    scatter.operation='POWER';link(scale.outputs[0],scatter.inputs[0]);link(8.4,scatter.inputs[1])
    energy=node('ShaderNodeMath',-164,-2450,'折射强度')
    energy.operation='MULTIPLY';link(scatter.outputs[0],energy.inputs[0])
    keyed(energy.inputs[1],[.41,.82,.57])
    scatter_factor=node('ShaderNodeMath',91,-2450,'仅向彩云散射')
    scatter_factor.operation='MULTIPLY';link(n['Math.005'].outputs[0],scatter_factor.inputs[0]);link(energy.outputs[0],scatter_factor.inputs[1])
    tint=node('ShaderNodeMixRGB',891,-588,'低空细云 • 对光向加色')
    tint.blend_type='ADD'
    link(scatter_factor.outputs[0],tint.inputs[0])
    link(n['Mix (Legacy).003'].outputs[0],tint.inputs[1])
    keyed(tint.inputs[2],[(2.13,2.02,1.66,1),(3.62,1.39,.44,1),(.047,.067,.11,1)])
    link(tint.outputs[0],n['Background'].inputs[0])
    s.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True,relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(dst),load_ui=False,use_scripts=False)
s=bpy.context.scene
s.render.resolution_x=W
s.render.resolution_y=H
s.cycles.samples=args.samples
s.cycles.device='CPU'
report=[]
for k in range(3):
    s.frame_set(k+1)
    s.render.image_settings.file_format='OPEN_EXR'
    s.render.image_settings.color_depth='16'
    t0=time.time()
    filename=EXR/f'Sky-{k}.exr' if W==4096 else OUT/f'West{k}.exr'
    s.render.filepath=str(filename)
    bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load(str(filename),check_existing=False)
    data=np.empty((H,W,4),'f4')
    im.pixels.foreach_get(data.ravel())
    assert np.isfinite(data).all() and data.min()>=0
    data[:,:,3]=1
    raw=data.astype('<f2')
    path=OUT/f'West{k}.rgba16f'
    raw.tofile(path)
    assert path.stat().st_size==W*H*8
    proof=(A/'Studies'/f'West{k}.png') if W==4096 else OUT/f'West{k}.png'
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_depth='8'
    s.view_settings.exposure=(0.,-.44,2.29)[k]
    im.save_render(str(proof),scene=s)
    s.view_settings.exposure=0
    sky=s.world.node_tree.nodes['Sky Texture']
    sun=Vector(sundir[k]).normalized()
    UV=(.5+math.atan2(sun.x,sun.y)/math.tau, math.asin(sun.z)*2/math.pi)
    py,px=np.unravel_index(data[:,:,:3].sum(-1).argmax(),(H,W))
    orig=np.memmap(R/f'Sky/West{k}.rgba16f','<f2','r').reshape(1024,4096,4)[::4,::4,:3].astype('f4')
    average=data[::4,::4,:3].mean((0,1))
    ratio=average/orig.mean((0,1))
    print('SKY',k,average,ratio,'peak',px/W,py/H,'light',UV,flush=True)
    # At dusk the brightest part of the *disc-free* sky is the aerosol bank
    # below the key. Test that its azimuth and elevation match the old probe,
    # while independently checking the actual light-vector keys.
    oy,ox=np.unravel_index(orig.sum(-1).argmax(),orig.shape[:2])
    if k<2:
        assert abs(px/W-UV[0])<.012 and abs(py/H-oy/orig.shape[0])<.025, 'Brightest cloud bank is misaligned'
        assert abs(sky.sun_elevation-math.asin(sun.z))<.0001
        assert abs((sky.sun_rotation-math.atan2(sun.x,sun.y)+math.pi)%math.tau-math.pi)<.0001
    assert np.all((ratio>.65)&(ratio<1.42)), 'Recheck sky exposure'
    report.append(dict(stage=k,blender=bpy.app.version_string,device=s.cycles.device,size=[W,H],samples=args.samples,disc=bool(sky.sun_disc),sun=tuple(sun),old_peak_uv=(ox/orig.shape[1],oy/orig.shape[0]),peak_uv=(px/W,py/H),sun_uv=UV,avg_rgb=average.tolist(),peak_rgb=data.max((0,1))[:3].tolist(),old_avg_rgb=orig.mean((0,1)).tolist(),ratio=ratio.tolist(),raw_sha256=hashlib.sha256(raw.tobytes()).hexdigest(),elapsed_seconds=round(time.time()-t0,2)))
    bpy.data.images.remove(im)
file=A/'Checks'/'skydome.json' if W==4096 else OUT/'summary.json'
file.write_text(json.dumps(report,ensure_ascii=False,indent=2))
