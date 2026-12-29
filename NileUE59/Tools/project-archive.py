"""Portable edition of the UE 5.9 project. Export selected authoring inputs only.

A clean checkout needs the packaged River data and geometry even though UE does
not cook them as UObjects. It does not need a developer's build products, local
profiles, sign-in state, logs, the private old game, or app binaries.
"""
from pathlib import Path
import argparse,hashlib,zipfile,stat,json,time,unicodedata,re,posixpath
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parents[1]
def digest(stream):
    h=hashlib.sha256()
    for b in iter(lambda:stream.read(2**20),b''):h.update(b)
    return h.hexdigest()
def filehash(file):
    with file.open('rb') as f:return digest(f)
def read(path):return json.loads((ROOT/path).read_text())
def inputs():
    chosen={}
    expected={}
    def one(name,sha=None):
        p=ROOT/name
        key=p.relative_to(ROOT).as_posix()
        assert all(not s.startswith('.') or s=='.gitignore' for s in Path(key).parts),key
        assert not p.is_symlink() and p.is_file() and p.resolve()==p,key
        assert not re.search(r'[\r\n\\]',key)
        assert not {'Build','Saved','Binaries','Intermediate','Logs','TestProfile','DerivedDataCache','__pycache__'}.intersection(p.parts),key
        assert p.suffix.lower() not in {'.log','.a','.dylib','.bundle','.o','.key','.p12','.p8','.pem','.mobileprovision','.projectstore','.blend1','.pyc','.bak'},key
        chosen[key]=p
        if sha:expected[key]=sha
    def tree(folder,extensions):
        base=ROOT/folder
        assert base.is_dir(),base
        for path in sorted(base.rglob('*')):
            if path.is_dir() or any(q in path.parts for q in ('__pycache__','.DS_Store')):continue
            if path.name.startswith('.'):continue
            assert path.suffix in extensions,path.relative_to(base)
            one(path)
    def manifest(folder,listing,n):
        lines=(ROOT/listing).read_text().splitlines()
        assert len(lines)==n
        for line in lines:
            checksum,name=line.split('  ',1)
            assert re.fullmatch('[a-f0-9]{64}',checksum)
            one(Path(folder)/name,checksum)
        one(listing)
    for path in ('.gitignore','README.md','Tasks/分工与验收.md','Game/Nile.uproject',
            'Verification/WorkshopHost/NileWorkshopHost.uproject','Verification/WorkshopAllowed.json',
            'Verification/场景工作坊.md','Verification/场景核对.html','Bridge/Reports/verification.json'):
        one(path)
    extensions={'.sh','.py','.cpp','.cs','.h','.hpp','.c','.mm','.m','.usf','.metal','.inl','.html','.cjs','.json','.ini','.md'}
    for directory in ('Game/Config','Game/Source','Game/Shaders','Bridge/Core','Bridge/Blender','Bridge/Tests','Tools',
                      'Verification/Tools','Verification/WorkshopHost/Source','Verification/WorkshopHost/Config'):
        tree(directory,extensions)
    for parent in ['Verification','Bridge']:
        for child in sorted((ROOT/parent).iterdir()):
            if child.is_file() and child.suffix in extensions:one(child)
    tree('Verification/Captures',{'.png','.jpg'})
    # Art/Tools/使用说明.md links to the source framing studies. Include
    # these editable references separately from the locked final frames.
    tree('Art/Studies',{'.png','.html'})
    for key in ('Evidence','GeometryAudit','ProjectReadback','GameCopy','modern','old','glass','photos','characters','GalleryTests','WorkshopEditor','RebuildAudit'):
        one('Verification/Records/'+key+'.json')
    for key in ('TwoStars-map','portraits','groom','atelier','paint','linen','panel-check','native-menu','quay-geometry','quay-sweep/summary','measured/paired','confirm/paired','crossing/comparison','plates/camera-match'):
        one('Reports/'+key+'.json')
    for key in ('era-reuse/pixels','residency-short/entries','residency/entries','printload/photo-cost'):
        one('Reports/'+key+'.json')
    for key in ('initial-build/integrity','initial-build/pixels','initial-build/sources','pressure/release','pressure/replay',
                'recovery-audit','endurance-hour/quarters','endurance-hour/last-quarter','endurance-hour/power-note',
                'recheck/screens','recheck/images','recheck-windows','pictures/screens','pictures-windows'):
        one('Reports/'+key+'.json')
    one('Reports/initial-build/River.sha256')
    for key in ('ship-base','ship-extra','visible-single','visible-singleextra','release-single','release-singleextra',
                'release-soakextra','release-repeatextra','release-hour'):
        folder='Reports/'+key+'/'
        if key in ('release-hour','release-soakextra') and not (ROOT/folder/'continuous.json').is_file():continue
        for part in ('verified','coverage','continuous','gpu-summary'):
            one(folder+part+'.json')
        if read(folder+'coverage.json')['complete']:one(folder+'summary.json')
        if key in ('release-hour','release-soakextra'):one(folder+'quarters.json')
    package=read('Reports/package-Delivery/integrity.json')
    assert package['ok']
    one('Reports/package-Delivery/integrity.json')
    one('Game/Content/NileGame/Maps/TwoStars.umap',package['map']['sha256'])
    for folder,ref,label in [
        ('Art','Art/Checks/成品校验.sha256','blender'),
        ('Game/Content/NileWorkshop','Verification/Records/NileWorkshop.sha256','workshop'),
        ('Game/Content/River','Reports/package-Delivery/River.sha256','assets')]:
        d=package[label]
        assert filehash(ROOT/ref)==d['list_sha256']
        manifest(folder,ref,d['files'])
    assert len(set(unicodedata.normalize('NFC',s).casefold()for s in chosen))==len(chosen)
    return dict(sorted(chosen.items())),expected

