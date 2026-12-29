"""Independent cross-check from raw frame logs to the figures in the player package."""
import csv,hashlib,math,json,sys
import arrival_cost
import release_checks
from collections import defaultdict,Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'Reports';D=ROOT/'Delivery';tables=D/'数据'
def load(path):return json.loads(path.read_text())
def records(path):
    with path.open(encoding='utf-8-sig')as stream:
        for r in csv.DictReader(stream):yield r
def q95(values):
    assert len(values)>0
    return sorted(values)[math.ceil(.95*len(values))-1]
def near(a,b,margin=.00051):
    assert abs(a-b)<=margin,(a,b)
def audit_pairs(record):
    name=record['source']
    assert name in ('measured','confirm') and record==load(R/name/'paired.json')
    order=[row.split()[1]for row in (R/name/'runs.txt').read_text().splitlines() if row.strip()]
    assert order==[name+'-'+k for k in ('before-a','after-a','after-b','before-b')]
    ref=None
    for side in ('before','after'):
        rows=[]
        for run in ('a','b'):
            section=list(records(R/(name+'-'+side+'-'+run)/'motion.csv'))
            assert len(section)==3240
            if ref is None:ref=section
            for a,b in zip(ref,section):
                assert all(a[col]==b[col] for col in ('frame','local_s','route','mode','era','day','first'))
                assert b['w']=='1920' and b['h']=='1080'
                assert all(abs(float(a[k])-float(b[k]))<.0001 for k in ('eye_x','eye_y','eye_z','view_x','view_y','view_z'))
                if float(b['local_s'])>=1:rows.append(b)
        assert len(rows)==5760
        for n,stats in enumerate(record[side]['scenes']+[record[side]['overall']]):
            values=[r for r in rows if n==6 or int(r['route'])==n]
            assert len(values)==stats['frames']
            gpu=[float(r['ms_gpu']) for r in values]
            assert min(gpu)>0
            near(sum(gpu)/len(gpu),stats['gpu_mean'])
            near(q95(gpu),stats['gpu_p95'])
            near(sum(float(r['ms_cpu'])for r in values)/len(values),stats['cpu_mean'])
            for key,column in [('draws','calls'),('triangles','triangles')]:
                assert round(sum(int(r[column])for r in values)/len(values))==stats[key]
            assert sum(t>1000/60 for t in gpu)==stats['exceed16']
    for key,delta in record['percent'].items():
        near((record['after']['overall'][key]/record['before']['overall'][key]-1)*100,delta)
    return dict(source=name,frames=len(order)*len(ref),verified=True)
