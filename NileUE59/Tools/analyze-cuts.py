"""Same-build switch experiment across 36 short consecutive actions per run."""
from pathlib import Path
import csv,json,sys
from statistics import median,mean
from collections import defaultdict
from evaluate import quantile
from gpu import read
root=Path(__file__).resolve().parents[1]/'Reports'
key=sys.argv[1]
folder=root/key;folder.mkdir(exist_ok=True)
def load(path):return json.loads(path.read_text())
batches=defaultdict(list)
for p in root.glob(key+'-*/continuous.json'):
    tag=p.parent
    width=(tag/'entry-width.txt').read_text().strip()
    test=load(p)
    rows=read(tag/'engine.csv')
    assert rows[-1]['route']=='35'
    routes=[next(int(r['scene_w'])for r in rows if int(r['route'])==k and float(r['local_s'])>.03) for k in range(6,36,6)]
    batches[width].append((tag.name,test,routes,load(tag/'verified.json')['overall']))
report={}
for width,pairs in batches.items():
    cuts=[x['max']for _,t,_,_ in pairs for x in t['ue']['cuts']if x['route']%6 in (0,3)]
    toCity=[x['max']for _,t,_,_ in pairs for x in t['ue']['cuts']if x['route']%6==0]
    toDelta=[x['max']for _,t,_,_ in pairs for x in t['ue']['cuts']if x['route']%6==3]
    frames=sum(x['ue']['total']['frames']-1 for _,x,_,_ in pairs)
    seconds=sum(x['ue']['total']['seconds'] for _,x,_,_ in pairs)
    skipped=sum(x['skipped']['entry']for _,x,_,_ in pairs)
    repeated=sum(x['skipped']['steady']for _,x,_,_ in pairs)
    print(width,'cuts',len(cuts),'skips',skipped,'steady',repeated,'mean peak ms',round(mean(cuts),2),'p95 peak',round(quantile(cuts,.95),2),'fps',round(frames/seconds,3))
    report[width]=dict(trials=sorted([n for n,_,_,_ in pairs]),entryWidths={n:r for n,_,r,_ in pairs},transitions=len(cuts),
        active_seconds=round(seconds,4),rate=round(frames/seconds,4),skipped_entry=skipped,skipped_steady=repeated,
        mean_peak_ms=round(mean(cuts),3),median_peak_ms=round(median(cuts),3),peak_p95_ms=round(quantile(cuts,.95),3),
        max_gap=round(max(cuts),3),mean_city_gap_ms=round(mean(toCity),3),mean_dock_gap_ms=round(mean(toDelta),3),
        render_intervals_over33=sum(x['ue']['total']['over33']for _,x,_,_ in pairs),
        full_pct_steady=round(mean(q['full']for _,_,_,q in pairs),3))
(folder/'comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
