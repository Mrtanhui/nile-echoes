"""Restore the project's linear RG normal, B roughness and A occlusion data in Cycles.
Blender import helper for in-game photos and full-resolution shot masters.
No data files, objects or frames are accessed outside the requested scene/asset root.
"""
from pathlib import Path
import json, re, hashlib
import bpy
import numpy as np

VERSION='NE59-01'
def connect(tree,x,dst):
    if isinstance(x,bpy.types.NodeSocket):
        tree.links.new(x,dst)
    else:
        dst.default_value=x

class Graph:
    def __init__(self,t,x=0,y=0):
        self.t=t
        self.x=x
        self.y=y
    def node(self,type,x,y,tag=''):
        n=self.t.nodes.new(type)
        n.location=(self.x+x,self.y+y)
        n.label=tag
        return n
    def math(self,op,a,b,x,y):
        n=self.node('ShaderNodeMath',x,y)
        n.operation=op
        connect(self.t,a,n.inputs[0]);connect(self.t,b,n.inputs[1])
        return n.outputs[0]
    def vm(self,op,a,b,x,y):
        n=self.node('ShaderNodeVectorMath',x,y)
        n.operation=op
        connect(self.t,a,n.inputs[0])
        if op=='SCALE':connect(self.t,b,n.inputs['Scale'])
        elif b is not None:connect(self.t,b,n.inputs[1])
        return n.outputs['Value' if op=='DOT_PRODUCT' else 'Vector']
    def xyz(self,a,b,c,x,y):
        n=self.node('ShaderNodeCombineXYZ',x,y)
        for j,v in enumerate([a,b,c]):connect(self.t,v,n.inputs[j])
        return n.outputs[0]
    def group(self,name,x,y):
        node=self.node('ShaderNodeGroup',x,y)
        node.node_tree=shared(name)
        node.width=215
        return node

def shared(name):
    label='NE | '+name+' | '+VERSION
    if label in bpy.data.node_groups:return bpy.data.node_groups[label]
    tree=bpy.data.node_groups.new(label,'ShaderNodeTree')
    V='NodeSocketVector';F='NodeSocketFloat';C='NodeSocketColor'
    if name=='三向贴图坐标':
        inputs=[('Position',V),('Normal',V)]
        outputs=[('UV',V),('U',V),('V',V)]
    elif name=='面法线':
        inputs=[('Encoded',C),('U',V),('V',V),('Strength',F),('Normal',V)]
        outputs=[('Normal',V)]
    elif name=='切线法线':
        inputs=[('Encoded',C),('Strength',F)]
        outputs=[('Normal',V)]
    else:raise ValueError(name)
    for i,kind in inputs:tree.interface.new_socket(name=i,in_out='INPUT',socket_type=kind)
    for i,kind in outputs:tree.interface.new_socket(name=i,in_out='OUTPUT',socket_type=kind)
    g=Graph(tree)
    i=g.node('NodeGroupInput',-1280,0).outputs
    o=g.node('NodeGroupOutput',1250,0).inputs
    if name=='三向贴图坐标':
        # Mirror the game's plane choice. Avoid applying a tangent normal
        # in world space, especially on wall returns and vertical shop signs.
        absn=g.vm('ABSOLUTE',i['Normal'],None,-1030,0)
        n=g.node('ShaderNodeSeparateXYZ',-805,0);connect(tree,absn,n.inputs[0])
        z=g.math('GREATER_THAN',n.outputs[2],.595,-580,210)
        x=g.math('GREATER_THAN',n.outputs[0],n.outputs[1],-580,-35)
        a=g.math('SUBTRACT',1.,z,-354,210)
        s=g.math('MULTIPLY',a,x,-139,-44)
        b=g.math('SUBTRACT',1.,s,76,170)
        u=g.xyz(b,s,0.,287,55)
        v=g.xyz(0.,z,a,287,-194)
        x0=g.vm('DOT_PRODUCT',i['Position'],u,540,120)
        y0=g.vm('DOT_PRODUCT',i['Position'],v,540,-175)
        connect(tree,g.xyz(x0,y0,0.,830,12),o['UV'])
        connect(tree,u,o['U']);connect(tree,v,o['V'])
    elif name=='面法线':
        rg=g.vm('MULTIPLY',i[0],(2.,2.,0.),-1024,80)
        slope=g.vm('SUBTRACT',rg,(1.,1.,0.),-797,85)
        q=g.node('ShaderNodeSeparateXYZ',-600,128);connect(tree,slope,q.inputs[0])
        u=g.vm('SCALE',i['U'],q.outputs[0],-408,230)
        v=g.vm('SCALE',i['V'],q.outputs[1],-408,-42)
        uv=g.vm('ADD',u,v,-204,156)
        proj=g.vm('PROJECT',uv,i['Normal'],12,0)
        flat=g.vm('SUBTRACT',uv,proj,234,190)
        gain=g.vm('SCALE',flat,i['Strength'],446,190)
        out=g.vm('ADD',i['Normal'],gain,672,192)
        connect(tree,g.vm('NORMALIZE',out,None,896,190),o['Normal'])
    else:
        rg=g.vm('MULTIPLY',i[0],(2.,2.,0.),-1030,123)
        xy=g.vm('SUBTRACT',rg,(1.,1.,0.),-790,140)
        sq=g.vm('DOT_PRODUCT',xy,xy,-562,130)
        r=g.math('SUBTRACT',1.,sq,-342,140)
        z0=g.math('SQRT',g.math('MAXIMUM',0.,r,-121,90),0.,97,79)
        zz=g.math('ADD',g.math('MULTIPLY',z0,.5,319,43),.5,512,59)
        c=g.node('ShaderNodeSeparateXYZ',55,351)
        connect(tree,i['Encoded'],c.inputs[0])
        v=g.xyz(c.outputs[0],c.outputs[1],zz,732,298)
        normal=g.node('ShaderNodeNormalMap',957,214,'恢复法线 Z 分量')
        normal.space='TANGENT'
        connect(tree,v,normal.inputs['Color']);connect(tree,i['Strength'],normal.inputs['Strength'])
        connect(tree,normal.outputs[0],o['Normal'])
    return tree

