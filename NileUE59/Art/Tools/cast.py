# -*- coding: utf-8 -*-
"""Use the source cast's full-precision Blender shape keys at a captured game time.
Material, tailoring and hair helpers adapted from the project's Blender-四位旅人/portraits.py.
Only a new group in the offline shot changes. Neither the pose bank nor the game is written.
"""
from pathlib import Path
import bpy, sys, math, json, runpy, re
import numpy as np
from math import pi, sin, cos, radians, tau
from mathutils import Vector as V, Matrix as M
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parents[3]
AUTHOR=ROOT/'NileEchoes31-分工'/'04'/'交付'/'可编辑工程'/'四位旅人 · 行走、骑乘与驾车.blend'
DATA=ROOT/'Nile-光影试玩-01'/'试玩'/'尼罗河回声·光影试玩.app'/'Contents'/'Resources'/'Data'
NAMES=('卡里姆','努尔','萨米尔','玛雅')
def norm(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-10)
def smooth(a,b,x):
    x=np.clip((x-a)/(b-a),0.,1.)
    return x*x*(3-2*x)
def rgb(x):
    return tuple(float(v) for v in x[:3])+(1.,)
def linear(hexcode):
    srgb=np.array([int(hexcode[i:i+2],16) for i in (1,3,5)])/255
    return tuple(np.where(srgb<.04045,srgb/12.92,((srgb+.055)/1.055)**2.4))
def coord(xs):
    return [round(float(x),6) for x in xs]
def make(node_tree,typ,loc,caption=''):
    nd=node_tree.nodes.new(typ)
    nd.location=loc
    if caption:nd.label=caption
    return nd
def value(t,s,x):
    if isinstance(x,bpy.types.NodeSocket):
        t.links.new(x,s)
    else:
        s.default_value=x
def texture(ix):
    if ix not in pictures:
        # 原版 RGBA 纹理层直接内嵌。保留 UV 朝向与 alpha，不从参考图取样。
        a=np.memmap(DATA/'paint.raw',mode='r',offset=ix*4194304,dtype='u1',shape=(1024,1024,4))
        im=bpy.data.images.new('原版纹理层 %02d'%ix,width=1024,height=1024,alpha=True)
        im.colorspace_settings.name='sRGB'
        im.alpha_mode='CHANNEL_PACKED'
        im.pixels.foreach_set((a.astype('f4')/255.).reshape(-1))
        im.update()
        im.pack()
        pictures[ix]=im
    return pictures[ix]

class Paint:
    def __init__(self,name):
        self.m=bpy.data.materials.new(name)
        self.m.use_nodes=True
        self.t=self.m.node_tree
        self.bs=next(n for n in self.t.nodes if n.type=='BSDF_PRINCIPLED')
        self.bs.location=(500,480)
        next(n for n in self.t.nodes if n.type=='OUTPUT_MATERIAL').location=(850,480)
        self.rows={}
        self.pos=self.add('TexCoord',-8).outputs['Object']
    def add(self,q,col,cap=''):
        y=self.rows.get(col,640)
        n=make(self.t,'ShaderNode'+q,(col*255,y),cap)
        self.rows[col]=y-({'TexImage':410,'TexNoise':405,'TexVoronoi':500,'ValToRGB':300,'TexWave':375}.get(q,260))
        return n
    def set(self,k,x):
        if k in self.bs.inputs:value(self.t,self.bs.inputs[k],x)
    def noise(self,sc,d=3,rough=.61,title='',v=None):
        n=self.add('TexNoise',-7,title)
        n.inputs['Scale'].default_value=sc
        n.inputs['Detail'].default_value=d
        n.inputs['Roughness'].default_value=rough
        value(self.t,n.inputs[0],self.pos if v is None else v)
        return n.outputs[0]
    def range(self,s,low,high,l=.235,h=.785,col=-5):
        n=self.add('MapRange',col)
        n.clamp=True
        for p,x in zip(n.inputs,(s,l,h,low,high)):value(self.t,p,x)
        return n.outputs[0]
    def tint(self,a,b,amount=1.,op='MULTIPLY',col=-3):
        n=self.add('MixRGB',col)
        n.blend_type=op
        for i,x in enumerate((amount,a,b)):value(self.t,n.inputs[i],x)
        return n.outputs[0]
    def colorattr(self,label):
        n=self.add('VertexColor',-6,label)
        n.layer_name=label
        return n.outputs[0]
    def bump(self,signal,dist,strength,previous=None,col=0):
        n=self.add('Bump',col,'实际尺寸的微表面起伏')
        for p,x in [('Height',signal),('Distance',dist),('Strength',strength)]:value(self.t,n.inputs[p],x)
        if previous is not None:value(self.t,n.inputs['Normal'],previous)
        self.set('Normal',n.outputs[0])
        return n.outputs[0]
    def ramp(self,signal,lo,hi,label,col=-5):
        n=self.add('ValToRGB',col,label)
        for el,clr,pos in zip(n.color_ramp.elements,[lo,hi],[.27,.73]):
            el.position=pos
            el.color=rgb(clr)
        value(self.t,n.inputs[0],signal)
        return n.outputs[0]
    def done(self,base):
        self.set('Base Color',base)
        return self.m

