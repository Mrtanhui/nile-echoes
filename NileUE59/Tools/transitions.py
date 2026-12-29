"""Continuous-route metrics including all cuts, without turning GPU time into presentation FPS."""
import json,csv,sys
from pathlib import Path
from collections import defaultdict,Counter
from evaluate import quantile,route_names,slowest_one_percent
from gpu import read

def study(path):
    labels=route_names(path)[1]
    engine=read(path/'engine.csv')
    finishes=read(path/'finish.csv')
    metal=read(path/'metal.csv')
    assert (path/'exit.txt').read_text().strip()=='0'
    owners={};skips=Counter();n=0
    def during(r):
        if float(r['engine_s'])<1.25: return 'startup'
        if float(r['local_s'])<1.: return 'entry'
        return 'steady'
    for item in engine:
        owners.setdefault(int(item['submitted']),item)
        loss=int(item['skipped'])-n
        assert loss>=0
        skips[during(item)]+=loss
        n+=loss
    def stats(entries):
        if len(entries)<2: return None
        intervals=[(q[0]-p[0])*1000. for p,q in zip(entries,entries[1:])]
        assert min(intervals)>0
        return dict(frames=len(entries),seconds=round(sum(intervals)*.001,5),
            rate=round(1000.*len(intervals)/sum(intervals),3),low1_per_s=slowest_one_percent(intervals),
            p95=round(quantile(intervals,.95),3),p99=round(quantile(intervals,.99),3),
            max=round(max(intervals),3),over33=sum(x>1000./30+.05 for x in intervals),
            over50=sum(x>50.05 for x in intervals),over100=sum(x>100.05 for x in intervals))
    def measure(rows,key):
        uniq=set();entries=[];byTime=set()
        for row in sorted(rows,key=lambda v:float(v[key])):
            serial=int(row['serial']);t=float(row[key])
            if serial in uniq or t<=0 or t in byTime:continue
            uniq.add(serial);byTime.add(t)
            x=owners[serial]
            if during(x)=='startup':continue
            entries.append((t,x))
        assert len(entries)>6
        cuts=defaultdict(list)
        for a,b in zip(entries,entries[1:]):
            k=int(b[1]['route'])
            if during(b[1])!='entry' or k==0:continue
            cuts[k].append((b[0]-a[0])*1000.)
        peakcuts=[dict(route=k,label=labels[k%6],max=round(max(deltas),3))for k,deltas in cuts.items()]
        return dict(total=stats(entries),cuts=peakcuts)
    result=dict(source=path.name,
        note='All actions after 1.25s pre-roll, including the first second of every segment. Maximum intervals use unrounded frame times.',
        skipped={k:skips[k]for k in ['startup','entry','steady']},ue=measure(finishes,'render_thread_s'),scene=measure(metal,'gpu_end_s'))
    if json.loads((path/'coverage.json').read_text())['complete']:
        result['screen']=measure(read(path/'present.csv'),'present_s')
    (path/'continuous.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print(path.name, result['skipped'],'submission',result['ue']['total'],'screen',result.get('screen',{}).get('total'))
    return result
if __name__=='__main__':
    for arg in sys.argv[1:]:study(Path(arg))
