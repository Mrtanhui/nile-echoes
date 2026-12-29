"""Build an offline comparison sheet from genuine PNG files and render evidence.
A temporary proof is kept separate from the deliverable and cannot replace it.
"""
from pathlib import Path
import hashlib, json, argparse, subprocess, shutil, struct
A=Path(__file__).resolve().parents[1]
src=A.parents[1]/'Nile-光影试玩-01/Blender-写实试渲'
p=argparse.ArgumentParser()
p.add_argument('--proof',action='store_true')
args=p.parse_args()
shots=[
    ('street','01-开罗商业街','卡里姆穿过开罗街头','沥青里的砂砾、车门上的亮边和棕榈树影，在路面上各自留下不同的纹理。','街道与车漆'),
    ('river','02-尼罗河与吉萨','从渡口望向吉萨','从近岸船头的绳结往上看，细波逐渐融进远处的帆影。水面与天空共用西岸日光。','河水与天空'),
    ('hero','03-集市人物近景','玛雅走过集市','焦点落在玛雅靠近镜头的眼睛上。放大可以检查虹膜、细发、领口和肩缝。','人物与织物'),
    ('night','04-照相馆夜街','努尔来到照相馆','相馆的冷光和咖啡馆的琥珀色灯火映在石板上。看风灯下的九重葛与橱窗玻璃。','夜色与橱窗')]
def hashfile(f):
    h=hashlib.sha256()
    with f.open('rb') as stream:
        for d in iter(lambda:stream.read(2**20),b''):h.update(d)
    return h.hexdigest()
def info(path):
    with path.open('rb') as f:head=f.read(26)
    assert head[:8]==b'\x89PNG\r\n\x1a\n'
    w,h,depth,ct=struct.unpack('>2IBB',head[16:])
    assert w*9==h*16 and ct==2
    return w,h,depth
def rel(path):
    return ('../' if args.proof else '')+str(path.relative_to(A))
def copyref(old,dest):
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists():
        try:subprocess.run(['cp','-c',str(old),str(dest)],check=True,stderr=subprocess.DEVNULL)
        except subprocess.CalledProcessError:shutil.copyfile(old,dest)
    assert hashfile(old)==hashfile(dest)
    return rel(dest)
def small(image,preview):
    preview.parent.mkdir(parents=True,exist_ok=True)
    if preview.exists() and preview.stat().st_mtime>image.stat().st_mtime:return
    subprocess.run(['ffmpeg','-loglevel','error','-nostdin','-y','-i',str(image),'-frames:v','1','-vf','scale=1600:-2:flags=lanczos','-q:v','2','-pix_fmt','yuvj444p',str(preview)],check=True)
payload=[]
for key,stem,title,desc,detail in shots:
    ref=copyref(src/'试玩截图'/(key+'.png'),A/'Reference'/(key+'-trial.png'))
    old=copyref(src/'成图'/(stem+'.png'),A/'Reference'/(key+'-cycles.png'))
    proof_name='-seams.json' if key=='hero' else '-proof.json'
    evidence=A/'Checks'/(key+(proof_name if args.proof else '-render.json'))
    log=json.loads(evidence.read_text())
    shot=A/('Studies' if args.proof else 'Frames')/log['frame']
    scene=A/'Scenes'/(stem+'.blend')
    assert hashfile(shot)==log['sha256'] and log['shot']==key
    if not args.proof:
        assert info(shot)==(3840,2160,16)
        check=json.loads((A/'Checks'/(key+'-verify.json')).read_text())
        assert hashfile(scene)==check['scene_sha256']==log['scene_sha256']
        assert max(log['errors'])<.00003 and not log['missing'] and not log['linked_libraries']
        assert check['verified_layers']==log['verified_layers'] and log['devices']
        preview=A/'Preview'/(key+'.jpg')
        small(shot,preview)
    else:preview=shot
    name=stem.split('-',1)[1]
    payload.append(dict(id=key,index=stem[:2],name=name,title=title,desc=desc,detail=detail,
        trial=ref,old=old,image=rel(shot),thumb=rel(preview),scene=rel(scene) if scene.exists() else '',
        evidence=rel(evidence),samples=log['rendered_samples'],fov=round(log['fov'],1),size=info(shot),
        duration=round(log['seconds']),count=log['scene_objects'],version=log['blender'],layers=len(log['verified_layers'])))
frame=A/'Tools/gallery_template.html'
page=frame.read_text().replace('<!--NILE_DATA-->',json.dumps(payload,ensure_ascii=False,separators=(',',':'))).replace('<!--NILE_MODE-->','机位小样' if args.proof else '四景对照')
dest=(A/'Studies/画幅校对.html' if args.proof else A/'四景对照.html')
dest.write_text(page)
print(dest,len(payload),len(page))
