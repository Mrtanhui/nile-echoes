"""Offline integrity/readback checks of the game, art, maps and game assets."""
import hashlib,json,sys,re,subprocess,plistlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
app=ROOT/(sys.argv[1] if len(sys.argv)>1 else 'Delivery/尼罗河回声.app')
dest=ROOT/'Reports'/('package-'+app.parent.name)
dest.mkdir(exist_ok=True)
def read(name):return json.loads((ROOT/name).read_text())
def digest(p):
    d=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):d.update(block)
    return d.hexdigest()
def verify(folder,checkfile):
    total=n=0
    for line in checkfile.read_text().splitlines():
        if not line.strip():continue
        expected,path=line.split('  ',1)
        p=folder/path
        assert p.is_file() and folder.resolve() in p.resolve().parents and digest(p)==expected,p
        n+=1;total+=p.stat().st_size
    print('Verified',folder.name,n,'files,',total,'bytes')
    return dict(files=n,bytes=total,list_sha256=digest(checkfile))
def command(*cmd):
    a=subprocess.run(cmd,capture_output=True,text=True)
    if a.returncode:raise ValueError(a.stderr[:420])
    return a.stdout.strip()
def relative_files(p):
    files={}
    for f in sorted(p.rglob('*')):
        if not f.is_file() or f.name.startswith('.'):continue
        assert p.resolve() in f.resolve().parents,f
        files[f.relative_to(p).as_posix()]=f
    return files
def uuid(p):
    s=command('xcrun','dwarfdump','--uuid',str(p))
    return re.search('UUID: ([A-F0-9-]+) ',s,re.I)[1]
status={}
contents=app/'Contents';macro=plistlib.loads((contents/'Info.plist').read_bytes())
assert macro['CFBundleIdentifier']=='local.nile.echoes.ue59'
assert macro['CFBundleExecutable']=='Nile-Mac-Shipping'
executable=contents/'MacOS'/macro['CFBundleExecutable']
command('codesign','--verify','--strict','--deep',str(app))
arch=command('lipo','-archs',str(executable))
assert 'arm64' in arch
packid=uuid(executable)
assert packid==uuid(ROOT/'Game/Binaries/Mac/Nile-Mac-Shipping')
assert read('Game/Nile.uproject')['EngineAssociation']=='5.9'
status['application']=dict(name=app.name,version=macro['CFBundleShortVersionString'],architecture=arch,
  bytes=sum(f.stat().st_size for f in app.rglob('*') if f.is_file()),signature='local ad hoc, strict deep verified',uuid=packid)
print('Verified version and architecture',status['application'])
status['blender']=verify(ROOT/'Art',ROOT/'Art/Checks/成品校验.sha256')
status['workshop']=verify(ROOT/'Game/Content/NileWorkshop',ROOT/'Verification/Records/NileWorkshop.sha256')
assert status['workshop']['files']==752 and read('Verification/Records/ProjectReadback.json')['ok']
assert read('Reports/TwoStars-map.json')['ok']
source=ROOT/'Game/Content/River';live=contents/'UE/Nile/Content/River'
a,b=relative_files(source),relative_files(live)
assert set(a)==set(b),(set(a)-set(b),set(b)-set(a))
disk={}
for key in a:
    ha=digest(a[key]);hb=digest(b[key])
    assert ha==hb,key
    disk[key]=ha
listing=dest/'River.sha256'
listing.write_text(''.join(f'{value}  {path}\n' for path,value in disk.items()))
for file in ['street','hero','river','night']:
    name=file+'.jpg'
    assert disk['Cinema/Gallery/'+name]==digest(ROOT/'Art/Runtime/Gallery'/name)
for index,p in enumerate(read('Reports/portraits.json')):
    assert disk[f'Cinema/Gallery/person{index}.jpg']==p['game_digest']
assert disk['Light.metal']==digest(ROOT/'Bridge/Core/Light.metal')
for m in (ROOT/'Bridge/Blender').glob('*.py'):
    assert disk['Blender/'+m.name]==digest(m),m.name
for era,result in read('Reports/groom.json').items():
    assert disk['Groom-'+era+'.raw']==result['sha256']
assert disk['Portrait-grade.raw']==read('Reports/atelier.json')['sha256']
for name in ['detail.raw','paint.raw']:
    report=read('Reports/paint.json')[name]
    with (live/'Data'/name).open('rb') as f:
        assert hashlib.sha256(f.read(57*4194304)).hexdigest()==report['sha256_of_first_57']
        assert hashlib.sha256(f.read()).hexdigest()==report['plate_sha256']
assert disk['WorkshopAllowed.json']==digest(ROOT/'Verification/WorkshopAllowed.json')
status['assets']=dict(files=len(disk),bytes=sum(f.stat().st_size for f in a.values()),list_sha256=digest(listing),data_verified=True)
status['map']=dict(name='TwoStars',verified=True,sha256=digest(ROOT/'Game/Content/NileGame/Maps/TwoStars.umap'))
status['ok']=True
(dest/'integrity.json').write_text(json.dumps(status,ensure_ascii=False,indent=2))
print('PASS staged assets and source',len(a),'matching files. Report:',dest/'integrity.json')
