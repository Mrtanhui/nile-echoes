"""Live camera. Fit the head and neck of nearby actors to the observer.
RenderScene performs mesh sampling, textile shading, lighting and Cycles setup.
Here, instance-local movement from the gameplay frame is applied in world space
to an independent mesh. Keep eyes open for posed photographs.
"""
import json, os, runpy, sys, time
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np

def smooth(x):
    y=np.clip(x,0.,1.)
    return y*y*(3.-2.*y)
def adjust(p,values):
    joint=np.asarray(values[0:3],'f8');gain=values[3]
    axis=np.asarray(values[4:6],'f8')
    q=p-joint
    weight=smooth((q[:,2]*gain+.103)/.146)*(1.-smooth((np.linalg.norm(q[:,:2],axis=1)*gain-.154)/.118))
    a=values[6]*weight;b=values[7]*weight
    f=q[:,:2]@axis
    x=f*np.cos(b)-q[:,2]*np.sin(b)
    v=q[:,:2]+(x-f)[:,None]*axis[None,:]
    out=np.column_stack((v[:,0]*np.cos(a)-v[:,1]*np.sin(a),
                         v[:,1]*np.cos(a)+v[:,0]*np.sin(a),
                         q[:,2]*np.cos(b)+f*np.sin(b)))
    return out+joint
def groom(env,people,turns):
    """Parent the real-time portrait guides to the deformed actor in Cycles."""
    cfg=env['cfg'];bpy=env['bpy']
    if not cfg.get('studio'):return
    data=Path(__file__).resolve().parents[1]/('Groom-modern.raw' if cfg['era'] else 'Groom-old.raw')
    if not data.is_file():return
    heads=np.fromfile(data,dtype='<u4',count=20).reshape(5,4)
    assert list(heads[0,:3])==[0x52494148,1,80]
    layout=np.dtype([('indices','<u4',3),('weights','<f2',2),('albedo','<f2',4),('normal','<f2',4),('curve','<f2',(6,4))])
    source=np.memmap(data,mode='r',offset=80,dtype=layout)
    assert len(source)==int(heads[0,3])
    for mid,begin,start,count in heads[1:]:
        for actor in people.get(int(mid),()):
            vertices=actor.data.vertices
            coords=np.empty(len(vertices)*3,dtype='f4')
            vertices.foreach_get('co',coords)
            records=source[int(start):int(start+count)]
            face=records['indices'].astype('i8')-int(begin)
            assert face.min()>=0 and face.max()<len(vertices)
            b=records['weights'].astype('f4')
            weight=np.column_stack((b,1.-b.sum(axis=1)))
            root=(coords.reshape((-1,3))[face]*weight[:,:,None]).sum(axis=1)
            location=np.asarray(actor.matrix_world)
            centre=location[:3,:3]@root.mean(axis=0)+location[:3,3]
            if np.linalg.norm(centre-np.asarray(cfg['eye']))>3.8:continue
            # Fit the close-up materials in the same bind space as the
            # attached guide hairs. Keep unrelated people on the cheaper material.
            from PortraitFinish import fit
            if actor.data.users>1:actor.data=actor.data.copy()
            meshinfo=env['meshes'][int(mid)]
            bind=env['verts'][int(begin):int(begin)+meshinfo['count']]['f0']
            count_materials=fit(actor,meshinfo,bind)
            print('NILE PORTRAIT',actor.name,count_materials,flush=True)
            curves=records['curve'].astype('f4')
            offsets=curves[:,:,:3]
            if actor.name in turns:
                # The mesh has already turned. Carry tangent vectors into
                # that same local frame once, without translating roots twice.
                gesture=turns[actor.name]
                forward=np.array(gesture[4:6])
                right=np.array([-forward[1],forward[0]])
                azimuth,elevation=gesture[6:8]
                basis=np.array([[*forward,0.],[*right,0.],[0.,0.,1.]])
                ca,sa=np.cos(azimuth),np.sin(azimuth)
                cb,sb=np.cos(elevation),np.sin(elevation)
                angular=np.array([[ca*cb,-sa,-ca*sb],[sa*cb,ca,-sa*sb],[sb,0.,cb]])
                world=location[:3,:3]
                change=np.linalg.inv(world)@basis.T@angular@basis@world
                offsets=offsets@change.T
            position=root[:,None,:]+offsets
            name='近景发丝 · '+actor.name
            strands=bpy.data.hair_curves.new(name)
            strands.add_curves([6]*int(count))
            strands.attributes['position'].data.foreach_set('vector',np.ascontiguousarray(position,'f4').ravel())
            radius=strands.attributes.get('radius') or strands.attributes.new('radius','FLOAT','POINT')
            # The live ribbon represents a small bundle at screen resolution.
            radius.data.foreach_set('value',np.ascontiguousarray(curves[:,:,3]*.336,'f4').ravel())
            paint=bpy.data.materials.new(name+' · 根部与梢部')
            if bpy.app.version < (5, 0, 0): paint.use_nodes=True
            nodes=paint.node_tree.nodes
            bsdf=nodes.get('Principled BSDF')
            if bsdf is None:bsdf=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
            tint=records['albedo'][:,:3].astype('f4').mean(axis=0)
            ramp=nodes.new('ShaderNodeValToRGB');ramp.location=(-400,245)
            for key,power in zip(ramp.color_ramp.elements,(.71,1.34)):key.color=(*tuple(tint*power),1.)
            info=nodes.new('ShaderNodeHairInfo');info.location=(-683,240)
            paint.node_tree.links.new(info.outputs['Intercept'],ramp.inputs[0])
            paint.node_tree.links.new(ramp.outputs['Color'],bsdf.inputs['Base Color'])
            bsdf.inputs['Roughness'].default_value=.547
            bsdf.inputs['Specular IOR Level'].default_value=.247
            strands.materials.append(paint)
            ob=bpy.data.objects.new(name,strands)
            env['sc'].collection.objects.link(ob);ob.parent=actor
            ob['曲线数量']=int(count)
            print('NILE GROOM',actor.name,int(count),flush=True)
