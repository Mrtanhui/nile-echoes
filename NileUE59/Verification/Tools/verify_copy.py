"""Verify an editor copy of the 752 native packages against the recorded import."""
from pathlib import Path
import sys,hashlib
from allowed import D,dump
from evidence import sha
def verify(target):
    index=D/'Records/NileWorkshop.sha256'
    rows={n:h for h,n in (line.split('  ',1) for line in index.read_text().splitlines())}
    assert len(rows)==752
    checked=0
    for name,digest in rows.items():
        p=target/name
        if not p.is_file() or sha(p)!=digest:raise ValueError('资源缺少或已修改 '+str(p))
        checked+=p.stat().st_size
    return dict(files=len(rows),bytes=checked,sha256_list=sha(index),matched=True)
if __name__=='__main__':
    primary=D.parent/'Game/Content/NileWorkshop'
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else primary
    report=verify(dest)
    if dest==primary:dump(D/'Records/GameCopy.json',report)
    print(report)
