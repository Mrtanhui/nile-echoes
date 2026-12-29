#!/usr/bin/env python3
"""Apply the art profile to a fresh copy of the source detail atlas."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import tempfile

HERE=Path(__file__).resolve().parent

def patch(source,dest):
    source=Path(source).expanduser().resolve(strict=True)
    dest=Path(dest).expanduser().absolute()
    if dest.is_symlink() or source==dest.resolve() or (dest.exists() and dest.samefile(source)):
        raise ValueError("不能原地修改图集，也不能写入它的符号链接或硬链接。")
    manifest=json.loads((HERE/'manifest.json').read_text(encoding='utf8'))
    size=manifest['size'][0]*manifest['size'][1]*4
    count=int(manifest['layer_count'])
    if size!=4194304 or count!=57 or source.stat().st_size!=count*size:
        raise ValueError("图集尺寸或图层数量与本版本不一致。")
    layers={row['index']:row for row in manifest['layers']}
    if len(layers)!=len(manifest['layers']) or not set(layers).issubset(range(count)):
        raise ValueError("图层序号无效。")
    dest.parent.mkdir(parents=True,exist_ok=True)
    # Never clobber a similarly named resource from another game or release.
    if dest.exists():
        digest=hashlib.sha256()
        with dest.open('rb') as stream:
            for block in iter(lambda:stream.read(size),b''):
                digest.update(block)
        if digest.hexdigest() not in (manifest['source_sha256'],manifest['patched_sha256']):
            raise ValueError("目标已存在且与原始版本、当前增强版本均不相符。")
    old=hashlib.sha256()
    new=hashlib.sha256()
    tmp=None
    try:
        with source.open('rb') as data, tempfile.NamedTemporaryFile(dir=dest.parent,prefix='.nile-detail-',suffix='.part',delete=False) as out:
            tmp=Path(out.name)
            for k in range(count):
                raw=data.read(size)
                if len(raw)!=size:
                    raise ValueError('图集缺少数据。')
                old.update(raw)
                if k in layers:
                    spec=layers[k]
                    file=(HERE/spec['file']).resolve(strict=True)
                    if file.parent!=(HERE/'Layers').resolve():
                        raise ValueError('图层目录无效。')
                    buf=file.read_bytes()
                    if len(buf)!=size or hashlib.sha256(buf).hexdigest()!=spec['sha256']:
                        raise ValueError(f"图层 {k} 未通过校验。")
                    if raw[3::4]!=buf[3::4]:
                        raise ValueError(f"图层 {k} 的原始遮蔽信息异常。")
                    raw=buf
                out.write(raw)
                new.update(raw)
            if data.read(1) or old.hexdigest()!=manifest['source_sha256']:
                raise ValueError("原始图集与本次游戏资源不匹配。")
            if new.hexdigest()!=manifest['patched_sha256']:
                raise ValueError("新图集未通过完整校验。")
            out.flush()
            os.fsync(out.fileno())
        if dest.is_symlink() or (dest.exists() and dest.samefile(source)):
            raise ValueError("目标已变成原始图集的链接。")
        os.replace(tmp,dest)
        return {'atlas':str(dest),'changed_layers':len(layers),'kept_layers':count-len(layers),'bytes':size*count,'sha256':new.hexdigest()}
    finally:
        if tmp and tmp.exists():
            tmp.unlink()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description='离线合并《尼罗河回声》增强材质，原图集保持只读。')
    parser.add_argument('--source',required=True,type=Path)
    parser.add_argument('--dest',required=True,type=Path)
    args=parser.parse_args()
    try:
        print(json.dumps(patch(args.source,args.dest),ensure_ascii=False,indent=2))
    except (ValueError,OSError,KeyError) as exc:
        parser.error(str(exc))
