"""Make the delivery folder self-contained for viewing and photo editing on Mac."""
import csv,sys,subprocess,hashlib,shutil,json,os,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];DEST=ROOT/'Delivery';ART=ROOT/'Art';REPORT=ROOT/'Reports'
copy_map={}
def digest(path):
    h=hashlib.sha256()
    with path.open('rb')as f:
        for b in iter(lambda:f.read(2**21),b''):h.update(b)
    return h.hexdigest()
def transfer(path,to):
    dst=DEST/to
    assert path.is_file() and path.stat().st_size and not dst.is_symlink()
    dst.parent.mkdir(parents=True,exist_ok=True)
    h=digest(path)
    if not dst.exists() or digest(dst)!=h:
        temp=dst.with_suffix(dst.suffix+'.partial')
        try:subprocess.run(['cp','-c',str(path),str(temp)],check=True)
        except subprocess.CalledProcessError:shutil.copyfile(path,temp)
        assert digest(temp)==h
        os.replace(temp,dst)
    copy_map[str(to)]=dict(source=str(path.relative_to(ROOT)) if ROOT in path.parents else path.name,bytes=dst.stat().st_size,sha256=h)
    return dst
def preview(image,name,edge=1460):
    dest=DEST/'画面/预览'/f'{name}.jpg'
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.is_file() or dest.stat().st_mtime_ns<image.stat().st_mtime_ns:
        subprocess.run(['sips','-Z',str(edge),'-s','format','jpeg','-s','formatOptions','94',str(image),'--out',str(dest)],check=True,stdout=subprocess.DEVNULL)
    return dest
def manifest(name):
    (REPORT/(name+'-media.json')).write_text(json.dumps(copy_map,ensure_ascii=False,indent=2))
    print(len(copy_map),'media sources verified')
    copy_map.clear()
if 'art' in sys.argv:
    details=json.loads((ART/'Checks/output.json').read_text())['frames']
    for k,v in details.items():
        blend=ART/v['master']
        png=ART/v['frame']
        assert digest(blend)==v['scene_hash'] and digest(png)==v['frame_hash']
        transfer(blend,'Blender/'+blend.name)
        transfer(png,'Blender/'+png.name)
        transfer(ART/'Runtime/Gallery'/(k+'.jpg'),'画面/Cycles/'+k+'.jpg')
        transfer(REPORT/'plates'/(k+'.png'),'画面/原试玩/'+k+'.png')
    transfer(next((ART/'PBR').glob('*.blend')),'Blender/开罗与西岸-29组材质.blend')
    transfer(ART/'Preview/环境材质.png','Blender/环境材质.png')
    transfer(ART/'Preview/四景.jpg','Blender/四景.jpg')
    manifest('art')
if 'play' in sys.argv:
    prefix=os.getenv('NILE_SCREENS','pictures')
    assert re.fullmatch('[a-zA-Z0-9_-]+',prefix)
    proof=json.loads((REPORT/prefix/'screens.json').read_text())
    assert len(proof)==8 and sum(x['checkpoints']for x in proof.values())==90
    for key,names in [('stills',['street','river','hero','night']),('cast',[f'cast-{i:02d}'for i in range(8)]),
          ('input',['input-00','input-01','input-04','input-09','input-11','input-13']),
          ('gallery',['gallery-17','gallery-02']),('extra',['route-00','route-01','route-02','route-03','route-04','route-05']),
          ('lens',['lens-01','lens-04']),('lighting',['lighting-02','lighting-04','lighting-07','lighting-08'])]:
        for item in names:
            src=REPORT/(prefix+'-'+key)/(item+'.png')
            output=transfer(src,'画面/实机/'+src.name)
            preview(output,item,1920 if item=='lighting-08' else 1680 if key!='cast' else 1100)
    manifest('play')
if 'album' in sys.argv:
    shots={}
    prefix=os.getenv('NILE_ALBUM','prints')
    assert re.fullmatch('[a-zA-Z0-9_-]+',prefix)
    for tag,filename in [('draft','01-街角试拍'),('car','02-行车灯'),('river','03-黄昏启航'),('portrait','04-街头人像')]:
        p=REPORT/(prefix+'-'+tag)
        cfg=next(p.rglob('Nile.json'))
        job=json.loads(cfg.read_text());readback=json.loads((cfg.parent/'reopened.json').read_text())
        assert readback['dimensions']==[job['width'],job['height']] and readback['packed']>0
        assert readback['samples']==job['samples']
        for suffix in ['png','blend']:
            file=cfg.with_suffix('.'+suffix)
            # Keep the editable project's original relative //Nile.png path
            # inside its own folder. Artists can render into a new file.
            label='游戏相册/'+filename+'/'+('原片.png' if suffix=='png' else 'Nile.blend')
            dest=transfer(file,label)
            if suffix=='png':preview(dest,'photo-'+tag,1600)
        thumb=transfer(p/'photo-00.png','画面/实机/拍照-'+tag+'.png')
        lines=(cfg.parent/'Blender.log').read_text()
        duration=re.search(r'CYCLES OK .*? ([\d.]+) s',lines)
        assert duration
        shots[tag]=dict(folder=filename,render_s=float(duration.group(1)),**{k:readback[k]for k in
            ('device','objects','packed','dimensions','samples','depth','native_fixtures','vehicle_spots','focus','hair_curves','aperture','bounces','threshold','portrait_materials','garment_seams','min_samples','glossy_bounces')})
    (REPORT/'album.json').write_text(json.dumps(shots,indent=2,ensure_ascii=False))
    manifest('album')
if 'poster' in sys.argv:
    from movie_frames import initial_frame
    src=initial_frame(REPORT/'footage-extra',1994)
    poster=transfer(src,'画面/实机/西岸船影.png')
    preview(poster,'hero-wide',1920)
    manifest('poster')
if 'detail' in sys.argv:
    # Read the exact same view from the pre-sewing and shipping game cameras.
    # Keep the 4K raster at 1:1. No retouching or contrast adjustment.
    from PIL import Image
    import numpy as np
    cfgs=[];stats=[]
    dest=REPORT/'seam-evidence';dest.mkdir(exist_ok=True)
    for label,s in [('细分初测','camera'),('衣片缝合','prints')]:
        p=next((REPORT/(s+'-portrait')).rglob('Nile.json'))
        cfgs.append(json.loads(p.read_text()))
        src=p.with_suffix('.png')
        out=dest/(label+'.png')
        subprocess.run(['sips','-c','393','507','--cropOffset','835','2036',str(src),'--out',str(out)],check=True,stdout=subprocess.DEVNULL)
        with Image.open(src)as image:
            assert image.size==(3840,2160)
            pixels=np.asarray(image.convert('RGB'))[835:1228,2036:2543]
        with Image.open(out)as cut:
            assert cut.size==(507,393)
            delta=np.abs(np.array(cut.convert('RGB')).astype('i2')-pixels)
            assert delta.max()<=1,int(delta.max())
        stats.append(dict(shot=label,dark_appx=int((pixels[165:300,279:390,:].max(axis=2)<45).sum()),sha256=digest(src)))
        transfer(out,'画面/肩部细节/'+out.name)
    assert cfgs[0]==cfgs[1] and stats[0]['dark_appx']>10*stats[1]['dark_appx']
    (REPORT/'seam-evidence.json').write_text(json.dumps(dict(camera_match=True,region=[2036,835,507,393],images=stats),indent=2,ensure_ascii=False))
    manifest('detail')
