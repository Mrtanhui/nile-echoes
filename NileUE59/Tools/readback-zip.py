"""Check how macOS unpacks the two actual UTF-8 ZIP64 deliverables in fresh locations.
The input archives and local saves are never modified. Writes below the OS temp
directory and two small receipts under Reports.
"""
from pathlib import Path
import hashlib,json,subprocess,tempfile,sys,os,stat,zipfile,unicodedata
root=Path(__file__).resolve().parents[1]
which=sys.argv[1]
assert which in ('project','player')
project=which=='project'
note='project-archive' if project else 'archive'
record=json.loads((root/'Reports'/(note+'.json')).read_text())
zipfile_path=root/record['name']
def hash_file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(2**20),b''):h.update(block)
    return h.hexdigest()
assert zipfile_path.parent==root and zipfile_path.suffix=='.zip'
assert zipfile_path.stat().st_size==record['zipped']
cli=subprocess.check_output(['/usr/bin/shasum','-a','256',str(zipfile_path)],text=True).split()[0]
sig=zipfile_path.with_suffix('.zip.sha256').read_text()
assert cli==record['sha256'] and sig==cli+'  '+record['name']+'\n'
print('Independent SHA-256 OK',which,flush=True)
outer=Path(tempfile.mkdtemp(prefix='NileCopy-'+which+'-'))
# ditto is the macOS archive tool. Keep names and permissions as shipped.
subprocess.run(['/usr/bin/ditto','-x','-k',str(zipfile_path),str(outer)],check=True)
target=outer/('NileUE59' if project else '尼罗河回声 · 两颗星')
assert [target]==list(outer.iterdir()) and target.is_dir()
manifest=target/('工程文件.sha256'if project else '文件校验.sha256')
assert hash_file(manifest)==record['manifest']
required={manifest.name}
for line in manifest.read_text().splitlines():
    digest,path=line.split('  ',1)
    assert path not in required and '..'not in Path(path).parts
    required.add(path)
    p=target/path
    assert p.is_file() and not p.is_symlink() and target.resolve() in p.resolve().parents,path
    assert hash_file(p)==digest,path
assert len(required)==record['files']
names={unicodedata.normalize('NFC',p.relative_to(target).as_posix()) for p in target.rglob('*')if p.is_file()}
assert names=={unicodedata.normalize('NFC',k)for k in required},(len(names),len(required))
if project:
    assert (target/'Game/Nile.uproject').is_file() and (target/'Game/Content/River/Data/modern/world.raw').is_file()
    assert not any((target/p).exists() for p in ['Game/Saved','Game/Binaries','Game/Intermediate','Bridge/libNileBridge.a','Delivery','Build'])
else:
    app=target/'尼罗河回声.app'
    assert os.access(app/'Contents/MacOS/Nile-Mac-Shipping',os.X_OK)
    assert os.access(target/'一键测帧.command',os.X_OK)
    subprocess.run(['/usr/bin/codesign','--verify','--deep','--strict',str(app)],check=True)
    assert len(list(target.rglob('*.blend')))==9
out=root/'Reports'/(which+'-readback.json')
out.write_text(json.dumps(dict(kind=which,verified=True,method='macOS ditto extraction, shasum and file digest comparison',
                count=len(names),sha256=cli,location=str(target)),indent=2,ensure_ascii=False))
print('PASS unpack',len(names),'files verified.',out)

