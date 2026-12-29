"""Build the local performance page and auditable tables from complete QA groups only."""
import csv,json,sys,math,statistics
from pathlib import Path
from types import SimpleNamespace
from functools import lru_cache
import arrival_cost
import release_checks
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'Reports';DEL=ROOT/'Delivery';FILES=DEL/'数据'
def load(file):
    return json.loads(Path(file).read_text())
def dump(file,data):
    file.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def write(file,rows):
    with (FILES/file).open('w',newline='',encoding='utf-8-sig')as fo:
        csv.writer(fo).writerows(rows)
def read_run(name):
    p=R/name
    v,g,s,ct,cov=[load(p/(file+'.json')) for file in ('verified','gpu-summary','session','continuous','coverage')]
    assert (p/'exit.txt').read_text().strip()=='0'
    cmd=(p/'launch.txt').read_text()
    assert '/Delivery/尼罗河回声.app/' in cmd,name
    offscreen='-RenderOffScreen' in cmd
    assert offscreen==('-MetalOffscreenOnly' in cmd)
    final=name.startswith('release-')
    assert len(v['segments'])==len(g['segments'])==len(cov['segments'])
    assert v['overall']['targets']==['1920×1080']
    assert v['source']==g['source']==ct['source']==p.name
    assert sum(ct['skipped'].values())==s['skipped']
    assert all(a['name']==b['name'] for a,b in zip(v['scenes'],g['scenes']))
    screen=None
    if cov['complete']:
        assert not offscreen
        screen=load(p/'summary.json')
        assert screen['source']==p.name and screen['method']=='CAMetalDrawable.presentedTime'
        assert all(r['samples']>1 and r['zero']>=0 for r in screen['segments'])
        assert all(float(r['visible'])>=.955*float(r['trial']) for r in cov['segments'].values())
    return SimpleNamespace(name=name,dir=p,ue=v,gpu=g,session=s,coverage=cov,continuous=ct,screen=screen,
             build='交付版' if final else '首轮整合版',offscreen=offscreen,final=final)
def gather():
    # Each measurement prefix maps to one explicitly chosen, isolated game run.
    groups=['ship-base','ship-extra','ship-ultra','ship-light','ship-40','ship-30','endurance-soak','endurance-soakextra']
    if (R/'endurance-hour/quarters.json').is_file():groups.append('endurance-hour')
    # Keep incomplete coverage in the data. Only complete runs enter presented().
    groups+=['visible-single','visible-singleextra','release-single','release-singleextra']
    for name in ('release-hour','release-soakextra','release-repeatextra'):
        if (R/name/'continuous.json').is_file():groups.append(name)
    runs=[read_run(n)for n in groups]
    for a,n in zip(runs,[3,3,1,1,1,1,12,8]):
        assert len(a.ue['loops'])==n
    return runs
def baseline(group='confirm'):
    comparison=load(R/group/'paired.json')
    assert comparison['source']==group
    assert comparison['perBuild']==6480 and comparison['eyeMax']<.0001 and comparison['directionMax']<.0001
    assert comparison['after']['overall']['frames']==comparison['before']['overall']['frames']==5760
    return comparison
def merge(pair):
    # Effective rates are weighted by interval counts and real durations, not the mean of printed FPS.
    total=sum(a.ue['overall']['samples']for a in pair)
    full=sum(sum(count for width,count in a.ue['overall']['widths'].items() if int(width)>=1920)for a in pair)
    duration=sum(a.ue['overall']['seconds'] for a in pair)
    intervals=sum(a.ue['overall']['unique']-len(a.ue['segments'])for a in pair)
    steady=sum(a.continuous['skipped']['steady'] for a in pair)
    return dict(seconds=duration,intervals=intervals,samples=total,rate=intervals/duration,
        full=100*full/total,steady=steady,attempts=sum(a.ue['overall']['attempts']for a in pair),
        continuous=sum(a.continuous['ue']['total']['frames']-1 for a in pair)/sum(a.continuous['ue']['total']['seconds']for a in pair))
