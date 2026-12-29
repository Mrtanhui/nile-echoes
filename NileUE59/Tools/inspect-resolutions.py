"""Check the render path under continuous motion at native and scaled sizes."""
import json,csv,sys,collections
from pathlib import Path
def test(folder,size,quality,rate):
    p=Path(folder)
    def load(k):return json.loads((p/(k+'.json')).read_text())
    ue,scene,continuous,coverage=map(load,['verified','gpu-summary','continuous','coverage'])
    w,h=map(int,size.split('x'))
    rendered=f'{w}×{h}'
    assert ue['overall']['targets']==[rendered]
    launch=(p/'launch.txt').read_text()
    assert '/Delivery/'in launch and (p/'exit.txt').read_text().strip()=='0'
    assert all(item in launch.split()for item in (f'-ResX={w}',f'-ResY={h}',f'-NileRate={rate}',f'-NileQuality={quality}'))
    assert len(scene['scenes'])==len(ue['scenes'])==len(ue['segments'])==6
    r=ue['overall'];g=scene['overall'];c=continuous['ue']['total']
    assert 52.5<c['seconds']<55.5
    assert all(d['seconds']>7.45 for d in ue['segments'])
    with (p/'finish.csv').open()as f:
        draws=list(csv.DictReader(f))
    # Count a reused scene against its original game update. The second UE
    # draw of the same scene can straddle the one-second exclusion boundary.
    owner={}
    with (p/'engine.csv').open() as f:
        for row in csv.DictReader(f):owner.setdefault(int(row['submitted']),row)
    def stable(draw):
        source=owner[int(draw['serial'])]
        return int(source['route'])>=0 and float(source['local_s'])>=1
    active=[x for x in draws if stable(x)]
    assert len(active)==r['samples'] and set(int(x['quality'])for x in active)=={quality}
    def pairs(a,b):return collections.Counter((int(x[a]),int(x[b]))for x in active)
    assert set(pairs('view_w','view_h'))=={(w,h)}
    output=(1920,1080) if w>1920 and quality==1 else (w,h)
    assert set(pairs('out_w','out_h'))=={output}
    source=pairs('scene_w','scene_h')
    for a,b in source:
        assert a<=output[0] and b<=output[1] and abs(a*h/w-b)<=1.05
    if quality==2:assert set(source)=={(w,h)}
    d=load('summary')['overall']if coverage['complete']else None
    result=dict(source=p.name,target=rendered,output='×'.join(map(str,output)),preset=quality,limit=rate,
       internal={f'{a}×{b}':n for (a,b),n in sorted(source.items())},
       full_width_pct=round(100*source.get(output,0)/len(active),2),samples=len(active),
       ue_rate=r['unique_per_s'],ue_p95_ms=r['submit_p95'],ue_p99_ms=r['submit_p99'],
       steady_skips=continuous['skipped']['steady'],continuous_rate=c['rate'],over_50_ms=c['over50'],
       scene_rate=g['fps'],scene_cost_p95_ms=g['gpu_p95'],lowest_scene=min(s['unique_per_s']for s in ue['scenes']),
       display_rate=d['unique_fps']if d else None,display_p95_ms=d['unique_p95']if d else None)
    print('Verified',rendered,'interface',output,'3D',result['internal'],'scene GPU P95',g['gpu_p95'],flush=True)
    (p/'pixels.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=='__main__':test(sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]))

