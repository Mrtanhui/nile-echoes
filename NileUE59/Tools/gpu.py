#!/usr/bin/env python3
"""Metrics for unique native scene GPU completions. A GPU end is not a display timestamp."""
from pathlib import Path
import csv,sys,json,statistics
from collections import defaultdict
from evaluate import metrics, route_names, quantile
def read(path):
    with path.open() as f:return list(csv.DictReader(f))
def evaluate(folder,quiet=False):
    names,labels=route_names(folder)
    trace=read(folder/'metal.csv');engine=read(folder/'engine.csv')
    scenes={};groups=defaultdict(list);attempted=defaultdict(list)
    for item in engine:
        if int(item['route'])<0 or float(item['local_s'])<1:continue
        k=int(item['route'])
        attempted[k].append(item)
    for item in engine:scenes.setdefault(int(item['submitted']),item)
    assert len(scenes)>=len(trace)
    for rec in trace:
        i=int(rec['serial']);x=scenes[i];k=int(x['route'])
        if k<0 or float(x['local_s'])<1:continue
        start,end=float(rec['gpu_start_s']),float(rec['gpu_end_s'])
        assert end>=start>0
        groups[k].append(dict(t=end,id=i,w=int(x['scene_w']),gpu=(end-start)*1000,tri=int(x['triangles']),draw=int(x['draws']),size=x['out_w']+'×'+x['out_h']))
    assert groups and len(groups)%6==0 and sorted(groups)==list(range(len(groups)))
    def combined(keys):
        result=metrics([groups[j] for j in keys])
        allframes=[x for j in keys for x in attempted[j]]
        result.update(engine_attempts=len(allframes),skipped=len(allframes)-result['samples'],
            engine_p95=round(quantile([float(x['engine_ms']) for x in allframes],.95),3),
            gpu_mean=round(statistics.mean(x['gpu'] for j in keys for x in groups[j]),3))
        return result
    overall=combined(range(len(groups)))
    result=dict(source=folder.name,method='MTLCommandBuffer.GPUEndTime, scene + HUD, before UE finish pass',overall=overall,
        scenes=[dict(name=names[k],label=labels[k],**combined([i for i in groups if i%6==k])) for k in range(6)],
        loops=[combined(range(j,j+6)) for j in range(0,len(groups),6)],segments=[dict(index=j,**combined([j])) for j in sorted(groups)])
    (folder/'gpu-summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    if not quiet:
        print(folder.name,'* scene completions only *')
        for x in [*result['scenes'],dict(name='TOTAL',**overall)]:
            print(f"{x['name']:<9} {x['fps']:6.2f}/s interval p95 {x['p95']:5.2f} p99 {x['p99']:5.2f}ms GPU {x['gpu_p50']:5.2f}/{x['gpu_p95']:5.2f}ms {x['width'][0]}..{x['width'][1]} {x['full']:5.1f}% skip {x['skipped']}")
    return result
if __name__=='__main__':
    for item in sys.argv[1:]:evaluate(Path(item))