def install_materials(scene,data,*,layers_dir=None,pack=True):
    """Add physically based detail to the active scene. Safe to call more than once.
    data points to Resources/Data. layers_dir is only used when building the
    offline masters against unmodified source resources plus enhanced sidecars.
    """
    data=Path(data)
    atlas=json.loads((data/'atlas.json').read_text())
    names=atlas['layers']
    size=atlas['res']
    name_id={n:i for i,n in enumerate(names)}
    maps=np.memmap(data/'detail.raw','u1','r').reshape(len(names),size,size,4)
    extras={}
    if layers_dir is not None:
        features=Path(layers_dir)/'manifest.json'
        catalog=json.loads(features.read_text())
        extras={int(e['index']):features.parent/e['file'] for e in catalog['layers']}
    images={}
    def get(k):
        if k not in images:
            raw=np.memmap(extras[k],'u1','r',shape=(size,size,4)) if k in extras else maps[k]
            # Only skip neutral, untextured placeholders.
            if k>=36 and np.all(raw==np.array((128,128,167,255),dtype='u1')):
                images[k]=None
                return None
            label='NE %02d • '%k+names[k]
            img=bpy.data.images.new(label,width=size,height=size,alpha=True,float_buffer=False)
            img.colorspace_settings.name='Non-Color'
            img.alpha_mode='CHANNEL_PACKED'
            img.file_format='PNG'
            img.pixels.foreach_set((raw.astype('f4')/255.).ravel())
            img.update()
            img['NE index']=k
            img['NE hash']=hashlib.sha256(raw).hexdigest()
            img['NE ao']=bool(np.min(raw[:,:,3])<255)
            if pack:img.pack()
            images[k]=img
        return images[k]
    def identify(img):
        if not img or img.name.startswith('NE '):return None
        match=re.match(r'原版纹理层 (\d+)',img.name)
        if match:return int(match.group(1))
        name=re.sub(r'\.\d{3}$','',img.name)
        return name_id.get(name)
    era='old' if '吉萨' in scene.name else 'modern'
    refs={}
    for label in (era,'old' if era=='modern' else 'modern'):
        db=data/label/'world.json'
        if not db.is_file():continue
        for src in json.loads(db.read_text())['materials']:
            v=src['v']
            refs.setdefault((src['name'],int(v[8])),float(v[12]))
    used=set(m for ob in scene.objects if ob.type=='MESH' for m in ob.data.materials if m)
    report={'version':VERSION,'materials':0,'projection':0,'uv':0,'ao':0,'layers':[],'already':0,'names':{}}
    for mat in sorted(used,key=lambda m:m.name):
        tree=mat.node_tree
        if not tree: continue
        if mat.get('NE detail'):
            report['already']+=1
            continue
        bs=next((n for n in tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        tx=next((n for n in tree.nodes if n.type=='TEX_IMAGE' and identify(n.image) is not None and n.outputs[0].is_linked),None)
        if not bs or not tx:continue
        k=identify(tx.image)
        if not 0<=k<len(names):continue
        image=get(k)
        if image is None:continue
        strength=refs.get((mat.name,k),.65)
        box=tx.projection=='BOX'
        if box and not tx.inputs[0].is_linked:continue
        used_ao=bool(image['NE ao'])
        bx=min(n.location.x for n in tree.nodes)
        by=min(n.location.y for n in tree.nodes)-510
        # Dynamic Blender captures build their nodes without a layout pass.
        g=Graph(tree,min(bx,-1270),by)
        detail=g.node('ShaderNodeTexImage',504,-94,'RG 法线  |  B 粗糙度  |  A 环境遮蔽')
        detail.image=image;detail.interpolation=tx.interpolation;detail.extension=tx.extension
        detail.width=247
        detail.projection='FLAT'
        split=g.node('ShaderNodeSeparateXYZ',800,-140,'线性粗糙度')
        connect(tree,detail.outputs['Color'],split.inputs[0])
        if box:
            uv=g.group('三向贴图坐标',242,56)
            texcoord=tx.inputs[0].links[0].from_socket
            # World coordinates for static shells, object coordinates for fabrics
            # and furniture whose UV frame must follow their actual transform.
            anchor=next((n for n in tree.nodes if n.type=='TEX_COORD'),None)
            if not anchor:anchor=g.node('ShaderNodeTexCoord',-363,66)
            normal=g.node('ShaderNodeNewGeometry',-268,-260,'光滑法线').outputs['Normal']
            local=k in (3,4,5) or 'cloth' in mat.name.lower()
            if local:
                tolocal=g.node('ShaderNodeVectorTransform',-16,-270,'物体空间法线')
                tolocal.vector_type='NORMAL';tolocal.convert_from='WORLD';tolocal.convert_to='OBJECT'
                connect(tree,normal,tolocal.inputs[0])
                normal=tolocal.outputs[0]
            elif texcoord.node.type=='VECT_MATH' and texcoord.node.operation=='SCALE':
                connect(tree,g.node('ShaderNodeNewGeometry',-265,135,'世界贴图原点').outputs['Position'],texcoord.node.inputs[0])
            connect(tree,texcoord,uv.inputs['Position']);connect(tree,normal,uv.inputs['Normal'])
            tx.projection='FLAT'
            connect(tree,uv.outputs[0],tx.inputs['Vector']);connect(tree,uv.outputs[0],detail.inputs['Vector'])
            unpack=g.group('面法线',1035,76)
            connect(tree,uv.outputs['U'],unpack.inputs['U']);connect(tree,uv.outputs['V'],unpack.inputs['V'])
            connect(tree,normal,unpack.inputs['Normal'])
            out=unpack.outputs[0]
            if local:
                world=g.node('ShaderNodeVectorTransform',1285,14,'世界法线')
                world.vector_type='NORMAL';world.convert_from='OBJECT';world.convert_to='WORLD'
                connect(tree,out,world.inputs[0])
                out=world.outputs[0]
            report['projection']+=1
        else:
            if tx.inputs[0].is_linked:connect(tree,tx.inputs[0].links[0].from_socket,detail.inputs['Vector'])
            unpack=g.group('切线法线',1035,62)
            out=unpack.outputs[0]
            report['uv']+=1
        connect(tree,detail.outputs['Color'],unpack.inputs['Encoded'])
        unpack.inputs['Strength'].default_value=min(1.22,max(.11,strength))*(.83 if k==3 else 1.)
        # Retain hand-authored water, glaze, wrinkles and micro-pore detail on
        # top of the measured normal. Remove the surrogate albedo bump only.
        current=bs.inputs['Normal']
        for _ in range(12):
            if not current.is_linked:break
            bump=current.links[0].from_node
            if bump.type!='BUMP':break
            height=bump.inputs['Height']
            if height.is_linked and height.links[0].from_node==tx:
                if len(bump.outputs[0].links)==1:tree.nodes.remove(bump)
                break
            current=bump.inputs['Normal']
        connect(tree,out,current)
        rough=bs.inputs['Roughness']
        old=rough.links[0].from_socket if rough.is_linked else (rough.default_value,)*3+(1.,)
        fac=.74 if not rough.is_linked else .53
        if k>=36:fac=.16
        if k in (11,12) and bs.inputs['Coat Weight'].is_linked:fac=.17
        mix=g.node('ShaderNodeMixRGB',1041,-258,'微表面粗糙度')
        mix.inputs[0].default_value=fac
        connect(tree,old,mix.inputs[1]);connect(tree,split.outputs['Z'],mix.inputs[2])
        connect(tree,mix.outputs[0],rough)
        if used_ao:
            # Cycles already traces occlusion. Limit baked microcavity weight.
            base=bs.inputs['Base Color']
            old=base.links[0].from_socket if base.is_linked else tuple(base.default_value)
            mod=g.node('ShaderNodeMixRGB',1040,-516,'局部凹陷遮蔽')
            mod.blend_type='MULTIPLY';mod.inputs[0].default_value=.24
            connect(tree,old,mod.inputs[1]);connect(tree,detail.outputs['Alpha'],mod.inputs[2])
            connect(tree,mod.outputs['Color'],base)
            report['ao']+=1
        mat['NE detail']=VERSION;mat['NE atlas']=k
        report['materials']+=1
        report['names'][mat.name]=k
    report['layers']=sorted(k for k,v in images.items() if v)
    scene['NE material profile']=VERSION
    return report
