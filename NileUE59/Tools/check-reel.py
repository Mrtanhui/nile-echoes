"""Verify that every frame in the fixed-step movie is a distinct game submission."""
import sys,json,csv,struct
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
base=Path(sys.argv[1]);count=int(sys.argv[2]);series=sys.argv[3]
n=8 if series=='cast' else 6
def read(f):
    with (base/f).open() as h:return list(csv.DictReader(h))
rows=read('engine.csv')
cues=read('cues.csv')
from movie_frames import sources
pictures=sorted(sources(base).glob('frame-*.png'))
assert (base/'exit.txt').read_text().strip()=='0'
assert len(rows)==len(pictures)==len(cues)==n*count,(len(rows),len(pictures),len(cues),n*count)
assert len({r['submitted'] for r in rows})==len(rows)
assert all(int(r['skipped'])==0 for r in rows)
labels=['street','car','night','shore','row','moon']
if series=='extra':labels=['driver','horse','cart','room','giza','turn']
if series=='cast':labels=['karim','nour','samir','maya','old 1','old 2','old 3','old 4']
cols=6
width,height=288,162
sheet=Image.new('RGB',(cols*width,n*(height+21)),(12,19,22))
ink=ImageDraw.Draw(sheet)
results=[]
for k in range(n):
    images=[]
    lo=count*k;sub=cues[lo:lo+count]
    for j in range(count):
        i=lo+j;r=rows[i];path=pictures[i]
        assert path.stem==f'frame-{i:06d}'
        with path.open('rb') as f:
            hdr=f.read(24)
        assert hdr[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>II',hdr[16:24])==(1920,1080),str(path)
        assert int(r['route'])==k and abs(float(r['local_s'])-j/60.)<.00001,(r['route'],r['local_s'],j)
        assert r['quality']=='2' and r['scene_w']=='1920' and r['scene_h']=='1080'
        assert int(r['page'])==1
    for col in range(cols):
        j=round((count-1)*(.055+.91*col/(cols-1)))
        with Image.open(pictures[lo+j]) as frame:
            frame=frame.convert('RGB')
            frame.thumbnail((width,height),Image.Resampling.LANCZOS)
            images.append(np.array(frame).astype(float))
            sheet.paste(frame,(col*width,k*(height+21)))
            ink.text((col*width+5,k*(height+21)+height+2),f'{k}   {labels[k]}    {j:03d}    {j/60:.2f}s',fill=(237,223,199))
    distance=float(np.mean(np.abs(images[-1]-images[0])))
    assert distance>.015,(k,distance)
    results.append(dict(id=k,name=labels[k],frames=count,sampled_difference=round(distance,3),
        sounds=sorted(set(s for cue in sub for s in (cue['music'],cue['vehicle'],*cue['events'].split())if s))))
sheet.save(base/'motions.jpg',quality=93)
summary=dict(source=base.name,category=series,rate=60,count=count,distinct_submissions=len(rows),output=[1920,1080],tracks=results)
(base/'movie.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False))
print('PASS',base.name,len(rows),'native UE output frames at fixed simulation step, no duplicate submissions')
