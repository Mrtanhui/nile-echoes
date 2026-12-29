"""Close-up Cycles shading for the playable character's exported posed mesh.

All markings are expressed in the bind pose. Nothing is projected onto the photo.
The fitted eyes, lid motion, gaze, colour, outfit and geometric hair come from the game.
"""
import numpy as np

def _node(tree,kind,x,y,title):
    ob=tree.nodes.new(kind);ob.location=x,y;ob.label=title
    return ob

def _links(tree,a,socket):
    if a.links:tree.links.new(a.links[0].from_socket,socket)
    else:socket.default_value=a.default_value

def _bsdf(mat):
    return next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')

def _coord(tree,name,offset=0):
    attr=_node(tree,'ShaderNodeAttribute',-1580,-740+offset,name)
    attr.attribute_name=name
    return attr.outputs['Vector']

def _eye(mat,tint):
    # A single continuous iris across the original pupil and three polygons
    # of source colour. The glints and shadows still come from scene lights.
    tree=mat.node_tree;bs=_bsdf(mat);link=tree.links.new
    norm=_coord(tree,'虹膜坐标')
    r=_node(tree,'ShaderNodeVectorMath',-1330,-548,'虹膜半径')
    r.operation='LENGTH';link(norm,r.inputs[0])
    direction=_node(tree,'ShaderNodeVectorMath',-1330,-815,'虹膜纤维方向')
    direction.operation='NORMALIZE';link(norm,direction.inputs[0])
    radial=_node(tree,'ShaderNodeVectorMath',-1130,-815,'基底色素')
    radial.operation='MULTIPLY_ADD';link(norm,radial.inputs[0])
    radial.inputs[1].default_value=(.117,.117,.117)
    link(direction.outputs[0],radial.inputs[2])
    rings=_node(tree,'ShaderNodeValToRGB',-996,-449,'瞳孔、虹膜与外缘')
    ramp=rings.color_ramp;ramp.interpolation='EASE'
    anchors=[
        (.0,(.0012,.00094,.00078)),(.363,(.0016,.00115,.001)),
        (.419,tint*.51),(.484,tint*1.23),(.563,tint*.82),(.753,tint*1.06),
        (.841,tint*.674),(.924,tint*.201),(1.,tint*.124)]
    for i,(pos,color) in enumerate(anchors):
        key=ramp.elements[0]if i==0 else ramp.elements[-1]if i==len(anchors)-1 else ramp.elements.new(pos)
        key.position=pos;key.color=(*color,1)
    link(r.outputs['Value'],rings.inputs[0])
    fibres=_node(tree,'ShaderNodeTexNoise',-853,-833,'虹膜纹理')
    fibres.inputs['Scale'].default_value=14.85;fibres.inputs['Detail'].default_value=2.
    fibres.inputs['Roughness'].default_value=.57;fibres.inputs['Distortion'].default_value=.26
    link(radial.outputs[0],fibres.inputs['Vector'])
    gain=_node(tree,'ShaderNodeMapRange',-608,-777,'纤维深浅')
    for i,x in enumerate((.239,.781,.456,1.54),1):gain.inputs[i].default_value=x
    link(fibres.outputs['Fac'],gain.inputs[0])
    paint=_node(tree,'ShaderNodeVectorMath',-358,-479,'角膜下的色素')
    paint.operation='SCALE';link(rings.outputs[0],paint.inputs[0])
    link(gain.outputs[0],paint.inputs['Scale'])
    link(paint.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value=.165
    bs.inputs['Specular IOR Level'].default_value=.206
    bs.inputs['Coat Weight'].default_value=.248
    bs.inputs['Coat IOR'].default_value=1.376
    bs.inputs['Coat Roughness'].default_value=.085

def _tailor(mat,leather):
    tree=mat.node_tree;link=tree.links.new;bs=_bsdf(mat)
    yarn=_coord(tree,'衣料原位')
    if leather:
        hide=_node(tree,'ShaderNodeTexNoise',-1120,-560,'皮面毛孔')
        hide.inputs['Scale'].default_value=416;hide.inputs['Detail'].default_value=3.2
        hide.inputs['Roughness'].default_value=.681;link(yarn,hide.inputs['Vector'])
        pattern=hide.outputs['Fac']
        bs.inputs['Coat Weight'].default_value=.153;bs.inputs['Coat Roughness'].default_value=.457
    else:
        weave=_node(tree,'ShaderNodeMath',-839,-545,'经纬交叠')
        weave.operation='MULTIPLY'
        for i,axis in enumerate(['X','Y']):
            thread=_node(tree,'ShaderNodeTexWave',-1270,-368-i*423,'经线' if not i else '纬线')
            thread.wave_type='BANDS';thread.bands_direction=axis;thread.wave_profile='SIN'
            thread.inputs['Scale'].default_value=309 if i==0 else 276
            thread.inputs['Distortion'].default_value=1.56
            thread.inputs['Detail'].default_value=2.78
            thread.inputs['Detail Scale'].default_value=1.182
            link(yarn,thread.inputs['Vector']);link(thread.outputs['Fac'],weave.inputs[i])
        pattern=weave.outputs[0]
        bs.inputs['Sheen Weight'].default_value=.154
        bs.inputs['Sheen Roughness'].default_value=.637
    relief=_node(tree,'ShaderNodeBump',-424,-746,'近景表面起伏')
    relief.inputs['Strength'].default_value=.238 if leather else .27
    relief.inputs['Distance'].default_value=.00053 if leather else .000235
    if bs.inputs['Normal'].links:link(bs.inputs['Normal'].links[0].from_socket,relief.inputs['Normal'])
    link(pattern,relief.inputs['Height']);link(relief.outputs['Normal'],bs.inputs['Normal'])
    level=_node(tree,'ShaderNodeMapRange',-618,-401,'纱线明暗')
    level.inputs[3].default_value=.795 if leather else .886
    level.inputs[4].default_value=1.184 if leather else 1.262
    link(pattern,level.inputs[0])
    tint=_node(tree,'ShaderNodeMixRGB',-335,-307,'保留原服装配色')
    tint.blend_type='MULTIPLY';tint.inputs[0].default_value=.829
    _links(tree,bs.inputs['Base Color'],tint.inputs[1])
    link(level.outputs[0],tint.inputs[2]);link(tint.outputs[0],bs.inputs['Base Color'])

def seam_sets(table,bind):
    """Get each split seam in the original mesh independently of the current pose."""
    panels={'牛仔裤','丝线衬衣','hand-stitched satchel','膝上百褶','叠襟','编织腰封'}
    # Leave eyes, hair, metal clasps, cuff embroidery and the extra expression
    # bank outside this group. Only duplicate panel vertices in *bind* space
    # can be sewn. The modifier further requires actual posed-space contact.
    for name in sorted(panels.intersection(table)):
        start,count=table[name]
        points=bind[start:start+count]
        _,inv,copies=np.unique(np.rint(points*1e6).astype('i4'),axis=0,
                               return_inverse=True,return_counts=True)
        yield name,start,inv.ravel(),np.flatnonzero(copies[inv.ravel()]>1)

def _close_panel_seams(ob,table,bind):
    """Sew UV-split garment panels before smooth subdivision without changing the rig."""
    selected=[]
    for _,start,_,points in seam_sets(table,bind):
        selected.extend((start+points).tolist())
    if not selected:return 0
    group=ob.vertex_groups.new(name='衣片接缝')
    group.add(selected,1.,'REPLACE')
    weld=ob.modifiers.new('缝合衣片','WELD')
    weld.mode='ALL';weld.merge_threshold=.000025
    weld.vertex_group=group.name
    ob['接缝控制点']=len(selected)
    return len(selected)

def fit(ob,info,bind):
    mesh=ob.data;table=info.get('sections',{})
    if '虹膜 0' not in table or '虹膜 1' not in table:return 0
    coords=np.zeros_like(bind,dtype='f4')
    best=np.full(len(bind),np.inf)
    for key in ('虹膜 0','虹膜 1'):
        start,n=table[key]
        section=bind[start:start+n,1:3].astype('f8')
        # Centred on the pupil; keep both eyes parallel to the authored gaze.
        centre=.5*(section.min(axis=0)+section.max(axis=0))
        radius=np.ptp(section,axis=0)*.19616
        if np.any(radius<.001):return 0
        # Blinking poses use a second copy of many source vertices.
        # Match both by position, so the open and expression banks agree.
        local=(bind[:,1:3]-centre)/radius
        dist=(local**2).sum(axis=1)
        use=dist<best
        coords[use,:2]=local[use];best[use]=dist[use]
    coords[best>16.]=0.
    def field(name,values):
        a=mesh.attributes.get(name) or mesh.attributes.new(name,'FLOAT_VECTOR','POINT')
        a.data.foreach_set('vector',np.ascontiguousarray(values,'f4').ravel())
    field('虹膜坐标',coords)
    field('衣料原位',bind@np.array([[.422,.319,.665],[.906,-.174,-.556],[.059,1.,.5]],'f4'))
    materials=list(mesh.materials)
    palette=[np.array(m.diffuse_color[:3]) for m in materials if m and '虹膜' in m.name and '虹膜 2' not in m.name]
    if not palette:return 0
    tone=np.mean(palette,axis=0)*np.array([.529,.538,.503])
    changed=0
    iris=None
    for index,original in enumerate(materials):
        if not original:continue
        name=original.name
        if any(t in name for t in ('瞳孔','虹膜')):
            if iris is None:
                iris=original.copy();iris.name='虹膜 · '+ob.name
                _eye(iris,tone)
            mesh.materials[index]=iris
        elif '巩膜' in name:
            mat=original.copy();mat.name='润泽 · '+name;mesh.materials[index]=mat
            bs=_bsdf(mat);bs.inputs['Roughness'].default_value=.226
            bs.inputs['Specular IOR Level'].default_value=.234
            bs.inputs['Subsurface Weight'].default_value=.065;bs.inputs['Subsurface Scale'].default_value=.00121
            bs.inputs['Base Color'].default_value=(*(.88*np.array(mat.diffuse_color[:3])),1)
        elif ('Tailor' in name and 'shirt' in name.lower()) or '旅人织物' in name or 'Saddle linen' in name:
            mat=original.copy();mat.name='近景 · '+name;mesh.materials[index]=mat
            _tailor(mat,'Saddle' in name)
        else:continue
        changed+=1
    _close_panel_seams(ob,table,bind)
    # Catmull-Clark smooths the faceted iris and eyelids at 4K. Keep
    # control points untouched so posing, material slots and hair roots remain editable.
    sub=ob.modifiers.new('近景柔化','SUBSURF')
    sub.render_levels=1;sub.levels=1;sub.boundary_smooth='PRESERVE_CORNERS'
    ob['近景服饰与眼睛']=changed
    mesh.update()
    return changed
