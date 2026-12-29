"""Compare fixed views of the first integrated build with the offscreen final app."""
from pathlib import Path
import csv,json,sys,hashlib
import numpy as np
from PIL import Image
R=Path(__file__).resolve().parents[1]/'Reports'
def shots(name):
    f=R/(name+'-stills')/'checkpoints.csv'
    with f.open()as data:
        return {s['shot']:s for s in csv.DictReader(data)if s['shot']!='boot'}
def pixels(path):
    with Image.open(path)as image:
        assert image.size==(1920,1080)
        return np.asarray(image.convert('RGB')).astype(np.int16)
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run(first,last):
    a,b=shots(first),shots(last)
    assert list(a)==list(b)==['street','river','hero','night']
    result=[]
    for key in a:
        for field in ('eye_x','eye_y','eye_z','aim_x','aim_y','aim_z','fov','era','hero','day','quality','scene_w','scene_h'):
            assert a[key][field]==b[key][field],(field,key)
        files=[R/(k+'-stills')/(key+'.png') for k in (first,last)]
        d=np.abs(pixels(files[0])-pixels(files[1]))
        stats=dict(shot=key,initial_sha256=digest(files[0]),final_sha256=digest(files[1]),
          channels=int(d.size),different=int((d>0).sum()),mae=float(d.mean()),p99=int(np.percentile(d,99)),maximum=int(d.max()))
        print(key,stats['different'],'changed RGB values, MAE',round(stats['mae'],6),'peak',stats['maximum'])
        result.append(stats)
    (R/last/'images.json').write_text(json.dumps(result,indent=2))
    assert all(s['mae']<1 and s['p99']<=4 for s in result)
if __name__=='__main__':run('pictures',sys.argv[1])
