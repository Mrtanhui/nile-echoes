"""Verify the locally authored Four Travellers Cycles originals, then package Mac previews."""
from pathlib import Path
import hashlib,json,struct,subprocess,os,tempfile
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT.parent/'Nile-光影试玩-01/Blender-四位旅人'
DST=ROOT/'Game/Content/River/Cinema/Gallery'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
    DST.mkdir(exist_ok=True,parents=True)
    report=[]
    for index,lead in enumerate(('卡里姆','努尔','萨米尔','玛雅')):
        entries=list((SRC/'成图').glob(f'{index+1:02d}-{lead}-*.png'))
        assert len(entries)==1
        p=entries[0]
        info=json.loads((SRC/'核验'/(p.stem+'-final.json')).read_text())
        with p.open('rb')as f:header=f.read(32)
        assert header[:4]==b'\x89PNG' and struct.unpack('>II',header[16:24])==(3840,2160)
        assert info['actor']==lead and digest(p)==info['sha256']
        target=DST/f'person{index}.jpg'
        with tempfile.TemporaryDirectory(dir=ROOT/'Build') as work:
            shot=Path(work)/target.name
            subprocess.run(['sips','-Z','2560','-s','format','jpeg','-s','formatOptions','96',str(p),'--out',str(shot)],check=True,stdout=subprocess.DEVNULL)
            assert digest(p)==info['sha256'] and shot.stat().st_size>100000
            os.replace(shot,target)
        report.append({'lead':lead,'name':p.stem,'file':str(p.relative_to(ROOT.parent)),'game':str(target.relative_to(ROOT)),'samples':info['samples'],'eye':info['eye_ndc'],'art_digest':info['sha256'],'game_digest':digest(target)})
    (ROOT/'Reports/portraits.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('Verified four original 4K portraits and exported 2560 x 1440 album copies.')
if __name__=='__main__':verify()