def audit(name,run):
    folder=R/name
    assert '/Delivery/尼罗河回声.app/'in (folder/'launch.txt').read_text()
    assert (folder/'exit.txt').read_text().strip()=='0'
    byserial={}
    for row in records(folder/'engine.csv'):
        sid=int(row['submitted'])
        if sid not in byserial:
            byserial[sid]=int(row['route']),float(row['local_s']),float(row['engine_s'])
    submitted=defaultdict(list);crossings={};proof=0
    width=Counter()
    actual={int(a['serial']):float(a['gpu_end_s']) for a in records(folder/'metal.csv')}
    for f in records(folder/'finish.csv'):
        sid=int(f['serial'])
        begin=float(f['render_thread_s'])
        assert actual[sid]>0 and float(f['poll_s'])>=begin
        proof+=1
        seq,age,elapsed=byserial[sid]
        if elapsed>=1.25:crossings.setdefault(sid,begin)
        if seq>=0 and age>=1:
            submitted[seq].append((begin,sid))
            width[int(f['scene_w'])]+=1
    assert len(submitted)%6==0 and sorted(submitted)==list(range(len(submitted)))
    durations=[group[-1][0]-group[0][0]for group in submitted.values()]
    distinct=[len(set(v[1]for v in group))for group in submitted.values()]
    rate=(sum(distinct)-len(submitted))/sum(durations)
    gaps=sorted(crossings.values())
    continuous=(len(gaps)-1)/(gaps[-1]-gaps[0])
    delays=[1000*(y-x)for x,y in zip(gaps,gaps[1:])]
    if run is not None:
        assert proof==run['submission']['observer']['passes']
        assert sum(width.values())==run['submission']['overall']['samples']
        near(rate,run['submission']['overall']['unique_per_s'])
        ct=run['continuous']['ue']['total']
        near(continuous,ct['rate'])
        near(q95(delays),ct['p95']);near(max(delays),ct['max'])
        assert sum(x>50.05 for x in delays)==ct['over50']
        many=math.ceil(len(delays)*.01)
        near(1000*many/sum(sorted(delays)[-many:]),ct['low1_per_s'])
        for k,segment in enumerate(run['submission']['segments']):
            near((distinct[k]-1)/durations[k],segment['unique_per_s'])
        shown=run['screen']
        complete=run['coverage']['complete']
    else:
        entry=load(folder/'pixels.json')
        near(rate,entry['ue_rate']);near(continuous,entry['continuous_rate'])
        assert sum(width.values())==entry['samples']
        complete=entry['display_rate']is not None
        shown=load(folder/'summary.json')if complete else None
    positive=defaultdict(dict)
    instants=[]
    for f in records(folder/'present.csv'):
        timestamp=float(f['present_s']);sid=int(f['serial'])
        k,age,_=byserial.get(sid,(-1,0.,0.))
        if timestamp>0 and k>=0 and age>=1:positive[k][timestamp]=sid
        if timestamp>0 and k>=0:instants.append((timestamp,sid))
    assert complete==(shown is not None)
    if shown:
        assert sorted(positive)==sorted(submitted)
        seconds=0;count=0;steady_gaps=[]
        for k,items in positive.items():
            ages=[byserial[v][1]for v in items.values()]
            assert max(ages)-min(ages)>=7.45
            seconds+=max(items)-min(items);count+=len(set(items.values()))-1
            unique={}
            for t,sid in sorted(items.items()):unique.setdefault(sid,t)
            times=list(unique.values())
            steady_gaps.extend(1000*(b-a) for a,b in zip(times,times[1:]))
            near((len(times)-1)/(max(items)-min(items)),shown['segments'][k]['unique_fps'])
        near(count/seconds,shown['overall']['unique_fps'])
        near(q95(steady_gaps),shown['overall']['unique_p95'])
        many=math.ceil(.01*len(steady_gaps))
        near(1000*many/sum(sorted(steady_gaps,reverse=True)[:many]),shown['overall']['low1_per_s'])
        if run:
            # Check the physical rate with all transitions retained. Different
            # callbacks can refer to the same system instant or frame number.
            seen_ids=set();seen_times=set();actual_screen=[]
            for stamp,sid in sorted(instants,key=lambda pair:pair[0]):
                if sid in seen_ids or stamp in seen_times:continue
                seen_ids.add(sid);seen_times.add(stamp)
                if byserial[sid][2]>=1.25:actual_screen.append(stamp)
            total=run['continuous']['screen']['total']
            assert len(actual_screen)==total['frames']
            near((len(actual_screen)-1)/(actual_screen[-1]-actual_screen[0]),total['rate'])
            display_delays=[1000*(b-a)for a,b in zip(actual_screen,actual_screen[1:])]
            near(q95(display_delays),total['p95']);near(max(display_delays),total['max'])
            assert sum(x>50.05 for x in display_delays)==total['over50']
    return dict(segments=len(submitted),proof=proof,rate=round(rate,4),continuous=round(continuous,4),
            screen_valid=bool(complete),positive_times=sum(len(t)for t in positive.values()))
