"""Pixel differences for two runs of the same movement and camera."""
import sys,json,numpy as np
from PIL import Image
from pathlib import Path
a,b=map(Path,sys.argv[1:3])
def frame(path):
    with Image.open(path) as im:return np.asarray(im.convert('RGB'),dtype=np.int16)
result={}
for x in sorted(a.glob('*-[123].png')):
    if not (b/x.name).is_file():continue
    orig=frame(x);dest=frame(b/x.name)
    assert orig.shape==dest.shape
    d=np.max(np.abs(orig-dest),axis=2)
    result[x.name]=dict(mean=round(float(d.mean()),6),p99=int(np.quantile(d,.99)),peak=int(d.max()),over3=round(float((d>3).mean()*100),5),over16=int((d>16).sum()))
assert len(result)==18
print('Frames',len(result),'mean of maximum channel error',round(np.mean([r['mean'] for r in result.values()]),5))
for k in sorted(result,key=lambda k:-result[k]['mean'])[:4]: print(k,result[k])
(b/('rgb-vs-'+a.name+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2))
