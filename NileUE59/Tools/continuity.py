"""Use decoded source images, traced movement and sound to choose shot in/out points."""
from pathlib import Path
import sys,json,subprocess,csv
import numpy as np
from movie_frames import sources
ROOT=Path(__file__).resolve().parents[1]
shots=json.loads((ROOT/'Tools/movie-cuts.json').read_text())
prefix=sys.argv[1];group=sys.argv[2]
folder=ROOT/'Reports'/(prefix+'-'+group)
meta=json.loads((folder/'movie.json').read_text())
series=meta['tracks'];duration=meta['count']
files=sources(folder)
data=list(csv.DictReader((folder/'engine.csv').open()))
cues=list(csv.DictReader((folder/'cues.csv').open()))
assert len(data)==len(cues)==len(series)*duration
out=folder/'changes.csv'
if len(sys.argv)>3 and sys.argv[3]=='--cached':
    q=list(csv.DictReader(out.open()))
    changes=[float(row['delta'])for row in q]
else:
    w,h=192,108
    reader=subprocess.Popen(['ffmpeg','-hide_banner','-v','error','-xerror','-f','image2','-threads','3',
            '-framerate','60','-i',str(files/'frame-%06d.png'),'-vf','scale=192:108:flags=area',
            '-pix_fmt','rgb24','-c:v','rawvideo','-threads','2','-f','rawvideo','-'],stdout=subprocess.PIPE)
    last=None;changes=[]
    while True:
        block=reader.stdout.read(w*h*3)
        if not block:break
        pic=np.frombuffer(block,dtype='uint8').astype(np.int16)
        changes.append(float(np.abs(pic-last).mean()) if last is not None and len(changes)%duration else 0)
        last=pic
    assert reader.wait()==0 and len(changes)==len(data)
    with out.open('w')as stream:
        writer=csv.writer(stream);writer.writerow(['index','shot','local','delta','speed','events'])
        for i,(a,c,d) in enumerate(zip(data,cues,changes)):
            writer.writerow((i,i//duration,i%duration,round(d,4),a['speed'],c['events']))
for k,track in enumerate(series):
    m=duration*k
    vals=np.array(changes[m:m+duration])
    cut=next(x for x in shots if x[0]==group and x[1]==k);a,b=cut[2:4]
    peak=vals.argsort()[::-1][:3];subset=vals[a+1:b]
    print(track['name'],a,b,'in',np.round(np.quantile(subset,[0,.50,.95,1]),2).tolist(),'peak',a+1+int(subset.argmax()),'all',[(int(i),round(float(vals[i]),1))for i in peak],flush=True)
    print('speed',','.join('%.1f'%float(row['speed']) for row in data[m:m+duration:30]))

