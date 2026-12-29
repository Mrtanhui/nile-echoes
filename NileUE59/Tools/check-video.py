"""Decode the full preview. Compare first/mid/last on each cut with the source UE frames."""
from pathlib import Path
import json,sys,subprocess,hashlib
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
name=sys.argv[1] if len(sys.argv)>1 else 'footage'
folder=ROOT/'Reports'/(name+'-edit');film=ROOT/'Delivery/实机漫游.mp4'
meta=json.loads((folder/'edit.json').read_text());picked=set()
for shot in meta['edits']:
    start=shot['first'];n=shot['frames'];picked.update((start,start+n//2,start+n-1))
from movie_frames import initial_frame
def frame(n):
    shot=next(x for x in meta['edits']if x['first']<=n<x['first']+x['frames'])
    folder=ROOT/'Reports'/(name+'-'+shot['group'])
    count=json.loads((folder/'movie.json').read_text())['count']
    index=shot['route']*count+shot['src_in']+n-shot['first']
    with Image.open(initial_frame(folder,index))as raw:
        return np.asarray(raw.convert('RGB').resize((320,180),Image.Resampling.LANCZOS)).astype(np.int16)
args=['ffmpeg','-hide_banner','-loglevel','error','-xerror','-threads','4','-i',str(film),'-an','-vf',
      'scale=320:180:flags=lanczos:in_color_matrix=bt709:out_range=full','-pix_fmt','rgb24','-f','rawvideo','-']
job=subprocess.Popen(args,stdout=subprocess.PIPE)
n=0;sd=[];diff=[];means=[];delta={};last=None
sheet=Image.new('RGB',(320*4,180*((len(meta['edits'])+3)//4)))
centers={r['first']+r['frames']//2:i for i,r in enumerate(meta['edits'])}
while True:
    data=job.stdout.read(320*180*3)
    if not data:break
    rgb=np.frombuffer(data,'uint8').reshape(180,320,3);view=rgb.astype('int16')
    sd.append(float(view.std()));means.append(float(view.mean()))
    if last is not None:diff.append(float(np.abs(view-last).mean()))
    last=view
    if n in picked:delta[n]=round(float(np.abs(view-frame(n)).mean()),4)
    if n in centers:
        idx=centers[n];sheet.paste(Image.fromarray(rgb),(320*(idx%4),180*(idx//4)))
    n+=1
assert job.wait()==0 and n==meta['frames']
assert len(delta)==len(picked) and max(delta.values())<5.,delta
assert min(sd)>8 and min(means)>5.
audio=subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(film),'-vn','-f','f32le','-ac','2','-ar','48000','-'])
arr=np.frombuffer(audio,dtype='<f4').reshape(-1,2)
assert abs(len(arr)/48000-meta['duration'])<.05
rms=(np.mean(arr**2,axis=0)**.5);peak=float(np.max(abs(arr)))
assert min(rms)>.015 and peak<1 and np.isfinite(arr).all()
actions=[]
for shot in meta['edits']:
    i=shot['first'];a=shot['frames']
    # Compare adjacent decoded frames only inside a shot, never at a hard cut.
    change=np.array(diff[i:i+a-1])
    assert len(change)==a-1 and change.size>0
    k=int(np.argmax(change))
    clip=arr[i*800:(i+a)*800]
    actions.append(dict(name=shot['shot'],n=a,min_delta=round(float(change.min()),3),
            median_delta=round(float(np.median(change)),3),max_delta=round(float(change[k]),3),
            peak_index=i+k+1,still_count=int((change==0.).sum()),
            rms=round(float(np.mean(clip**2)**.5),5)))
    assert np.median(change)>0. and np.mean(clip**2)**.5>.002,shot
proof=dict(decoded_frames=n,source_comparisons=len(delta),source_mae=delta,peak_mean_error=max(delta.values()),lowest_spatial_sd=round(min(sd),3),
    mean_brightness_range=[round(min(means),3),round(max(means),3)],identical_320_frames=sum(q==0 for q in diff),
    audio_seconds=round(len(arr)/48000,5),peak=round(peak,4),rms=[round(float(v),4)for v in rms],
    shots=actions,sha256=hashlib.sha256(film.read_bytes()).hexdigest())
(folder/'check.json').write_text(json.dumps(proof,indent=2))
sheet.save(folder/'contact.jpg',quality=94)
print('PASS',n,'frames /',len(delta),'source comparisons, maximum MAE',proof['peak_mean_error'],'identical',proof['identical_320_frames'],'audio',proof['audio_seconds'],'peak',proof['peak'])
