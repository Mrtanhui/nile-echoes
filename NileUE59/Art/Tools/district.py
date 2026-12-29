"""Build a small, editable Blender prop library and export both eras' extra
geometry to the game's 24-byte vertex stream. The original arrays and IDs stay
as identical prefixes. No main map, collision, nav or animation data is touched.
"""
from pathlib import Path
import bpy, numpy as np
import hashlib, json, math, random
from math import sin,cos,pi,tau
from mathutils import Vector as V
A=Path(__file__).resolve().parents[1]
R=A.parents[1]/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources'
DST=A/'Runtime/District'
DST.mkdir(parents=True,exist_ok=True)
LIB=A/'Skydome/灯影与纸莎草 · 材质道具.blend'
rng=random.Random(782101)
u=rng.uniform
Z=V((0,0,1))
def radial(angle):return V((cos(angle),sin(angle),0.))
def tint(c,f):return [v*f for v in c]
def shade(name,c,r=.62,m=0.,e=0.,variance=.148):
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    mat.diffuse_color=(*c,1.)
    for k,v in [('Base Color',(*c,1.)),('Roughness',r),('Metallic',m),('Emission Color',(*c,1.)),('Emission Strength',e)]:
        bs.inputs[k].default_value=v
    mat['Nile surface']=[*tint(c,1.-variance),r,*tint(c,1.+variance),m,-1.,1.,float(16384 if e>0 else 0),0.,.4,e,.06,0.]
    return mat
class Part:
    def __init__(self,collection,name,kind=0):
        self.col=collection;self.name=name;self.kind=kind;self.ma=[];self.ids=[];self.points=[];self.faces=[]
    def face(self,ma,*points):
        idx=len(self.points)
        self.points.extend(points)
        self.faces.append(tuple(range(idx,idx+len(points))))
        if ma not in self.ma:self.ma.append(ma)
        self.ids.append(self.ma.index(ma))
    def rod(self,start,end,r1,r2,ma,sides=5):
        a=(end-start).normalized()
        q=a.cross(Z if abs(a.z)<.93 else V((0,1,0))).normalized()
        v=a.cross(q)
        def f(t):return q*cos(t*tau/sides)+v*sin(t*tau/sides)
        for k in range(sides):
            p=f(k);m=f(k+1)
            self.face(ma,start+p*r1,start+m*r1,end+m*r2,end+p*r2)
    def blade(self,p,tip,width,ma,bend=.38):
        a=tip-p
        side=a.normalized().cross(Z)
        if side.length<.1:side=V((.125,.68,.0))
        side.normalize()
        mid=p+.53*a+Z*width*bend
        self.face(ma,p,mid-side*width,tip,mid+side*width)
    def done(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.points,[],self.faces)
        for m in self.ma:me.materials.append(m)
        me.polygons.foreach_set('material_index',np.asarray(self.ids,'i4'))
        assert not me.validate(verbose=False)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        self.col.objects.link(ob)
        ob['Nile kind']=self.kind
        ob['Nile uid']=len(self.col.objects)
        ob['通行']='仅外观，无碰撞。'
        return ob

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
s=bpy.context.scene;s.name='灯影与纸莎草 • 游戏坐标'
s.render.engine='CYCLES';s.cycles.samples=64;s.cycles.use_denoising=True
s.view_settings.view_transform='AgX'
cols={}
for name,code in [('开罗','modern'),('古代西岸','old')]:
    col=bpy.data.collections.new('NE • '+name)
    s.collection.children.link(col)
    col['era']=code;cols[code]=col
    col.hide_render=code=='old'
    col.hide_viewport=code=='old'
