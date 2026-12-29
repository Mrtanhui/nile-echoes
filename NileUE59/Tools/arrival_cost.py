"""Inspect camera cuts and stalls from the original per-draw samples."""
import statistics, math, csv, json, re, sys
from pathlib import Path
from collections import defaultdict
R=Path(__file__).resolve().parents[1]/'Reports'
def rows(p):
    with p.open() as stream:yield from csv.DictReader(stream)
def stats(seq):
    v=sorted(seq);n=len(v)
    return dict(count=n,mean=round(statistics.mean(v),3),median=round(statistics.median(v),3),
                p95=round(v[math.ceil(n*.95)-1],3),worst=round(v[-1],3),
                over50=sum(x>50.05 for x in v),over100=sum(x>100.05 for x in v))
def run(path):
    def data(file):return json.loads((path/(file+'.json')).read_text())
    assert (path/'exit.txt').read_text().strip()=='0'
    log=(path/'console.log').read_text()
    summary=data('continuous');base=data('session')
    owners={};eras={};slices=defaultdict(list);gpu=defaultdict(list);gaps=[]
    for row in rows(path/'engine.csv'):
        route=int(row['route']);id_=int(row['submitted'])
        owners.setdefault(id_,(route,float(row['local_s']),float(row['engine_s'])))
        eras.setdefault(route,int(row['era']))
    last=None;seen=set()
    for row in rows(path/'finish.csv'):
        id_=int(row['serial'])
        t=float(row['render_thread_s'])
        if id_ in seen or t<=0:continue
        seen.add(id_)
        route,age,total=owners[id_]
        if total<1.25:continue
        if last is not None:
            interval=(t-last)*1e3
            if interval>50.05:gaps.append(dict(ms=round(interval,3),age=round(age,4),route=route))
            if age<1:slices[route].append(interval)
        last=t
    for row in rows(path/'metal.csv'):
        serial=int(row['serial'])
        route,age,total=owners[serial]
        if total<1.25 or age>=1:continue
        gpu[route].append((float(row['gpu_end_s'])-float(row['gpu_start_s']))*1e3)
    ue=summary['ue']['total']
    assert len(gaps)==ue['over50']
    cuts=[]
    for cut in summary['ue']['cuts']:
        k=cut['route'];peak=max(slices[k]);assert abs(cut['max']-peak)<.001
        cuts.append(dict(route=k,label=cut['label'],era=eras[k],change=eras[k-1]!=eras[k],
                        peak=round(peak,3),gpu_peak=round(max(gpu[k]),3),gpu_first=round(gpu[k][0],3)))
    return dict(name=path.name,hint='NILE STREAM requested'in log,ue=ue,
      warm_message=[line for line in log.splitlines() if line.startswith('NILE STREAM immutable')],
      steady_fps=base['game_submit_rate'],full=base['full'],skips=summary['skipped'],cuts=cuts,over50=gaps,
      memory=base['memory']['peak_ue_mib']if 'memory'in base else None)
def group(tests):
    items=[c for t in tests for c in t['cuts']if c['change']]
    same=[c for t in tests for c in t['cuts']if not c['change']]
    summary=dict(trials=[t['name']for t in tests],crossing=stats(c['peak']for c in items),
            within=stats(c['peak']for c in same),first_scene_gpu=stats(c['gpu_first']for c in items),
            peak_gpu=stats(c['gpu_peak']for c in items),peak_memory_mib=max(t['memory']or 0 for t in tests),
            total_ue_over50=sum(t['ue']['over50']for t in tests),
            entry_skips=sum(t['skips']['entry']for t in tests),steady_skips=sum(t['skips']['steady']for t in tests),
            avg_rate=round(sum(t['ue']['frames']-1 for t in tests)/sum(t['ue']['seconds']for t in tests),3))
    return summary
if __name__=='__main__':
    name=sys.argv[1]
    assert re.fullmatch(r'[a-zA-Z0-9_-]+',name)
    result=R/name;result.mkdir(exist_ok=True)
    if len(sys.argv)>2:
        tests=[run(R/p)for p in sys.argv[2:]]
        report={'combined':group(tests)}
    else:
        tests=[run(R/(name+'-'+s)) for s in ('coldA','warmA','warmB','coldB')]
        assert [t['hint']for t in tests]==[False,True,True,False]
        assert all([(c['route'],c['label'],c['era']) for c in t['cuts']]==[(c['route'],c['label'],c['era']) for c in tests[0]['cuts']]for t in tests)
        report={s:group([t for t in tests if t['hint']==enabled]) for s,enabled in [('without',False),('with',True)]}
    for k,x in report.items():
        print(k,'/','UE peaks',x['crossing'],'/ GPU first',x['first_scene_gpu'],'/ full timing',x['avg_rate'],'/ skipped',x['entry_skips'],'/ peak memory',x['peak_memory_mib'])
    (result/'entries.json').write_text(json.dumps(dict(summary=report,traces=tests),indent=2,ensure_ascii=False))