def timeline(run):
    # Each bin is a second of real simulation, counting cuts and excluding the pre-roll.
    owner={}
    with (run.dir/'engine.csv').open()as file:
        for item in csv.DictReader(file):
            owner.setdefault(int(item['submitted']),item)
    bins=[[]for i in range(9*len(run.ue['segments']))]
    with (run.dir/'metal.csv').open()as file:
        for item in csv.DictReader(file):
            source=owner[int(item['serial'])]
            if float(source['engine_s'])<1.25:continue
            offset=9*int(source['route'])+min(8,int(float(source['local_s'])))
            cost=(float(item['gpu_end_s'])-float(item['gpu_start_s']))*1000
            bins[offset].append((cost,int(source['scene_w'])))
    def pack(row):
        if not row:return None
        p95=sorted(q[0]for q in row)[math.ceil(len(row)*.95)-1]
        return [round(p95,2),min(q[1]for q in row),len(row)]
    return [pack(row)for row in bins]

def performance(pair,test,display):
    b=test['before']['overall'];a=test['after']['overall']
    totals=merge(pair)
    values=[
      [f"{-test['percent']['gpu_mean']:.1f}",'%','场景 GPU 平均耗时降低',f"同镜头对照，从 {b['gpu_mean']:.2f} 降到 {a['gpu_mean']:.2f} 毫秒。"],
      [f"{totals['rate']:.2f}",'帧/秒','UE 有效提交速率',f"12 段动作，共 {totals['intervals']:,} 次有效帧间隔。"],
      [f"{totals['full']:.1f}",'%','三维场景保留全宽', '其余帧按负载调整内部像素，界面仍以 1080p 绘制。' if totals['full']<99.95 else '窗口和内部三维画面均以 1080p 为目标。']
    ]
    if not display:
        message='本轮测试时屏幕锁定，系统没有提供覆盖整段路线的有效显示时间。因此只能核实完成绘制的速率，实际显示帧率尚未验证。'
    else:
        details=[]
        for run in display:
            label='街道与河面' if run.ue['scenes'][0]['name']=='street' else '骑乘与近景'
            res=run.screen['overall']
            cont=run.continuous['screen']['total']
            details.append(f"{run.build}的{label}六段平均 {res['unique_fps']:.2f} FPS，帧间隔 P95 为 {res['unique_p95']:.2f} 毫秒，计入换景后 {cont['rate']:.2f} FPS")
        message='窗口实际呈现按 Metal 的显示时间去重计算。'+'。'.join(details)+'。'
        if len(display)==1:message+='另一组有片段缺少有效显示时间，未列入显示帧率。'
    chart=[[[u['label'],u['unique_per_s'],s['gpu_p95'],u['full']]for u,s in zip(run.ue['scenes'],run.gpu['scenes'])]for run in pair]
    return dict(stats=values,visible=message,groups=chart,timeline=[timeline(run)for run in pair])
def presented(runs):
    selected=[]
    for kind in ['street','cockpit']:
        eligible=[a for a in runs if a.screen and a.ue['scenes'][0]['name']==kind and a.name not in ['ship-ultra','ship-light','ship-30','ship-40'] and not a.name.startswith('endurance')]
        # Prefer the most recent signed application where full coverage exists.
        eligible.sort(key=lambda r:not r.final)
        if eligible:selected.append(eligible[0])
    return selected
def before_display():
    # Only fresh, six-shot recordings of the original app. Its built-in
    # sampler assigns section IDs after the first second of each 9 s route.
    for file in sorted(R.glob('before-live*/summary.json')):
        old=load(file)
        if not (file.parent/'presented.csv').is_file():continue
        if old['method']!='CAMetalDrawable.presentedTime' or len(old['segments'])!=6:continue
        if all(7.64<=s['seconds']<=8.32 for s in old['segments']):return old
    return None
def resolution_runs():
    keys=('small','tall','wide','detail','detail40','detail30')
    items=[load(R/('resolution-'+name)/'pixels.json')for name in keys]
    for item,name in zip(items,keys):
        assert item['source']=='resolution-'+name and item['samples']==sum(item['internal'].values())
        assert item['samples']>0
    return items
@lru_cache(maxsize=1)
def arrivals():
    # Every non-initial cut, including those that stay on the same bank.
    names=('ship-base','ship-extra','endurance-soak','endurance-soakextra')
    groups=[arrival_cost.run(R/n) for n in names]
    assert [len(g['cuts']) for g in groups]==[17,17,71,47]
    summary={'steady_route':arrival_cost.group(groups[:2]),'long_run':arrival_cost.group(groups[2:])}
    assert [part['crossing']['count'] for part in summary.values()]==[16,54]
    return dict(summary=summary,traces=groups)