def modern():
    col=cols['modern']
    wall=shade('青铜 • 压边',(.303,.137,.059),.376,.76)
    ink=shade('铸铁 • 花篮',(.072,.052,.041),.56,.67)
    amber=shade('风灯 • 玻璃',(.966,.433,.108),.23,.036,3.7,.043)
    gold=shade('黄铜 • 星纹',(.633,.412,.171),.29,.74)
    petals=[shade('苞片 • '+str(i),c,.59,0,.0,.12) for i,c in enumerate([(.522,.026,.111),(.804,.045,.223),(.563,.069,.288),(.951,.333,.375),(.964,.675,.438),(.923,.372,.139)])]
    leaf=[shade('嫩叶 • '+str(i),c,.721) for i,c in enumerate([(.034,.068,.013),(.052,.107,.018),(.124,.182,.036),(.23,.291,.053),(.078,.109,.021)])]
    bark=shade('枝条 • 木纹',(.108,.069,.033),.78)
    # Flank the studio while leaving the opening and its full lintel clear.
    g=Part(col,'照相馆 | 铜边花窗灯')
    for x in (365.69,370.349):
        p=V((x,-221.15,4.277))
        def q(a,b,c):return p+V((a,b,c))
        g.rod(q(0,.363,.131),q(0,.363,.51),.062,.05,ink,8)
        g.rod(q(0,.415,.46),q(0,-.011,.46),.021,.013,wall,7)
        g.rod(q(0,.35,.226),q(0,.07,.46),.019,.009,wall,6)
        for y,z,Y,Z_,ma in [
            (0.,.49,0.,.306,ink),(0.,.291,0.,.325,gold)]:
            g.rod(q(0,y,z),q(0,Y,Z_),.014,.013,ma)
        for r0,h0,r1,h1,ma in [(.014,-.244,.024,-.189,gold),(.024,-.189,.134,-.163,wall),
                (.134,-.163,.134,-.14,gold),(.111,-.14,.111,.135,amber),(.132,.134,.133,.151,gold),(.139,.151,.018,.306,wall),(.027,.294,.011,.34,gold)]:
            g.rod(p+Z*h0,p+Z*h1,r0,r1,ma,8)
        for j in range(8):
            d=radial(j*tau/8)
            g.rod(p+d*.116-Z*.147,p+d*.116+Z*.145,.009,.008,wall)
            c=p+radial((j+.5)*tau/8)*.112
            t=Z.cross(radial((j+.5)*tau/8))
            for h in (-.079,.079):
                centre=c+h*Z
                g.face(gold,centre-.043*Z,centre+t*.027,centre+.043*Z,centre-t*.027)
    g.done()
    db=json.loads((R/'Data/modern/world.json').read_text())
    # All plant locations are taken from the original planter transforms.
    # Petals are small, aligned folded bracts on connected woody stems.
    for group,ids in enumerate(((860,861),(845,846,847,850,851),(842,854,857,859,862))):
        g=Part(col,'商铺 | 九重葛和花苞 '+str(group+1),5)
        for ident in ids:
            row=db['objects'][ident];assert row['mesh'] in (407,410) and row['group']==-1
            o=V(row['x'][3::4])
            n=18 if ident in (860,861) else 9
            for j in range(n):
                d=radial(2.4*j+u(-.143,.143))
                root=o+d*.069+Z*.47
                tip=o+d*u(.27,.569)+Z*u(.872,1.302)
                g.rod(root,tip,.006,.003,bark,3)
                for side in (-1,1):
                    off=d.cross(Z)*side
                    arc=tip+off*u(.083,.147)+Z*u(-.053,.082)
                    g.rod(tip,arc,.003,.002,bark,3)
                    for m in range(3):
                        t=tip+(arc-tip)*(.244+.352*m)
                        tgt=t+d*u(.026,.112)+off*u(.03,.109)+Z*u(-.076,.082)
                        g.blade(t,tgt,u(.023,.046),rng.choice(leaf))
                    hue=0 if ident%2==0 else 1
                    for m in range(5):
                        r=radial(m*tau/5+2.4*j+group)
                        g.blade(arc,arc+r*u(.037,.064)+Z*u(.019,.079),u(.017,.031),petals[rng.choice((0,1,2,3,4) if hue==0 else (0,1,1,3,5))],.83)
                    g.rod(arc,arc+.051*Z,.006,.004,petals[4],3)
        g.done()
    # Only thicken existing broadleaf silhouettes high above pedestrian paths.
    for j,ident in enumerate((766,774)):
        row=db['objects'][ident];assert row['mesh']==403
        o=V(row['x'][3::4])
        g=Part(col,'商街 | 树冠投影 '+str(j+1),5)
        for k in range(17):
            d=radial(2.39996*k);q=d.cross(Z)
            root=o+Z*u(3.25,4.66)
            tip=o+d*u(2.01,3.13)+Z*u(4.177,6.023)
            edge=(root+tip)*.5+q*u(-.452,.452)+Z*.397
            g.rod(root,edge,.057,.034,bark,5)
            g.rod(edge,tip,.034,.009,bark,5)
            for b in range(5):
                a=tip+(edge-tip)*(.067+.17*b)
                end=a+q*u(-.49,.49)+d*u(.14,.67)+Z*u(-.47,.61)
                g.rod(a,end,.012,.003,bark,3)
                for x in range(13):
                    pt=end+(a-end)*(x/16.)
                    side=radial(2.39*x+2*k+.4*b)
                    g.blade(pt,pt+side*u(.108,.277)+Z*u(-.118,.168),u(.041,.091),rng.choice(leaf))
        g.done()

