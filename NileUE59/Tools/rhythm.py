"""Measure real CPU submission and GPU scheduling jitter separately from presentation."""
import sys,statistics,csv
from pathlib import Path
from evaluate import quantile

def analysis(path):
    def load(name):return list(csv.DictReader((path/(name+'.csv')).open()))
    e={};f={};m={}
    for r in load('engine'):e.setdefault(int(r['submitted']),r)
    for r in load('finish'):f.setdefault(int(r['serial']),r)
    for r in load('metal'):m.setdefault(int(r['serial']),r)
    first=list(sorted(set(e)&set(f)&set(m)))[0]
    offset=float(f[first]['render_thread_s'])-float(e[first]['engine_s'])
    arr=[]
    for i in sorted(set(e)&set(f)&set(m)):
        if float(e[i]['local_s'])<1:continue
        route=int(e[i]['route'])
        submit=float(f[i]['render_thread_s'])
        gpu=float(m[i]['gpu_start_s']);end=float(m[i]['gpu_end_s'])
        t=float(e[i]['engine_s'])+offset
        arr.append(dict(i=i,k=route,t=t,submit=submit,gpu=gpu,end=end))
    print(path.name,'ms / p05 p50 p95 p99 stdev')
    for key in ['t','submit','gpu','end']:
        seq=[1000*(b[key]-a[key])for a,b in zip(arr,arr[1:])if a['k']==b['k']]
        print(key.ljust(8),*[round(quantile(seq,q),3)for q in [.05,.50,.95,.99]],round(statistics.pstdev(seq),3))
    for left,right in [('gpu','t'),('submit','t'),('submit','gpu')]:
        t=[1000*(b[left]-b[right])for b in arr]
        p=quantile(t,.5)
        print((left+'-'+right).ljust(13),'relative to median',*[round(quantile(t,q)-p,3)for q in [.05,.95]],'sd',round(statistics.pstdev(t),3))
for p in sys.argv[1:]:analysis(Path(p))
