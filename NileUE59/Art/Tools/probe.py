"""Read-only scene inventory for the four source .blend files and the sky."""
from pathlib import Path
import bpy, json, sys, math
A=Path(__file__).resolve().parents[1]
B=A.parents[1]/'Nile-光影试玩-01'
C=A.parents[1]/'NileEchoes31/Blender/西岸天光.blend'
paths=[C,*sorted((B/'Blender-写实试渲/工程').glob('*.blend')),*sorted((B/'Blender-四位旅人/工程').glob('*.blend'))]
file=A/'Checks'/'inputs.json'
result={}
for path in paths:
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    c=s.camera
    fields={}
    def graph(tree):
        def desc(i):
            if i.is_linked:return [(str(a.from_node.name),a.from_socket.name) for a in i.links]
            if not hasattr(i,'default_value'): return None
            v=i.default_value
            if isinstance(v,(float,int,str,bool)):return v
            try: return list(v)
            except TypeError:return str(v)
        return {n.name:dict(label=n.label,type=n.type,attrs={k:str(getattr(n,k,None)) for k in ('operation','projection','blend_type','sky_type','sun_elevation','sun_rotation','sun_disc') if hasattr(n,k)},inputs={i.name:desc(i) for i in n.inputs if i.enabled},outputs={o.name:desc(o) for o in n.outputs if o.enabled}) for n in tree.nodes} if tree else {}
    fields['cam']=[list(c.location),list(c.rotation_euler),c.data.lens,math.degrees(c.data.angle),c.data.sensor_fit,c.data.dof.use_dof,c.data.dof.aperture_fstop,c.data.dof.focus_distance]
    fields['objects']=len(s.objects)
    fields['images']=[(i.name,list(i.size),i.colorspace_settings.name,i.source,bool(i.packed_file)) for i in bpy.data.images]
    fields['materials']=[(m.name,[(n.image.name,n.projection) for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image]) for m in bpy.data.materials if m.node_tree]
    fields['world']=graph(s.world.node_tree)
    fields['compositor']=graph(s.compositing_node_group)
    fields['lights']=[(o.name,list(o.location),list(o.rotation_euler),list(o.data.color),o.data.energy,o.data.type) for o in s.objects if o.type=='LIGHT']
    fields['targets']=[(o.name,o.get('meshIndex'),o.type,[list(v) for v in o.matrix_world],list(o.dimensions)) for o in s.objects if o.get('meshIndex') in [2238,2239,2240,2241,364,67] or o.type=='CURVE' or '玛雅' in o.name or '卡里姆' in o.name or '努尔' in o.name]
    fields['example']={m.name:graph(m.node_tree) for m in bpy.data.materials if m.node_tree and any(term in m.name for term in ['•  road','•  slab','•  water','•  ash','•  linen_sail','•  oldwall','•  Block5','•  patina','面庞 · 玛雅','细棉衬衣','•  taxiwhite'])}
    fields['scene']={'name':s.name,'exposure':s.view_settings.exposure,'look':s.view_settings.look,'transform':s.view_settings.view_transform,'samples':s.cycles.samples}
    result[path.stem]=fields
    file.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('PROBE',path.stem,fields['cam'],len(fields['targets']),fields['scene'],flush=True)
