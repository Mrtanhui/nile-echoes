"""Audit game-facing material, prop and sky outputs, including rendered game copies."""
from pathlib import Path
import hashlib, json, struct, zlib, argparse
import numpy as np
A=Path(__file__).resolve().parents[1]
SRC=A.parents[1]/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources'
RT=A/'Runtime'
args=argparse.ArgumentParser()
args.add_argument('--game',type=Path)
opt=args.parse_args()
def hashfile(p):
    digest=hashlib.sha256()
    with p.open('rb') as f:
        for data in iter(lambda:f.read(4194304),b''):digest.update(data)
    return digest.hexdigest()
def png(p):
    result=bytearray()
    with p.open('rb') as src:
        assert src.read(8)==b'\x89PNG\r\n\x1a\n'
        while True:
            count,tag=struct.unpack('>I4s',src.read(8))
            d=src.read(count)
            assert zlib.crc32(tag+d)==struct.unpack('>I',src.read(4))[0]
            if tag==b'IHDR':assert struct.unpack('>2I5B',d)==(1024,1024,8,2,0,0,0)
            if tag==b'IDAT':result.extend(d)
            if tag==b'IEND':break
    a=np.frombuffer(zlib.decompress(result),'u1').reshape(1024,-1)
    assert np.all(a[:,0]==0)
    return a[:,1:].reshape(1024,1024,3)
manifest=json.loads((RT/'manifest.json').read_text())
assert hashfile(SRC/'Data/detail.raw')==manifest['source_sha256']
report={'source_verified':True,'patched_sha256':manifest['patched_sha256'],'assets':{}}
maps=np.memmap(SRC/'Data/detail.raw','u1','r').reshape(57,1024,1024,4)
for row in manifest['layers']:
    p=RT/row['file']
    assert hashfile(p)==row['sha256']
    raw=np.fromfile(p,'u1').reshape(1024,1024,4)
    k=row['index']
    assert np.array_equal(maps[k,:,:,3],raw[:,:,3])
    n=png(A/'PBR'/(p.stem+'_Normal.png'))
    orm=png(A/'PBR'/(p.stem+'_ORM.png'))
    assert np.array_equal(n[:,:,:2],raw[:,:,:2])
    assert np.array_equal(orm[:,:,0],raw[:,:,3])
    assert np.array_equal(orm[:,:,1],raw[:,:,2])
    assert not np.any(orm[:,:,2])
    length=np.linalg.norm(n.astype('f4')/127.5-1.,axis=2)
    assert np.max(np.abs(length-1.))<.0041
report['pbr_pairs']=len(manifest['layers'])
report['ao_unchanged']=True
if opt.game:
    # The full build appends the car plate after the 57 original surface layers.
    # Authenticate both sections independently and reject any other changes.
    game_data=opt.game/'Data'
    layers=json.loads((game_data/'atlas.json').read_text())['layers']
    original=json.loads((SRC/'Data/atlas.json').read_text())['layers']
    assert len(original)==57
    assert layers in (original,original+['Nile Echoes · Two stars · enamel'])
    report['atlas_layer_count']=len(layers)
    report['original_57_sha256']={}
    if len(layers)==58:
        plate=json.loads((A.parent/'Reports/paint.json').read_text())
        assert plate['layer_count']==len(layers)
        report['car_plate_sha256']={}
    for area,expected in [('detail.raw',manifest['patched_sha256']),('paint.raw',hashfile(SRC/'Data/paint.raw'))]:
        path=game_data/area
        assert path.stat().st_size==len(layers)*4194304
        prefix=hashlib.sha256()
        with path.open('rb') as stream:
            for _ in original:
                block=stream.read(4194304)
                assert len(block)==4194304
                prefix.update(block)
            assert prefix.hexdigest()==expected
            report['original_57_sha256'][area]=prefix.hexdigest()
            if len(layers)==58:
                assert plate[area]['sha256_of_first_57']==expected
                last=stream.read(4194304)
                assert len(last)==4194304
                assert hashlib.sha256(last).hexdigest()==plate[area]['plate_sha256']
                report['car_plate_sha256'][area]=hashlib.sha256(last).hexdigest()
                prefix.update(last)
            assert not stream.read(1)
        report['assets']['Data/'+area]=prefix.hexdigest()
    report['base_color_unchanged']=True
    assert hashfile(opt.game/'Blender/NileSurface.py')==hashfile(RT/'NileSurface.py')
    report['photo_material_loader_matches']=True