@lru_cache(maxsize=1)
def resource_trials():
    data=[]
    for prefix,count,shots in [('residency-short',22,35),('residency',30,23)]:
        item=load(R/prefix/'entries.json')
        assert [a['hint'] for a in item['traces']]==[False,True,True,False]
        for trial in item['traces']:
            assert len(trial['cuts'])==shots
            log=(R/trial['name']/'launch.txt').read_text()
            assert '/Delivery/尼罗河回声.app/' in log
            assert trial['memory']>0
        for value in item['summary'].values():
            assert value['crossing']['count']==count and len(value['trials'])==2
        data.append(item)
    return data
def resource_chart():
    short,extended=resource_trials()
    def row(trials):
        return [arrival_cost.group([t for t in trials if t['hint']==flag])['crossing'] for flag in (False,True)]
    return [row(short['traces']+extended['traces']),row(short['traces']),row(extended['traces'])]
def photo_section():
    photos=load(R/'album.json')
    assert set(photos)=={'river','portrait','car','draft'}
    assert all(o['depth']==16 and o['packed']>0 for o in photos.values())
    assert photos['portrait']['hair_curves']>0 and photos['car']['vehicle_spots']>0
    return photos
def reopened():
    projects=load(R/'packed-projects.json')
    maps=load(ROOT/'Verification/Records/ProjectReadback.json')
    assert maps['ok'] and len(maps['maps'])==3
    assert maps['maps_sha256']['NileGame/Maps/TwoStars.umap']==load(R/'package-Delivery/integrity.json')['map']['sha256']
    assert projects['count']==len(projects['projects'])==9
    for kind,n in [('library',1),('fixed',4),('photo',4)]:
        assert len([s for s in projects['projects'].values()if s['kind']==kind])==n
    assert all((DEL/key).is_file() and p['textures']>0 for key,p in projects['projects'].items())
    return dict(blender=projects,unreal=maps,menu=load(R/'native-menu.json'))
def chapters(edit):
    choices={('base',0):'商业街',('base',1):'驾车',('base',3):'渡口',('extra',1):'骑乘',('base',4):'离岸',('base',5):'夜航'}
    result=[]
    for shot in edit['edits']:
        k=shot['group'],shot['route']
        if k in choices:result.append([shot['first']/edit['fps'],choices[k]])
    assert len(result)==len(choices)
    return result