def render():
    path=Path(__file__).resolve().parent/'RenderScene.py'
    env=runpy.run_path(str(path),run_name='scene')
    cfg=env['cfg'];sc=env['sc']
    t=env['assemble']()
    # One mesh may be shared by several people. Locate it by its full matrix
    # as well as the mesh index before making the expression instance-specific.
    people={}
    for ob in sc.objects:
        if 'meshIndex' in ob:
            people.setdefault(ob['meshIndex'],[]).append(ob)
    used=set();changed=0;turns={}
    for index,*values in cfg.get('gesture',[]):
        item=cfg['items'][index];mesh=int(item[0])
        mat=np.asarray(item[1:13],dtype='f8').reshape(3,4)
        near=[(np.max(np.abs(np.asarray(ob.matrix_world)[:3,:4]-mat)),ob.name,ob)
              for ob in people.get(mesh,[]) if ob.name not in used]
        if not near:continue
        err,_,ob=min(near)
        if err>.001:continue
        used.add(ob.name)
        turns[ob.name]=values
        ob.data=ob.data.copy()
        me=ob.data;raw=np.empty(len(me.vertices)*3,dtype='f4')
        me.vertices.foreach_get('co',raw)
        v=raw.reshape(-1,3)
        info=env['meshes'][mesh]
        if 'expression' in info and values[8]>.0:
            i,k,n=info['expression']
            v[i+k:i+n]+=values[8]*(v[i+n+k:i+2*n]-v[i+k:i+n])
        pos=v@mat[:,:3].T+mat[:,3]
        out=adjust(pos,values)
        verts=(out-mat[:,3])@np.linalg.inv(mat[:,:3].T)
        me.vertices.foreach_set('co',np.ascontiguousarray(verts,'f4').reshape(-1))
        me.update();ob['视线转角']=list(values[6:8])
        changed+=1
    print('LIVE ACTORS',changed,'/',len(cfg.get('gesture',[])),flush=True)
    groom(env,people,turns)
    if cfg.get('saveBlend',False):env['pack']()
    env['bpy'].ops.render.render(write_still=True)
    print('CYCLES OK',cfg['name'],sc.render.filepath,round(time.time()-t,2),'s',flush=True)
if __name__=='__main__':render()
