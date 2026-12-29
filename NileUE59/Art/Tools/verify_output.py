"""QA-only readback of full-size Cycles output. Requires NumPy and ffmpeg."""
from pathlib import Path
import argparse, json, hashlib, subprocess, struct, zlib, re
import numpy as np

A=Path(__file__).resolve().parents[1]
KEYS=['street','river','hero','night']
p=argparse.ArgumentParser()
p.add_argument('--key',choices=KEYS)
args=p.parse_args()
def filehash(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for d in iter(lambda:f.read(1<<20),b''):h.update(d)
    return h.hexdigest()
def read(k):return json.loads((A/'Checks'/(k+'.json')).read_text())
def png(path):
    with path.open('rb') as f:
        assert f.read(8)==b'\x89PNG\r\n\x1a\n'
        while True:
            size,name=struct.unpack('>I4s',f.read(8))
            data=f.read(size)
            assert zlib.crc32(name+data)==int.from_bytes(f.read(4),'big')
            if name==b'IHDR':
                w,h,depth,mode,comp,filt,interlace=struct.unpack('>2I5B',data)
                assert mode==2 and not comp and not filt and not interlace
            if name==b'IEND':
                assert f.read()==b''
                break
    frame=subprocess.check_output(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-threads','2','-i',str(path),'-frames:v','1','-f','rawvideo','-pix_fmt','rgb48le','-'])
    a=np.frombuffer(frame,dtype='<u2').reshape(h,w,3)
    y=a[:,:,0].astype('f4')*(.2126/65535.)
    y+=a[:,:,1]*(.7152/65535.)
    y+=a[:,:,2]*(.0722/65535.)
    perc=np.percentile(y,[1,5,50,95,99])
    dark=(a.max(2)==0).mean()
    white=(a.min(2)==65535).mean()
    # Statistics describe each delivered image at its native resolution.
    # Do not use these values as a perceptual score or game performance test.
    return dict(size=[w,h],depth=depth,mean_display_luma=round(float(y.mean()),5),
        display_luma_p1_p5_p50_p95_p99=perc.round(5).tolist(),pure_black_ratio=round(float(dark),8),
        pure_white_ratio=round(float(white),8),unique_green_levels=int(len(np.unique(a[:,:,1]))))
def preview(img,key):
    dst=A/'Preview'/(key+'.jpg')
    dst.parent.mkdir(exist_ok=True)
    if not dst.exists() or img.stat().st_mtime>=dst.stat().st_mtime:
        subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-y','-i',str(img),'-frames:v','1','-vf','scale=1600:-2:flags=lanczos','-q:v','2','-pix_fmt','yuvj444p',str(dst)],check=True)
    return dst
def inspect(k):
    src=read('preflight')['shots'][k]
    data=read(k+'-render')
    build=read(k+'-build')
    check=read(k+'-verify')
    log=(A/'Logs'/(k+'-render.log')).read_text()
    img=A/'Frames'/data['frame']
    assert data['sha256']==filehash(img)
    assert check['scene_sha256']==build['scene_sha256']==data['scene_sha256']==filehash(A/src['scene'])
    assert filehash(Path(src['original']))==src['original_hash']
    assert data['stage']=='render' and data['render']=='CYCLES' and data['bit_depth']==16
    assert data['rendered_camera']==data['camera']==check['camera']
    assert data['rendered_samples']==check['max_samples']
    assert data['dof']==data['rendered_dof']==(k=='hero')
    assert data['devices'] and all(isinstance(name,str) and name for name in data['devices'])
    assert data['verified_layers']==check['verified_layers'] and not data['linked_libraries'] and not data['missing']
    assert 'IMAGE' not in data['compositor'] and 'R_LAYERS' in data['compositor']
    assert 'sky relative difference' in log and 'NILE '+k+' DONE' in log
    if data['devices']!=['CPU']:
        assert all('METAL_'+name in log for name in data['devices'])
    assert len(build['changes']['props'])==6 and max(data['errors'])<.00003
    assert data['materials_linked']==build['changes']['materials']['materials']
    new=png(img)
    assert new['size']==[3840,2160] and new['depth']==16
    assert new['unique_green_levels']>512
    assert new['pure_white_ratio']<.03 and new['pure_black_ratio']<.03
    old=png(A/'Reference'/(k+'-cycles.png'))
    game=png(A/'Reference'/(k+'-trial.png'))
    thumb=preview(img,k)
    peak=[int(s) for s in re.findall(r'Mem: (\d+)M',log)]
    return dict(frame=str(img.relative_to(A)),master=src['scene'],preview=str(thumb.relative_to(A)),
                scene_hash=check['scene_sha256'],frame_hash=data['sha256'],thumbnail_hash=filehash(thumb),
                size_ratio_to_older_cycles=[a/b for a,b in zip(new['size'],old['size'])],
                new=new,older_cycles=old,game_capture=game,device=data['devices'],samples=data['max_samples'],
                adaptive=data['threshold'],render_seconds=data['seconds'],total_seconds=data['total_seconds'],
                camera_error=data['errors'],packed_layers=data['verified_layers'],packed_count=data['packed'],
                linked_materials=data['materials_linked'],objects=data['scene_objects'],max_reported_mb=max(peak) if peak else None)
def overview():
    cmd=['ffmpeg','-loglevel','error','-nostdin','-y']
    for k in KEYS:cmd+=['-i',str(A/'Preview'/(k+'.jpg'))]
    filters=';'.join('[%s:v]scale=960:540:flags=lanczos[v%s]'%(j,j) for j in range(4))
    filters+=';[v0][v1][v2][v3]xstack=inputs=4:layout=0_0|960_0|0_540|960_540[v]'
    cmd+=['-filter_complex',filters,'-map','[v]','-frames:v','1','-q:v','2','-pix_fmt','yuvj444p',str(A/'Preview/四景.jpg')]
    subprocess.run(cmd,check=True)
records={}
for key in ([args.key] if args.key else KEYS):
    row=records[key]=inspect(key)
    print(key,row['frame'],row['render_seconds'],row['new'],flush=True)
    (A/'Checks'/(key+'-output.json')).write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n')
if not args.key:
    overview()
    report=dict(render_seconds=sum(r['render_seconds'] for r in records.values()),
        total_seconds=sum(r['total_seconds'] for r in records.values()),frames=records,
        notes='时长取自同一次 Cycles 静帧渲染。原试玩和旧图仅作同机位参考，均未作为合成底图。亮度为显示编码值，不能作为质量分或游戏帧率。')
    (A/'Checks/output.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
