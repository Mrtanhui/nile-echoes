#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
base="$PWD/../Nile-光影试玩-01"
origin="$base/试玩/尼罗河回声·光影试玩.app/Contents/Resources"
whichBuild="${1:-after}"; testId="${2:-compile}"
[[ "$whichBuild" == "before" || "$whichBuild" == "after" || "$whichBuild" == "stages" ]] || exit 64
[[ "$testId" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
if [ "$whichBuild" = before ];then directory="$base/Src";assets="$origin";flags=-DNILE_CURRENT=0;else directory="$PWD/Bridge/Core";assets="$PWD/Game/Content/River";flags=-DNILE_CURRENT=1;fi
driver=Tools/NileBench.mm
if [ "$whichBuild" = stages ];then
    directory="$PWD/Build/StageProfiling"
    driver="$directory/NileBench.mm"
    if [ "$testId" = compile ]; then python3 Tools/profile-stages.py; fi
fi
exe="$PWD/Build/bench-$whichBuild"
if [ "$testId" = compile ]; then
    export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
    mkdir -p Build/Modules
    xcrun clang++ "$flags" -I"$directory" -arch arm64 -std=c++20 -mmacosx-version-min=14.0 -fobjc-arc -fmodules -fmodules-cache-path="$PWD/Build/Modules" -ffp-contract=fast -O3 -Wno-deprecated-declarations -Wno-deprecated-anon-enum-enum-conversion -Wno-sign-compare "$driver" -framework Metal -framework MetalKit -framework AppKit -framework AVFoundation -framework Foundation -framework CoreVideo -framework QuartzCore -framework CoreGraphics -framework CoreText -framework ImageIO -framework AudioToolbox -framework CoreMedia -lcompression -o "$exe"
    exit
fi
folder="$PWD/Reports/$testId"
if [ -d "$folder" ];then echo "Output exists, use a fresh test id";exit 64;fi
mkdir -p "$folder"
"$exe" "$assets" "$folder" "${3:-1920}" "${4:-30}" "${5:-12}" "${6:-1}" 2>&1 | tee "$folder/result.log"