def material(i):
    if i in cache:return cache[i]
    item=db['materials'][i]; v=item['v']; name=item['name']
    lo=name.lower()
    p=Paint(NAMES[cid]+' | '+name)
    col=np.asarray(v[:3])*.61+np.asarray(v[4:7])*.39
    layer,bits,typ=int(v[8]),int(v[10]),int(v[11])
    rough,metal=float(v[3]),float(v[7])
    p.set('Roughness',max(.10,rough));p.set('Metallic',max(0.,metal))
    src=None
    if layer>=0:
        t=p.add('TexImage',-8,'光影试玩的原始 UV 图层')
        t.image=texture(layer);t.interpolation='Cubic'
        src=t.outputs['Color']
        if bits&32:p.set('Alpha',t.outputs['Alpha'])
    base=rgb(col)
    if '面庞' in name:
        # 三层皮肤细节。面部先使用原 UV 与原顶点肤色，再补面颊、眼周与唇色的非均匀变化。
        raw=p.tint(src,rgb(col*np.array([.94,1.18,1.32])),.93,col=-5)
        tone=p.tint(raw,p.colorattr('肤色'),.84,col=-4)
        tone=p.tint(tone,p.colorattr('面部调色'),1.,col=-3)
        broad=p.noise(48,3.3,.66,'皮下色温')
        medium=p.noise(237,3.4,.69,'毛细血管与雀斑')
        pore=p.noise(1150,2.6,.56,'亚毫米皮肤纹理')
        nuanced=p.ramp(broad,(.77,.72,.66),(1.10,1.16,1.24),'血色过渡')
        tone=p.tint(tone,nuanced,.59,col=-2)
        desat=p.add('HueSaturation',-1,'肤色平衡')
        desat.inputs['Saturation'].default_value=(.81,.855,.88,.86)[cid]
        value(p.t,desat.inputs['Color'],tone)
        base=desat.outputs['Color']
        speck=p.range(medium,0.,.41,.595,.76)
        base=p.tint(base,(.39,.24,.18,1),speck,col=-1)
        p.set('Subsurface Weight',.219)
        p.set('Subsurface Radius',(1.,.44,.25))
        p.set('Subsurface Scale',.0037)
        p.set('Specular IOR Level',.31)
        p.set('IOR',1.43)
        sheen=p.range(medium,.43,.636,.17,.76)
        p.set('Roughness',p.tint(sheen,p.colorattr('面部粗糙度'),.90,col=-2))
        p.set('Coat Weight',.057);p.set('Coat Roughness',.27)
        skin=p.bump(medium,.00042,.25,None,-2)
        p.bump(pore,.000141,.395,skin)
    elif '虹膜' in name or '瞳孔' in name or '巩膜' in name:
        # 瞳孔、虹膜边缘和巩膜共用原眼球曲率，反光来自真实灯具。
        n=p.noise(1650,3,.62,'眼部微细纹')
        if '虹膜' in name:
            base=p.tint(rgb(col*(.62 if cid==3 else .81)),p.colorattr('虹膜纤维'),1.,col=-3)
            base=p.tint(base,p.range(n,.56,1.35),.69,col=-1)
        elif '巩膜' in name:
            base=p.tint(rgb(col*[.764,.924,1.065]),p.range(n,.86,1.05),.83)
        else:
            base=p.tint(rgb(col*.42),p.range(n,.65,1.09))
        p.set('Coat Weight',.64);p.set('Coat Roughness',.055)
        p.set('Coat IOR',1.37);p.set('Specular IOR Level',.075)
        p.set('Roughness',.34 if '巩膜' in name else .26)
    elif '眼睑' in name:
        n=p.noise(411,2.7,.56,'睑缘微纹')
        base=p.tint(rgb(col*[.89,.88,.81]),p.range(n,.79,1.15))
        p.set('Subsurface Weight',.13);p.set('Subsurface Scale',.0013)
        p.set('Coat Weight',.22);p.set('Coat Roughness',.18)
    elif i in (557,558,559,560,561,151,166,538,135,697,699,715,716,717,718,728,737,738):
        # 短卷发、发髻与马尾保留原造型，发束表面降亮，轮廓交给另外生成的细丝。
        n=p.noise(475,3.3,.55,'发束间隙')
        if src is not None:
            base=p.tint(src,rgb(col*(.9 if i in (135,538) else 1.24)),.88,col=-4)
        else:
            base=rgb(col*(.74 if i!=699 else .4))
        base=p.tint(base,p.range(n,.47,1.17),.84,col=-2)
        p.bump(n,.00038,.29);p.set('Roughness',.60)
        p.set('Specular IOR Level',.064);p.set('Metallic',0.);p.set('Sheen Weight',.032)
    elif metal>=.5 or any(tag in lo for tag in ['brass','bronze','copper','gold','fasteners','shell buttons']):
        n=p.add('TexVoronoi',-7,'拉丝金属微粒')
        n.inputs['Scale'].default_value=2950.
        value(p.t,n.inputs[0],p.pos)
        fac=n.outputs['Distance']
        g=p.noise(148,2,.64,'氧化与抛光差异')
        base=p.tint(rgb(col),p.range(g,.55,1.20))
        base=p.tint(base,p.range(fac,.66,1.14),.13,col=-1)
        p.set('Metallic',max(.88,metal));p.set('Coat Weight',1.)
        p.set('Coat Roughness',.05);p.set('Roughness',p.range(g,.18,.40))
        p.bump(fac,.000038,.09)
    elif i in (722,732,743,712,742,623,554) or (bits&8388608 and typ in (3,6)):
        n=p.noise(26,4.1,.66,'棉纱与染料晕染')
        n2=p.noise(520,2.6,.56,'棉纤维')
        if i==554:
            # 一张图涵盖裤子和上衣，用原始衣片蒙版保留蓝色牛仔裤。
            dye=p.tint(rgb(col),src,.24,col=-4)
            base=p.tint(src,dye,p.colorattr('衣片'),'MIX',col=-3)
        else:base=rgb(col)
        base=p.tint(base,p.range(n,.60,1.2),.92,col=-2)
        base=p.tint(base,p.range(n2,.43,1.33),.37,col=-1)
        p.set('Roughness',p.range(n2,.58,.79));p.set('Sheen Weight',.185)
        p.set('Sheen Roughness',.65);p.set('Specular IOR Level',.238)
        wave=p.add('TexWave',-7,'斜纹经纬')
        wave.bands_direction='DIAGONAL'
        for sock,x in [('Vector',p.pos),('Scale',205.),('Distortion',2.8),('Detail',3.)]:value(p.t,wave.inputs[sock],x)
        weave=p.tint(n2,wave.outputs[0],.43,'MIX',-3)
        coord=p.add('VectorMath',-8,'横纹与折痕的走向')
        coord.operation='MULTIPLY'
        value(p.t,coord.inputs[0],p.pos)
        coord.inputs[1].default_value=(12,9,42)
        wrinkle=p.noise(1.,3.25,.55,'衣料起伏',coord.outputs[0])
        base=p.tint(base,p.range(wrinkle,.73,1.17),.49,col=0)
        p.bump(weave,.00057,.55,p.bump(wrinkle,.0077,.58,None,-2))
    elif typ==10 or any(t in lo for t in ('strap','saddle','leather','bag flap','hide','piping','sandal')):
        p.set('Roughness',.48);p.set('Sheen Weight',.043);p.set('Coat Weight',.083)
        p.set('Coat Roughness',.39);p.set('Specular IOR Level',.23)
        n=p.noise(43,4.2,.74,'磨损')
        micro=p.noise(640,3.5,.64,'皮革粒面')
        base=p.tint(rgb(col*[.75,.78,.83]),p.range(n,.55,1.2))
        base=p.tint(base,p.range(micro,.54,1.13),.35,col=-1)
        p.bump(micro,.00042,.39)
    else:
        n=p.noise(157,3,.63,'材质自然起伏')
        if src:base=p.tint(src,rgb(col),.87,col=-4)
        base=p.tint(base,p.range(n,.68,1.18),.82,col=-1)
        if typ==4:
            p.set('Coat Weight',.48);p.set('Coat Roughness',.10)
        else:p.bump(n,.0002,.17)
    result=cache[i]=p.done(base)
    return result


def point_attr(mesh,name,rgba):
    a=mesh.color_attributes.new(name=name,domain='POINT',type='FLOAT_COLOR')
    a.data.foreach_set('color',np.ascontiguousarray(rgba,'f4').reshape(-1))

def mesh_object(label,xyz,tris,matids=None,uv=None,attrs=None,subdiv=0,weld=False,material_override=None):
    # 新物体只在工作副本里创建。衣缝和 UV 接缝分开处理。
    me=bpy.data.meshes.new(label)
    ids,inv=np.unique(np.asarray(tris,'i4').reshape(-1),return_inverse=True)
    faces=inv.reshape(-1,3).astype('i4')
    count=len(faces)
    P=xyz[ids]
    me.vertices.add(len(P));me.vertices.foreach_set('co',np.ascontiguousarray(P,'f4').ravel())
    me.loops.add(count*3);me.loops.foreach_set('vertex_index',faces.ravel())
    me.polygons.add(count)
    me.polygons.foreach_set('loop_start',np.arange(0,count*3,3,dtype='i4'))
    me.polygons.foreach_set('use_smooth',np.ones(count,dtype=bool))
    me.update(calc_edges=True)
    if material_override is not None:me.materials.append(material_override)
    elif matids is not None:
        tabs,idx=np.unique(matids,return_inverse=True)
        for matid in tabs:me.materials.append(material(int(matid)))
        me.polygons.foreach_set('material_index',np.ascontiguousarray(idx,'i4').ravel())
    if uv is not None:
        layer=me.uv_layers.new(name='UVMap')
        layer.data.foreach_set('uv',np.ascontiguousarray(uv,'f4').ravel())
    if attrs:
        for title,values in attrs.items():point_attr(me,title,values[ids])
    if weld:
        import bmesh
        bm=bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(me);bm.free()
    me.update()
    o=bpy.data.objects.new(label,me); col.objects.link(o);o.parent=rig
    if subdiv:
        mod=o.modifiers.new('近景细分 · 轮廓与曲面','SUBSURF')
        mod.levels=1;mod.render_levels=subdiv
        mod.boundary_smooth='PRESERVE_CORNERS'
    return o

