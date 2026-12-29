#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
base="$PWD/../Nile-光影试玩-01"
source="$base/试玩/尼罗河回声·光影试玩.app/Contents/Resources"
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
mkdir -p Build/Modules
xcrun clang++ -I"$base/Src" -arch arm64 -std=c++20 -mmacosx-version-min=14.0 -fobjc-arc -fmodules -fmodules-cache-path="$PWD/Build/Modules" -ffp-contract=fast -O3 -Wno-deprecated-declarations -Wno-deprecated-anon-enum-enum-conversion -Wno-sign-compare Tools/Plates.mm -framework Metal -framework MetalKit -framework AppKit -framework AVFoundation -framework Foundation -framework CoreVideo -framework QuartzCore -framework CoreGraphics -framework CoreText -framework ImageIO -framework AudioToolbox -framework CoreMedia -lcompression -o Build/plates
if [ "${1:-}" = compile ];then exit 0;fi
name="${1:?new ID}"
[[ "$name" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
folder="$PWD/Reports/$name"
mkdir "$folder"
Build/plates "$source" "$folder" "$PWD/Tools/reference_views.json" > "$folder/run.log" 2>&1 || { tail -14 "$folder/run.log";exit 1; }
bash Tools/local-py.sh Tools/plates.py "$folder"
