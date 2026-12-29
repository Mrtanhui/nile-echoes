"""Compare actual native UE fixed-step draws around the dock camera discontinuity."""
from pathlib import Path
import csv,sys,tempfile,subprocess,os,hashlib,json
import numpy as np
from movie_frames import sources
base=Path(__file__).resolve().parents[1]
traces=base/'Reports';dest=base/'Delivery/画面/栈桥环视.mp4'
old=traces/'Trials-rc7/footage-base';new=traces/'footage-base'
folders=(old,new)
def data(path):
    with path.open() as f:return list(csv.DictReader(f))
meta=[json.loads((folder/'movie.json').read_text())for folder in folders]
assert all(q['tracks'][3]['name']=='shore'and q['rate']==60 and q['count']==330 for q in meta)
n=meta[0]['count'];offset=n*3
records=[data(folder/'engine.csv')[offset:offset+n]for folder in folders]
assert all(len(v)==n for v in records)
for i,(a,b)in enumerate(zip(*records)):
    assert all(a[k]==b[k]for k in ('local_s','route','x','y','z','mode','era','day','hero','first_person','speed','out_w','scene_w'))
    assert abs(float(b['local_s'])-i/60)<.00001
assert min(int(x['scene_w'])for x in records[1])==1920
sweep=json.loads((traces/'quay-sweep/summary.json').read_text())['reference']
ix=sweep['before']['maximum_frame']
assert ix==256
tmp=tempfile.TemporaryDirectory(prefix='nile-camera.')
film=Path(tmp.name)/'camera.mp4'
args=['ffmpeg','-hide_banner','-loglevel','error','-xerror','-y']
for p in folders:
    args+=['-f','image2','-threads','3','-framerate','60','-start_number',str(offset),'-i',str(sources(p)/'frame-%06d.png')]
conv='scale=960:540:in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd,format=yuv420p'
graph=f'[0:v]{conv}[a];[1:v]{conv}[b];[a][b]hstack=inputs=2[v]'
subprocess.run(args+['-filter_complex_threads','3','-filter_complex',graph,'-map','[v]','-an',
    '-frames:v',str(n),'-c:v','libx264','-threads','5','-crf','15','-preset','fast','-g','15',
    '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv',
    '-metadata','title=尼罗河回声 · 同步环视 · 初测与交付','-movflags','+faststart',str(film)],check=True)
info=json.loads(subprocess.check_output(['ffprobe','-v','error','-print_format','json','-show_streams',str(film)]))
assert len(info['streams'])==1
v=info['streams'][0]
assert int(v['nb_frames'])==330 and v['width']==1920 and v['height']==540 and v['r_frame_rate']=='60/1'
assert abs(float(v['duration'])-5.5)<.001
raw=subprocess.check_output(['ffmpeg','-hide_banner','-v','error','-xerror','-i',str(film),
      '-vf','scale=640:180:flags=area','-pix_fmt','gray','-f','rawvideo','-'])
frames=np.frombuffer(raw,dtype='uint8').reshape(n,180,2,320).astype('i2')
between=np.abs(frames[:,:,0]-frames[:,:,1]).mean(axis=(1,2))
adjacent=np.abs(np.diff(frames,axis=0)).mean(axis=(1,3))
assert np.median(between[:180])<1.5 and between[ix]>6
assert adjacent[ix-1][0]>1.4*adjacent[ix-1][1]
summary=dict(frames=n,method='330 original camera pairs, simultaneous 60 Hz fixed game input, 1:2 output scale, no interpolation',
     peak_index=ix,pair_delta_at_peak=round(float(between[ix]),4),matching_median=round(float(np.median(between[:180])),4),
     changes_at_peak=adjacent[ix-1].round(4).tolist(),sha256=hashlib.sha256(film.read_bytes()).hexdigest())
os.replace(film,dest)
(traces/'quay-sweep/split.json').write_text(json.dumps(summary,indent=2))
print('PASS',summary)
