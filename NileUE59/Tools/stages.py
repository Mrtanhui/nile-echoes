"""Counter timing diagnostics in the single-buffer Metal test. Stages may overlap."""
import statistics as stat
from pathlib import Path
from collections import defaultdict
import csv,json,sys
for name in sys.argv[1:]:
    dst=Path(name);traces=defaultdict(lambda:defaultdict(list))
    with (dst/'stages.csv').open() as f:
        rows=list(csv.DictReader(f))
    limit=(1+max(int(x['frame']) for x in rows))/9
    for row in rows:
        if int(row['frame'])<limit:continue
        group=traces[row['scene']]
        complete=float(row['gpu_ms'])
        assert float(row['tick_ns'])==1. and float(row['relative_end_ms'])<complete+.18
        for k in ('vertex','fragment','compute'):
            v=float(row[k+'_ms'])
            if v>0:group[row['stage']+'-'+k[0]].append(v)
        if row['stage']=='main':group['total'].append(complete)
    stages=['total','atlas-c','shadow-near-v','shadow-far-v','mirror-v','mirror-f','main-v','main-f','polish-f','glow-c','resolve-f']
    print('        '+' '.join(f'{s[:4]}{s[-1]:1}'for s in stages))
    result={}
    for label,idata in traces.items():
        print(label.ljust(7),' '.join(f'{stat.median(idata.get(s,[0])):5.2f}' for s in stages))
        result[label]={s:dict(n=len(values),median=round(stat.median(values),4),mean=round(stat.mean(values),4)) for s,values in idata.items()}
    (dst/'stages.json').write_text(json.dumps(result,indent=2))