def old():
    col=cols['old']
    pigments=[shade('棕榈缆索 • '+str(i),c,.734) for i,c in enumerate([(.673,.464,.238),(.142,.084,.032),(.429,.255,.133),(.311,.073,.027),(.016,.135,.184)])]
    for j,(x,y,z) in enumerate(((360.842,-220.6,2.15),(342.875,-223.094,2.335))):
        # Top courses of the existing posts on meshes 78 and 77.
        g=Part(col,'渡口 | 双股绑缆 '+str(j+1))
        o=V((x,y,z))
        for turn in range(3):
            for m in range(2):
                def point(k):
                    a=k*tau/60
                    t=6*a+m*pi
                    return o+radial(a)*(.145+.0043*cos(t))+Z*(-.043*turn+.0051*sin(t))
                for k in range(60):
                    g.rod(point(k),point(k+1),.0068,.0068,pigments[[0,2,3,2,0,2][2*turn+m]],4)
        p=o+V((-.148,0.,-.041))
        for side in (-1,1):
            q=p+V((-.043,.055*side,-.134))
            g.rod(p,q,.008,.006,pigments[0],6)
            for b in range(3):g.rod(q-b*.027*Z,q-(b+1)*.027*Z,.012,.012,pigments[[2,4,3][b]],7)
            for h in range(7):
                g.rod(q-Z*.078,q+radial(h*tau/7)*.02-Z*u(.134,.176),.0045,.001,pigments[2],3)
        g.done()
    stalk=[shade('纸莎草 • '+str(i),c,.776) for i,c in enumerate([(.179,.21,.036),(.12,.149,.028),(.074,.13,.03),(.317,.331,.064),(.54,.413,.105),(.413,.318,.092)])]
    # Place sparse fans inside existing reed margins. Do not dress the boat,
    # its mooring point or any area used by the docking animation.
    patches=[[(348.,-228.),(351.6,-228.3),(353.77,-228.45)],[(369.,-228.5),(373.3,-228.3),(376.4,-228.25)],[(283.9,-65.77),(309.5,-65.7),(324.3,-65.64)],[(349.1,-66.35),(358.66,-65.47),(394.6,-65.35)]]
    for j,strip in enumerate(patches):
        g=Part(col,'浅滩 | 开花的纸莎草 '+str(j+1),5)
        for x,y in strip:
            for k in range(13):
                pt=V((x+u(-1.34,1.34),y+u(-.324,.324),-.18))
                d=radial(k*2.39996+u(-.58,.58))
                scale=u(.72,1.21)*(1.45 if j>=2 else 1.)
                end=pt+scale*(d*u(.12,.59)+Z*u(1.12,2.15))
                g.rod(pt,end,.018*scale,.006*scale,rng.choice(stalk[:3]),3)
                for m in range(4):
                    tangent=radial(1.5*m+k)
                    g.blade(pt,pt+tangent*u(.28,.62)+Z*u(.74,1.22)*scale,.027*scale,rng.choice(stalk[:4]),.67)
                for m in range(12):
                    tangent=radial(m*tau/12+.61*k)
                    r=u(.117,.228)*scale;z=u(.077,.198)*scale
                    top=end+tangent*(r*.47)+Z*z
                    tip=top+tangent*(r*.53)-Z*u(.023,.152)*scale
                    c=rng.choice(stalk)
                    width=tangent.cross(Z)*.009*scale
                    g.face(c,end-width*.38,end+width*.38,top+width,top-width)
                    g.face(c,top-width,top+width,tip)
        g.done()