def docs(chosen):
    # Keep the paths for reference, but never offer a dead link to a build
    # product, a QA log, or the separate player distribution.
    targets=set(chosen)|{'先读我.md','工程文件.sha256'}
    for key in chosen:
        targets.update(d.as_posix() for d in Path(key).parents)
    result={}
    for key in ['README.md','Bridge/README.md','Tasks/分工与验收.md']:
        folder=posixpath.dirname(key)
        def resolve(match):
            title,path=match.groups()
            if path.startswith(('https://','#')):return match[0]
            target=posixpath.normpath(posixpath.join(folder,unquote(path.split('#')[0])))
            if target in targets:return match[0]
            return title+'（见原工作目录 `'+target+'`）'
        content=re.sub(r'\[([^\]\n]+)\]\(([^)\n]+)\)',resolve,chosen[key].read_text())
        if key=='README.md':
            title,body=content.split('\n',1)
            body=body[body.index('本版以工作区'):]
            content=title+'\n\n**开发工程**　请先阅读 [构建与启动](先读我.md) 和 [分工与验收](Tasks/分工与验收.md)。下文同时记录原工作目录的发布流程。游玩包、测试日志和本机生成文件单独存放。\n\n'+body
        result[key]=content.encode()
    return result

def export(dest,listing=False):
    chosen,required=inputs()
    portable=docs(chosen)
    assert not portable.keys() & required.keys()
    print(len(chosen),'project files',len(required),'locked assets,',sum(p.stat().st_size for p in chosen.values()),'bytes',flush=True)
    if listing:return
    tmp=dest.with_suffix('.zip.part');sig=dest.with_suffix('.zip.sha256')
    assert dest.parent==ROOT and dest.suffix=='.zip'
    assert all(not a.exists()for a in [tmp,dest,sig])
    start=time.monotonic()
    hashes={}
    for name,path in chosen.items():
        sha=hashes[name]=hashlib.sha256(portable[name]).hexdigest() if name in portable else filehash(path)
        assert name not in required or required[name]==sha,name
    print('Release digests checked',flush=True)
    header=(ROOT/'Tools/工程包说明.md').read_text().replace('](../','](').encode()
    assert all(p in chosen for p in re.findall(r'\]\(([^)]+)\)',header.decode()))
    assert '先读我.md' not in hashes and '工程文件.sha256' not in hashes
    hashes['先读我.md']=hashlib.sha256(header).hexdigest()
    manifest=''.join(v+'  '+k+'\n' for k,v in hashes.items()).encode()
    added={'工程文件.sha256':manifest,'先读我.md':header}
    hashes['工程文件.sha256']=hashlib.sha256(manifest).hexdigest()
    prefix='NileUE59/'
    with zipfile.ZipFile(tmp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=4,allowZip64=True) as arc:
        for name,raw in added.items():arc.writestr(prefix+name,raw)
        for i,(name,p) in enumerate(chosen.items()):
            if name in portable:
                arc.writestr(zipfile.ZipInfo.from_file(p,prefix+name),portable[name],compress_type=zipfile.ZIP_DEFLATED)
                continue
            stored=p.suffix.lower() in ('.png','.jpeg','.jpg','.icns','.mp4','.webp')
            if p.suffix.lower()=='.blend':
                with p.open('rb')as f:stored=f.read(7)!=b'BLENDER'
            arc.write(p,prefix+name,compress_type=zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)
            if i%400==0:print(i,round(tmp.stat().st_size/2**20),'MiB',flush=True)
    with zipfile.ZipFile(tmp)as arc:
        assert len(arc.infolist())==len(hashes) and set(arc.namelist())=={prefix+x for x in hashes}
        for name,sha in hashes.items():
            info=arc.getinfo(prefix+name)
            if name in chosen:
                source=chosen[name]
                assert info.file_size==(len(portable[name]) if name in portable else source.stat().st_size)
                assert stat.S_IMODE(info.external_attr>>16)==stat.S_IMODE(source.stat().st_mode),name
            with arc.open(info,'r')as f:assert digest(f)==sha,name
    signature=filehash(tmp)
    tmp.rename(dest)
    sig.write_text(signature+'  '+dest.name+'\n')
    data=dict(files=len(hashes),frozen=len(required),zipped=dest.stat().st_size,name=dest.name,
              sha256=signature,manifest=hashes['工程文件.sha256'],elapsed_seconds=round(time.monotonic()-start,1),
              verification='read back SHA-256, entry CRC and permissions')
    (ROOT/'Reports/project-archive.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print(json.dumps(data,ensure_ascii=False))
if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--list',action='store_true')
    args.add_argument('filename',nargs='?',default='尼罗河回声-两颗星-UE5.9-工程-4.0.0.zip')
    opts=args.parse_args()
    export(ROOT/opts.filename,opts.list)
