"""Derive comparable game-loop summaries without silently changing timing sources."""
from pathlib import Path
from collections import Counter
import json,csv,statistics,sys
from evaluate import quantile
def load(path):
    with path.open()as file:return list(csv.DictReader(file))
def stats(values):
    return dict(mean=round(statistics.mean(values),4),p50=round(quantile(values,.5),4),p95=round(quantile(values,.95),4),p99=round(quantile(values,.99),4),max=round(max(values),4))
def run(folder):
    engine=load(folder/'engine.csv');metal=load(folder/'metal.csv')
    energy=json.loads((folder/'gpu-summary.json').read_text())
    render=json.loads((folder/'verified.json').read_text())
    general=render['overall']
    assert (folder/'exit.txt').read_text().strip()=='0'
    assert general['targets']==['1920×1080']
    owner={}
    for item in engine:owner.setdefault(int(item['submitted']),item)
    seq=[s for s in metal if float(owner[int(s['serial'])]['local_s'])>=1.]
    assert len(seq)==energy['overall']['samples']
    measured=[r for r in engine if float(r['local_s'])>=1.]
    all_skipped=int(engine[-1]['skipped']);first_skips=0
    for a,b in zip([dict(skipped=0)]+engine,engine):
        if float(b['engine_s'])<1.25:first_skips+=int(b['skipped'])-int(a['skipped'])
    result=dict(frames=len(engine),duration=float(engine[-1]['engine_s']),skipped=all_skipped,first_skips=first_skips,
       analyzed=len(seq),viewports=general['targets'],engine=stats([float(r['engine_ms']) for r in measured]),
       game_submit_rate=general['unique_per_s'],scene_completion_rate=energy['overall']['fps'],
       gpu_p95_ms=energy['overall']['gpu_p95'],full=general['full'],
       positive_callbacks=render['positive_callbacks'])
    if 'scene_begin_s' in seq[0]:
        def elapsed(start,stop,xs):return stats([1000*(float(s[stop])-float(s[start]))for s in xs])
        result['cpu']=dict(reserve_and_encode=elapsed('scene_begin_s','hud_begin_s',seq),
            draw_ui=elapsed('hud_begin_s','hud_end_s',seq),
            new_ui=sum(int(s['changed_ink']) for s in seq),
            queue_lag=elapsed('hud_end_s','gpu_start_s',seq),scene_time=elapsed('scene_begin_s','gpu_end_s',seq))
    if (folder/'memory.csv').is_file():
        samples=load(folder/'memory.csv')
        mib=lambda x:round(int(x)/2**20,2)
        rss=[mib(x['physical_bytes']) for x in samples]
        cap=[mib(x['metal_bytes']) for x in samples]
        segments={}
        for x in samples:segments.setdefault(int(x['route'])//6,[]).append(mib(x['physical_bytes']))
        result['memory']=dict(sampling_seconds=1,count=len(samples),peak_ue_mib=max(mib(v['peak_physical_bytes'])for v in samples),
            process_mib=stats(rss),device_allocation_mib=stats(cap),
            loop_medians_mib=[round(statistics.median(y),2) for y in segments.values()],
            loop_peaks_mib=[max(y) for y in segments.values()],last_mib=rss[-1])
    if (folder/'summary.json').is_file():
        shown=json.loads((folder/'summary.json').read_text())
        positive=shown['overall']['samples']
        result['display']=dict(samples=positive,positive_ratio=round(positive/general['samples'],4),rate=shown['overall']['unique_fps'],
          p95=shown['overall']['unique_p95'],zero=shown['overall']['zero'],reused=shown['overall']['duplicates'])
    (folder/'session.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(folder.name,'UE result',result['game_submit_rate'],'/s,',general['submit_p95'],'ms p95, GPU',result['gpu_p95_ms'],'ms p95, full%',result['full'],'skips',result['skipped'],'initial',result['first_skips'],'display',result.get('display'))
    if 'cpu' in result:print('CPU (mean ms)',{k:round(s['mean'],3)if isinstance(s,dict)else s for k,s in result['cpu'].items()})
    if 'memory' in result:print('Sampled total process memory by six-route loop, MiB',result['memory']['loop_medians_mib'])
if __name__=='__main__':
    for item in sys.argv[1:]:run(Path(item))
