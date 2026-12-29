#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
if [[ "${1:-compile}" = compile ]]; then
    export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
    mkdir -p Build/Modules
    xcrun clang++ -IBridge/Core -arch arm64 -std=c++20 -mmacosx-version-min=14.0 -fobjc-arc -fmodules -fmodules-cache-path="$PWD/Build/Modules" -ffp-contract=fast -O3 -Wno-deprecated-declarations -Wno-deprecated-anon-enum-enum-conversion -Wno-sign-compare Tools/HudBench.mm -framework Metal -framework MetalKit -framework AppKit -framework AVFoundation -framework Foundation -framework CoreVideo -framework QuartzCore -framework CoreGraphics -framework CoreText -framework ImageIO -framework AudioToolbox -framework CoreMedia -lcompression -o Build/bench-hud
    exit
fi
name="$1"; shift
[[ "$name" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
mkdir "Reports/$name"
Build/bench-hud "$PWD/Game/Content/River" "$PWD/Reports/$name" "$@" > "Reports/$name/diagnosis.log" 2>&1 || { tail "Reports/$name/diagnosis.log";exit 1; }
tail -1 "Reports/$name/diagnosis.log"
python3 Tools/hud.py "Reports/$name"
