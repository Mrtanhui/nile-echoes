#!/usr/bin/env python3
"""Check route/camera equivalence and aggregate full-resolution GPU times by scene."""
import csv,json,sys,statistics,math
from pathlib import Path
from evaluate import quantile,LABELS,NAMES
def take(p):
    with (p/'motion.csv').open() as f:rows=list(csv.DictReader(f))
    assert len(rows)%6==0
    assert set(x['route'] for x in rows)==set(map(str,range(6)))
    return rows
def analyze(rows):
    scenes=[];modes=[]
    for k in range(7):
        group=[r for r in rows if (k==6 or int(r['route'])==k) and float(r['local_s'])>=1]
        n=len(group)
        gpu=[float(r['ms_gpu']) for r in group]
        cpu=[float(r['ms_cpu']) for r in group]
        assert n>=24 and all(v>0 for v in gpu)
        avg=lambda values:round(statistics.mean(values),4)
        result=dict(name=NAMES[k] if k<6 else 'all',label=LABELS[k] if k<6 else '合计',frames=n,
            gpu_mean=avg(gpu),gpu_p50=quantile(gpu,.5),gpu_p95=quantile(gpu,.95),gpu_p99=quantile(gpu,.99),
            cpu_mean=avg(cpu),cpu_p95=quantile(cpu,.95),exceed16=sum(v>1000/60 for v in gpu),
            triangles=round(statistics.mean(int(r['triangles']) for r in group)),
            draws=round(statistics.mean(int(r['calls']) for r in group)))
        if k<6:
            result['positionChange']=round(math.dist([float(group[0][c]) for c in 'xyz'],[float(group[-1][c]) for c in 'xyz']),4)
            result['maxSpeed']=round(max(abs(float(x['speed']))for x in group),4)
            result['modes']=sorted(set(int(x['mode'])for x in group))
            modes.append(result['modes'])
            scenes.append(result)
    return dict(overall=result,scenes=scenes)
def compare(left,right):
    x,y=take(left),take(right);assert len(x)==len(y)
    angles=[];distance=[]
    for a,b in zip(x,y):
        assert all(a[col]==b[col] for col in ('route','label','frame','local_s','era','day','mode','first','w','h'))
        for col,target in [('eye_',distance),('view_',angles)]:
            target.append(math.dist([float(a[col+v]) for v in 'xyz'],[float(b[col+v]) for v in 'xyz']))
    assert max(angles)<.0001 and max(distance)<.001, ('camera mismatch',max(angles),max(distance))
    old=analyze(x);new=analyze(y)
    def diff(a,b):
        return {key:round(100*(b[key]/a[key]-1),3) for key in ('gpu_mean','gpu_p50','gpu_p95','cpu_mean','draws','triangles')}
    changes=diff(old['overall'],new['overall'])
    print('fixed simulation',len(x),'frames in each build, maximum eye / axis difference',max(distance),max(angles))
    for a,b in zip(old['scenes']+[old['overall']],new['scenes']+[new['overall']]):
        print(f"{a['name']:<8} mean {a['gpu_mean']:.2f} > {b['gpu_mean']:.2f}, P95 {a['gpu_p95']:.2f} > {b['gpu_p95']:.2f}  draw {a['draws']} > {b['draws']} triangles {a['triangles']} > {b['triangles']}")
    result=dict(measurement='MTLCommandBuffer scene only',baseline=left.name,current=right.name,size=[int(x[0]['w']),int(x[0]['h'])],
                perBuild=len(x),eyeMax=max(distance),directionMax=max(angles),before=old,after=new,percent=changes)
    print(changes)
    (right/'motion-comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':compare(Path(sys.argv[1]),Path(sys.argv[2]))
