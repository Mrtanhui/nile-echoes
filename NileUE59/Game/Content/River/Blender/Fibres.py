"""Native Cycles material nodes for dynamically posed, groomed animals."""
def equine(bs,clr,tag):
    tree=bs.id_data;n=tree.nodes.new;l=tree.links.new
    v=n('ShaderNodeAttribute');v.attribute_name='Tonal'
    vec=n('ShaderNodeTexCoord');ribs=n('ShaderNodeVectorMath');ribs.operation='MULTIPLY'
    ribs.inputs[1].default_value=(6.71,22.35,29.1) if tag==11 else (23.6,29.8,4.84)
    l(vec.outputs['Object'],ribs.inputs[0])
    coat=n('ShaderNodeTexNoise');coat.inputs['Scale'].default_value=5.2;coat.inputs['Detail'].default_value=2.99;coat.inputs['Distortion'].default_value=.14
    l(ribs.outputs[0],coat.inputs[0])
    g=n('ShaderNodeBump');g.inputs['Strength'].default_value=.213;g.inputs['Distance'].default_value=.000553
    l(coat.outputs[0],g.inputs['Height']);l(g.outputs['Normal'],bs.inputs['Normal'])
    scale=n('ShaderNodeMapRange');scale.inputs[3].default_value=.746;scale.inputs[4].default_value=1.219
    l(coat.outputs[0],scale.inputs[0])
    mul=n('ShaderNodeVectorMath');mul.operation='SCALE';l(v.outputs['Color'],mul.inputs[0]);l(scale.outputs[0],mul.inputs['Scale'])
    l(mul.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Sheen Weight'].default_value=.184 if tag==11 else .23
    bs.inputs['Sheen Roughness'].default_value=.51
    bs.inputs['Specular IOR Level'].default_value=.321 if tag==11 else .43
    bs.inputs['Coat Weight'].default_value=.074;bs.inputs['Coat Roughness'].default_value=.451
def colourize(mesh,verts,mats):
    import numpy as np
    a=np.array([m['v'] for m in mats],'f4')[verts['f3']]
    shade=verts['f4'].astype('f4')[:,None]/128
    white=verts['f5'].astype('f4')[:,None]/255
    nose=verts['f2'][:,0:1].astype('f4')
    base=(a[:,:3]*.558+a[:,4:7]*.442)
    tint=base*(1.-nose)+np.array((.037,.023,.022))*nose
    rgb=tint*shade*(1.-white)+np.array((.723,.666,.549))*(.818+.169*shade)*white
    field=mesh.color_attributes.new(name='Tonal',domain='POINT',type='FLOAT_COLOR')
    field.data.foreach_set('color',np.column_stack((rgb,np.ones(len(rgb)))).astype('f4').ravel())
def shoreline(bs,matId):
    """One continuous sand mixture at the join between quay and carriage road.
    The larger satellite texture still governs the more distant plateau."""
    tree=bs.id_data;node=tree.nodes.new;link=tree.links.new
    pos=node('ShaderNodeNewGeometry').outputs['Position']
    def scalar(op,a,b):
        m=node('ShaderNodeMath');m.operation=op
        for j,s in enumerate((a,b)):
            if isinstance(s,(float,int)):m.inputs[j].default_value=s
            else:link(s,m.inputs[j])
        return m.outputs[0]
    def blend(a,b,t):
        m=node('ShaderNodeMixRGB')
        for j,v in enumerate([t,a,b]):
            if isinstance(v,(float,int,tuple)):m.inputs[j].default_value=v
            else:link(v,m.inputs[j])
        return m.outputs[0]
    def noise(scale,detail,r=.631):
        n=node('ShaderNodeTexNoise');n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=r;n.inputs['Distortion'].default_value=.183;link(pos,n.inputs[0])
        return n.outputs[0]
    q=node('ShaderNodeVectorMath');q.operation='SUBTRACT';link(pos,q.inputs[0]);q.inputs[1].default_value=(251.8,-236.725,1.74)
    d=node('ShaderNodeVectorMath');d.operation='MULTIPLY';link(q.outputs[0],d.inputs[0]);d.inputs[1].default_value=(.0263,.042,.27)
    z=node('ShaderNodeVectorMath');z.operation='LENGTH';link(d.outputs[0],z.inputs[0])
    r=node('ShaderNodeMapRange');r.interpolation_type='SMOOTHSTEP';r.inputs['From Min'].default_value=.374;r.inputs['From Max'].default_value=1.;r.inputs['To Min'].default_value=1.;r.inputs['To Max'].default_value=0.
    link(z.outputs['Value'],r.inputs[0])
    tw=noise(.81,5.429);grit=noise(22,4.31,.735);dust=noise(328,3.68)
    comp=blend(blend(tw,grit,.527),dust,.497)
    ramp=node('ShaderNodeValToRGB');link(comp,ramp.inputs[0]);ramp.color_ramp.elements[0].position=.31;ramp.color_ramp.elements[1].position=.702
    ramp.color_ramp.elements[0].color=(.283,.181,.099,1)
    ramp.color_ramp.elements[1].color=(.879,.668,.401,1)
    val=ramp.outputs[0]
    if matId==346:val=blend(val,(.169,.097,.039,1),.061)
    base=bs.inputs['Base Color'];surf=base.links[0].from_socket if base.links else tuple(base.default_value)
    link(blend(surf,val,r.outputs[0]),base)
    g=node('ShaderNodeBump');g.inputs['Strength'].default_value=.48;g.inputs['Distance'].default_value=.008
    link(blend(grit,dust,.741),g.inputs['Height']);link(g.outputs[0],bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value=.819

