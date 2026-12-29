"""Add a readable embossed hero vehicle plate in the working copy only.

The original first 57 albedo layers and the art team's 57 normal/roughness
layers are verified independently. The new layer uses the original bolts,
moulding, baked AO, and all three LODs of the actual car mesh.
"""
from pathlib import Path
import hashlib,json,os,tempfile,shutil,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT.parent/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources/Data'
DST=ROOT/'Game/Content/River/Data'
sys.path.insert(0,str(ROOT/'Art/Runtime'))
from patch_detail import patch
original=json.loads((BASE/'atlas.json').read_text())
N=len(original['layers'])
assert N==57 and original['res']==1024
one=1024*1024*4
files=['detail.raw','paint.raw','modern/world.json','modern/world.raw','atlas.json']
assert all(not (BASE/f).samefile(DST/f) and (DST/f).resolve().is_relative_to(DST.resolve()) for f in files)
def atomic_json(path,d):
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as out:
        json.dump(d,out,ensure_ascii=False)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name,path)
def run():
    raw=(ROOT/'Build/paint58.rgba').read_bytes()
    assert len(raw)==one
    material='Nile Echoes · Two stars · enamel'
    atlas=json.loads((DST/'atlas.json').read_text())
    assert atlas['layers']==original['layers'] or atlas['layers']==original['layers']+[material]
    meta=json.loads((DST/'modern/world.json').read_text())
    car=meta['meshes'][meta['objects'][2560]['mesh']]
    assert meta['objects'][2560]['name']=='VA_car_body' and car['count']==102679
    # 1 mm wide rolled edge to catch the sun. Keep a neutral normal on blank enamel.
    rgb=np.frombuffer(raw,dtype=np.uint8).reshape(1024,1024,4)
    gray=rgb[:,:,:3].astype('f4').mean(axis=2)/255
    h=np.where(np.arange(1024)[:,None]>510,1-gray,gray)
    for _ in range(3):
        h=(h*4+sum(np.roll(h,s,axis=a) for s in (-1,1) for a in (0,1)))/8
    dy,dx=np.gradient(h)
    response=np.empty_like(rgb)
    response[:,:,0]=np.clip(128+dx*121,0,255)
    response[:,:,1]=np.clip(128+dy*121,0,255)
    response[:,:,2]=np.clip(110-h*27,0,255)
    response[:,:,3]=255
    oldsig=json.loads((ROOT/'Art/Runtime/manifest.json').read_text())
    with tempfile.TemporaryDirectory(prefix='plate-',dir=ROOT/'Build') as stage:
        fresh=Path(stage)
        patch(BASE/'detail.raw',fresh/'detail.raw')
        shutil.copyfile(BASE/'paint.raw',fresh/'paint.raw')
        report={}
        for key,payload in [('detail.raw',response.tobytes()),('paint.raw',raw)]:
            def prefix(path):
                digest=hashlib.sha256()
                with path.open('rb') as f:
                    for i in range(N):digest.update(f.read(one))
                return digest.hexdigest()
            checksum=prefix(fresh/key)
            allowed={checksum}
            if key=='detail.raw':allowed.add(oldsig['source_sha256'])
            assert prefix(DST/key) in allowed and (DST/key).stat().st_size in [one*N,one*(N+1)]
            with (fresh/key).open('ab') as out:out.write(payload)
            report[key]=dict(original_layers=N,sha256_of_first_57=checksum,plate_sha256=hashlib.sha256(payload).hexdigest())
        assert report['detail.raw']['sha256_of_first_57']==oldsig['patched_sha256']
        for key in ['detail.raw','paint.raw']:os.replace(fresh/key,DST/key)
    # Split front and rear projections without adding a draw or more vertices.
    vertices=np.memmap(DST/'modern/world.raw',mode='r+',dtype='3f4,4u1,2f2,u2,u1,u1')
    v=vertices[car['begin']:car['begin']+car['count']]
    for mat,name,back,front,center,n in [(529,'Two Stars · enamel',.591295,.419576,252,160),(530,'Two Stars · blue band',.678295,.506576,772,96)]:
        sel=v['f3']==mat
        assert int(sel.sum())==n
        xyz=v['f0'][sel];x,y,z=xyz.T
        origin=np.where(x<0,back,front)
        midpoint=.044 if mat==529 else .0155
        chart=np.stack((512+np.sign(x)*y*2080,1024-center-(z-origin-midpoint)*2080),axis=1)/1024
        assert chart.min()>0 and chart.max()<1
        v['f2'][sel]=chart
        m=meta['materials'][mat];m['name']=name;values=m['v']
        values[:3]=values[4:7]=[1.0,1.0,1.0]
        values[8]=float(N);values[10]=1.;values[12]=.61;values[14]=.011
    vertices.flush()
    atlas['layers']=original['layers']+[material]
    atomic_json(DST/'atlas.json',atlas);atomic_json(DST/'modern/world.json',meta)
    report.update(layer_count=N+1,hero_car_vertices=256,extra_draws=0)
    atomic_json(ROOT/'Reports/paint.json',report)
    print('Verified original 57 layers and applied plate to 256 vertices with no additional draw.')
if __name__=='__main__':run()
