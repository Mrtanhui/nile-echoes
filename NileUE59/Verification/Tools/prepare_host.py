"""Prepare only a missing stand-alone editor content copy from the verified main project."""
import os,shutil,tempfile
from pathlib import Path
from verify_copy import verify
here=Path(__file__).resolve().parents[1]
primary=here.parent/'Game/Content/NileWorkshop'
target=here/'WorkshopHost/Content/NileWorkshop'
summary=verify(primary)
if target.exists() or target.is_symlink():
    if target.is_symlink():raise SystemExit('独立工程目录是链接，未写入。')
    if verify(target)!=summary:raise SystemExit('独立工程含有改动。已保留，不覆盖。')
    print('Verified the existing stand-alone workshop',summary['files'])
else:
    target.parent.mkdir(parents=True,exist_ok=True)
    tmp=Path(tempfile.mkdtemp(dir=target.parent,prefix='.workshop-copy-'))
    for line in (here/'Records/NileWorkshop.sha256').read_text().splitlines():
        rel=line.split('  ',1)[1]
        src=primary/rel;dst=tmp/rel
        assert primary.resolve() in src.resolve().parents and tmp.resolve() in dst.resolve().parents and not dst.exists()
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(src,dst)
    assert verify(tmp)==summary and not target.exists() and not target.is_symlink()
    tmp.rename(target)
    print('Created stand-alone workshop',summary['files'])
