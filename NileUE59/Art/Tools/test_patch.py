"""Test the atlas integration entry point on a disposable destination."""
from pathlib import Path
import json, os, hashlib, shutil, tempfile, subprocess, sys
A=Path(__file__).resolve().parents[1]
S=A.parents[1]/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources/Data/detail.raw'
cmd=A/'Runtime'/'patch_detail.py'
profile=json.loads((cmd.parent/'manifest.json').read_text())
size=4*1024*1024
def call(src,dst,expected):
    p=subprocess.run([sys.executable,str(cmd),'--source',str(src),'--dest',str(dst)],capture_output=True,text=True)
    assert (p.returncode==0)==expected,(p.stderr,p.stdout)
    return json.loads(p.stdout) if expected else p.stderr.strip().splitlines()[-1]
with tempfile.TemporaryDirectory(prefix='atlas-',dir=str(A/'Checks')) as work:
    root=Path(work)
    dst=root/'detail.raw'
    result=call(S,dst,True)
    result.pop('atlas')
    changed=set()
    def validate():
        with S.open('rb') as src, dst.open('rb') as out:
            h1,h2=hashlib.sha256(),hashlib.sha256()
            for i in range(profile['layer_count']):
                s=src.read(size);d=out.read(size)
                assert len(s)==len(d)==size
                if s!=d:changed.add(i)
                assert s[3::4]==d[3::4]
                h1.update(s);h2.update(d)
            assert h1.hexdigest()==profile['source_sha256'] and h2.hexdigest()==profile['patched_sha256']
            assert not src.read(1) and not out.read(1)
            assert changed=={x['index'] for x in profile['layers']}
    validate()
    result.update(source_sha256=profile['source_sha256'],indices=sorted(changed),all_ao_equal=True)
    call(S,dst,True)
    validate()
    result.update(repeat=True)
    # Alias tests use disposable copies only.
    test=root/'copy.raw'
    shutil.copyfile(S,test)
    symlink=root/'symlink.raw';symlink.symlink_to(test)
    hardlink=root/'hardlink.raw';os.link(test,hardlink)
    errors=[call(test,x,False) for x in (test,symlink,hardlink)]
    assert symlink.is_symlink() and hardlink.samefile(test)
    errors.append(call(dst,root/'foreign.raw',False))
    assert not (root/'foreign.raw').exists()
    foreign=root/'unknown.raw';foreign.write_bytes(b'other data')
    errors.append(call(test,foreign,False))
    assert foreign.read_bytes()==b'other data'
    result.update(negative_tests=errors)
    assert len(list(root.glob('*.part')))==0
proof=json.dumps(result,ensure_ascii=False,indent=2)
(A/'Checks'/'patch.json').write_text(proof+'\n')
print(proof)
