"""Render small native-camera regions for Cycles portrait material validation."""
from pathlib import Path
import bpy,sys,json,os
import numpy as np
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'Bridge/Blender'))
from PortraitFinish import fit
sc=bpy.context.scene
cfg=json.loads(Path(bpy.data.filepath).with_name('Nile.json').read_text())
path=root/'Game/Content/River/Data'/('modern' if cfg['era']else'old')
g=json.loads((path/'world.json').read_text())['meshes']
vs=np.memmap(path/'world.raw',mode='r',dtype='3f4,4u1,2f2,u2,u1,u1')
label=sys.argv[sys.argv.index('--')+1];args=sys.argv[sys.argv.index('--')+2:]
region=next((k for k in ('eyes','cloth','shoulder') if k in args),'face')
where=root/'Reports'/('study-'+label);where.mkdir(exist_ok=True)
assert label.isalnum()
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='METAL';prefs.refresh_devices()
for d in prefs.devices:d.use=(d.type=='METAL')
sc.cycles.device='GPU'
counts={}
for hair in sc.objects:
    if hair.type!='CURVES' or not hair.parent:continue
    actor=hair.parent;mid=actor['meshIndex'];info=g[mid]
    bind=vs[info['begin']:info['begin']+info['count']]['f0'].copy()
    before=[m.name for m in actor.data.materials]
    changed=0 if 'control' in args else fit(actor,info,bind)
    if 'subdivide' in args:
        sub=actor.modifiers.new('摄影柔化','SUBSURF')
        sub.render_levels=1;sub.levels=1;sub.boundary_smooth='PRESERVE_CORNERS'
    counts[actor.name]=dict(id=mid,toon=before,changed=changed)
    print('Actor',mid,'changed',changed,flush=True)
(where/'actors.json').write_text(json.dumps(counts,ensure_ascii=False,indent=2))
if 'norender' in args:sys.exit(0)
sc.cycles.adaptive_min_samples=12;sc.cycles.adaptive_threshold=.016
sc.cycles.samples=48 if region=='eyes' else 32
sc.render.resolution_x=3840;sc.render.resolution_y=2160;sc.render.resolution_percentage=100
l,t,r,b={'eyes':(1560,431,2038,624),'cloth':(1750,1030,2320,1395),'shoulder':(1880,818,2600,1338),'face':(1510,209,2100,974)}[region]
sc.render.use_border=True;sc.render.use_crop_to_border=True
sc.render.border_min_x=l/3840;sc.render.border_max_x=r/3840
sc.render.border_min_y=1.-b/2160;sc.render.border_max_y=1.-t/2160
sc.render.filepath=str(where/(region+'.png'))
bpy.ops.render.render(write_still=True)
print('Finished',label,region,flush=True)