for row in json.loads((A/'Checks/skydome.json').read_text()):
    p=RT/'Sky'/f"West{row['stage']}.rgba16f"
    digest=hashfile(p)
    assert p.stat().st_size==4096*1024*8 and digest==row['raw_sha256']
    data=np.fromfile(p,'<f2').reshape(1024,4096,4)
    assert np.all(np.isfinite(data)) and np.min(data)>=0
    assert np.all(data[:,:,3]==1)
    if opt.game:assert hashfile(opt.game/'Sky'/p.name)==digest
    report['assets']['Sky/'+p.name]=digest
report['district']={}
for era,proof in json.loads((A/'Checks/district.json').read_text()).items():
    for stem,h in proof['hashes'].items():
        assert hashfile(RT/'District'/stem)==h
        if opt.game:assert hashfile(opt.game/stem)==h
        report['assets'][stem]=h
    stem=f'Detail-{era}'
    p=RT/'District'/stem
    meta=json.load(p.with_suffix('.json').open())
    src=json.load((SRC/(stem+'.json')).open())
    n=len(src['parts']);m=len(src['materials'])
    assert meta['parts'][:n]==src['parts']
    assert meta['materials'][:m]==src['materials']
    for suffix in ('.raw','.idx'):
        old=(SRC/(stem+suffix)).read_bytes()
        assert p.with_suffix(suffix).read_bytes().startswith(old)
    vs=np.fromfile(p.with_suffix('.raw'),dtype='3f4,4u1,2f2,u2,u1,u1')
    ix=np.fromfile(p.with_suffix('.idx'),dtype='<u4')
    mats=np.array(meta['materials'])
    assert mats.shape[1]==16 and np.isfinite(mats).all()
    assert np.isfinite(vs['f0']).all() and np.isfinite(vs['f2']).all()
    assert np.all((vs['f3']>=meta['base'])&(vs['f3']<meta['base']+mats.shape[0]))
    count=0
    min_alignment=1.
    wind=[]
    for i,k in enumerate(meta['parts']):
        tri=ix[k['start']:k['start']+k['length']].reshape(-1,3)
        assert len(tri)*3==k['length'] and tri.max()<k['count']
        v=vs['f0'][k['begin']:k['begin']+k['count']]
        assert len(v)==k['count']
        assert np.allclose(v.min(0),k['lo'],atol=.001) and np.allclose(v.max(0),k['hi'],atol=.001)
        if i>=n:
            e0=v[tri[:,1]]-v[tri[:,0]]
            e1=v[tri[:,2]]-v[tri[:,0]]
            g=np.cross(e0,e1)
            length=np.linalg.norm(g,axis=1)
            assert np.min(length)>1e-8
            geometry=g/length[:,None]
            local=vs[k['begin']:k['begin']+k['count']]
            normal=local['f1'][tri][:,:,:3]
            normal=normal.astype('f4')/127.5-1.
            unit=normal/np.linalg.norm(normal,axis=2)[:,:,None]
            match=float(np.min(np.sum(geometry[:,None,:]*unit,axis=2)))
            min_alignment=min(min_alignment,match)
            assert match>.9997,(k['title'],match)
            lo=int(local['f5'].min());hi=int(local['f5'].max())
            if k['kind']==5:
                assert lo==0 and hi<=69 and hi>0
                wind.append(k['title'])
            else:assert lo==hi==0
            count+=len(tri)
    assert count==proof['added_triangles']
    report['district'][era]={'prior':n,'batches':len(meta['parts']),'added_triangles':count,'prefix_intact':True,'degenerate_new_faces':0,'minimum_normal_alignment':min_alignment,'wind_masks':wind}
report['compared_to_copy']=str(opt.game.resolve()) if opt.game else None
out=A/'Checks'/('copy-assets.json' if opt.game else 'assets.json')
out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(report['pbr_pairs'],report['district'],report['compared_to_copy'])
