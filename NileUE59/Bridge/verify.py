"""Summarize fresh bridge regressions without running any game or renderer."""
from itertools import product
from pathlib import Path
import json
import plistlib
import re

import numpy as np
from PIL import Image

base = Path(__file__).resolve().parent
reports = base / 'Reports'
summary = {'scope': 'Shared gameplay core, C API, Apple Metal and Blender photo. No UE presentation timing.'}

def require(test, message):
    if not test:
        raise ValueError(message)

def log(folder):
    report = (reports / folder / 'run.log').read_text()
    require('FAIL' not in report and 'PASS' in report, f'{folder} log')
    return report

def newest(kind):
    candidates = sorted(reports.glob(kind + '.*'), key=lambda path:path.stat().st_mtime_ns)
    require(candidates, kind)
    return candidates[-1]

for name in ('play', 'story'):
    text = log(name)
    rows = re.findall(r'^PASS story route=(\d+) mount=(\S+) fight=(\d+) ending=(\S+)', text, re.M)
    expected = set(product('123', ('cart', 'horse'), '01'))
    require(len(rows) == 12 and {r[:3] for r in rows} == expected, f'{name} combinations')
    blocks = text.split('PASS story ')[:-1]
    for index, block in enumerate(blocks):
        stages = set(map(int, re.findall(r'^begin stage=(\d+)', block, re.M)))
        require(stages == set(range(27)), f'{name}, campaign {index+1}, missing stages {set(range(27))-stages}')
    summary[name] = dict(campaigns=len(rows), stages_per_campaign=27,
                         route_mount_fight_outcome=rows, log=name + '/run.log')
rows = re.findall(r'^Route (\d+) \| (\S+) (normal|fast) .*?blocked (\d+)', log('ride'), re.M)
require(len(rows) == 20 and {r[:3] for r in rows} == set(product('12345', ('双马车','骑马'), ('normal','fast')))
        and not any(int(r[-1]) for r in rows), 'route, mount, speed or blockage')
summary['rides'] = dict(count=len(rows), blocked=0)
endings=log('endings')
require(set(re.findall(r'^PASS ending truth=(\d+) registry=(\d+)', endings, re.M)) == set(product('01', repeat=2)),
        'ending combinations')
require(len(re.findall(r'^PASS pair ', endings, re.M)) == 4, 'souvenir portraits')
summary['endings'] = dict(combinations=4, saved_portraits=4)
for name, needle in [('district','36 rooms'), ('album','81 locations · 36 entrances · 366 stills'),
                     ('sides','seven side quests, five vehicles'), ('boxing','combat -> F -> save/resume'),
                     ('parser','PASS workshop parser'), ('pilot','PASS images and both glass paths')]:
    text=log(name)
    summary[name]=next(line for line in text.splitlines() if needle in line)
edits=re.findall(r'^PASS workshop era=(\d+) count=(\d+) checked=(\d+) unchanged_other=(\d+)',log('workshop'),re.M)
require(len(edits)==2 and {e[0] for e in edits}=={'0','1'},'two eras checked')
summary['workshop']={}
for era, moved, checked, untouched in edits:
    require(int(moved)>0 and int(moved)+int(untouched)==int(checked),'fixed whitelist integrity')
    summary['workshop'][era] = dict(moved=int(moved),checked=int(checked),unchanged=int(untouched))

smoke=newest('smoke')
text=log(smoke.name)
require(text.count('PASS 4 leased surfaces')==2 and 'PASS NileBridge C API' in text,'shared and independent queues')
require({int(x) for x in re.findall(r'^PASS route=(\d+)',text,re.M)}==set(range(6)), 'six real-time routes')
summary['api'] = dict(log=smoke.name+'/run.log', queues=['independent','shared'], routes=6, leases=4)
require('PASS portrait F4, frozen story clock' in text, 'portrait mode')
summary['api']['portrait']='F4, pause, orbit, aperture, gaze, hide UI, return'
profile=smoke/'Player'
summary['slots']={}
for slot, era, stage in [('Journey',1,0),('Explore',0,27)]:
    decoded=plistlib.loads((profile/(slot+'.plist')).read_bytes())
    require(decoded['schema']==3 and decoded['era']==era and decoded['stage']==stage,f'{slot} slot')
    summary['slots'][slot] = {key:decoded[key] for key in ('schema','era','hero','stage','mode')}
views=json.loads((base.parent/'Tools/reference_views.json').read_text())
cameras=re.findall(r'^PASS photo=(\d+) hero=(\d+) day=(\d+) era=(\d+) eye=\(([^)]+)\) aim=\(([^)]+)\) fov=([.\d]+)', text, re.M)
require(len(cameras)==len(views)==4, 'four cameras')
summary['cameras']=[]
for index,hero,day,era,eye,aim,fov in cameras:
    expected=views[int(index)]
    position=np.asarray(expected['eye'])
    axis=np.asarray(expected['target'])-position
    axis/=np.linalg.norm(axis)
    actual=np.fromstring(eye,sep=',')
    require(int(day)==expected['day'] and int(era)==expected['era'] and abs(float(fov)-expected['fov'])<.001, 'scene and lens')
    require(np.linalg.norm(actual-position)<.0001, 'eye')
    require(np.dot(axis,np.fromstring(aim,sep=','))>.99999, 'aim')
    summary['cameras'].append(dict(shot=expected['name'],hero=int(hero),fov=float(fov),position_delta_m=float(np.linalg.norm(actual-position))))
def read_rgb(path):
    with Image.open(path) as image:
        return np.asarray(image.convert('RGB'),dtype=np.float32)
a,b,c=(read_rgb(smoke/f) for f in ('10-native-before.png','11-native-after.png','12-native-cleared.png'))
require(a.shape==b.shape==c.shape, 'consistent dimensions')
effect=float((b-a).mean(axis=(0,1))[0])
residual=float(np.abs(c-a).mean())
require(effect>8 and residual<1.5, 'red diagnostic lamp and return to baseline')
summary['light_test'] = dict(red_channel_gain=effect,mean_absolute_residual_rgb=residual,
                             before_after_cleared=[frame.mean(axis=(0,1),dtype=np.float64).tolist() for frame in (a,b,c)])
live=newest('live')
require('PASS rendered and returned' in log(live.name), 'M key and completion')
jobs=list(live.glob('PhotoProfile/*/*/reopened.json'))
require(len(jobs)==1,'one Blender job was produced and reopened')
job=jobs[0].parent
check=json.loads(jobs[0].read_text())
info=json.loads((job/'Nile.json').read_text())
photo=read_rgb(job/'Nile.png')
require(check['engine']=='CYCLES' and check['packed']>0 and check['native_fixtures']==1 and check['detail_materials']>0,'Blender data')
require(photo.shape[:2]==(info['height'],info['width']) and photo.std()>10,'photograph')
summary['photo']={k:check[k] for k in ('version','objects','packed','native_fixtures','detail_materials','detail_layers','fov')}
summary['photo'].update(test_samples=info['samples'], test_width=info['width'], test_height=info['height'],
                        relative_path=str(job.relative_to(reports)))
destination=reports/'verification.json'
destination.write_text(json.dumps(summary, indent=2, ensure_ascii=False)+'\n')
print('PASS bridge reports',destination)
print('Diagnostic lamp gain / residual', effect, residual)
