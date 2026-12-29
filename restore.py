#!/usr/bin/env python3
"""Restore missing 4.0.0 assets beside the Git sources. Never replace an existing file."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
GAME = ROOT / 'NileUE59'
RELEASE = json.loads((ROOT / 'release.json').read_text(encoding='utf-8'))
DEV = next(item for item in RELEASE['archives'] if item['name'].endswith('-Dev.zip'))
BUFFER = 4 * 1024 * 1024


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(BUFFER), b''):
            sha.update(chunk)
    return sha.hexdigest()


def verify(path, meta):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != meta['bytes'] or digest(path) != meta['sha256']:
        raise ValueError('文件缺失或校验失败，请单独重新下载 ' + str(path))


def archive(folder, download, repo):
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / DEV['name']
    if target.exists() or target.is_symlink():
        verify(target, DEV)
        return target
    parts = []
    for item in DEV['parts']:
        path = folder / item['name']
        if download and not path.exists() and not path.is_symlink():
            print('正在下载', path.name, flush=True)
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                url = f"https://github.com/{repo}/releases/download/{RELEASE['tag']}/{path.name}"
                subprocess.run(['curl', '--disable', '--fail', '--location', '--proto', '=https',
                                '--proto-redir', '=https', '--retry', '4', '--retry-delay', '3',
                                '--connect-timeout', '30', '--progress-bar', '--output',
                                str(Path(tmp) / path.name), url], cwd=ROOT, check=True)
                verify(Path(tmp) / path.name, item)
                os.link(Path(tmp) / path.name, path)
        else:
            verify(path, item)
        parts.append(path)
    with tempfile.NamedTemporaryFile(dir=folder) as tmp:
        for part in parts:
            with part.open('rb') as data:
                shutil.copyfileobj(data, tmp, BUFFER)
        tmp.flush()
        verify(Path(tmp.name), DEV)
        os.link(tmp.name, target)
    return target


def location(name):
    path = GAME / name
    if not name or name.startswith('/') or '..' in Path(name).parts or path.resolve() != path or GAME not in path.parents:
        raise ValueError('文件路径无效或包含链接 ' + name)
    return path


def inspect(entries):
    missing, changed = [], []
    for name, expected in entries.items():
        target = location(name)
        if not target.exists():
            missing.append(name)
        elif not target.is_file() or digest(target) != expected:
            changed.append(name)
    return missing, changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--from-dir', type=Path, help='本地 Dev 分卷目录或完整 Dev.zip 所在目录，全程离线')
    parser.add_argument('--check', action='store_true', help='只核对 4.0.0 清单，不写入文件')
    parser.add_argument('--repo', default='Mrtanhui/nile-echoes', help='GitHub OWNER/REPO')
    args = parser.parse_args()
    manifest = GAME / '工程文件.sha256'
    entries = {line[66:]: line[:64] for line in manifest.read_text(encoding='utf-8').splitlines()}
    if len(entries) != 2089:
        raise ValueError('请核对 4.0.0 原始清单。')
    missing, changed = inspect(entries)
    if missing and not args.check:
        folder = args.from_dir.expanduser().resolve() if args.from_dir else ROOT / '.cache'
        if args.from_dir and not folder.is_dir():
            raise ValueError('找不到分卷目录 ' + str(folder))
        with zipfile.ZipFile(archive(folder, args.from_dir is None, args.repo)) as bundle:
            print('仅补齐缺失文件', len(missing), flush=True)
            for name in missing:
                target = location(name)
                target.parent.mkdir(parents=True, exist_ok=True)
                info = bundle.getinfo('NileUE59/' + name)
                with bundle.open(info) as src, tempfile.NamedTemporaryFile(dir=target.parent) as out:
                    shutil.copyfileobj(src, out, BUFFER)
                    out.flush()
                    if digest(Path(out.name)) != entries[name]:
                        raise ValueError('解压内容与清单不符 ' + name)
                    os.fchmod(out.fileno(), 0o755 if (info.external_attr >> 16) & 0o111 else 0o644)
                    os.link(out.name, target)
        missing, changed = inspect(entries)
    for name in changed:
        print('与 4.0.0 不同，已保留', name)
    for name in missing[:12]:
        print('缺少', name)
    print(f'原始清单 {len(entries)} 项，匹配 {len(entries)-len(missing)-len(changed)} 项，缺少 {len(missing)} 项，差异 {len(changed)} 项。')
    return 1 if changed or missing else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