modern();old()
# Keep a useful inspection camera and a neutral outdoor rig in the library.
cam=bpy.data.objects.new('相馆门口',bpy.data.cameras.new('相馆门口'));s.collection.objects.link(cam);s.camera=cam
cam.location=(365.275,-223.2,4.01);cam.rotation_euler=(V((365.985,-221.17,3.94))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.lens=37
sun=bpy.data.objects.new('方向光',bpy.data.lights.new('方向光','SUN'));s.collection.objects.link(sun)
sun.rotation_euler=(-V((.44,-.57,.68))).to_track_quat('-Z','Y').to_euler();sun.data.energy=3.
s.world=bpy.data.worlds.new('天空');s.world.color=(.21,.35,.49)
s.render.filepath='//灯影与纸莎草.png'
bpy.ops.wm.save_as_mainfile(filepath=str(LIB),compress=True,relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(LIB),load_ui=False,use_scripts=False)
report={}
for col in bpy.data.collections:
    era=col.get('era')
    if not era:continue
    src=R/f'Detail-{era}'
    item=json.loads(src.with_suffix('.json').read_text())
    mesh=bytearray(src.with_suffix('.raw').read_bytes())
    index=bytearray(src.with_suffix('.idx').read_bytes())
    first=len(mesh);end=len(index);initial=len(item['parts']);base=item['base']
    palette={}
    results=[]
    for ob in sorted(col.objects,key=lambda o:o['Nile uid']):
        me=ob.data;me.calc_loop_triangles()
        mats=[]
        for ma in me.materials:
            if ma.name not in palette:
                palette[ma.name]=base+len(item['materials'])
                item['materials'].append(list(ma['Nile surface']))
            mats.append(palette[ma.name])
        v=np.empty(len(me.vertices)*3,'f4');me.vertices.foreach_get('co',v)
        v=v.reshape(-1,3)
        tris=np.empty(len(me.loop_triangles)*3,'i4')
        me.loop_triangles.foreach_get('vertices',tris)
        m=np.empty(len(me.loop_triangles),'i4')
        me.loop_triangles.foreach_get('material_index',m)
        n=np.empty(len(me.loop_triangles)*3,'f4');me.loop_triangles.foreach_get('normal',n)
        n=n.reshape(-1,3)
        assert np.isfinite(v).all() and np.isfinite(n).all()
        assert np.all(np.linalg.norm(n,axis=1)>.96)
        kind=int(ob['Nile kind'])
        vt=np.zeros(len(tris),dtype='3f4,4u1,2f2,u2,u1,u1')
        vt['f0']=v[tris]
        vt['f1'][:,:3]=np.clip(np.rint((n.repeat(3,axis=0)+1)*127.5),0,255).astype('u1')
        vt['f1'][:,3]=243
        vt['f3']=np.take(mats,m).repeat(3)
        vt['f4']=128
        if kind==5:
            # Mask sway by world height; never animate anchors out of the ground.
            z=vt['f0'][:,2]
            strength=69 if era=='old' else 21
            vt['f5']=np.clip((z-z.min())/max(.1,float(np.ptp(z)))*strength,0,255).astype('u1')
        assert vt.dtype.itemsize==24
        ids=np.arange(len(tris),dtype='<u4')
        entry=dict(title=ob.name,kind=kind,begin=len(mesh)//24,count=len(vt),start=len(index)//4,length=len(ids),lo=v.min(0).tolist(),hi=v.max(0).tolist())
        item['parts'].append(entry)
        mesh.extend(vt.tobytes());index.extend(ids.tobytes())
        results.append(dict(name=ob.name,triangles=len(tris)//3,bounds=[entry['lo'],entry['hi']]))
    out=DST/f'Detail-{era}'
    out.with_suffix('.json').write_text(json.dumps(item,ensure_ascii=False,separators=(',',':')))
    out.with_suffix('.raw').write_bytes(mesh)
    out.with_suffix('.idx').write_bytes(index)
    added_tris=(len(index)-end)//12
    assert added_tris<30000 and len(results)<=10
    original=json.loads(src.with_suffix('.json').read_text())
    assert item['parts'][:initial]==original['parts']
    assert item['materials'][:len(original['materials'])]==original['materials']
    assert mesh[:first]==src.with_suffix('.raw').read_bytes() and index[:end]==src.with_suffix('.idx').read_bytes()
    assert len(index)%12==0 and len(mesh)%24==0
    report[era]=dict(original_batches=initial,added_batches=len(results),added_triangles=added_tris,source_prefix_verified=True,library=str(LIB.relative_to(A)),items=results,hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(DST.glob('Detail-'+era+'.*'))})
    print('DISTRICT',era,initial,len(results),added_tris,flush=True)
(A/'Checks/district.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
