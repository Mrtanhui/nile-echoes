"""Bundle the same local measurement readers that produced the performance report."""
from pathlib import Path
import shutil,hashlib,json
origin=Path(__file__).resolve().parent
dest=origin.parent/'Delivery'
out=dest/'帧率工具'
out.mkdir(exist_ok=True)
entry=dest/'一键测帧.command'
scripts=('player-test','gpu','finish','evaluate','session','transitions','display-coverage')
outputs=[]
for name in scripts:
    src=origin/(name+'.py')
    target=out/src.name
    shutil.copyfile(src,target)
    assert target.read_bytes()==src.read_bytes()
    outputs.append(target)
entry.write_text('''#!/bin/bash
# Optional one-minute offline measurement. Does not modify normal saves.
set -u
cd "$(dirname "$0")" || exit 1
if [[ ! -f "帧率工具/player-test.py" || ! -x "尼罗河回声.app/Contents/MacOS/Nile-Mac-Shipping" ]];then
    echo '请将一键测帧、帧率工具和游戏放在同一个文件夹里。'
    exit 2
fi
code=0
if [[ -x /usr/bin/python3 ]] && /usr/bin/xcode-select -p >/dev/null 2>&1; then
    /usr/bin/python3 -I -B "帧率工具/player-test.py" "$@" || code=$?
else
    echo '可选测试使用本机 Xcode 或命令行工具中的 Python 3。普通游玩不需要它。'
    code=3
fi
if [[ -t 0 && -t 1 ]];then
    printf '\\n按回车键退出。'
    read -r _answer
fi
exit "$code"
''')
entry.chmod(0o755);outputs.append(entry)
items={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()for p in outputs}
(origin.parent/'Reports/runner.json').write_text(json.dumps(items,indent=2,ensure_ascii=False))
print('Installed',len(items),'local files')
