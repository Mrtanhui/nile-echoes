"""Inspect the fixed last quarter of the long exercise after a Mac sleep.
Do not select by observed performance. Always preserve every segment's
coverage and never report a full-suite FPS from a partial run.
"""
import csv,json,sys
from pathlib import Path
from collections import defaultdict
from evaluate import metrics,route_names

def scan(path):
    suite=json.loads((path/'quarters.json').read_text())
    n=len(suite['loops'])
    assert n==40 and suite['route_seconds']==15
    first=int(n*.75)*6;last=n*6
    owners={};bounds=defaultdict(list)
    with (path/'engine.csv').open()as f:
        for row in csv.DictReader(f):
            k=int(row['route']);age=float(row['local_s'])
            owners.setdefault(int(row['submitted']),(k,age))
            if first<=k<last and age>=1:bounds[k].append(age)
    indices=range(first,last)
    assert list(sorted(bounds))==list(indices)
    positive=defaultdict(dict);seen=defaultdict(list);zero=defaultdict(int)
    with (path/'present.csv').open()as f:
        for r in csv.DictReader(f):
            t=float(r['present_s']);sid=int(r['serial'])
            k,age=owners.get(sid,(-1,0))
            if k not in indices or age<1:continue
            if t<=0:zero[k]+=1;continue
            seen[k].append(age)
            positive[k][t]=dict(t=t,id=sid,w=int(r['scene_w']),gpu=float(r['scene_gpu_ms']),tri=int(r['triangles']),
                draw=int(r['draws']),size=r['display_w']+'×'+r['display_h'])
    coverage=[]
    groups=[]
    for k in indices:
        expected=max(bounds[k])-min(bounds[k])
        assert 13.4<expected<=14.1
        span=max(seen[k])-min(seen[k]) if seen[k]else 0.
        values=list(positive[k].values())
        complete=span>=.955*expected and len(values)>1 and len({item['id']for item in values})>1
        groups.append(values+[dict(t=0)]*zero[k])
        coverage.append(dict(segment=k+1,trial=round(expected,5),positive=round(span,5),timestamps=len(values),
                             zero=zero[k],complete=complete))
    result=dict(source=path.name,first_segment=first+1,method='CAMetalDrawable.presentedTime',
                measured_segments=sum(v['complete'] for v in coverage),coverage=coverage)
    # Insist on all 60 preselected trials to avoid extrapolating isolated fragments.
    if result['measured_segments']==len(coverage):
        _,labels=route_names(path)
        result['overall']=metrics(groups)
        result['scenes']=[dict(label=label,**metrics(groups[i::6]))for i,label in enumerate(labels)]
    (path/'last-quarter.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('Complete trials in last 15 minutes',result['measured_segments'],'of',len(coverage),
         {k:result.get('overall',{}).get(k)for k in ['samples','unique_fps','unique_p95','unique_p99','low1_per_s']})
    return result

if __name__=='__main__':
    scan(Path(sys.argv[1]))
