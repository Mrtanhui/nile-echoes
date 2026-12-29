"""Read the pose bank. Audit duplicated garment vertices considered for Cycles welding.

This test does not alter the source data. Blender's modifier acts only on the
close-up copy. Check for degenerate triangles and non-manifold edges before
and after applying the same equivalence classes to the original mesh.
"""
import numpy as np
from pathlib import Path
import json,sys
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'Bridge/Blender'))
from PortraitFinish import seam_sets
def edge_stats(f):
    e=np.concatenate([f[:,(0,1)],f[:,(1,2)],f[:,(2,0)]])
    q,d=np.unique(np.sort(e,axis=1),axis=0,return_counts=True)
    assert not np.any(q[:,0]==q[:,1])
    assert d.max()<=2
    return int((d==1).sum())
def check(era):
    p=base/'Game/Content/River/Data'/era
    model=json.loads((p/'world.json').read_text())
    verts=np.memmap(p/'world.raw',mode='r',dtype='3f4,4u1,2f2,u2,u1,u1')['f0']
    motion=np.memmap(p/'motion.raw',mode='r',dtype='3f2,2u1')['f0']
    tris=np.memmap(p/'faces.raw',mode='r',dtype='u4')
    tests=[]
    for mid,m in enumerate(model['meshes']):
        if not ('虹膜 0' in m.get('sections',{}) and 'cast' in m):continue
        b=m['begin'];start=m['pose'];n=m['count'];frames=m['ns']
        bind=verts[b:b+n];q=motion[start:start+frames*n].reshape(frames,n,3)
        a,c=m['ranges'][0]
        f=tris[a:a+c].reshape(-1,3).astype('i4')
        panels={}
        for name,i,inv,selected in seam_sets(m['sections'],bind):
            if not selected.size:continue
            rep=np.unique(inv,return_index=True)[1]
            left=q[:,i+selected]
            right=q[:,i+rep[inv[selected]]]
            # Exact correspondence at every key ensures interpolation agrees.
            assert np.isfinite(left).all() and np.array_equal(left,right)
            original=f[((f>=i)&(f<i+len(inv))).all(axis=1)]-i
            stitched=inv[original]
            before=edge_stats(original);after=edge_stats(stitched)
            assert after<before
            panels[name]=dict(candidates=int(selected.size),merged=int(len(inv)-len(rep)),faces=len(original),
                              open_edges_before=before,open_edges_after=after,key_pairs=int((len(inv)-len(rep))*frames))
        if era=='modern':assert panels['丝线衬衣']['open_edges_after']<=140
        tests.append(dict(mesh=mid,role=m['name'],frames=frames,panels=panels))
    assert len(tests)==4
    return tests
data={era:check(era) for era in ('modern','old')}
entries=[panel for era in data.values()for user in era for panel in user['panels'].values()]
summary={k:sum(p[k]for p in entries)for k in entries[0]}
(base/'Reports/panel-check.json').write_text(json.dumps(dict(summary=summary,garments=data),ensure_ascii=False,indent=2))
print('PASS',summary)