def sew_leather(xy,tri,matids):
    """Use the actual shoulder strap edges as rails for rolled leather and thread."""
    start,_=info['sections']['hand-stitched satchel']
    selected=(tri.min(1)>=start+413)&(tri.max(1)<start+1633)
    core=tri[selected&(matids==683)]
    assert selected.sum()==1010 and len(core)==202
    assert (core[2::2,0]==core[1:-1:2,2]).all()
    rails=np.vstack((core[::2,:2],core[-1,2:0:-1]))
    source=xy[rails]
    # The lengthwise stitching in the low-poly model is represented by alternating
    # 3 mm wide strips of material. Generate a true pair of 0.58 mm cords from
    # the same two edges, leaving the fit over the animated shoulder untouched.
    u=np.linspace(0,len(source)-1,404+1)
    i=np.minimum(np.floor(u).astype(int),len(source)-2)
    w=(u-i)[:,None,None]
    a,b=source[i],source[i+1]
    m=(b-source[np.maximum(i-1,0)])*.5
    n=(source[np.minimum(i+2,len(source)-1)]-a)*.5
    strip=(1.-w)*(1.-w)*((1.+2*w)*a+w*m)+w*w*((3.-2*w)*b-(1.-w)*n)
    center=strip.mean(1)
    span=strip[:,1]-strip[:,0]
    side=norm(span)
    normal=norm(np.cross(np.gradient(center,axis=0),span))
    if normal[192,0]<0:normal=-normal
    radius=np.linalg.norm(span,axis=1)*.5
    def edge(d,h,sign):return center+side*(radius+d)[:,None]*sign+h*normal
    # Coordinates for one rounded edge, in millimetres. A convex front catches
    # a narrow highlight, with a shallow groove on the stitched seam.
    bevel=[(-.9,1.31),(.43,1.18),(1.53,1.13),(2.49,1.26),(4.54,1.45),(5.55,1.2),(5.93,.73),(6.,-.48),(5.72,-1.01),(5.12,-1.24),(3.77,-1.32)]
    sections=[center+normal*.00169]
    sections.extend(edge(d/1000,h/1000,1.) for d,h in bevel)
    sections.append(center-normal*.00136)
    sections.extend(edge(d/1000,h/1000,-1.) for d,h in reversed(bevel))
    grid=np.stack(sections,1)
    stride=grid.shape[1]
    polygons=[];materials=[]
    for j in range(len(center)-1):
        for k in range(stride):
            left=j*stride+k;right=j*stride+(k+1)%stride
            polygons.append((left,left+stride,right+stride,right))
            materials.append(0 if k<4 or k>=stride-4 else 1)
    polygons.extend([tuple(range(stride)),tuple(range(len(center)*stride-1,(len(center)-1)*stride-1,-1))])
    materials.extend([1,1])
    me=bpy.data.meshes.new('压边牛皮 · 肩带')
    me.from_pydata(grid.reshape(-1,3).tolist(),[],polygons)
    for idx in [683,542]:me.materials.append(material(idx))
    me.polygons.foreach_set('material_index',np.asarray(materials,dtype='i4'))
    me.polygons.foreach_set('use_smooth',np.ones(len(polygons),dtype=bool))
    me.update()
    leather=bpy.data.objects.new(me.name,me);col.objects.link(leather);leather.parent=rig
    leather['肩带截面数']=len(center)
    # Tuck each end into the punched holes, maintaining a physical stitch pitch
    # independent of the non-uniform density of the source character's vertices.
    curve=bpy.data.curves.new('亚麻双排鞍缝','CURVE')
    curve.dimensions='3D';curve.bevel_depth=.00029;curve.bevel_resolution=1
    curve.fill_mode='FULL';curve.resolution_u=1
    curve.materials.append(material(543))
    for sign in (-1.,1.):
        line=edge(.00138,.00136,sign)
        dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(line,axis=0),axis=1))]
        starts=np.arange(.002,dist[-1]-.0055,.0062)
        t=starts[:,None]+np.array([0.,.00047,.00118,.00336,.00482,.00516])[None,:]
        interp=lambda data:np.stack([np.interp(t,dist,v) for v in data.T],axis=-1)
        stitches=interp(line)+interp(normal)*np.array([-.00072,0.,.00012,.00016,0.,-.00066])[None,:,None]
        for row in stitches:
            sp=curve.splines.new('POLY')
            sp.points.add(len(row)-1)
            sp.points.foreach_set('co',np.c_[row,np.ones(len(row))].astype('f4').ravel())
    thread=bpy.data.objects.new(curve.name,curve);col.objects.link(thread);thread.parent=rig
    thread['针脚']=len(curve.splines)
    return selected

