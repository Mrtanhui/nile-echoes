"""Aggregate the two balanced-order paired trials with equal sample counts."""
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec
import json,sys,re
test=Path(sys.argv[1])
spec=spec_from_file_location('ab',Path(__file__).with_name('compare-motion.py'))
mod=module_from_spec(spec);spec.loader.exec_module(mod)
takes=[json.loads((test.parent/(test.name+'-after-'+suffix)/'motion-comparison.json').read_text()) for suffix in 'ab']
outputs=dict(method='1920 × 1080, q1, fixed 60 Hz camera path, scene command buffer, ABBA',
    source=test.name,perBuild=sum(t['perBuild'] for t in takes),eyeMax=max(t['eyeMax'] for t in takes),
    directionMax=max(t['directionMax'] for t in takes))
for key in ('before','after'):
    run_key='baseline' if key=='before' else 'current'
    runs=[mod.take(test.parent/t[run_key]) for t in takes]
    assert all(len(r)==3240 for r in runs)
    outputs[key]=mod.analyze(runs[0]+runs[1])
    outputs[key]['individual']=[t[key]['overall'] for t in takes]
    outputs[key]['peakResidentMiB']=[]
    for suffix in 'ab':
        line=(test/(key+'-'+suffix+'.time')).read_text()
        match=re.search(r'(\d+)\s+maximum resident set size', line)
        if match:outputs[key]['peakResidentMiB'].append(round(int(match[1])/(1024*1024),2))
fields=['gpu_mean','gpu_p50','gpu_p95','gpu_p99','cpu_mean','cpu_p95','draws','triangles']
def difference(a,b):return {k:round((b[k]/a[k]-1)*100,3) for k in fields}
outputs['percent']=difference(outputs['before']['overall'],outputs['after']['overall'])
for a,b in zip(outputs['before']['scenes'],outputs['after']['scenes']):
    b['percent']=difference(a,b)
    print(a['label'],a['gpu_mean'],'→',b['gpu_mean'],'ms, P95',a['gpu_p95'],'→',b['gpu_p95'])
print(outputs['percent'])
(test/'paired.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2)+'\n')
