"""Long UE workload with separate game-clock and wall-clock checks.
Never infer monitor timings from the render thread or count a sleeping Mac
as an uninterrupted test.
Account for inter-shot gaps, including the one entering a new reporting period.
"""
from pathlib import Path
import csv,json,statistics,sys,math
from collections import defaultdict
from evaluate import quantile,slowest_one_percent

def trace(path):
    with path.open()as stream:
        yield from csv.DictReader(stream)

def read(path):
    return json.loads(path.read_text())

def blocks(path,loops=40,seconds=15):
    assert loops>=4 and loops%4==0
    assert (path/'exit.txt').read_text().strip()=='0'
    args=(path/'launch.txt').read_text().split()
    for flag in ('-NileMeasure','-NileMemory','-NileQuality=1','-NileExtended',f'-NileRouteSeconds={seconds}',f'-NileLoops={loops}'):
        assert flag in args,flag
    durations=defaultdict(list)
    owners={}
    for r in trace(path/'engine.csv'):
        k=int(r['route'])
        assert 0<=k<loops*6
        assert r['out_w']=='1920' and r['out_h']=='1080' and r['quality']=='1'
        owners.setdefault(int(r['submitted']),(k,float(r['engine_s']),int(r['scene_w'])))
    memory=defaultdict(list);device=defaultdict(list)
    for r in trace(path/'memory.csv'):
        if float(r['engine_s'])<1.25: continue
        n=int(r['route'])//6
        memory[n].append(int(r['physical_bytes'])/2**20)
        device[n].append(int(r['metal_bytes'])/2**20)
    observed=set()
    prior=None
    for row in trace(path/'finish.csv'):
        sid=int(row['serial'])
        marker=float(row['render_thread_s'])
        assert float(row['poll_s'])>=marker>0
        if sid in observed: continue
        observed.add(sid)
        route,age,w=owners[sid]
        if age<1.25:continue
        if prior is not None:
            assert marker>prior
            durations[route//6].append(((marker-prior)*1000,w,route))
        prior=marker
    assert sorted(durations)==sorted(memory)==list(range(loops))
    assert {bucket[2]for points in durations.values()for bucket in points}==set(range(loops*6))
    def span(a,b):
        data=[p for n in range(a,b) for p in durations[n]]
        gaps=[p[0]for p in data]
        total=math.fsum(gaps)
        rss=[size for j in range(a,b)for size in memory[j]]
        alloc=[size for j in range(a,b)for size in device[j]]
        assert abs(total*.001-(b-a)*seconds*6)<.5
        # UE schedules the next memory reading one second after the last,
        # so accumulated frame-boundary delay also scales with test length.
        target=(b-a)*seconds*6
        assert .95*target-1<=len(rss)<=target+1
        return dict(first_loop=a+1,last_loop=b,seconds=round(total*.001,5),intervals=len(gaps),
              rate=round(1000*len(gaps)/total,4),low1=slowest_one_percent(gaps),
              p95_ms=round(quantile(gaps,.95),3),p99_ms=round(quantile(gaps,.99),3),
              worst_ms=round(max(gaps),3),over50=sum(g>50.05 for g in gaps),
              full=round(100*sum(p[1]>=1920 for p in data)/len(gaps),3),
              memory_samples=len(rss),process_mib=round(statistics.median(rss),2),
              metal_mib=round(statistics.median(alloc),2),metal_max_mib=round(max(alloc),2))
    step=loops//4
    periods=[span(i,i+step)for i in range(0,loops,step)]
    rows=[span(i,i+1)for i in range(loops)]
    overall=span(0,loops)
    proof=read(path/'continuous.json')['ue']['total']
    assert proof['frames']==overall['intervals']+1
    assert abs(proof['rate']-overall['rate'])<.001
    for name,other in [('p95','p95_ms'),('p99','p99_ms'),('max','worst_ms'),('over50','over50'),('low1_per_s','low1')]:
        assert proof[name]==overall[other],name
    wall=(path/'exit.txt').stat().st_mtime-(path/'launch.txt').stat().st_mtime
    timing=dict(wall_seconds=round(wall,1),trace_seconds=overall['seconds'],
                interrupted=(wall-overall['seconds']>60))
    if (path/'power-note.json').is_file():
        note=read(path/'power-note.json')
        assert note['event']=='system_sleep' and 0<note['sleep_after_launch_s']<wall
        assert 0<note['wake_after_launch_s']-note['sleep_after_launch_s']<wall
        timing.update(note)
        timing['interrupted']=True
    return dict(source=path.name,route_seconds=seconds,loops=rows,periods=periods,overall=overall,timing=timing)

if __name__=='__main__':
    path=Path(sys.argv[1])
    result=blocks(path)
    (path/'quarters.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print('Verified full hour',result['overall'])

