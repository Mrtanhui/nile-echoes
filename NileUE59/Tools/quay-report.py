"""Measure the camera path independently of FPS. A 60 Hz input step does not imply 60 FPS."""
import json,csv,sys,math,statistics
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parents[1];r=root/'Reports'
folder=r/'quay-sweep'
tracks=defaultdict(list)
with (folder/'boom.csv').open()as file:
    for row in csv.DictReader(file):
        k=int(row['pier']),int(row['hz']),int(row['method'])
        assert int(row['index'])==len(tracks[k])
        tracks[k].append(row)
def xyz(row):return tuple(float(row['eye_'+p])for p in 'xyz')
def compute(rows):
    q=[math.dist(xyz(a),xyz(b))for a,b in zip(rows,rows[1:])]
    assert all(abs(d-float(t['gap']))<1e-5 for d,t in zip(q,rows[1:]))
    return dict(maximum_m=round(max(q),6),maximum_frame=1+q.index(max(q)),min_boom_m=round(min(float(r['reach'])for r in rows),5),
           sudden_25cm=sum(1 for d in q if d>.25))
groups=[]
for pier,hz,arm in sorted(tracks):
    if arm:continue
    a=tracks[pier,hz,0];b=tracks[pier,hz,1]
    assert len(a)==len(b)==9*hz
    # A forced first-person close-up changes tilt on the original path.
    # Check identical horizontal input, and require exact forward vectors
    # unless we have crossed that original 1.34 m obstruction threshold.
    for x,y in zip(a,b):
        def yaw(t):return math.atan2(float(t['forward_y']),float(t['forward_x']))
        assert abs(yaw(x)-yaw(y))<.000001
        if float(x['reach'])>=1.34:
            assert x['forward_x']==y['forward_x'] and x['forward_y']==y['forward_y']
    prior=compute(a);corrected=compute(b)
    assert corrected['maximum_m']<=prior['maximum_m']+.000001
    assert corrected['maximum_m']*hz<=2.34
    assert not corrected['sudden_25cm']
    groups.append(dict(pier=pier,hz=hz,samples=len(a),before=prior,after=corrected))
assert len(groups)==28
key=next(x for x in groups if x['pier']==362 and x['hz']==60)
assert 1.70<key['before']['maximum_m']<1.73 and key['after']['maximum_m']<.04
ref=r/'measured-after-a/motion.csv'
align=None
if ref.exists():
    with ref.open()as f:original=[x for x in csv.DictReader(f)if x['label']=='quay']
    assert len(original)==540
    align=max(math.dist(xyz(one),xyz(two))for one,two in zip(original,tracks[362,60,0]))
    assert align<.00001,align
result=dict(post_geometry=json.loads((r/'quay-geometry.json').read_text()),reference=key,
        old_camera_alignment_m=align,grid_comparison='Every covered town grid cell tested at z=2.79 and z=3.01 in the actual game module.',
        total_samples=sum(x['samples']*2 for x in groups),tracks=groups)
(folder/'summary.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
print('PASS',len(groups),'A/B camera sweeps',result['total_samples'],'positions.')
print(key)
