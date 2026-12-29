#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
mkdir -p Build/Modules Reports/era-reuse
xcrun clang++ -IBridge/Core -arch arm64 -mmacosx-version-min=14.0 -std=c++20 -O3 -fobjc-arc -ffp-contract=fast -fmodules -fmodules-cache-path="$PWD/Build/Modules" -Wno-deprecated-declarations -Wno-sign-compare -Wno-deprecated-anon-enum-enum-conversion Tools/EraChecks.mm -framework Metal -framework MetalKit -framework AppKit -framework AVFoundation -framework Foundation -framework CoreVideo -framework CoreMedia -framework CoreGraphics -framework CoreText -framework ImageIO -framework AudioToolbox -framework QuartzCore -lcompression -o Build/EraChecks >Build/test-eras.log 2>&1 || { tail -22 Build/test-eras.log;exit 1; }
out="$(mktemp -d "$PWD/Reports/era-reuse/check.XXXXXX")"
Build/EraChecks "$PWD/Game/Content/River" "$out" >"$out/result.json" 2>"$out/console.log" || {
    code="$?"
    tail -10 "$out/console.log"
    if test -s "$out/result.json";then cat "$out/result.json";fi
    exit "$code"
}
cp "$out/result.json" Reports/era-reuse/pixels.json
cat Reports/era-reuse/pixels.json
