"""Same-lens RGB deviation and equal-steady-frame geometry (not display speed)."""
import csv,pathlib,sys,numpy as np
from PIL import Image
def read(p):
    data={}
    with open(p/'render.csv') as f:
        for row in csv.DictReader(f): data[row['shot']]=row
    return data
a,b=[pathlib.Path(n) for n in sys.argv[1:3]]
r=read(a);s=read(b)
tot=[0]*4
for name,x in r.items():
    y=s.get(name)
    if y is None:continue
    if not (b/(name+'.png')).is_file():continue
    z=np.asarray(Image.open(a/(name+'.png')).convert('RGB')).astype(np.int16)
    delta=np.abs(z-np.asarray(Image.open(b/(name+'.png')).convert('RGB')))
    stats=[int(d[k]) for k in ('calls','triangles') for d in (x,y)]
    tot=[a+b for a,b in zip(tot,stats)]
    print(f"{name:<11} avg={delta.mean():.5f} p99={np.percentile(delta,99):.1f} max={delta.max():<3d} pixels>3={np.mean(delta.max(2)>3)*100:.3f}%   draws {stats[0]}→{stats[1]} triangles {stats[2]}→{stats[3]}")
if tot[0]:print("Totals:",*tot,"draw cost %.3f%%, geometry cost %.3f%%"%(100*tot[1]/tot[0],100*tot[3]/tot[2]))
