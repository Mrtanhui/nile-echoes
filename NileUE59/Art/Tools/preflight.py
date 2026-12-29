"""Confirm source files and independent PNG previews before GPU rendering."""
from pathlib import Path
import json,hashlib,struct,datetime
A=Path(__file__).resolve().parents[1]
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
e={}
for k in ['street','river','hero','night']:
    label='seams' if k=='hero' else 'proof'
    b,v,r=[json.loads((A/'Checks'/f'{k}-{name}.json').read_text()) for name in ['build','verify',label]]
    shot=A/'Studies'/r['frame']
    original=Path(b['changes']['source'])
    new=A/'Scenes'/original.name
    assert 'Blender-写实试渲' in original.parts and original.suffix=='.blend'
    assert new.is_file() and original.is_file() and original.resolve()!=new.resolve()
    assert digest(new)==v['scene_sha256']==b['scene_sha256']
    assert r['sha256']==digest(shot)
    assert v['camera']==r['camera'] and v['direction']==r['direction']
    assert not v['missing'] and not v['linked_libraries'] and len(v['verified_layers'])>5
    assert max(v['errors'])<.00003
    with shot.open('rb') as f:
        assert list(struct.unpack('>2I',f.read(24)[16:24]))==r['render_size']
    e[k]=dict(original=str(original),original_hash=digest(original),scene=str(new.relative_to(A)),scene_hash=v['scene_sha256'],preview=str(shot.relative_to(A)),preview_hash=r['sha256'],size=r['render_size'],packed_images=v['packed'],layers=v['verified_layers'],camera_error=v['errors'])
    print(k,new.name,shot.name,v['packed'],flush=True)
(A/'Checks/preflight.json').write_text(json.dumps({'time':datetime.datetime.now(datetime.timezone.utc).isoformat(),'shots':e},ensure_ascii=False,indent=2)+'\n')
