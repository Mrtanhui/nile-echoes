#!/usr/bin/env python3
"""Rate of distinct game images submitted to UE's final render pass.

The pass must have finished as verified by GPU fence or explicit device drain.
The poll is an upper bound, not a GPU timestamp. No screen FPS is implied.
"""
from pathlib import Path
from collections import Counter,defaultdict
import csv,json,sys
from evaluate import route_names,quantile,slowest_one_percent
from gpu import read

def check(path, quiet=False):
    names,labels=route_names(path)
    log=json.loads((path/'observer.json').read_text())
    passes=read(path/'finish.csv');present=read(path/'present.csv')
    assert log['passes']==len(passes)>0 and log['callbacks']==len(present)
    trace={int(v['serial']):v for v in read(path/'metal.csv')}
    groups=defaultdict(list);rows={};attempts=Counter()
    for row in read(path/'engine.csv'):
        serial=int(row['submitted'])
        if int(row['route'])>=0 and float(row['local_s'])>=1:attempts[int(row['route'])]+=1
        if serial>0:rows.setdefault(serial,row)
    times=[];drain=0
    for p in passes:
        sid=int(p['serial'])
        assert sid in trace and sid in rows,sid
        start,end=float(p['render_thread_s']),float(p['poll_s'])
        assert end>=start>0 and (not times or start>=times[-1])
        assert float(trace[sid]['gpu_end_s'])>0
        times.append(start);drain+=int(p['drain'])
        first=rows[sid];k=int(first['route'])
        if k<0 or float(first['local_s'])<1:continue
        w,h=int(p['view_w']),int(p['view_h'])
        assert w>0 and h>0
        groups[k].append(dict(t=start,serial=sid,w=int(p['scene_w']),view=f'{w}×{h}',poll_ms=(end-start)*1000))
    assert len(groups)%6==0 and sorted(groups)==list(range(len(groups))) and set(groups)==set(attempts)
    def combined(keys):
        n=0;unique=0;total_t=0;intervals=[];allrows=[]
        for k in keys:
            items=groups[k]
            assert len(items)>1
            total_t+=items[-1]['t']-items[0]['t']
            allrows+=items
            seen=set();prev=None
            for b in items:
                n+=1
                if b['serial'] in seen:continue
                unique+=1
                seen.add(b['serial'])
                if prev is not None:intervals.append(1000*(b['t']-prev))
                prev=b['t']
        counts=Counter(r['w'] for r in allrows)
        return dict(seconds=round(total_t,5),samples=n,unique=unique,duplicates=n-unique,attempts=sum(attempts[j] for j in keys),
            unique_per_s=round((unique-len(keys))/total_t,3),low1_per_s=slowest_one_percent(intervals),
            submit_p50=round(quantile(intervals,.5),3),
            submit_p95=round(quantile(intervals,.95),3),submit_p99=round(quantile(intervals,.99),3),
            worst=round(max(intervals),3),over25=sum(v>25.05 for v in intervals),over33=sum(v>1000/30+.05 for v in intervals),
            poll_p95_ms=round(quantile([r['poll_ms'] for r in allrows],.95),3),
            full=round(100*sum(c for width,c in counts.items() if width>=1920)/n,2),
            widths=dict(counts),targets=sorted(set(x['view'] for x in allrows)))
    result=dict(source=path.name,method='UE render-thread final draw submissions, verified with FRHIGPUFence or device drain. No presentation timing.',
       observer=log,positive_callbacks=sum(float(x['present_s'])>0 for x in present),drained=drain,polled=len(passes)-drain,
       overall=combined(range(len(groups))),scenes=[dict(name=names[j],label=labels[j],**combined([i for i in groups if i%6==j])) for j in range(6)],
       loops=[combined(range(i,i+6)) for i in range(0,len(groups),6)],segments=[dict(index=i,**combined([i])) for i in sorted(groups)])
    (path/'verified.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    if not quiet:
        print(path.name,log,'positive callbacks',result['positive_callbacks'],'drained',drain)
        for r in [*result['scenes'],dict(name='TOTAL',**result['overall'])]:
            print(f"{r['name']:<9} {r['unique_per_s']:6.2f}/s submit {r['submit_p95']:.2f}/{r['submit_p99']:.2f}ms max {r['worst']:.2f} {r['full']:4.1f}% {r['unique']}/{r['attempts']}",*r['targets'])
    return result
if __name__=='__main__':
    for arg in sys.argv[1:]:check(Path(arg))
