#!/bin/bash
# Download this release's missing parts, check them, and join without overwriting.
set -euo pipefail
cd -- "$(dirname -- "$0")"
target='NileEchoes-4.0.0-Mac.zip'
expected='002c761d2b70ae3d7151c50389cd810967e0dfba4b838d329365ed99b288a69d'
base='https://github.com/Mrtanhui/nile-echoes/releases/download/v4.0.0'
mode="${1:-download}"
case "$mode" in download|--offline) ;; *) echo "Usage: bash $0 [--offline]" >&2; exit 2;; esac
verify() {
    local actual
    [[ -f "$1" && ! -L "$1" ]] || return 1
    actual=$(/usr/bin/shasum -a 256 "$1") || return 1
    [[ "${actual%% *}" == "$2" ]]
}
if [[ -e "$target" || -L "$target" ]]; then
    if verify "$target" "$expected"; then echo "已校验 ${target}，可以解压。"; exit 0; fi
    echo "同名文件校验失败。请先将它移到其他文件夹，已保留原文件。" >&2
    exit 1
fi
temp=''
cleanup() { if [[ -n "$temp" && -f "$temp" ]]; then /bin/rm -f -- "$temp"; fi; }
trap cleanup EXIT
parts=()
while read -r number sha; do
    part="$target.$number"
    echo "检查分卷 $number / 32"
    if [[ ! -e "$part" && ! -L "$part" ]]; then
        if [[ "$mode" == --offline ]]; then echo "缺少 $part" >&2; exit 1; fi
        temp=$(/usr/bin/mktemp "./.$part.XXXXXXXX")
        /usr/bin/curl --disable --fail --location --proto '=https' --proto-redir '=https' \
            --retry 4 --retry-delay 3 --connect-timeout 30 --progress-bar \
            --output "$temp" "$base/$part" </dev/null
        verify "$temp" "$sha" || { echo "下载校验失败，请重试 $part" >&2; exit 1; }
        /bin/ln "$temp" "$part"
        cleanup
        temp=''
    else
        verify "$part" "$sha" || { echo "校验失败，请将 $part 移出此文件夹再重试。" >&2; exit 1; }
    fi
    parts+=("$part")
done <<'CHECKSUMS'
001 416441ebf61300b39eae4d78df5d0936d89ef635e867a40bb31671b06522a2b6
002 6483570fad138c2320a67929e6817502bd6e7b6f9ec5e8b938c88f1106f301a8
003 18a9d4febfa0ed5366d05e1da1980ec256e22b922fb4a473142225aeb46abbd7
004 27c6ca6cb8a35f5bf0bbb63d6bdfff47b5a354c2e815bf8c4063c8e70aff15fc
005 827eb000f2608fad73651a517e03a47b7e58766f1af4fa99bebb33caf99083f3
006 ea68d7e25d6a3c9fc03263247fbc795201c23c5d1c96a07e0f4f0ab39fbc72b3
007 1b367ccf0d554636bc24e4ffee357d5e8cc95cc01cc03aceecb9161a02a9cea0
008 af079d368672a405c9e7af8503b9d3d878b06b420a2d5f115078fa6fdd858c9b
009 cd3c3a6a208ea9d1af2769ba770e65f6fc8669f7bdc67ca9e73842ded06d2a10
010 23c8b0778cd7c71e2d29ca19011039b64b9dac94ac62a455f523df4d3e1af690
011 4567edadf9b4073fdd1e66f66f9a443dcdb336e2a9cfbf9bb789281f3e3bf125
012 a801d70c8fc97cefc21b46767aa5825b5d1c2525cb8d15bad9b1d778a178cab7
013 153db98d13bad81b8feb804478179886b9a046827994e8c1a1097ab323e0ab02
014 5605c5716c3631eb564cdac915f3a0c515eb29af20167211a03a82648bb2f1c1
015 7c5c79da4fd864dcbcf0aea0513b3f6e2c37e0a6fe7f0e9dba8a5d7667ac4e57
016 7eda0d5df539f7a0a5fce2c207aab0d59a9caf3f8ca5efcb86e15a4f2e1f2519
017 0b8805964ed4c00a632c119a0021f43092c591fed5a8907087cd798e03d7a0d7
018 401987093141a2c7660a7966eaf42d60b7d739fb8608d7f49640c5e9d7b58ae2
019 69093a045c35a95676d6dc989bd0c34a3f4d8f16a332f57844d926f8c2f6df79
020 6af58c50d3d30d96098eb2af163dbf5845652b6ef638bf9780783c3caab12fac
021 9b2b960053cb64b06855a68cc6a92b928ad4483f3c5f60fb3968af726d3fc745
022 7d872b7e6ce3803ac0a2a3ae8e584bc676646003ec2570c81616465e301fae91
023 b4e5a31107051038bf8309c8a862da9a287fae5fe7e70fc1dc1c68741e5dd347
024 d124075eaba377804717e85fe7c3b6a3e7dbc5ce321231882689745fd6d32ed2
025 0b2f912d34707b60d414c5c1006bd0107a1bd53087bab096ea28042c06deda61
026 cd12e1b39463fcbacdcc474222dcaa304a1ef4906f4a1a38a0a2ddb7a1191467
027 9ddff76195f5626a80e7934db0c55cc302e18a152745fbd9952afad9820c18ca
028 373b9a7bd1c5050c34fd472685f4376bdec3ad96185ffee8e30f6be7487f1ed2
029 1d30fb576172fbc6f57ff42a89b63838492d2b12e42a0ec0cad397f41494f915
030 353cd85326e1e505b2d83141575d16a76b0c3019f53915a8989bb743594d2eda
031 4751ffd4c0e48f7cf7fd9dfdb214ef221df59d2691d3022715a92292bae87631
032 86a81e32be8401c37b5d131149a25a06bed883baf190fe691ecaef27b3de863e
CHECKSUMS
echo '正在合并并校验完整 ZIP。'
temp=$(/usr/bin/mktemp "./.$target.XXXXXXXX")
/bin/cat "${parts[@]}" > "$temp"
verify "$temp" "$expected" || { echo '合并校验失败。' >&2; exit 1; }
/bin/ln "$temp" "$target"
echo "已校验并生成 ${target}。请双击解压。"