def tables(runs,compare,photos):
    FILES.mkdir(parents=True,exist_ok=True)
    rows=[['组名','线路','轮次','动作','UE最终合成次数','去重画面数','UE提交帧每秒','提交间隔P95毫秒','提交间隔P99毫秒','最大提交间隔毫秒','GPU场景每秒完成数','场景GPU耗时P95毫秒','场景GPU完成间隔P95毫秒','全宽帧百分比','最小内部宽度','最大内部宽度','显示时间全覆盖','实际呈现FPS','实际呈现间隔P95毫秒','实际呈现有效样本']]
    continuous=[['组名','轮数','总秒数','包括换景的UE提交帧每秒','连续提交间隔P95毫秒','连续提交最大间隔毫秒','连续提交间隔超过50毫秒次数','启动跳过','换景首秒跳过','稳定段跳过','稳定段UE提交帧每秒','稳定段场景GPU耗时P95毫秒','全宽帧百分比','实际呈现FPS']]
    continuous[0]+=['构建','输出方式','计入换景的实际呈现FPS']
    measurements={}
    for run in runs:
        for i,(u,g)in enumerate(zip(run.ue['segments'],run.gpu['segments'])):
            assert i==u['index']==g['index']
            d=run.screen['segments'][i]if run.screen else {}
            rows.append([run.name,i+1,i//6+1,run.ue['scenes'][i%6]['label'],u['samples'],u['unique'],u['unique_per_s'],u['submit_p95'],u['submit_p99'],u['worst'],g['fps'],g['gpu_p95'],g['p95'],u['full'],*g['width'],'是' if d else '否',d.get('unique_fps',''),d.get('unique_p95',''),d.get('samples','')])
        t=run.continuous['ue']['total'];sk=run.continuous['skipped'];allrows=run.ue['overall']
        continuous.append([run.name,len(run.ue['loops']),t['seconds'],t['rate'],t['p95'],t['max'],t['over50'],sk['startup'],sk['entry'],sk['steady'],allrows['unique_per_s'],run.gpu['overall']['gpu_p95'],allrows['full'],run.screen['overall']['unique_fps']if run.screen else ''])
        continuous[-1]+=[run.build,'离屏' if run.offscreen else '窗口',run.continuous['screen']['total']['rate'] if run.screen else '']
        measurements[run.name]=dict(build=run.build,offscreen=run.offscreen,session=run.session,continuous=run.continuous,coverage=run.coverage,
            submission=run.ue,scene=run.gpu,screen=run.screen)
    write('分段记录.csv',rows)
    write('连续运行.csv',continuous)
    write('切换明细.csv',[['组名','进入段号','进入动作','目的地','跨时代','首秒最长UE提交间隔毫秒','首张场景GPU耗时毫秒','首秒最慢场景GPU耗时毫秒']]+[
        [t['name'],c['route']+1,c['label'],'开罗' if c['era'] else '西岸','是' if c['change'] else '否',c['peak'],c['gpu_first'],c['gpu_peak']]
        for t in arrivals()['traces'] for c in t['cuts']])
    write('跨时代对照.csv',[['路线','组名','资源预载与目标复用','进入段号','进入动作','切换目的地','首秒最长UE提交间隔毫秒','首张场景GPU耗时毫秒','首秒最慢场景GPU耗时毫秒']]+[
        [label,t['name'],'开' if t['hint'] else '关',c['route']+1,c['label'],'开罗' if c['era'] else '西岸',
         c['peak'],c['gpu_first'],c['gpu_peak']] for label,item in zip(('基础','扩展'),resource_trials())
         for t in item['traces'] for c in t['cuts'] if c['change']])
    resolutions=resolution_runs()
    headings=['组名','目标窗口','界面与合成','画质','帧率上限','实测三维场景分辨率及帧数','稳态UE提交帧每秒','连续UE提交帧每秒','稳定段提交间隔P95毫秒','场景GPU耗时P95毫秒','稳定段跳过','实际呈现FPS','实际呈现间隔P95毫秒']
    write('窗口与运动.csv',[headings]+[[r['source'],r['target'],r['output'],('轻量','精细','超清')[r['preset']],r['limit'],
        '、'.join(f'{k} 共 {n} 帧'for k,n in r['internal'].items()),r['ue_rate'],r['continuous_rate'],r['ue_p95_ms'],
        r['scene_cost_p95_ms'],r['steady_skips'],r['display_rate'],r['display_p95_ms']]for r in resolutions])
    write('慢帧.csv',[['组名','稳定段UE提交1%低帧','全程UE提交1%低帧','稳定段屏幕1%低帧','全程屏幕1%低帧']]+[
        [a.name,a.ue['overall']['low1_per_s'],a.continuous['ue']['total']['low1_per_s'],
         a.screen['overall']['low1_per_s']if a.screen else '',a.continuous['screen']['total']['low1_per_s']if a.screen else '']for a in runs])
    header=['版本','动作','样本','场景GPU均值毫秒','场景GPU耗时P95毫秒','场景GPU耗时P99毫秒','准备CPU均值毫秒','三角形均值','绘制调用均值']
    comp=[header]
    for dataset,label in [('before','光影试玩 01'),('after','两颗星 4.0')]:
        for scene in compare[dataset]['scenes']+[compare[dataset]['overall']]:
            comp.append([label]+[scene[k] for k in ('label','frames','gpu_mean','gpu_p95','gpu_p99','cpu_mean','triangles','draws')])
    write('同机位对照.csv',comp)
    write('游戏拍照.csv',[['相册','宽','高','每通道位深','采样上限','设备','对象','内嵌图片','关卡灯具','车灯','发丝曲线','出片秒数']]+[[p['folder'],*p['dimensions'],p['depth'],p['samples'],p['device'],p['objects'],p['packed'],p['native_fixtures'],p['vehicle_spots'],p['hair_curves'],p['render_s']]for p in photos.values()])
    camera=load(R/'printload/photo-cost.json')
    long_test=None
    if any(r.name=='endurance-hour' for r in runs):
        long_test=load(R/'endurance-hour/quarters.json')
        assert len(long_test['loops'])==40 and len(long_test['periods'])==4
        write('一小时逐轮.csv',[['轮次','该轮时长秒','有效间隔数','UE提交帧每秒','提交间隔P95毫秒','提交间隔P99毫秒','提交1%低帧','最长间隔毫秒','超过50毫秒次数','全宽帧百分比','内存采样数','进程内存中位数MiB','Metal分配中位数MiB','Metal最高分配MiB']]+[
            [row[k]for k in ('first_loop','seconds','intervals','rate','p95_ms','p99_ms','low1','worst_ms','over50','full','memory_samples','process_mib','metal_mib','metal_max_mib')] for row in long_test['loops']])
    write('拍照期间.csv',[['组名','设备','CPU渲染线程','出片秒数','观察秒数','起始编号','结束编号','合成次数','去重画面数','UE提交帧每秒','提交间隔P95毫秒','提交间隔P99毫秒','最大间隔毫秒','超过50毫秒次数','全宽帧百分比','场景GPU耗时P95毫秒']]+[
        [s['source'],s['device'],s['threads'] or '',s['blender_seconds'],s['seconds'],s['serial_first'],s['serial_last'],s['passes'],s['unique'],
         s['rate'],s['p95'],s['p99'],s['max'],s['over50'],s['full'],s['scene_gpu_p95']] for s in camera['trials']])
    extended=None
    if any(r.name=='release-soakextra' for r in runs):
        import longevity
        extended=longevity.blocks(R/'release-soakextra',loops=8,seconds=9)
        dump(R/'release-soakextra/quarters.json',extended)
        write('交付版逐轮.csv',[['轮次','时长秒','有效间隔数','UE提交帧每秒','提交间隔P95毫秒','提交间隔P99毫秒','提交1%低帧','最长间隔毫秒','超过50毫秒次数','全宽帧百分比','进程内存中位数MiB','Metal分配中位数MiB']]+[
            [loop[k]for k in ('first_loop','seconds','intervals','rate','p95_ms','p99_ms','low1','worst_ms','over50','full','process_mib','metal_mib')]for loop in extended['loops']])
    replay=None
    if any(r.name=='release-repeatextra' for r in runs):
        import replay_diagnostics
        replay=replay_diagnostics.publish()
        write('长间隔排查.csv',[['组名','画面号','动作段号','轮次','动作内秒数','切入新动作','UE提交间隔毫秒','该画面场景GPU耗时毫秒','场景GPU结束至UE提交毫秒']]+[
            [sample['source'],row['serial'],row['route']+1,row['loop'],row['local_s'],'是' if row['new_segment'] else '否',
             row['ue_gap_ms'],row['scene_gpu_ms'],row['gpu_end_to_finish_submit_ms']]
            for sample in (replay['trial'],replay['replay'])for row in sample['over50']])
    dump(FILES/'本机记录.json',dict(sources='NileUE59/Reports, per-route records and aggregate statistics. Invalid presentation suites are marked null.',
        tests=measurements,paired=compare,previous_paired=baseline('measured'),album=photos,era_transitions=load(R/'crossing/comparison.json'),
        windows=load(R/'pictures-windows.json'),integrity=load(R/'package-Delivery/integrity.json'),
        readback=reopened(),seams=load(R/'panel-check.json'),quay=load(R/'quay-sweep/summary.json'),
        benchmark_sizes=resolutions,before_display=before_display(),motion_cuts=arrivals(),
        resource_trials=resource_trials(),reused_pixels=load(R/'era-reuse/pixels.json'),photo_load=camera,hour=long_test,
        recovery=release_checks.build(),release_extended=extended,replay=replay,
        repeat_hour=load(R/'release-hour/quarters.json')if any(r.name=='release-hour' for r in runs)else None))
def publish():
    photos=photo_section();pkg={'album':photos}
    if '--photos' not in sys.argv:
        runs=gather();compare=baseline()
        pkg['tests']=performance(runs[:2],compare,presented(runs))
        pkg['tests']['arrivals']=resource_chart()
        tables(runs,compare,photos)
        print(pkg['tests']['stats'],pkg['tests']['visible'])
    if (R/'footage-edit/edit.json').is_file():pkg['chapters']=chapters(load(R/'footage-edit/edit.json'))
    (DEL/'验收.js').write_text('// Rendered by Tools/edition_data.py from local test records.\nwindow.NILE = '+json.dumps(pkg,ensure_ascii=False,indent=2)+';\n')
if __name__=='__main__':publish()