def audit_camera(cost):
    assert cost==load(R/'printload/photo-cost.json')
    traces=list(records(tables/'拍照期间.csv'))
    assert len(traces)==len(cost['trials'])==4
    rates=defaultdict(list);widths=defaultdict(list)
    for i,(trace,trial) in enumerate(zip(traces,cost['trials'])):
        dev=['CPU','Metal','Metal','CPU'][i]
        assert trace['设备']==trial['device']==dev
        assert trace['组名']==trial['source']
        folder=R/trial['source']
        a,b=list(records(folder/'checkpoints.csv'))[-2:]
        start=int(a['submitted'])+6;end=int(b['submitted'])
        assert start==trial['serial_first'] and end==trial['serial_last']
        times={};w={};total=0
        for f in records(folder/'finish.csv'):
            key=int(f['serial'])
            if start<=key<=end:
                total+=1
                times.setdefault(key,float(f['render_thread_s']))
                w.setdefault(key,int(f['scene_w']))
                assert float(f['poll_s'])>=times[key]
        assert total==trial['passes']==int(trace['合成次数'])
        assert len(times)==trial['unique']==int(trace['去重画面数'])
        durations=[(times[s+1]-times[s])*1000 for s in range(start,end)]
        near(q95(durations),float(trace['提交间隔P95毫秒']))
        near(1000*len(durations)/sum(durations),float(trace['UE提交帧每秒']))
        assert sum(d>50.05 for d in durations)==int(trace['超过50毫秒次数'])
        rates[dev].extend(durations);widths[dev].extend(w.values())
    for dev,expected in cost['summary'].items():
        ds=rates[dev]
        near(expected['rate'],1000*len(ds)/sum(ds))
        near(expected['p95'],q95(ds))
        tail=sorted(ds,reverse=True)[:math.ceil(.01*len(ds))]
        near(expected['low1'],1000*len(tail)/sum(tail))
        near(expected['full'],widths[dev].count(1920)*100/len(widths[dev]))
    return {k:len(x) for k,x in rates.items()}
