import sys,json,csv,statistics
from pathlib import Path
from evaluate import NAMES,quantile
def summarize(path):
    with (path/'hud.csv').open() as f:rows=list(csv.DictReader(f))
    totals={}
    for i,name in enumerate(NAMES+['all','stress']):
        group=[r for r in rows if (int(r['section'])==i if i<6 else (int(r['section'])<6)==(i==6)) and (i==7 or float(r['seconds'])>=1)]
        if not group:continue
        t=[float(r['cpu_ms'])for r in group]
        stat=dict(valid=len(t),mean=round(statistics.mean(t),5),p50=quantile(t,.5),p95=quantile(t,.95),p99=quantile(t,.99),
                  reused=sum(int(r['reuse'])for r in group))
        totals[name]=stat
        print(f"{name:8s} {stat['mean']:5.2f} ms p95 {stat['p95']:5.2f}, reused {stat['reused']}/{len(t)}")
    totals['check']=(path/'diagnosis.log').read_text().splitlines()[-1]
    (path/'summary.json').write_text(json.dumps(totals,indent=2,ensure_ascii=False))
for p in sys.argv[1:]:summarize(Path(p))
