from pathlib import Path
import math,json,csv,sys,hashlib
from PIL import Image
import numpy as np
ROOT=Path(__file__).resolve().parents[1];p=Path(sys.argv[1]);a=json.loads((p/'before.json').read_text())
q=ROOT/'Reports'/((sys.argv[2] if len(sys.argv)>2 else 'pictures')+'-stills')
with (q/'checkpoints.csv').open()as f:b=[row for row in csv.DictReader(f) if row['shot']!='boot']
assert len(a)==len(b)==4
results=[]
for x,y in zip(a,b):
    k=x['key'];assert k==y['shot']
    assert all(x[t]==int(y[t])for t in ('hero','era','day'))
    eye=math.dist(x['eye'],[float(y['eye_'+v])for v in 'xyz'])
    aim=math.dist(x['aim'],[float(y['aim_'+v])for v in 'xyz'])
    fov=abs(float(y['fov'])-x['fov'])
    assert eye<.0002 and aim<.00001 and fov<.002
    src=p/(k+'.png');dst=q/(k+'.png');old=Image.open(src);new=Image.open(dst)
    assert old.size==new.size==(1920,1080)
    ref=Image.open(ROOT/'Art/Reference'/(k+'-trial.png'))
    def sim(u):
        return np.asarray(u.convert('RGB').resize((320,180),Image.Resampling.LANCZOS)).astype(float)
    drift=float(np.abs(sim(old)-sim(ref)).mean())
    result=dict(scene=k,eye_delta_m=eye,aim_delta=aim,fov_delta=fov,reference_preview_mae=drift,
                width=old.width,height=old.height,before_sha=hashlib.sha256(src.read_bytes()).hexdigest(),
                after_sha=hashlib.sha256(dst.read_bytes()).hexdigest())
    print(k,'eye',round(eye,8),'aim',round(aim,8),'vs original @320',round(drift,2))
    results.append(result)
(p/'camera-match.json').write_text(json.dumps(results,indent=2))
