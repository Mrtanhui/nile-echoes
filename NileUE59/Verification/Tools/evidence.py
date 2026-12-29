"""Read-only validation of the independent UE package and the capture records."""
from pathlib import Path
import hashlib,struct
from allowed import D,read,dump,RES
R=D/'Records'
CONTENT=D/'WorkshopHost/Content/NileWorkshop'
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()
def latest(stage):
    path=D/(R/(stage+'.latest')).read_text().strip()
    doc=read(path)
    assert doc['success'] and doc['stage']==stage,doc.get('error',stage)
    return doc
def scene(e,verify,capture):
    source=read(R/(e+'.json'))
    geometry=read(R/'GeometryAudit.json')[e]
    placed=verify['maps'][e]
    live=capture['maps'][e]
    assert placed['meshes']==live['meshes']==len(source['chunks'])
    assert placed['triangles']==live['triangles']
    assert live['depth_changed']>=2 and len(live['depth_cm'])==2
    assert placed['preview_and_guard'] and placed['offset_restored']
    assert len(placed['presets'])==3 and len(live['captures'])==8
    assert source['snapshot_instances']==geometry['snapshot_items']
    assert source['revision']==read(RES/'Data'/e/'world.json')['workshop']['revision']
    proofs=live['captures'][:]
    if e=='old' and any(row['shot']=='old_0_king.png' for row in proofs):
        shots=latest('capture_sphinx')['maps']['old']
        assert shots['triangles']==placed['triangles']
        front=next(item for item in shots['captures'] if item['shot']=='old_0_front.png')
        assert sha(R/'Sphinx'/front['shot'])==sha(D/'Captures'/front['shot'])
        proofs=[front if item['shot']=='old_0_king.png' else item for item in proofs]
    assert abs(sum((x-y)**2 for x,y in zip(proofs[0]['eye_cm'],proofs[1]['eye_cm']))**.5-85.)<.0001
    assert placed['max_camera_error_cm']<.02 and placed['max_pivot_error_cm']<.02
    assert placed['glass_groups']==(71 if e=='modern' else 0)
    assert placed['paper_groups']==(29 if e=='modern' else 0)
    for cap in proofs:
        p=D/'Captures'/cap['shot']
        with p.open('rb') as f:
            h=f.read(33)
        assert h[:8]==b'\x89PNG\r\n\x1a\n'
        assert struct.unpack_from('>II',h,16)==(cap['width'],cap['height'])
        assert p.stat().st_size==cap['bytes']
        cap.update(sha256=sha(p))
    assert len({p['sha256'] for p in proofs})==len(proofs)
    return dict(source_objects=source['snapshot_instances'],blender_groups=source['added'],blender_triangles=geometry['new_triangles'],source_lod_counts=source['source_lods'],reopened=placed,free_camera_shift_cm=85,depth_points=live['depth_valid'],sample_grid=live['sample_grid'],depth_changes=live['depth_changed'],depth_cm=live['depth_cm'],renders=proofs)
def verify_all():
    verify=latest('verify')
    files=sorted(p for p in CONTENT.rglob('*') if p.is_file() and p.suffix in ('.uasset','.umap'))
    sizes=0;checks=[]
    counts={}
    for p in files:
        rel=p.relative_to(CONTENT);type_=rel.parts[0]
        counts[type_]=counts.get(type_,0)+1
        data=p.read_bytes()
        assert data[:4]==b'\xc1\x83*\x9e'
        assert b'/Script/NileWorkshopHost' not in data,rel
        checks.append(hashlib.sha256(data).hexdigest()+'  '+str(rel))
        sizes+=len(data)
    assert counts==dict(Maps=2,Materials=7,Textures=6,Meshes=737),counts
    (R/'NileWorkshop.sha256').write_text('\n'.join(checks)+'\n')
    layers=read(D.parent/'Art/Runtime/manifest.json')
    enhanced=D/'Intermediate/UE_detail.raw'
    if not enhanced.exists():enhanced=D.parent/'Game/Content/River/Data/detail.raw'
    assert layers['patched_sha256']==sha(enhanced)
    assert read(D/'WorkshopAllowed.json')==read(D.parent/'Game/Content/River/WorkshopAllowed.json')
    result=dict(engine=verify['engine'],bytes=sizes,native_packages=counts,enhanced_layers=len(layers['layers']),texture_layers=layers['layer_count'],offset_ids={k:len(v) for k,v in read(D/'WorkshopAllowed.json').items()})
    result['album']=latest('studio')['album']
    result['photo_triangles']=sum(v['triangles'] for v in read(R/'photos.json').values())
    result['glass_slots']=len(read(R/'glass.json'))
    for e in ('modern','old'):
        capture=latest('capture_'+e)
        assert capture['engine']==verify['engine']
        result[e]=scene(e,verify,capture)
    dump(R/'Evidence.json',result)
    print(result['engine'],sizes,counts,[(e,result[e]['depth_changes']) for e in ('modern','old')])
if __name__=='__main__':verify_all()
