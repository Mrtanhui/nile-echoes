#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
folder="${1:-$PWD/Delivery}"
test -s "$folder/从这里开始.html"
folder="$(cd "$folder";pwd)"
trace=verified
flags=()
if [[ "${2:-}" = draft ]];then flags=(draft); trace=layout;fi
out=Reports/edition
if [[ "$folder" != "$PWD/Delivery" ]]; then out=Reports/edition-copy;fi
mkdir -p Build "$out"
xcrun clang++ -std=c++20 -fobjc-arc -O2 -framework Cocoa -framework WebKit Tools/OfflineGuide.mm -o Build/OfflineGuide
Build/OfflineGuide "$folder" "$PWD/$out/webkit-$trace.json" ${flags[@]+"${flags[@]}"}
