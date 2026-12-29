"""Binary and source cross-check independent of the UE asset importer."""
from pathlib import Path
import json,struct,sys
from collections import Counter
import numpy as np
from allowed import D,RES,SHOTS,read,dump
from pack import PACK,CACHE,Snapshot
def reconstruct(w,rows,c):
    vertices=[];indices=[];total=0
    for src in c['instances']:
        v,f=w.geometry(rows[src])
        vertices.append(v);indices.append(f+total);total+=len(v)
    v=np.concatenate(vertices);idx=np.concatenate(indices).astype('<u4')
    v['p']-=np.asarray(c['pivot'])
    return v,idx

def audit(era):
    job=read(D/'Records'/(era+'.json'))
    source=read(SHOTS/(job['source']+'.json'))
    assert job['revision']==source['revision']
    assert len(source['items'])==job['snapshot_instances']
    assert sorted(x for c in job['chunks'] for x in c['instances'])==list(range(job['instances']))
    assert sorted(c['editable'] for c in job['chunks'] if c['editable']>=0)==read(D/'WorkshopAllowed.json')[era]
    vertices=faces=flipped=total=0; layers=set();peak=0.
    eps=0.;adds=0;w=None;rows=None
    for c in job['chunks']:
        f=CACHE/era/(c['asset']+'.nile')
        nv=c['vertices'];nt=c['triangles']
        if f.exists():
            with f.open('rb') as h:tag,nvs,nts,stride=struct.unpack('<4I',h.read(16))
            assert tag==0x344c494e and stride==PACK.itemsize
            assert nv==nvs and nt==nts and 16+stride*nv+12*nt==f.stat().st_size
            v=np.memmap(f,mode='r',dtype=PACK,offset=16,shape=(nv,))
            idx=np.memmap(f,mode='r',dtype='<u4',offset=16+stride*nv,shape=(nt,3))
        if not f.exists() or '--rebuild' in sys.argv:
            if w is None:
                w=Snapshot(era);rows={r.src:r for r in w.build_list()}
            generated,indices=reconstruct(w,rows,c)
            assert len(generated)==nv and len(indices)==nt,c['asset']
            if f.exists():
                assert np.array_equal(generated.view('u1'),v.view('u1')),c['asset']
                assert np.array_equal(indices,idx),c['asset']
            v=generated;idx=indices
        assert idx.max()<nv and (idx!=np.roll(idx,1,axis=1)).all()
        assert np.isfinite(v.view('f4').reshape(-1,19)[:,:18]).all()
        dn=np.sum(v['n']*v['n'],axis=1)
        dt=np.sum(v['t']*v['t'],axis=1)
        ortho=np.abs(np.sum(v['t']*v['n'],axis=1))
        eps=max(eps,float(ortho.max()))
        assert abs(v['s']).min()>.99
        assert dn.min()>.99 and dt.min()>.99,(c['asset'],dn.min(),dt.min())
        assert v['aux'][:,0].min()>=-1 and v['aux'][:,0].max()<=56.
        layers.update(np.unique(v['aux'][:,0]).astype(int).tolist())
        co=v['p'][idx[::37]];nm=v['n'][idx[::37]]
        # The source-to-UE reflection turns +cross into -cross at the UE side.
        area=np.cross(co[:,1]-co[:,0],co[:,2]-co[:,0]);a=np.linalg.norm(area,axis=1)
        sign=np.sum(area*nm.mean(1),axis=1)
        significant=a>.00001
        flipped+=int(np.count_nonzero((sign>0)&significant));total+=int(significant.sum())
        vertices+=nv;faces+=nt;peak=max(peak,float(abs(v['p']).max()))
        if c['group']=='Blender':adds+=nt
    assert len(layers)>26
    assert eps<.03,eps
    return dict(source=job['source'],snapshot_items=job['snapshot_instances'],new_groups=job['added'],new_triangles=adds,unique_meshes=len(job['chunks']),vertices=vertices,triangles=faces,legacy_texture_layers=sorted(x for x in layers if x>=0),maximum_tangent_error=eps,max_local_vertex_cm=peak,normal_sample_count=total,normal_sample_backface_fraction=round(flipped/max(total,1),5))
if __name__=='__main__':
    q={e:audit(e) for e in ('modern','old')}
    for era,d in q.items():print(era,d)
    target=D/'Records'/'GeometryAudit.json'
    if '--rebuild' in sys.argv and target.exists():
        assert read(target)==q
        dump(D/'Records'/'RebuildAudit.json',dict(source_matches_cached=True,meshes=sum(d['unique_meshes'] for d in q.values())))
    else:dump(target,q)
