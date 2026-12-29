"""Drop only the reproducible binary import cache produced by prepare.sh after native checks."""
from pathlib import Path
import json,struct,re
from allowed import D,read,dump
from evidence import CONTENT,sha

def inventory():
    assert read(D/'Records/RebuildAudit.json')=={'source_matches_cached':True,'meshes':735}
    recorded=(D/'Records/NileWorkshop.sha256').read_text().splitlines()
    expected=read(D/'Records/Evidence.json')
    assert expected['native_packages']==dict(Maps=2,Meshes=737,Materials=7,Textures=6)
    assert len(recorded)==752
    for line in recorded:
        h,name=line.split('  ',1)
        assert sha(CONTENT/name)==h,name
    folder=D/'Intermediate'
    if not folder.is_dir():return []
    assert folder.resolve()==folder
    files=[]
    for era in ('modern','old'):
        bank=folder/era
        if not bank.is_dir():continue
        assert bank.resolve()==bank
        for p in sorted(bank.glob('SM_*.nile')):
            if not re.fullmatch('SM_(?:Modern|Old|Cast)_[a-zA-Z0-9_]+[.]nile',p.name):continue
            assert p.resolve()==p and p.is_file() and p.stat().st_nlink==1
            with p.open('rb') as f:magic,nv,nf,stride=struct.unpack('<4I',f.read(16))
            assert magic==0x344C494E and stride==76 and 16+stride*nv+nf*12==p.stat().st_size
            files.append(p)
    detail=folder/'UE_detail.raw'
    if detail.exists():
        assert detail.resolve()==detail and detail.stat().st_nlink==1
        assert sha(detail)==sha(D.parent/'Game/Content/River/Data/detail.raw')
        files.append(detail)
    return files
if __name__=='__main__':
    import sys
    items=inventory()
    result=dict(files=len(items),bytes=sum(p.stat().st_size for p in items),regenerate='bash prepare.sh')
    print(result)
    if sys.argv[1:]==['--release'] and items:
        for p in items:p.unlink()
        dump(D/'Records/ReleasedImportCache.json',result)