def get_character():
    # 读取原工程高精度顶点与形态键，避免游戏实时半精度数据造成眼睑和发际的阶梯。
    global db,info
    db=json.loads((DATA/'modern'/'world.json').read_text())
    info=db['meshes'][2238+cid]
    with bpy.data.libraries.load(str(AUTHOR),link=False) as (src,dst):
        assert info['name'] in src.objects
        dst.objects=[info['name']]
    src=dst.objects[0];me=src.data
    keys=me.shape_keys.key_blocks
    n=len(me.vertices);nk=info['expression'][0]
    assert n==nk and len(me.polygons)*3==info['ranges'][0][1]
    def xyz(k):
        a=np.empty(n*3,dtype='f4')
        keys[k].data.foreach_get('co',a)
        return a.reshape(-1,3).astype('f8')
    a,b,blend=current_item[-3:]
    pick=1+(a-info['pose'])//info['count']
    following=1+(b-info['pose'])//info['count']
    assert (a-info['pose'])%info['count']==0 and (b-info['pose'])%info['count']==0
    orig=xyz(pick)
    xy=orig*(1.-blend)+xyz(following)*blend
    rig['形态键']=keys[pick].name+' → '+keys[following].name
    rig['权重']=float(blend)
    if current_gesture:
        mat=np.asarray(current_item[1:13],'f8').reshape(3,4)
        # Restore the pose-space expression at the same instant as the original.
        if len(current_gesture)>8 and current_gesture[8]>0:
            xy+=float(current_gesture[8])*(xyz('神态 · 开口')-xyz(0))
        adjust=runpy.run_path(str(DATA.parent/'Blender'/'Photograph.py'),run_name='geometry')['adjust']
        global_points=xy@mat[:,:3].T+mat[:,3]
        xy=(adjust(global_points,current_gesture)-mat[:,3])@np.linalg.inv(mat[:,:3].T)
    # 同一人不同发行版的虹膜拓扑有差别，逐角确认后才能移用贴图。
    face=np.empty(len(me.loops),dtype='i4');me.loops.foreach_get('vertex_index',face)
    face=face.reshape(-1,3)
    raw=np.memmap(DATA/'modern'/'world.raw',mode='r',dtype='3f4,4u1,2f2,u2,u1,u1',offset=info['begin']*24,shape=(info['count'],))
    faces=np.memmap(DATA/'modern'/'faces.raw',mode='r',dtype='u4',offset=info['ranges'][0][0]*4,shape=face.shape)
    idx=faces[:,0]
    mid=raw['f3'][idx].astype(int)
    uv=raw['f2'][faces].astype('f4')
    back=np.arange(info['count'],dtype='i4')
    back[faces.ravel()]=face.ravel()
    assert np.array_equal(back[faces],face)
    orig_uv=np.empty(len(me.loops)*2,'f4')
    me.uv_layers.active.data.foreach_get('uv',orig_uv)
    assert np.max(np.abs(orig_uv-uv.ravel()))<.00002
    pose=np.memmap(DATA/'modern'/'motion.raw',mode='r',dtype='3f2,2u1',offset=8*(info['pose']+(pick-1)*info['count']),shape=(n,))
    assert np.array_equal(orig.astype('f2'),pose['f0'])
    # 眼睛中心直接使用原工程虹膜分组，以下所有距离为米。
    irises=[info['sections']['虹膜 '+str(i)][0] for i in range(2)]
    center=np.mean([xy[a+320] for a in irises],axis=0)
    side=norm(xy[irises[1]+320]-xy[irises[0]+320])
    if side[1]<0:side=-side
    fwd=norm(np.cross(side,[0.,0.,1.]));up=norm(np.cross(fwd,side))
    torso_reference=center.copy()
    face_ids=np.arange(n)<info['sections']['面部与肢体'][1]
    newx,newy,newz=((xy-center)@np.stack((fwd,side,up)).T).T
    corners=(np.exp(-((np.abs(newy)-.0215)/.009)**2-((newz-(-.0686,-.0616,-.0703,-.0625)[cid])/.0125)**2)
             *smooth(-.048,-.017,newx)*face_ids)
    # 单侧嘴角略高，眼睑和眉峰留一点表情差异。
    xy+=corners[:,None]*(((.0011,.00195,-.00055,.00152)[cid]+.00079*np.tanh(newy*140))[:,None]*up-.00066*fwd)
    # Tuck the lower edge of the skin mesh into the shirt collar.
    cutoff=(.2205,.207,.227,.210)[cid]
    under=face_ids*smooth(cutoff-.034,cutoff,-newz)*smooth(cutoff+.046,cutoff+.015,-newz)
    under*=smooth(.094,.034,np.abs(xy[:,1]))*smooth(.025,.082,xy[:,0])
    xy[:,2]-=.054*under
    xy[:,0]+=.027*under
    # 实时模型为动作穿插留的安全间隔会让口袋在侧面悬空。定格时使前片回贴到衬衫。
    if cid in (1,3):
        pocket_start,pocket_count=info['sections']['hand-stitched satchel']
        parts=np.arange(pocket_start,pocket_start+pocket_count)
        offset=smooth(.052,.138,xy[parts,0])*smooth(.148,.259,-newz[parts])*smooth(.685,.545,-newz[parts])
        badge=np.isin(raw['f3'][parts],[623,742,545,547])
        xy[parts,0]-=offset*np.where(badge,.0128,.0109)
    basis=np.stack((fwd,side,up),axis=0)
    x,y,z=((xy-center)@basis.T).T.copy()
    a=np.abs(y)
    # 给轮廓留一点真实的非对称。保留原眼裂和唇缘，不改变身份。
    head_end=info['sections']['面部与肢体'][1]
    skin_ok=(np.arange(n)<head_end)&(x>-.068)&(z>-.123)&(z<.069)
    def patch(c,h,w,r):
        return np.exp(-((a-c)/w)**2-((z-h)/r)**2)*smooth(-.057,-.014,x)*skin_ok
    mouth=[-.0686,-.0616,-.0703,-.0625][cid]
    lips=patch(.006,mouth,.0147,.0076)
    cheek=patch(.044,-.034,.023,.024)
    orbit=patch(.032,-.004,.022,.013)
    eye_fold=patch(.032,-.011,.021,.0046)
    furrow=patch(.018,-.049,.0049,.011)
    nose=patch(.004,-.037,.0135,.012)
    nostril=patch(.011,-.043,.0043,.0026)
    # 百分之几毫米到半毫米的小起伏，眼窝和鼻翼保留明暗转折。
    detail=.00046*cheek-.00038*eye_fold-.00029*furrow-.00031*nostril
    xy+=detail[:,None]*fwd
    tone=np.ones((n,4),'f4')
    rough=np.ones((n,4),'f4')
    def colour(mask,delta):
        tone[:,:3]+=mask[:,None]*np.array(delta)
    colour(lips,(.135,-.166,-.117) if cid in (1,3) else (.075,-.118,-.077))
    colour(cheek,(.089,-.024,-.02))
    colour(orbit,(-.139,-.161,-.137))
    colour(nose,(.061,-.028,-.035))
    colour(eye_fold,(-.055,-.078,-.044))
    colour(nostril,(-.36,-.446,-.411))
    colour(furrow,(-.03,-.05,-.041))
    rough[:,:3]-=(.17*lips+.185*nose+.112*patch(.008,.038,.048,.023)+.11*cheek)[:,None]
    source_tone=np.ones((n,4),'f4')
    shade=raw['f4'][:n].astype('f4')/128.-1
    source_tone[:,:3]+=np.maximum(shade[:,None],0)*[.19,-.388,-.267]
    source_tone[:,:3]+=np.minimum(shade[:,None],0)*[.782,.704,.653]
    shirt=np.ones((n,4),'f4');shirt[:,:3]=smooth(.542,.599,raw['f5'][:n].astype('f4')/255.)[:,None]
    iris=np.ones((n,4),'f4')
    pupil_centers=[]
    for start in irises:
        pc=xy[start+320].copy()
        # 极轻微地朝视线方向调动瞳孔，保留外眼球与眼眶原有相接位置。
        ix=np.arange(start,start+321)
        ring=np.minimum(10,(ix-start)//32)
        ww=1.-smooth(2.,7.,ring)
        ww[-1]=1.
        shift=(-1. if cid==0 else 1.)*(.00041 if cid!=3 else .00056)
        xy[ix]+=ww[:,None]*(shift*side-.000102*up)
        # 角膜中心曲率略高，反映窗沿的反射不应铺满虹膜。
        weight=1.-smooth(-1.,5.,ring)
        weight[-1]=1.
        xy[ix]+=.000318*weight[:,None]*fwd
        pc=xy[start+320].copy()
        pupil_centers.append(pc)
        seed=rng.uniform(.71,1.23,32)
        for j in range(5):
            factor=seed*[1.22,1.13,.92,.73,.52][j]
            iris[start+j*32:start+(j+1)*32,:3]=factor[:,None]*[1.04,1.,.93]
    groups=[
        ('皮肤与五官',[(696,713,723,733)[cid]],2,True,{'肤色':source_tone,'面部调色':tone,'面部粗糙度':rough}),
        ('角膜与虹膜',[704,705,706,707,708,709,710,719,720,721,729,730,731,739,740,741],1,False,{'虹膜纤维':iris}),
        ('下眼睑与睫缘',[698,714,724,734,699],1,False,None),
        ('眉形',[135,538],0,False,None),
        ('织物与衣褶',[712,722,732,742,743,623,554],1,True,{'衣片':shirt}),
        ('背包与皮革',[543,544,679,683,684],1,True,None),
        ('发型基底',[557,558,559,560,715,716,717,718,737,738,151,166],0,False,None),
    ]
    # 用立体毛发替换稀疏的胡须三角片。去掉固定在眼球表面的假高光。
    used=np.isin(mid,[697,711,561,728])
    if cid==3:used|=sew_leather(xy,face,mid)
    for label,indices,level,weld,attrs in groups:
        sel=np.isin(mid,indices)&~used
        if not sel.any():continue
        used|=sel
        if '织物' in label:
            ids=np.unique(face[sel])
            # 褶皱围绕肩缝和胸廓，衣领与袖口保持原形。
            q=xy[ids];front=q[:,0];width=np.abs(q[:,1]);ht=q[:,2]-center[2]
            sleeve=smooth(.13,.22,width)
            cloth_mask=smooth(-.122,-.212,ht)*smooth(-.71,-.41,ht)
            drape=np.sin(98*ht+width*21+2*np.sin(35*width+6*ht))
            ripple=np.sin(153*ht-width*50+1.7*np.sin(28*width-7*ht))
            pull=smooth(.030,.18,width)
            v=cloth_mask*(.00275*drape+.0012*ripple)*(.23+.64*pull+.22*sleeve)
            xy[ids,0]+=v*np.tanh((front+.022)*22.)
            xy[ids,1]+=v*sleeve*np.sign(q[:,1])
        obj=mesh_object(label,xy,face[sel],mid[sel],uv[sel],attrs,level,weld)
        obj['演员']=NAMES[cid]
        if '皮肤' in label:contour_skin(obj,center,basis)
        if '织物' in label:tailor(obj,torso_reference)
    if np.any(~used):
        mesh_object('配饰与扣件',xy,face[~used],mid[~used],uv[~used],None,0,False)
    if cid==2:glasses(xy,raw,center,fwd)
    strands(xy,face,mid,raw,center,basis)
    bpy.data.objects.remove(src,do_unlink=True)
    return xy,pupil_centers,basis

def contour_skin(ob,center,basis):
    # 用近景细分网格刻画皮肤折线。只在眼下、鼻翼、额头、嘴角等软组织区域作亚毫米调整。
    for mod in ob.modifiers:
        if mod.type=='SUBSURF':mod.levels=2
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    me=bpy.data.meshes.new_from_object(ob.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
    ob.modifiers.clear()
    old=ob.data;ob.data=me
    if not old.users:bpy.data.meshes.remove(old)
    v=np.empty((len(me.vertices),3),'f4')
    me.vertices.foreach_get('co',v.reshape(-1))
    x,y,z=((v-center)@basis.T).T
    w=np.abs(y);side=np.tanh(y*130.)
    face=smooth(-.052,-.016,x)*smooth(.068,.048,w)*smooth(-.115,-.09,z)*smooth(.084,.054,z)
    def crest(q,len0):
        return np.exp(-np.square(q/len0))-.41*np.exp(-np.square((q+.00175)/(len0*1.3)))
    age=(.81,.42,1.18,.56)[cid]
    # 鼻唇沟沿鼻翼外缘向下渐弱，并避开正面唇缘。
    arc=w-.016+.44*(z+.042)+.085*(z+.04)**2-.00068*side
    cheek=crest(arc,.00195)*smooth(-.032,-.047,z)*smooth(-.088,-.062,z)
    # 眼下的小弧线和眼角的浅纹。不透过眼球，也不移动虹膜。
    bow=z+.0114+.00035*side-9.1*(w-.029)**2
    orbit=crest(bow,.00115)*np.exp(-np.square((w-.032)/.0158))
    corner=(crest(z+.0033+.47*(w-.046),.00085)+.56*crest(z-.00055+.17*(w-.046),.0011))*np.exp(-np.square((w-.052)/.0055))
    wing=crest(w-.0117-.23*(z+.041),.0015)*np.exp(-np.square((z+.04)/.0054))
    term=crest(w-.0235+.13*(z+.068),.0015)*np.exp(-np.square((z+.068)/.0075))
    forehead=sum((.78-.1*i)*crest(z-a-.0014*np.sin(133*y+.3*i)-.55*y*y,.00094) for i,a in enumerate((.031,.041,.049)))
    forehead*=smooth(.042,.005,w)
    trough=(.59+.41*age)*(.00057*cheek+.0003*orbit+.00033*wing+.00024*term)+age*(.000134*forehead+.000152*corner)
    v-=np.asarray((face*trough)[:,None]*basis[0],'f4')
    me.vertices.foreach_set('co',v.reshape(-1))
    # 色素随区域改变，增强明暗转折的位置保留较细的纹理。
    colors=me.color_attributes['面部调色']
    slope=me.color_attributes['面部粗糙度']
    tint=np.empty((len(v),4),'f4');surf=np.empty_like(tint)
    colors.data.foreach_get('color',tint.reshape(-1))
    slope.data.foreach_get('color',surf.reshape(-1))
    mip=(-.0686,-.0616,-.0703,-.0625)[cid]
    lips=face*np.exp(-((w-.005)/.0167)**4-((z-mip-.0024*(w/.022)**2)/.00755)**4)
    tint[:,:3]*=1.-np.clip(face*trough*245,-.051,.129)[:,None]
    tint[:,:3]+=lips[:,None]*[.097,-.23,-.14]
    surf[:,:3]-=lips[:,None]*.161
    colors.data.foreach_set('color',tint.ravel())
    slope.data.foreach_set('color',surf.ravel())
    me.update()
    ob['细分肌理顶点']=len(v)

def tailor(ob,eye):
    # 将衬衫副本细分后再加褶皱。这里的折痕会在镜头轮廓和投影中真实出现。
    for m in ob.modifiers:
        if m.type=='SUBSURF':m.levels=2
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    geo=bpy.data.meshes.new_from_object(ob.evaluated_get(graph),preserve_all_data_layers=True,depsgraph=graph)
    ob.modifiers.clear()
    old=ob.data;ob.data=geo
    if not old.users:bpy.data.meshes.remove(old)
    n=len(geo.vertices)
    a=np.empty(n*3,'f4');geo.vertices.foreach_get('co',a)
    P=a.reshape(-1,3).astype('f8')
    x,y,z=P.T.copy()
    d=eye[2]-z
    w=np.abs(y)
    sign=np.sign(y)
    arm=smooth(.16,.205,w)
    down=smooth(.128,.204,d)*smooth(.70,.54,d)
    # 袖窿和肘部周围的放射状张力纹，胸前与肩带相遇处略压平。
    def fold(q,r):
        return np.exp(-np.square(q/r))-.61*np.exp(-np.square((q+r*1.25)/(.82*r)))
    bust=smooth(.021,.141,w)*(1-arm)
    pinch=d-.297-.027*sign-.011*cid
    pull=np.maximum(.178-w,0.)
    bias=.012*np.sin(27*y+cid*1.1)
    delta=(.0068*fold(pinch-pull*.52,.009+pull*.042)
         +.0046*fold(pinch+.042+pull*.39+bias,.0095+pull*.034)
         +.0038*fold(pinch+.083+pull*.81,.0125)
         +.0064*fold(pinch-.066-pull*.91+bias,.013)
         +.0041*fold(pinch-.032-pull*1.92,.0075+pull*.051))*bust
    delta+=.0035*(1-arm)*fold(w-.117-.015*np.sin(22*d)-.17*(d-.25),.0125)*smooth(.48,.34,d)
    delta-=.0028*(1-arm)*fold(w-.080-.010*np.sin(24*d+.73*sign),.009)*smooth(.39,.27,d)
    delta+=.67*arm*(.0051*fold(d-.344+.41*(w-.211)+.012*np.sin(15*x+cid),.014)
           -.0049*fold(d-.392+.053*sign-.65*x+.019*np.sin(33*w),.012)
           +.0068*fold(d-.447+.06*sign-.39*x+.047*np.sin(18*w),.016)
           +.0067*fold(d-.488-.58*(w-.215)+.021*np.sin(29*x),.014)
           +.004*np.sin(79*d-26*x+2.15*np.sin(31*w-9*d))*(.37+.59*smooth(.31,.51,d)))
    delta+=.00185*smooth(.012,.118,w)*np.sin(75*d+23*y+.79*np.sin(71*x+2*sign))
    strap=1.-.78*np.exp(-np.square((y+.76*(d-.357))/.041)) if cid!=2 else 1.
    shift=down*strap*delta
    P[:,0]+=shift*np.tanh((x-.031)*31)
    P[:,1]+=.51*arm*shift*np.tanh((w-.204)*60)*sign
    geo.vertices.foreach_set('co',np.ascontiguousarray(P,'f4').reshape(-1))
    geo.update()
    ob['近景二次细分点数']=n
    # 在真实衣面投射滚边、细棉线，纽扣则用独立旋转截面网格。
    tree=BVHTree.FromPolygons(P.tolist(),[tuple(f.vertices) for f in geo.polygons],all_triangles=False)
    def ray(y,d):
        hit=tree.ray_cast((.45,y,eye[2]-d),(-1.,0.,0.),.43)[0]
        return hit.x if hit is not None else None
    thread=Paint(NAMES[cid]+' | 打蜡棉线')
    c=np.array(((.042,.124,.135),(.55,.231,.061),(.253,.054,.032),(.135,.083,.154))[cid])
    thread.set('Roughness',.68);thread.set('Sheen Weight',.21)
    stitching=thread.done(thread.tint(rgb(c*1.28),thread.range(thread.noise(1600),.51,1.62)))
    lines=[];threaded=[]
    def stitch(path,radius,mat,name):
        if not path:return
        b=bpy.data.curves.new(name,'CURVE')
        b.dimensions='3D';b.bevel_depth=radius;b.bevel_resolution=1;b.use_fill_caps=True
        b.materials.append(mat)
        for track in path:
            line=b.splines.new('POLY');line.points.add(len(track)-1)
            val=np.column_stack((track,np.ones(len(track),'f4')))
            line.points.foreach_set('co',np.asarray(val,'f4').ravel())
        tire=bpy.data.objects.new(name,b);col.objects.link(tire);tire.parent=rig
    def cross(y0,y1,d0,d1,dy,dd,lift):
        track=[]
        for t in np.linspace(0.,1.,max(15,int(math.hypot(y1-y0,d1-d0)/.0013))):
            y=y0+t*(y1-y0)+dy*sin(pi*t)
            d=d0+t*(d1-d0)+dd*sin(pi*t)
            x=ray(y,d)
            if x is None or (track and abs(x-track[-1][0])>.011):
                if len(track)>5:lines.append(track)
                track=[]
                if x is None:continue
            track.append((x+lift,y,eye[2]-d))
        if len(track)>5:lines.append(track)
    for side in (-1,1):
        cross(.135*side,.176*side,.146,.304,.014*side,-.018,.00023)
    if cid==2:
        # 萨米尔原服装保留砖红染料，按原有开领位置补门襟。
        def middle(d):
            return .0046-.051*(d-.253)-.0052*np.sin((d-.248)*9.)
        widths=np.array([-.015,-.0145,-.0138,-.011,-.007,0.,.007,.011,.0138,.0145,.015])
        raised=np.array([-.0006,.0018,.0032,.0024,.0031,.00345,.003,.0022,.0032,.00165,-.00055])
        V0=[];F0=[]; rows=np.linspace(.260,.621,151)
        stride=len(widths)
        for i,d in enumerate(rows):
            yy=middle(d)+widths
            front=[ray(y,d) for y in yy]
            if None in front:
                # 衣片开口处用相邻布面插值跨过窄缝，不会射到后背。
                valid=np.array([v is not None for v in front])
                if valid.sum()<5:raise ValueError('衣襟与身体未相接 %s'%str(round(d,4)))
                front=np.interp(yy,yy[valid],np.array(front,dtype=float)[valid])
            # 在旧衬衫开口边界外留出一层向外翻折的布料。
            front=np.asarray(front)
            front=np.maximum(front,np.convolve(np.pad(front,(1,1),mode='edge'),[.24,.52,.24],'valid'))
            for j,y in enumerate(yy):
                k=len(V0)
                xx=front[j]+raised[j]+.00034*sin(157*d+35*y)
                V0.append((xx,y,eye[2]-d))
                if j>0 and i>0:F0.extend(((k-stride-1,k-1,k),(k-stride-1,k,k-stride)))
        form=mesh_object('麻布门襟',np.asarray(V0),F0,material_override=material(732))
        foldmod=form.modifiers.new('折回的底边','SOLIDIFY');foldmod.thickness=.00105
        arr=np.asarray(V0).reshape(len(rows),stride,3)
        for j in (3,7):
            for i in range(1,len(rows)-2,2):
                v0=arr[i,j].copy();v1=v0+.68*(arr[i+1,j]-v0)
                threaded.append([v0+(.00019,0,0),v1+(.00019,0,0)])
        shell=Paint('萨米尔 | 牛角纽扣')
        var=shell.noise(555,3.8,.53,'角质纹路')
        shell.set('Roughness',.36);shell.set('Coat Weight',.29);shell.set('Coat Roughness',.17)
        shell.bump(var,.00016,.19)
        sm=shell.done(shell.ramp(var,(.019,.007,.004),(.225,.095,.035),'深琥珀纹'))
        filled=[]; idx=[]
        for j,d in enumerate((.285,.36,.435,.51,.585)):
            x,y,z=arr[np.argmin(abs(rows-d)),5].copy()
            for r,(off,rad) in enumerate(((-.001,.00002),(-.0003,.0049),(.0007,.00598),(.0022,.00595),(.00269,.0054),(.00245,.00445),(.00174,.00383),(.00159,.000025))):
                for k in range(32):
                    theta=k*tau/32
                    a,b=cos(theta),sin(theta)
                    filled.append((x+off+.046*rad*b,y+rad*a,z+rad*b))
                    if r:
                        k0=len(filled)-1;k1=k0+1 if k<31 else k0-31
                        idx.extend(((k0-32,k1-32,k1),(k0-32,k1,k0)))
            for d0 in (-.00068,.00068):
                lines.append([(x+.0014,y-.00162,z+d0),(x+.00253,y,z+d0),(x+.0014,y+.00162,z+d0)])
        mesh_object('手缝琥珀色衣扣',np.asarray(filled),idx,material_override=sm)
    stitch(lines,.00043,stitching,'过肩线与收边')
    stitch(threaded,.00027,stitching,'明线针脚')

def glasses(xy,raw,eye,fwd):
    # 原眼镜只有镜框。沿两圈真实铜框的截面加略微凸起的透明镜片。
    lens=Paint('萨米尔 | 浅青镀膜玻璃')
    lens.set('IOR',1.43);lens.set('Roughness',.020);lens.set('Transmission Weight',1.)
    # 用透明度近似抗反光镀层的直通分量，降低双面折射的多余暗影。
    lens.set('Alpha',.20)
    lens.set('Specular IOR Level',.18);lens.set('Coat Weight',.022);lens.set('Coat Roughness',.056)
    var=lens.range(lens.noise(295),.985,1.0)
    m=lens.done(lens.tint((.95,.991,.992,1),var))
    ids=np.flatnonzero(raw['f3'][:len(xy)]==568)
    for j,k in enumerate((0,192)):
        frame=xy[ids[k:k+192]].reshape(32,6,3).mean(axis=1)
        c=frame.mean(axis=0)
        if not (.018<np.mean(np.linalg.norm(frame-c,axis=1))<.032):
            raise RuntimeError('铜框拓扑已改变')
        pts=[c+.00145*fwd];tris=[]
        for rr in range(1,7):
            frac=rr/6
            pts.extend((c+frac*.972*(frame-c)+.00145*(1.-frac*frac)*fwd).tolist())
            for m0 in range(32):
                a=1+(rr-1)*32+m0;b=1+(rr-1)*32+(m0+1)%32
                if rr==1:tris.append([0,a,b])
                else:tris.extend([[a-32,a,b],[a-32,b,b-32]])
        P=np.asarray(pts)
        F=np.asarray(tris)
        if np.dot(np.cross(P[1]-P[0],P[2]-P[0]),fwd)<0:F=F[:,::-1]
        ob=mesh_object('薄镜片 %d'%(j+1),P,F,material_override=m)
        # 镜片不遮挡眼部直接补光，镜框仍投影，保留镜片的折射和真实环境反光。
        ob.visible_shadow=False
        mod=ob.modifiers.new('镜片厚度','SOLIDIFY');mod.thickness=.0012;mod.offset=-1


def add_hair(name,points,radius,base,taper=.22):
    # 真实三维曲线，按米设置发根和发梢粗细。保留可梳理的曲线数据。
    points=np.ascontiguousarray(points,'f4')
    if len(points)==0:return
    assert np.isfinite(points).all()
    n,steps,_=points.shape
    dat=bpy.data.hair_curves.new(name)
    dat.add_curves([steps]*n)
    dat.attributes['position'].data.foreach_set('vector',points.ravel())
    attr=dat.attributes.get('radius') or dat.attributes.new('radius','FLOAT','POINT')
    roots=rng.uniform(.65,1.17,size=(n,1))*radius
    curve_width=taper+(1-taper)*(1.-np.linspace(0,1,steps)**1.45)
    attr.data.foreach_set('value',np.ascontiguousarray(roots*curve_width[None,:],'f4').ravel())
    paint=Paint(name+' | 发根到发梢')
    infoh=paint.add('HairInfo',-7)
    hue=paint.range(infoh.outputs['Random'],.51,1.61,.03,.96)
    tip=paint.range(infoh.outputs['Intercept'],.69,1.42,.24,.94)
    dye=paint.tint(rgb(base),hue)
    dye=paint.tint(dye,tip,col=-1)
    paint.set('Roughness',.485);paint.set('Specular IOR Level',.235)
    paint.set('Sheen Weight',.057)
    dat.materials.append(paint.done(dye))
    ob=bpy.data.objects.new(name,dat);col.objects.link(ob);ob.parent=rig
    ob['曲线数量']=int(n)
    counts[name]=int(n)
    return ob

def strands(xyz,faces,mid,raw,eye,basis):
    fwd,side,up=basis
    def sample(subset,number):
        tri=xyz[faces[np.isin(mid,subset)]]
        areas=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        weight=np.linalg.norm(areas,axis=1)
        ids=rng.choice(len(tri),number,p=weight/weight.sum())
        weights=rng.dirichlet([1.0,1.,1.],size=number)
        return (tri[ids]*weights[:,:,None]).sum(1), norm(areas[ids])
    def local(P):
        return ((P-eye)@basis.T).T
    def tangent(D,N):
        return norm(D-(D*N).sum(-1,keepdims=True)*N)
    def rand(n,a,b):
        return rng.uniform(a,b,size=(n,1))
    def lift(arr):return arr[:,None,:]
    def steps(n):return np.linspace(0,1,n)[None,:,None]
    # 发型按原角色的头皮、发髻与马尾采样。粗短卷发分组生成独立卷曲细丝。
    ids=([557,558,559,560],[715,716,717,718],[151],[166,737,738])[cid]
    P,N=sample(ids,[9300,55000,78500,64800][cid])
    loc=local(P)
    outward=norm(P-(eye-fwd*.091+up*.022))
    N=np.where((N*outward).sum(1,keepdims=True)<0,-N,N)
    if cid in (0,2):
        N=norm(.34*N+.66*outward)
        direction=tangent(up*.52-.95*fwd+side*.28,N)
        frizz=norm(np.cross(direction,N))
        repeat=5 if cid==0 else 1
        n=len(P)
        phi=rand(n,0.,tau)
        radius=rand(n,.00135,.00345) if cid==0 else rand(n,.00017,.00077)
        grow=rand(n,.0023,.0070) if cid==0 else rand(n,.001,.0037)
        distance=rand(n,.004,.012)
        turns=rand(n,.79,1.68) if cid==0 else rand(n,.22,.60)
        t=steps(14 if cid==0 else 6)
        def rep(a):
            return np.repeat(a,repeat,axis=0)[:,None,:]
        angle=rep(phi)+tau*t*rep(turns)+lift(rand(n*repeat,-.4,.4))
        rad=rep(radius)*lift(rand(n*repeat,.70,1.14))
        base=rep(P)+rep(frizz)*lift(rand(n*repeat,-.00065,.00065))
        H=(base+rep(N)*(-.00064+t*rep(grow)+rad*(1.-np.cos(angle))*np.sin(pi*t))+
           rep(direction)*(t*rep(distance)+rad*.68*np.cos(angle)*t)+rep(frizz)*rad*np.sin(angle))
        add_hair('卷发 | 轮廓与碎发' if cid==0 else '短发 | 发际与绒毛',H,.000093 if cid==0 else .000083,(.017,.009,.0065))
    else:
        # 在编发和盘发的原有走势上叠加细丝，鬓发顺着耳前向下。
        X,Y,Z=loc
        N=norm(.77*N+.23*outward)
        flow=norm(-fwd+(1.60*(X+.1)/.1)[:,None]*up-.18*np.sign(Y[:,None])*side)
        bun=(X<-.087)&(Z>.045)
        if cid==1:
            flow[bun]=norm((-.52*Y[bun,None])*fwd+(X[bun,None]+.139)*side+.033*up)
        else:
            tail=(X<-.155)&(Z<.061)
            flow[tail]=norm(-up+np.zeros((int(tail.sum()),3))-.16*fwd)
        temples=(X>-.089)&(Z<.036)&(np.abs(Y)>.042)
        flow[temples]=norm(-up+np.zeros((int(temples.sum()),3))+.085*fwd)
        D=tangent(flow,N);T=norm(np.cross(D,N))
        n=len(P);t=steps(7)
        length=lift(rand(n,.005,.023))
        loose=rng.random(n)<.016
        width=rand(n,.00031,.00196);width[loose]*=2.4
        wiggle=np.sin(pi*t*lift(rand(n,.78,1.24)))
        dx=-.00048+lift(width)*np.sin(2.36*t)+t*.00051
        H=lift(P)+lift(D)*t*length+lift(N)*dx+lift(T)*lift(rand(n,-.00146,.00146))*wiggle
        add_hair('发髻 | 编发细丝' if cid==1 else '马尾 | 发束与鬓发',H,.000064,(.024,.012,.008))
    # 让发际周围的细发打散几何发束边缘。方向由发型和头骨表面的切向共同决定。
    if cid in (1,2,3):
        P,N=sample(ids,72000)
        X,Y,Z=local(P)
        ok=(X>-.075)&(X<.015)&(Z>.004)&(Z<.121)&(np.abs(Y)<.084)
        P=P[ok];N=N[ok];Y=Y[ok];Z=Z[ok];X=X[ok]
        n=len(P);u=steps(8)
        outward=norm(P-(eye-.094*fwd+.012*up))
        N=norm(.79*outward+.21*N*np.sign((N*outward).sum(1,keepdims=True)))
        base=norm(-fwd+.86*up-.18*np.sign(Y)[:,None]*side)
        base[Z<.033]=norm(-.37*fwd-.82*up+np.zeros((sum(Z<.033),3)))
        D=tangent(base,N);S=norm(np.cross(D,N))
        curled=rand(n,.0003,.00175)
        length=rand(n,.0054,.0204)
        flyaway=rng.random(n)<.016
        curled[flyaway]*=2.56
        phi=lift(rand(n,.82,1.7))
        h=lift(P-.0005*N)+u*lift(D*length)+np.sin(u*2.42)*lift(N*curled)+np.sin(pi*u*phi)*lift(S*rand(n,-.00138,.00138))
        add_hair('发际 | 细短过渡',h,.000063,(.024,.012,.008))
    # 用原胡须的生长方向生成逐根锥形胡茬，代替粗大的三角片。
    if cid in (0,2):
        A=xyz[faces[mid==(561 if cid==0 else 728)]]
        delta=np.linalg.norm(A-np.roll(A,-1,axis=1),axis=-1)
        order=np.argmin(delta,axis=1)
        row=np.arange(len(A))
        root=(A[row,order]+A[row,(order+1)%3])*.5
        tip=A[row,(order+2)%3]
        copies=4 if cid==0 else 9
        P=np.repeat(root,copies,axis=0)
        D=np.repeat(tip-root,copies,axis=0)
        N=norm(P-(eye-.089*fwd-.038*up))
        n=len(P);t=steps(5)
        P=P+rng.normal(0,.00057 if cid==0 else .00092,(n,3))
        D=D*rand(n,.54,1.21)+rng.normal(0,.00035,(n,3))
        H=lift(P)+lift(N)*(-.00019+.00071*np.sin(t*pi))+lift(D)*t
        add_hair('沿下颌生长的短须',H,.000068 if cid==0 else .000078,(.016,.0085,.0053))
        # 在相邻胡须束之间补上沿脸部曲率生长的短须，根部向内埋，避免浮在脸上。
        faceob=next(o for o in rig.children if o.name.startswith('皮肤与五官'))
        surface=faceob.data
        pos=np.empty((len(surface.vertices),3),'f4')
        normal=np.empty_like(pos)
        surface.vertices.foreach_get('co',pos.ravel())
        surface.vertices.foreach_get('normal',normal.ravel())
        x,y,z=local(pos);a=np.abs(y)
        lip_mask=np.exp(-((z+.067+.0017*np.sin(97*y))/.0114)**4-(y/.0231)**4)
        stache=np.exp(-((a-.012)/.0115)**2-((z+.056+np.maximum(a-.015,0)*.36)/.0056)**2)
        must=stache*smooth(-.026,.004,x)*smooth(-.043,-.054,z)
        jaw=smooth(-.046,-.092,z-.32*a)*smooth(-.134,-.103,z)*smooth(-.078,-.028,x)
        edge_weight=np.maximum(jaw*.76,must*1.2)*(1.-lip_mask)*smooth(.068,.052,a)*smooth(-.04,-.061,z)
        edge_weight*=smooth(-.01,.38,normal@fwd)
        if edge_weight.sum()>0:
            samples=rng.choice(len(pos),4500 if cid==0 else 9100,p=edge_weight/edge_weight.sum())
            P=pos[samples];N=normal[samples];n=len(P)
            sideflow=np.tanh(80*y[samples])
            D=norm(N*.58-.94*up+side*.46*sideflow[:,None]+rng.normal(0,.23,(n,3)))
            L=rand(n,.00068,.00194) if cid==0 else rand(n,.00148,.0058)
            u=steps(5)
            H=lift(P-.00014*N+rng.normal(0,.00026,(n,3)))+u*lift(D*L)+.000332*np.sin(pi*u)*lift(N)
            add_hair('短须 | 人中与颊部',H,.000055 if cid==0 else .000066,(.016,.009,.0054))
    # 眉毛方向由鼻根向外。逐根调节长度和弯曲，不覆盖原眼窝。
    P,N=sample([135,538],1320)
    X,Y,Z=local(P)
    valid=(np.abs(Y)>.011)&(np.abs(Y)<.054)&(Z>.005)
    P=P[valid];Y=Y[valid];Z=Z[valid]
    n=len(P);sign=np.sign(Y[:,None])
    rise=.90-1.16*smooth(.012,.05,np.abs(Y[:,None]))
    D=side*sign+rise*up
    D=norm(D+.12*fwd+rng.normal(0,.087,(n,3)))
    t=steps(6)
    H=lift(P)+lift(D*rand(n,.0019,.0047))*t+.00059*np.sin(pi*t)*up+(.00047*np.sin(2.2*t)+.0001)*fwd
    add_hair('眉毛 | 自然生长线',H,.000045,(.013,.0064,.0036))
    ids=np.flatnonzero(raw['f3'][:len(xyz)]==699)
    if len(ids)==156:
        # 上睫毛原有两条截面中心线，每一条与原眼睑同步变形。
        line=xyz[ids].reshape(2,13,6,3).mean(axis=2)
        for k in range(2):
            n=112 if cid in (1,3) else 76
            q=np.linspace(.85,11.6,n)+rng.uniform(-.048,.048,n)
            ix=np.floor(q).astype(int)
            weight=q[:,None]-ix[:,None]
            roots=line[k,ix]*(1-weight)+line[k,ix+1]*weight
            sign=np.sign(local(roots)[1].mean())
            L=rand(n,.0025,.0059)*(.61+.72*q[:,None]/12.)*(1.22 if cid in (1,3) else .88)
            D=norm(fwd+sign*side*(.18+.63*q[:,None]/12.)+rng.normal(0,.125,(n,3)))
            u=steps(6)
            H=lift(roots)-.00014*up+lift(L)*(u*lift(D)+(.63*u*u-.14*u)*up)
            add_hair('上睫毛 %d'%(k+1),H,.000046,(.010,.004,.003))
    lower=np.flatnonzero(raw['f3'][:len(xyz)]==(698,714,724,734)[cid])
    if len(lower)==156:
        line=xyz[lower].reshape(2,13,6,3).mean(axis=2)
        for k in range(2):
            q=np.linspace(2.47,11.3,45)+rng.uniform(-.060,.060,45)
            ix=np.floor(q).astype(int);w=q[:,None]-ix[:,None]
            roots=(1-w)*line[k,ix]+w*line[k,ix+1]
            D=norm(.93*fwd-.68*up+np.sign(local(roots)[1])[:,None]*side*.35+rng.normal(0,.17,(45,3)))
            u=steps(5)
            H=lift(roots)+.00008*up+lift(rand(45,.00082,.00239))*(u*lift(D)-.16*u*u*up)
            add_hair('下睫毛 %d'%(k+1),H,.000029,(.028,.012,.009))
    # 耳缘、下颌和面颊的逆光绒毛。只作用在朝外、未被五官覆盖的脸部三角形上。
    P,N=sample([(696,713,723,733)[cid]],72000)
    X,Y,Z=local(P)
    ok=(Z>-.118)&(Z<.048)&(X>-.092)&(np.abs(Y)>.038)&(np.abs(Y)<.081)&((N*side).sum(axis=1)*Y>.002)
    ok&=((Z<-.018)|(np.abs(Y)>.060))
    P=P[ok];N=N[ok]
    n=len(P);t=steps(4)
    H=lift(P)-.00008*lift(N)+lift((.87*N-.65*up+rng.normal(0,.20,(n,3)))*rand(n,.00036,.00105))*t
    add_hair('轮廓绒毛',H,.000021,(.164,.092,.058))




def place_actor(scene,camera_info,index):
    global rng,pictures,cache,counts,cid,col,rig,current_item,current_gesture
    cid=index-2238
    rng=np.random.default_rng(314159+cid*110)
    pictures={};cache={};counts={}
    entry,current_item=next((j,o) for j,o in enumerate(camera_info['items']) if o[0]==index)
    current_gesture=next((g[1:] for g in camera_info['gesture'] if g[0]==entry),None)
    original=next(o for o in scene.objects if o.type=='MESH' and o.get('meshIndex')==index)
    mat=np.array(current_item[1:13],dtype='f8').reshape(3,4)
    assert np.max(np.abs(mat-np.asarray(original.matrix_world)[:3]))<.0002
    for o in list(scene.objects):
        if o==original or o.parent==original or (cid==3 and o.type=='CURVE' and ((o.location-original.location).length<.1 or o.name.startswith(('玛雅 |','鬓边碎发')))):
            o.hide_render=True
            o.hide_set(True)
    col=bpy.data.collections.new('近景细化 | '+NAMES[cid])
    scene.collection.children.link(col)
    rig=bpy.data.objects.new(NAMES[cid]+' | 实机姿态',None)
    rig.empty_display_size=.16
    col.objects.link(rig);rig.matrix_world=original.matrix_world.copy()
    rig['试玩版索引']=index
    rig['源工程']=AUTHOR.name
    rig['角色']=NAMES[cid]
    points,eyes,basis=get_character()
    bpy.context.view_layer.update()
    eyes=[rig.matrix_world@V(p) for p in eyes]
    focus=min(eyes,key=lambda p:(p-scene.camera.location).length)
    f=bpy.data.objects.new('对焦 | '+NAMES[cid]+'的近眼',None)
    f.empty_display_size=.027
    col.objects.link(f);f.location=focus
    floor=float(points[:,2].min()+rig.location.z)
    return dict(name=NAMES[cid],id=index,eye=list(focus),hair=int(sum(counts.values())),shapes=rig['形态键'],blend=float(current_item[-1]),floor=floor,original_origin=list(original.location),material_count=len(cache))
