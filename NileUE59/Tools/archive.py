"""Make one offline play-and-render package, not an archive of caches, profiles or logs.

Stage the already verified local application and its companion media, preserving
the executable bit, empty directories and NFC filenames. Verify all data by
streaming a fresh read from the completed zip before publishing the filename.
"""
from pathlib import Path
import zipfile,sys,os,hashlib,stat,json,time,unicodedata
BASE=Path(__file__).resolve().parents[1]
source=BASE/'Delivery'
manifest=source/'文件校验.sha256'
app=source/'尼罗河回声.app'
root='尼罗河回声 · 两颗星'
def digest(file):
    h=hashlib.sha256()
    for part in iter(lambda:file.read(2**20),b''):h.update(part)
    return h.hexdigest()
def checksum(path):
    with path.open('rb')as f:return digest(f)
def label(p):
    return p.relative_to(source).as_posix()
def members():
    for item in sorted(source.rglob('*')):
        assert not item.is_symlink() and source.resolve() in item.resolve().parents,item
        if item==manifest or item.name=='.DS_Store':continue
        assert item.is_dir()or item.is_file()
        assert item.name not in ('Build','Saved','TestProfile','Logs','Intermediate') and item.suffix.lower() not in ('.projectstore','.log','.p12','.pem','.blend1','.key','.mobileprovision','.part'),label(item)
        assert not any(c in label(item) for c in ('\r','\n','\\')),label(item)
        yield item
def required():
    record=json.loads((BASE/'Reports/package-Delivery/integrity.json').read_text())
    assert record['ok'] and record['application']['architecture']=='arm64'
    for item in ['从这里开始.html','实测报告.html','实测报告.md','使用说明.html','使用说明.md','导览.css','导览.js','曲线.js','验收.js','实机漫游.mp4','数据/本机记录.json','尼罗河回声.app/Contents/MacOS/Nile-Mac-Shipping']:
        assert (source/item).is_file(),item
    assert (app/'Contents/MacOS/Nile-Mac-Shipping').stat().st_mode&0o111
    assert len(list((source/'游戏相册').glob('*/Nile.blend')))==4
    assert len(list((source/'Blender').glob('*.blend')))==5
    assert json.loads((BASE/'Reports/edition/verified.json').read_text())['mode']=='full'
    native=json.loads((BASE/'Reports/edition/webkit-verified.json').read_text())
    assert native['full'] and len(native['checks'])==4
    assert all(u['dock']==[1920,540,330] and u['movie']==[1920,1080,3046] for u in native['checks'])
    runner=json.loads((BASE/'Reports/runner.json').read_text())
    assert len(runner)==8 and all(checksum(source/path)==h for path,h in runner.items())
    assert (source/'一键测帧.command').stat().st_mode&0o111
    assert json.loads((BASE/'Reports/packed-projects.json').read_text())['count']==9
    audit=json.loads((BASE/'Reports/readings-audit.json').read_text())
    assert audit['passed'] and all(checksum(source/key)==value for key,value in audit['files'].items())
    assert checksum(source/'实机漫游.mp4')==json.loads((BASE/'Reports/footage-edit/check.json').read_text())['sha256']
    assert checksum(source/'画面/栈桥环视.mp4')==json.loads((BASE/'Reports/quay-sweep/split.json').read_text())['sha256']
    assert json.loads((source/'数据/本机记录.json').read_text())['integrity']==record
    return record
def build(target):
    report=required()
    dest=BASE/target
    assert dest.parent==BASE and dest.suffix=='.zip'
    part=dest.with_suffix('.zip.part')
    check=dest.with_suffix('.zip.sha256')
    assert all(not f.exists()for f in (part,dest,check)), 'Choose an unused final filename.'
    items=list(members());files={label(x):x for x in items if x.is_file()}
    assert sum(x.stat().st_size for x in files.values()if app in x.parents)==report['application']['bytes']
    assert len(set(unicodedata.normalize('NFC',s).casefold() for s in files))==len(files)
    started=time.monotonic()
    digests={k:checksum(v)for k,v in files.items()}
    # Authoring sources are kept separately. The files below are the payload
    # checked when collecting screenshots, Blender projects and original stills.
    for group in ['play','art','album','detail']:
        info=json.loads((BASE/'Reports'/(group+'-media.json')).read_text())
        assert all(digests[k]==r['sha256'] for k,r in info.items()),group
    manifest.write_text(''.join(v+'  '+k+'\n' for k,v in digests.items()))
    digests[label(manifest)]=checksum(manifest)
    files[label(manifest)]=manifest
    print('All delivery sources checked',len(files),'files',flush=True)
    total=sum(x.stat().st_size for x in files.values())
    assert not any(parts.startswith('/')for parts in files)
    with zipfile.ZipFile(part,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=4,allowZip64=True)as arc:
        # Finder handles a single hierarchy with ordinary relative entries.
        arc.write(source,root+'/',compress_type=zipfile.ZIP_STORED)
        count=0
        for path in [*items,manifest]:
            stored=path.is_dir() or path.suffix.lower()in ('.png','.jpg','.jpeg','.mp4','.icns')
            if path.suffix.lower()=='.blend':
                with path.open('rb')as f:stored=f.read(7)!=b'BLENDER'
            arc.write(path,root+'/'+label(path),compress_type=zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)
            count+=1
            if count%250==0:print('Packed',count,'entries',round(part.stat().st_size/2**20),'MiB',flush=True)
    with zipfile.ZipFile(part)as archive:
        assert len(archive.infolist())==len(items)+2
        tree={entry.filename[len(root)+1:]:entry for entry in archive.infolist() if not entry.is_dir()}
        assert set(tree)==set(files)
        for key,e in tree.items():
            path=files[key]
            assert e.file_size==path.stat().st_size,key
            assert stat.S_IMODE(e.external_attr>>16) == stat.S_IMODE(path.stat().st_mode),key
            with archive.open(e,'r')as stream:assert digest(stream)==digests[key],key
    signature=checksum(part)
    part.rename(dest)
    check.write_text(signature+'  '+dest.name+'\n')
    status=dict(files=len(digests),uncompressed=total,zipped=dest.stat().st_size,name=dest.name,
        sha256=signature,manifest=digests[label(manifest)],elapsed_seconds=round(time.monotonic()-started,2),
        entry_checks='All files streamed with matching size, mode, zip CRC and SHA-256',application=report['application'])
    (BASE/'Reports/archive.json').write_text(json.dumps(status,ensure_ascii=False,indent=2))
    print(json.dumps(status,ensure_ascii=False))
if __name__=='__main__':
    if '--list' in sys.argv:
        data=list(members())
        print(len(data),'entries',sum(x.stat().st_size for x in data if x.is_file()),'bytes')
    else:
        build(sys.argv[1]if len(sys.argv)>1 else '尼罗河回声-两颗星-Mac-4.0.0.zip')
