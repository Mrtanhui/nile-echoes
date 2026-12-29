from pathlib import Path
from PIL import Image,ImageStat
import sys,csv,json
def read(file):
    with file.open()as h:return list(csv.DictReader(h))
root=Path(__file__).resolve().parents[1]
name=sys.argv[1];results={}
for test,w,h,limit in [('first',0,0,1920),('small',1280,720,1920),('tall',1728,1118,1920),('wide',2560,1440,1920),('fixed',2560,1440,2560)]:
    folder=root/'Reports'/(name+'-'+test)
    assert (folder/'exit.txt').read_text().strip()=='0'
    shots=read(folder/'checkpoints.csv')
    record=next(x for x in shots if x['shot']=='first')
    image=Image.open(folder/'first.png');image.load()
    view=image.size
    if w:assert view==(w,h),(test,view,w,h)
    image.thumbnail((520,320))
    assert ImageStat.Stat(image.convert('L')).stddev[0]>10.
    drawable=read(folder/'finish.csv')
    assert len(drawable)>20
    output={(int(x['out_w']),int(x['out_h'])) for x in drawable}
    assert len(output)==1
    target=next(iter(output))
    assert target[0]<=min(limit,view[0])+1 and target[1]<=min(view[1],1600)+1
    assert abs(target[0]/target[1]-view[0]/view[1])<.003
    assert all(float(x['poll_s'])>=float(x['render_thread_s'])>0 for x in drawable)
    assert set((int(x['view_w']),int(x['view_h'])) for x in drawable)=={view}
    actual=int(record['scene_w']),int(record['scene_h'])
    if test=='fixed':assert target==actual==view
    if test=='wide':assert target==(1920,1080)
    results[test]=dict(backbuffer=view,scene=actual,ui=target,quality=int(record['quality']),confirmed=len(drawable))
    print(test,results[test])
(root/'Reports'/(name+'-windows.json')).write_text(json.dumps(results,indent=2))
