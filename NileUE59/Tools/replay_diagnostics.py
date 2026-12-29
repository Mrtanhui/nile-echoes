"""Inspect the frame gap and fresh-process replay without assigning an OS cause."""
import csv,json,math
from pathlib import Path
R=Path(__file__).resolve().parents[1]/'Reports'
def read(p):return json.loads(p.read_text())
def rows(p):
    with p.open()as f:yield from csv.DictReader(f)
def inspect(key,loops):
    folder=R/key
    assert (folder/'exit.txt').read_text().strip()=='0'
    args=(folder/'launch.txt').read_text().split()
    for item in ('-NileExtended','-NileMeasure','-NileMemory','-NileQuality=1','-NileRouteSeconds=9',
        '-NileLoops='+str(loops),'-RenderOffScreen','-MetalOffscreenOnly'):assert item in args
    log=(folder/'console.log').read_text()
    assert log.count('NILE STREAM requested')==1
    restores=log.count('NILE STREAM resumed after normal pressure')
    assert 'NILE FRAME FAILED' not in log and 'NILE BOOT FAILED' not in log
    memory=list(rows(folder/'memory.csv'))
    allocation_edges=[]
    for a,b in zip(memory,memory[1:]):
        if abs(int(a['metal_bytes'])-int(b['metal_bytes']))<52*2**20:continue
        allocation_edges.append([float(b['engine_s']),round(int(a['metal_bytes'])/2**20,1),round(int(b['metal_bytes'])/2**20,1)])
    g={int(row['serial']):row for row in rows(folder/'metal.csv')}
    owners={}
    for row in rows(folder/'engine.csv'):owners.setdefault(int(row['submitted']),row)
    spent=[];selected=set();prev=None
    for row in rows(folder/'finish.csv'):
        sid=int(row['serial'])
        if sid in selected:continue
        selected.add(sid)
        if float(owners[sid]['engine_s'])<1.25:continue
        if prev is not None:
            gap=(float(row['render_thread_s'])-float(prev['render_thread_s']))*1000
            spent.append((gap,int(prev['serial']),sid,float(row['render_thread_s'])))
        prev=row
    ref=read(folder/'continuous.json')['ue']['total']
    assert len(spent)+1==ref['frames'] and round(max(spent)[0],3)==ref['max']
    assert sum(v[0]>50.05 for v in spent)==ref['over50']
    def decode(test):
        delay,prior,sid,end=test
        m=g[sid];o=owners[sid]
        return dict(serial=sid,since_start_s=float(o['engine_s']),route=int(o['route']),loop=1+int(o['route'])//6,
            local_s=float(o['local_s']),new_segment=o['route']!=owners[prior]['route'],ue_gap_ms=round(delay,3),
            scene_gpu_ms=round(1000*(float(m['gpu_end_s'])-float(m['gpu_start_s'])),3),
            begin_to_finish_submit_ms=round(1000*(end-float(m['scene_begin_s'])),3),
            gpu_end_to_finish_submit_ms=round(1000*(end-float(m['gpu_end_s'])),3))
    # Use the same +/-1s window around the initial outlier in both runs.
    area=[row for row in spent if int(owners[row[2]]['route'])==6 and abs(float(owners[row[2]]['local_s'])-2.14106)<=1]
    assert len(area)>10
    first_two=[row for row in spent if int(owners[row[2]]['route'])<12]
    first_two_ms=sum(t[0]for t in first_two)
    return dict(source=key,loops=loops,clock_s=ref['seconds'],pressure_resumes=restores,
        overall_max=decode(max(spent)),over50=[decode(row)for row in spent if row[0]>50.05],
        same_window_max=decode(max(area)),same_window_count=len(area),first_two_rate=1000*len(first_two)/first_two_ms,
        first_two_max_ms=round(max(first_two)[0],3),first_two_over50=sum(r[0]>50.05 for r in first_two),
        allocations_mib=allocation_edges)
def calculate():
    trial=inspect('release-soakextra',8)
    replay=inspect('release-repeatextra',2)
    assert not trial['overall_max']['new_segment'] and trial['overall_max']['route']==6
    assert trial['overall_max']==trial['same_window_max']
    assert trial['pressure_resumes']>=1
    return dict(method='Final UE draw gaps compared without counting repeated serials. Offscreen. Same interval around time 2.14106 +/-1 s in segment 7. Positive GPU-end offset indicates scene complete before UE composite submission.',trial=trial,replay=replay)
def publish():
    value=calculate()
    dest=R/'pressure/replay.json'
    dest.write_text(json.dumps(value,indent=2)+'\n')
    for key in ['trial','replay']:
        x=value[key];print(key,x['first_two_rate'],x['overall_max'],x['same_window_max']['ue_gap_ms'])
    return value
if __name__=='__main__':publish()
