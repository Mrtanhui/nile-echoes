"""Fine aeolian relief and abrasion. Distances and banding are in world metres."""
def sediments(n,l,bs,full,wheel):
    geo=n('ShaderNodeNewGeometry');where=geo.outputs['Position']
    parts=n('ShaderNodeSeparateXYZ');l(where,parts.inputs[0])
    dry=n('ShaderNodeMapRange');l(parts.outputs['Y'],dry.inputs[0])
    dry.inputs['From Min'].default_value=-429.;dry.inputs['From Max'].default_value=-337.
    dry.clamp=True
    rotate=n('ShaderNodeVectorRotate');rotate.rotation_type='Z_AXIS';rotate.inputs['Angle'].default_value=.512
    l(where,rotate.inputs['Vector']);coord=rotate.outputs[0]
    dye=n('ShaderNodeMixRGB')
    dye.inputs[1].default_value=(.911,.611,.447,1.) if full else (.851,.575,.434,1.)
    dye.inputs[2].default_value=(1.025,.958,.923,1.) if full else (.902,.841,.79,1.)
    l(dry.outputs[0],dye.inputs[0])
    def noise(scale,detail,co=coord,twist=.0):
        w=n('ShaderNodeTexNoise');w.inputs['Scale'].default_value=scale
        w.inputs['Detail'].default_value=detail;w.inputs['Roughness'].default_value=.628
        w.inputs['Distortion'].default_value=twist;l(co,w.inputs[0])
        return w.outputs[0]
    def add(a,b,t):
        q=n('ShaderNodeMixRGB');q.inputs[0].default_value=t;l(a,q.inputs[1]);l(b,q.inputs[2]);return q.outputs[0]
    def times(a,b,t=1.):
        q=n('ShaderNodeMixRGB');q.inputs[0].default_value=t;q.blend_type='MULTIPLY'
        l(a,q.inputs[1]);l(b,q.inputs[2]);return q.outputs[0]
    def remap(v,x0,x1,lhs,rhs):
        q=n('ShaderNodeValToRGB');a,b=q.color_ramp.elements
        a.position=x0;b.position=x1;a.color=(*lhs,1.);b.color=(*rhs,1.)
        l(v,q.inputs[0]);return q.outputs[0]
    src=bs.inputs['Base Color'].links[0].from_socket
    tone=times(src,dye.outputs[0])
    macro=noise(.376,4.17,twist=.365);dust=noise(77.62,3.23);grain=noise(9.814,3.29,twist=.143)
    if full:
        # Preserve the large valley forms on the original terrain but break
        # up the broad aerial texture on the ground to keep the granularity.
        background=times(remap(noise(.071,4.47),.18,.796,(.322,.188,.087),(.547,.393,.219)),dye.outputs[0])
        tone=add(tone,background,.594)
        node=n('ShaderNodeTexWave');node.wave_type='BANDS';node.bands_direction='Y'
        node.inputs['Scale'].default_value=.917;node.inputs['Distortion'].default_value=6.628
        node.inputs['Detail'].default_value=3.559;node.inputs['Detail Scale'].default_value=.736
        l(coord,node.inputs[0]);dunes=node.outputs['Fac']
        texture=add(add(add(grain,macro,.435),dust,.22),dunes,.167)
        altitude=add(add(dunes,macro,.419),dust,.286)
        rise=.036
    else:
        abrasion=add(macro,noise(1.976,2.41,twist=.247),.472)
        texture=add(add(dust,grain,.48),abrasion,.632)
        altitude=add(add(grain,abrasion,.51),dust,.383)
        if wheel:
            lane=remap(texture,.228,.71,(.56,.48,.43),(.992,.949,.91))
            tone=times(tone,lane)
        rise=.019
    rough=remap(texture,.294,.688,(.643,.574,.537),(1.227,1.307,1.39))
    l(times(tone,rough),bs.inputs['Base Color'])
    bm=n('ShaderNodeBump');bm.inputs['Strength'].default_value=.613
    bm.inputs['Distance'].default_value=rise
    if bs.inputs['Normal'].links and not full:l(bs.inputs['Normal'].links[0].from_socket,bm.inputs['Normal'])
    l(altitude,bm.inputs['Height']);l(bm.outputs[0],bs.inputs['Normal'])

