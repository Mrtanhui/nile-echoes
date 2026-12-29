#!/bin/bash
# Run with bash, with every part in the same directory as this script.
set -euo pipefail
cd -- "$(dirname -- "$0")"
target=NileEchoes-4.0.0-Dev.zip
test_hash() {
    if [[ ! -f "$1" || -L "$1" ]]; then echo "缺少文件或遇到链接 $1" >&2; exit 1; fi
    actual=$(/usr/bin/shasum -a 256 "$1")
    if [[ "${actual%% *}" != "$2" ]]; then echo "校验失败，请重新下载 $1" >&2; exit 1; fi
}
if [[ -e "$target" || -L "$target" ]]; then
    test_hash "$target" 138b2185f6a6ddf61c92459960d901f151f4dcde596d8252a93d93db456b90dd
    echo "已存在完整的 $target，无需重复合并。"
    exit 0
fi
echo '正在检查分卷，请稍候。'
test_hash NileEchoes-4.0.0-Dev.zip.001 bbac26745791f40140ef0739483310a53a81bc0e7b9b22c2a29d55d99059f24a
test_hash NileEchoes-4.0.0-Dev.zip.002 3441fc604b00e14f38e16bdd7675a8b729535e5ce25b60073218cc68d65ef74a
test_hash NileEchoes-4.0.0-Dev.zip.003 e90ff69f9baaecdbe0366b848e1af847bc10646e69787c17c6dbf3770928cd78
test_hash NileEchoes-4.0.0-Dev.zip.004 c964577bd66c05a0cd3a4ea8a0b00a7cb8edf8c48ed5c0827e2bb1be9fe7e17d
temporary=$(/usr/bin/mktemp "./.$target.XXXXXXXX")
trap '/bin/rm -f -- "$temporary"' EXIT
/bin/cat NileEchoes-4.0.0-Dev.zip.001 NileEchoes-4.0.0-Dev.zip.002 NileEchoes-4.0.0-Dev.zip.003 NileEchoes-4.0.0-Dev.zip.004 > "$temporary"
test_hash "$temporary" 138b2185f6a6ddf61c92459960d901f151f4dcde596d8252a93d93db456b90dd
/bin/ln "$temporary" "$target"
echo "合并和 SHA-256 校验通过。请双击 $target 解压。"