def verify():
    package=load(tables/'本机记录.json');tests=package['tests'];extra=package['benchmark_sizes']
    pairs=[audit_pairs(package[k]) for k in ('paired','previous_paired')]
    assert package['integrity']==load(R/'package-Delivery/integrity.json')
    check=package['recovery']
    assert check==load(R/'recovery-audit.json')
    assert check==dict(**release_checks.properties(),**release_checks.recheck())
    for key,run in tests.items():
        mode=(R/key/'launch.txt').read_text()
        assert run['offscreen']==('-MetalOffscreenOnly' in mode)
        assert run['build']==('交付版' if key.startswith('release-') else '首轮整合版')
        if run['offscreen']:assert run['screen'] is None
        if key.startswith('release-'):
            assert (R/key/'launch.txt').stat().st_mtime>(R/'initial-build/sources.json').stat().st_mtime
            assert 'NILE STREAM requested' in (R/key/'console.log').read_text()
    assert all(len(tests[k]['submission']['segments'])==6 for k in ['release-single','release-singleextra'])
    assert tests['visible-single']['coverage']['complete'] and not tests['visible-singleextra']['coverage']['complete']
    if package['repeat_hour']:
        import longevity
        encore=package['repeat_hour']
        assert encore==load(R/'release-hour/quarters.json')==longevity.blocks(R/'release-hour')
        assert len(tests['release-hour']['scene']['segments'])==240
    if package['release_extended']:
        import longevity
        extended=package['release_extended']
        assert tests['release-soakextra']['offscreen'] and len(tests['release-soakextra']['scene']['segments'])==48
        assert extended==load(R/'release-soakextra/quarters.json')==longevity.blocks(R/'release-soakextra',loops=8,seconds=9)
        rows=list(records(tables/'交付版逐轮.csv'))
        assert len(rows)==8
        for actual,expected in zip(rows,extended['loops']):
            assert int(actual['轮次'])==expected['first_loop']
            near(float(actual['有效间隔数'])/float(actual['时长秒']),expected['rate'])
            near(float(actual['最长间隔毫秒']),expected['worst_ms'])
    if package['replay']:
        import replay_diagnostics
        trial=package['replay']['trial'];retake=package['replay']['replay']
        assert package['replay']==load(R/'pressure/replay.json')==replay_diagnostics.calculate()
        jumps=list(records(tables/'长间隔排查.csv'))
        assert len(jumps)==len(trial['over50'])+len(retake['over50'])
        for series in (trial,retake):
            total=tests[series['source']]['continuous']['ue']['total']
            near(series['overall_max']['ue_gap_ms'],total['max'])
            assert sum(x['组名']==series['source'] for x in jumps)==total['over50']
    assert package['readback']['blender']['count']==9
    assert load(R/'runner-test.json')['ok']
    assert len(list(records(tables/'分段记录.csv')))==sum(len(t['scene']['segments'])for t in tests.values())
    assert len(list(records(tables/'连续运行.csv')))==len(tests)
    assert len(list(records(tables/'窗口与运动.csv')))==len(extra)==6
    assert len(list(records(tables/'游戏拍照.csv')))==4
    if package['hour']:
        hour=package['hour']
        assert hour==load(R/'endurance-hour/quarters.json')
        assert len(hour['loops'])==40 and hour['route_seconds']==15
        points=list(records(tables/'一小时逐轮.csv'))
        assert len(points)==40 and len(tests['endurance-hour']['scene']['segments'])==240
        whole=tests['endurance-hour']['continuous']['ue']['total']
        assert sum(int(x['有效间隔数'])for x in points)==whole['frames']-1
        near(sum(float(x['该轮时长秒']) for x in points),whole['seconds'])
        near(whole['rate'],hour['overall']['rate'],.001)
        for i,row in enumerate(points):
            assert int(row['轮次'])==i+1
            near(int(row['有效间隔数'])/float(row['该轮时长秒']),hour['loops'][i]['rate'])
            near(float(row['全宽帧百分比']),hour['loops'][i]['full'])
    switches=list(records(tables/'切换明细.csv'))
    assert len(switches)==152 and sum(r['跨时代']=='是' for r in switches)==70
    by_number={(r['组名'],int(r['进入段号'])):r for r in switches}
    assert len(by_number)==len(switches)
    for trial in package['motion_cuts']['traces']:
        for entry in tests[trial['name']]['continuous']['ue']['cuts']:
            row=by_number[trial['name'],entry['route']+1]
            assert entry['label']==row['进入动作']
            near(entry['max'],float(row['首秒最长UE提交间隔毫秒']))
    receipts=list(records(tables/'跨时代对照.csv'))
    assert len(receipts)==104
    printed={(r['组名'],int(r['进入段号'])):r for r in receipts}
    assert len(printed)==len(receipts)
    for item in package['resource_trials']:
        assert [row['hint'] for row in item['traces']]==[False,True,True,False]
        for trial in item['traces']:
            folder=R/trial['name']
            assert trial==arrival_cost.run(folder)
            primary=load(folder/'continuous.json')['ue']['cuts']
            assert all(test['peak']==source['max'] and test['label']==source['label']
                       for test,source in zip(trial['cuts'],primary))
            for entry in trial['cuts']:
                if not entry['change']:continue
                row=printed.pop((trial['name'],entry['route']+1))
                near(entry['peak'],float(row['首秒最长UE提交间隔毫秒']))
                near(entry['gpu_first'],float(row['首张场景GPU耗时毫秒']))
                assert (row['资源预载与目标复用']=='开')==trial['hint']
        for k,flag in [('without',False),('with',True)]:
            samples=[t for t in item['traces'] if t['hint']==flag]
            assert arrival_cost.group(samples)==item['summary'][k]
    assert not printed
    result={k:audit(k,v)for k,v in tests.items()}
    result.update({t['source']:audit(t['source'],None)for t in extra})
    assert len(result)==len(tests)+6
    for p in (D/'数据').iterdir():
        text=p.read_text(encoding='utf-8-sig')
        assert not any(a in text for a in ('/Users/','/private/','/var/folders/','TestProfile','launch.txt')),p
    for p in list(D.glob('*.md'))+list(D.glob('*.html')):
        assert '../'not in p.read_text() and '/Users/'not in p.read_text()
    for file,sha in load(R/'runner.json').items():
        assert hashlib.sha256((D/file).read_bytes()).hexdigest()==sha
    byname={k:hashlib.sha256((D/k).read_bytes()).hexdigest()for k in ['实测报告.md','实测报告.html','验收.js','数据/本机记录.json','从这里开始.html','使用说明.html','使用说明.md']}
    record=dict(total_segments=sum(a['segments']for a in result.values()),photo_intervals=audit_camera(package['photo_load']),
        proof_draws=sum(a['proof']for a in result.values()),files=byname,checks=result,paired=pairs,passed=True)
    (R/'readings-audit.json').write_text(json.dumps(record,indent=2,ensure_ascii=False))
    print('PASS',len(result),'runs',record['total_segments'],'segments',record['proof_draws'],'fence/drain draw receipts')
if __name__=='__main__':verify()

