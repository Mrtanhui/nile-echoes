#!/usr/bin/env python3
"""Presentation metrics from the two original CAMetalDrawable callbacks.
Only positive timestamps count. Do not bridge route boundaries or warm-ups.
Do not hide duplicate images or zero callbacks by calling update ticks FPS.
"""
from pathlib import Path
import csv,math,sys,json,statistics
from collections import defaultdict,Counter
NAMES = ['street','drive','night','quay','sail','moon']
LABELS=['商业街步行','黄昏驾车','夜街转头','码头环视','日落行船','夜航第一人称']
def route_names(folder):
    launch=folder/'launch.txt'
    if launch.exists() and b'-NileExtended' in launch.read_bytes().split():
        return (['cockpit','horse','cart','room','giza','bend'],
          ['夜间驾驶舱','沙地骑行','运河马车','店内环视','吉萨近景','夕照转桨'])
    return NAMES,LABELS
def scene_updates(folder):
    # When UE draws the same surface twice near a segment boundary, keep
    # both submissions with the route and age of its first game update.
    owners={}
    with (folder/'engine.csv').open()as f:
        for item in csv.DictReader(f):
            owners.setdefault(int(item['submitted']),(int(item['route']),float(item['local_s'])))
    return owners
def quantile(values,p):
    if not values:return 0
    return sorted(values)[max(0,math.ceil(len(values)*p)-1)]
def slowest_one_percent(gaps):
    # Mean interval of the slowest ceil(1%) frames, expressed as a rate.
    if not gaps:return None
    tail=sorted(gaps,reverse=True)[:(len(gaps)+99)//100]
    return round(1000.*len(tail)/sum(tail),3) if sum(tail)>0 else None
def intervals(rows):
    seq=sorted((x for x in rows if x['t']>0),key=lambda e:e['t'])
    unique=[];seen=set()
    for item in seq:
        serial=item['id']
        if serial in seen:continue
        unique.append(item)
        seen.add(serial)
    d=[(b['t']-a['t'])*1e3 for a,b in zip(seq,seq[1:])]
    u=[(b['t']-a['t'])*1e3 for a,b in zip(unique,unique[1:])]
    return d,u,seq
def metrics(groups):
    d=[];u=[];seq=[];total=0
    for group in groups:
        ds,us,rows=intervals(group)
        d.extend(ds);u.extend(us);seq.extend(rows);total+=len(group)
    if not d or sum(d)<=0:raise ValueError("No display interval")
    w=[x['w'] for x in seq];ms=[x['gpu'] for x in seq if x['gpu']>0]
    result=dict(seconds=round(sum(d)/1000,4),samples=len(seq),intervals=len(d),
      zero=total-len(seq),duplicates=len(d)-len(u),
      fps=round(len(d)*1000/sum(d),3),unique_fps=round(len(u)*1000/sum(d),3),
      p50=round(quantile(d,.50),3),p95=round(quantile(d,.95),3),p99=round(quantile(d,.99),3),
      unique_p95=round(quantile(u,.95),3),unique_p99=round(quantile(u,.99),3),
      low1_per_s=slowest_one_percent(u),worst=round(max(d),3),over25=sum(t>25.05 for t in d),
      over33=sum(t>1000/30+.05 for t in d),over50=sum(t>50.05 for t in d),
      full=round(sum(x>=1920 for x in w)*100/len(w),2),width=[min(w),max(w)],widths=dict(Counter(w)),
      display=sorted(set(x['size'] for x in seq)),
      gpu_p50=round(quantile(ms,.5),3),gpu_p95=round(quantile(ms,.95),3),
      mean_triangles=round(statistics.mean(x['tri'] for x in seq)),mean_draws=round(statistics.mean(x['draw'] for x in seq)))
    return result
def evaluate(folder,quiet=False):
    names,labels=route_names(folder)
    old=(folder/'presented.csv').exists()
    owners={}if old else scene_updates(folder)
    file=folder/('presented.csv' if old else 'present.csv')
    groups=defaultdict(list);skipped=0
    with file.open() as f:
        for n,x in enumerate(csv.DictReader(f)):
            if old:
                k=NAMES.index(x['route']);ww=int(x['scene_width'])
                groups[k].append(dict(t=float(x['presented_time_s']),id=n,w=ww,gpu=0,tri=0,draw=0,size='MTKView'))
            else:
                k,elapsed=owners.get(int(x['serial']),(-1,0.))
                if elapsed<1 or k<0:continue
                ww=int(x['scene_w'])
                groups[k].append(dict(t=float(x['present_s']),id=int(x['serial']),w=ww,gpu=float(x['scene_gpu_ms']),
                    tri=int(x['triangles']),draw=int(x['draws']),size=x['display_w']+'×'+x['display_h']))
    assert groups and len(groups)%6==0 and sorted(groups)==list(range(len(groups))), ('incomplete routes',sorted(groups))
    # Two callbacks may describe a single compositor instant. Count an
    # instant once. Do not merge zero (unpresented) timestamps.
    collapsed=0
    for k,items in groups.items():
        zero=[r for r in items if r['t']<=0]
        unique={r['t']:r for r in items if r['t']>0}
        collapsed+=len(items)-len(zero)-len(unique)
        groups[k]=zero+list(unique.values())
    overall=metrics(groups.values())
    overall['coincident_callbacks']=collapsed
    if not old:
        with (folder/'engine.csv').open() as f:
            engine=list(csv.DictReader(f))
            skipped=int(engine[-1]['skipped'])
            overall.update(skipped=skipped,engine_frames=len(engine),target=sorted(set(r['out_w']+'×'+r['out_h'] for r in engine)),quality=sorted(set(int(r['quality']) for r in engine)))
    scenes=[]
    for k in range(6):
        value=metrics([items for j,items in groups.items() if j%6==k])
        value.update(name=names[k],label=labels[k])
        scenes.append(value)
    loops=[metrics([groups[x] for x in range(k,k+6)]) for k in range(0,len(groups),6)]
    individual=[dict(index=k,**metrics([rows])) for k,rows in groups.items()]
    out=dict(source=folder.name,method='CAMetalDrawable.presentedTime',overall=overall,scenes=scenes,loops=loops,segments=individual)
    (folder/'summary.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
    if not quiet:
        print(folder.name,'- positive callbacks, distinct image rate, P95, P99, max, render width, native%, GPU(P50 / P95)')
        for r in [*scenes,dict(name='TOTAL',**overall)]:
            print(f"{r['name']:<9} {r['fps']:6.2f} {r['unique_fps']:6.2f} | {r['p95']:5.2f} {r['p99']:5.2f} {r['worst']:6.2f} | {r['width']} {r['full']:5.1f}% | {r['gpu_p50']:.1f}/{r['gpu_p95']:.1f}")
        print('Display',overall['display'],'zero',overall['zero'],'reused',overall['duplicates'],'skipped-all',skipped,'time',overall['seconds'])
    return out
if __name__=='__main__':
    for item in sys.argv[1:]:evaluate(Path(item))
