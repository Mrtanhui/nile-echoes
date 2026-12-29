"""Permit physical FPS claims only for a complete suite of on-screen tracks."""
import csv,sys,json
from pathlib import Path
from collections import defaultdict
from evaluate import scene_updates
p=Path(sys.argv[1])
def read(name):
    with (p/name).open()as f:return list(csv.DictReader(f))
full=defaultdict(list);on_screen=defaultdict(list)
owners=scene_updates(p)
for dst,file in ((full,'engine.csv'),(on_screen,'present.csv')):
    for r in read(file):
        k,t=owners.get(int(r['serial']),(-1,0.)) if dst is on_screen else (int(r['route']),float(r['local_s']))
        if k<0 or t<1:continue
        if dst is on_screen and float(r['present_s'])<=0:continue
        dst[k].append(t)
def span(v):return max(v)-min(v) if v else 0.
coverage={k:dict(trial=round(span(v),3),visible=round(span(on_screen[k]),3),timestamps=len(on_screen[k]))for k,v in full.items()}
# Require a positive timestamp near both ends of each measured run. A low
# frame rate in between remains visible as large gaps. Never patch missing data.
ok=bool(full) and all(x['timestamps']>1 and x['visible']>=x['trial']*.955 for x in coverage.values())
(p/'coverage.json').write_text(json.dumps(dict(complete=ok,segments=coverage),indent=2))
sys.exit(0 if ok else 1)
