#!/bin/bash
# Run with bash, with every part in the same directory as this script.
set -euo pipefail
cd -- "$(dirname -- "$0")"
target=NileEchoes-4.0.0-Mac.zip
test_hash() {
    if [[ ! -f "$1" || -L "$1" ]]; then echo "缺少文件或遇到链接 $1" >&2; exit 1; fi
    actual=$(/usr/bin/shasum -a 256 "$1")
    if [[ "${actual%% *}" != "$2" ]]; then echo "校验失败，请重新下载 $1" >&2; exit 1; fi
}
if [[ -e "$target" || -L "$target" ]]; then
    test_hash "$target" 002c761d2b70ae3d7151c50389cd810967e0dfba4b838d329365ed99b288a69d
    echo "已存在完整的 $target，无需重复合并。"
    exit 0
fi
echo '正在检查分卷，请稍候。'
test_hash NileEchoes-4.0.0-Mac.zip.001 c392ada3caa04b5611047d852baff3e7047fdfef76fa8f7826c66efdd9270a6d
test_hash NileEchoes-4.0.0-Mac.zip.002 e076add89ad331005db3ad692a33165a02a13dfa8a3c96ec959358d60236755e
temporary=$(/usr/bin/mktemp "./.$target.XXXXXXXX")
trap '/bin/rm -f -- "$temporary"' EXIT
/bin/cat NileEchoes-4.0.0-Mac.zip.001 NileEchoes-4.0.0-Mac.zip.002 > "$temporary"
test_hash "$temporary" 002c761d2b70ae3d7151c50389cd810967e0dfba4b838d329365ed99b288a69d
/bin/ln "$temporary" "$target"
echo "合并和 SHA-256 校验通过。请双击 $target 解压。"
