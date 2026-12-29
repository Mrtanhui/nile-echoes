"""Evidence for the recovery-only revision, independent of the original timing runs."""
import csv,hashlib,json,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'Reports'
def load(name):return json.loads((R/name).read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def trace(path):
    with path.open()as file:return list(csv.DictReader(file))
def properties():
    original=load('initial-build/integrity.json')
    release=load('package-Delivery/integrity.json')
    assert original['ok'] and release['ok']
    for key in ['assets','blender','workshop','map']:assert original[key]==release[key]
    assert original['application']['uuid']!=release['application']['uuid']
    assert (R/'package-Delivery/River.sha256').read_bytes()==(R/'initial-build/River.sha256').read_bytes()
    before=load('initial-build/sources.json')
    changed=[key for key,value in before.items()if digest(ROOT/key)!=value]
    assert changed==['Bridge/Core/EraResidency.hpp'],changed
    initial=load('initial-build/pixels.json')
    pressure=load('pressure/release.json')
    assert pressure['signals']=='synthetic' and 30<=pressure['wait_s']<32 and pressure['clock']=='elapsed'
    assert pressure['frames']==sum(pressure[k]for k in ('normal','released','restored'))
    assert 0<pressure['using_cache_again']<=pressure['restored']
    assert len(pressure['entry_ms'])==pressure['crossings']==22 and min(pressure['entry_ms'])>0
    # The two middle crossings straddle the 30 s cooldown. Keep every raw
    # entry, and base the comparison on 5 visits in each direction per side.
    first,last=pressure['entry_ms'][:10],pressure['entry_ms'][-10:]
    pressure['median_before_ms']=statistics.median(first)
    pressure['median_after_ms']=statistics.median(last)
    px=load('era-reuse/pixels.json')
    assert px['frames']==12 and px['repeats']==5 and px['cooldown']==30
    assert px['geometry_matches']==px['frames']*(4*px['repeats']-1)
    assert min(px['resumed_reuses'],px['reused'])>=9
    assert max(px['resumed_peak'],px['max'],px['repeat_max'])<=2
    for t in px['individual']:
        assert t['channels']==px['repeats']*px['channels'] and t['absolute']*1000<t['channels']
    return dict(initial=original,initial_pixels=initial,changed=changed,checked_sources=len(before),
                sha256=digest(ROOT/changed[0]),pressure=pressure)
def recheck(name='recheck'):
    runs=load(name+'/screens.json');windows=load(name+'-windows.json')
    assert set(runs)==set(load('pictures/screens.json'))
    assert sum(r['checkpoints']for r in runs.values())==90 and len(windows)==5
    assert set(windows)==set(load('pictures-windows.json'))
    for key in list(runs)+list(windows):
        here=R/(name+'-'+key)
        args=(here/'launch.txt').read_text()
        assert '/Delivery/尼罗河回声.app/'in args and '-RenderOffScreen' in args and '-MetalOffscreenOnly' in args
        assert (here/'exit.txt').read_text().strip()=='0'
        assert not (here/'present.csv').is_file() or not any(float(x['present_s'])>0 for x in trace(here/'present.csv'))
        assert 'NILE STREAM requested' in (here/'console.log').read_text()
    for key in runs:
        a,b=(trace(R/(tag+'-'+key)/'checkpoints.csv') for tag in ('pictures',name))
        assert len(a)==len(b)
        for old,new in zip(a,b):
            for field in ['shot','page','era','day','mode','hero','story','slot','quality','target_fps','portrait','first_person','clean','gaze','gallery','stats','photo_index']:
                assert new[field]==old[field],(key,old['shot'],field,old[field],new[field])
    images=load(name+'/images.json')
    assert len(images)==4
    for a,b in zip(images,load('plates/camera-match.json')):
        assert a['shot']==b['scene'] and a['initial_sha256']==b['after_sha']
        assert a['final_sha256']==digest(R/(name+'-stills')/(a['shot']+'.png'))
        assert a['mae']<1 and a['p99']<=4
    return dict(screens=runs,windows=windows,images=images,method='RenderOffScreen + MetalOffscreenOnly',count=90)
def build():
    result=properties()
    result.update(recheck())
    (R/'recovery-audit.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print('PASS',result['checked_sources'],'runtime source hashes, changed',result['changed'],
          'and',result['count'],'offscreen checkpoints')
    return result
if __name__=='__main__':build()
