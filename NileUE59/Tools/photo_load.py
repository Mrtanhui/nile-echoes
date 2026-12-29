"""Bounded M-key measurements. The UE window remains idle at the photo position.
We count final draw submissions only if the corresponding GPU work completes.
Never interpret these as presentation rates or as measurements while driving.
"""
from pathlib import Path
import csv, json, re, sys, collections, math, statistics
from evaluate import quantile,slowest_one_percent
here=Path(__file__).resolve().parents[1]
reports=here/'Reports'
order=['cpuA','metalA','metalB','cpuB']

def load(p):
    return json.loads(p.read_text())

def read(path):
    with path.open()as f:return list(csv.DictReader(f))

def read_test(name):
    assert re.fullmatch(r'[a-zA-Z0-9_-]+',name)
    root=reports/name
    assert (root/'exit.txt').read_text().strip()=='0'
    launch=(root/'launch.txt').read_text()
    assert '/Delivery/尼罗河回声.app/' in launch and '-NileDriverPhoto' in launch
    a,b=[row for row in read(root/'checkpoints.csv')if row['shot']!='boot']
    assert a['shot']=='photo-00' and b['shot']=='photo-01'
    assert all(a[k]==b[k] for k in ('mode','hero','day','era','target_fps','quality','photo_index','page'))
    assert [int(a[k]) for k in ('mode','day','era','target_fps','quality','photo_index','page')]==[1,2,1,60,1,1,1]
    config,=root.glob('TestProfile/Blender */*/Nile.json')
    cfg=load(config)
    camera={k:cfg[k] for k in ['era','day','eye','target','fov','samples','width','height','saveBlend']}
    assert camera['saveBlend'] and camera['width']==2560 and camera['height']==1440 and camera['samples']==48
    assert camera['era']==1 and camera['day']==2
    recipe=load(config.parent/'reopened.json')
    assert recipe['dimensions']==[2560,1440] and recipe['samples']==48
    assert recipe['native_fixtures']>0 and recipe['vehicle_spots']>=2
    logs=(config.parent/'Blender.log').read_text()
    cpu=cfg['spareGPU']
    assert cpu==('-NilePhotoMetal' not in launch)
    assert recipe['device']==('CPU' if cpu else 'GPU')
    if cpu:threads=int(re.search(r'CYCLES background CPU threads (\d+)',logs)[1])
    else:
        assert 'METAL' in logs
        threads=None
    blender=float(re.search(r'CYCLES OK .*? ([\d.]+) s',logs)[1])
    log=load(root/'observer.json')
    metal={int(r['serial']):r for r in read(root/'metal.csv')}
    finish=read(root/'finish.csv')
    assert log['passes']==len(finish)
    # The input script taps M after six new submissions past photo-00.
    # photo-01 is the first checkpoint after the task completes. Exclude
    # the screenshot after that checkpoint and all unrelated startup frames.
    low,high=int(a['submitted'])+6,int(b['submitted'])
    timestamps={};width=collections.Counter();all_frames=0;cost=[]
    prev=0
    for p in finish:
        sid=int(p['serial'])
        if not low<=sid<=high:continue
        t=float(p['render_thread_s'])
        assert float(p['poll_s'])>=t>0 and t>=prev and int(p['drain'])==0
        prev=t
        assert p['view_w']=='1920' and p['view_h']=='1080' and p['mode']=='1'
        assert p['era']=='1' and p['day']=='2' and p['page']=='1' and p['quality']=='1'
        all_frames+=1
        if sid in timestamps:continue
        timestamps[sid]=t
        width[int(p['scene_w'])]+=1
        gpu=metal[sid]
        cost.append((float(gpu['gpu_end_s'])-float(gpu['gpu_start_s']))*1000)
    assert list(timestamps)==list(range(low,high+1))
    assert min(cost)>0
    t=list(timestamps.values())
    span=t[-1]-t[0]
    assert span>0 and abs(blender-span)<max(10,blender*.1),(blender,span)
    gaps=[(j-i)*1000 for i,j in zip(t,t[1:])]
    answers=dict(source=name,device='CPU'if cpu else 'Metal',threads=threads,blender_seconds=blender,
                serial_first=low,serial_last=high,seconds=round(span,6),passes=all_frames,unique=len(t),widths=dict(width),
                full=round(100*width[1920]/len(t),3),rate=round(len(gaps)/span,4),p95=round(quantile(gaps,.95),3),
                p99=round(quantile(gaps,.99),3),low1=slowest_one_percent(gaps),over50=sum(x>50.05 for x in gaps),
                max=round(max(gaps),3),scene_gpu_p95=round(quantile(cost,.95),3))
    return camera,answers,gaps

def compare(prefix):
    cameras=[];trials=[];intervals=collections.defaultdict(list)
    for suffix in order:
        camera,data,gaps=read_test(prefix+'-'+suffix)
        cameras.append(camera);trials.append(data);intervals[data['device']].extend(gaps)
    assert [r['device']for r in trials]==['CPU','Metal','Metal','CPU']
    for other in cameras[1:]:
        for key,v in cameras[0].items():
            if key in ('eye','target'):assert math.dist(v,other[key])<.0001,key
            else:assert v==other[key],key
    summary={}
    for k,gaps in intervals.items():
        group=[q for q in trials if q['device']==k]
        summary[k]=dict(blender_seconds=round(statistics.mean(x['blender_seconds']for x in group),3),
                        rate=round(1000*len(gaps)/sum(gaps),4),p95=round(quantile(gaps,.95),3),
                        low1=slowest_one_percent(gaps),over50=sum(x>50.05 for x in gaps),
                        full=round(100*sum(x['widths'][1920]for x in group)/sum(x['unique'] for x in group),3))
    assert trials[0]['threads']==trials[3]['threads']
    output=dict(camera=cameras[0],trials=trials,summary=summary)
    folder=reports/prefix
    folder.mkdir(exist_ok=True)
    (folder/'photo-cost.json').write_text(json.dumps(output,indent=2))
    print('PASS same photo position',summary)

if __name__=='__main__':
    if sys.argv[1]=='--single':print(read_test(sys.argv[2])[1])
    else:compare(sys.argv[1])
