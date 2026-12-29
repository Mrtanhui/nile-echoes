#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
mkdir -p Build/Modules Reports/quay-sweep
xcrun clang++ -IBridge/Core -arch arm64 -mmacosx-version-min=14.0 -std=c++20 -O3 -fobjc-arc -ffp-contract=fast -fmodules -fmodules-cache-path="$PWD/Build/Modules" -Wno-deprecated-declarations -Wno-sign-compare -Wno-deprecated-anon-enum-enum-conversion Tools/QuaySweep.mm -framework Metal -framework MetalKit -framework AppKit -framework AVFoundation -framework Foundation -framework CoreVideo -framework CoreMedia -framework CoreGraphics -framework CoreText -framework ImageIO -framework AudioToolbox -framework QuartzCore -lcompression -o Build/QuaySweep >Build/test-quay.log 2>&1 || { tail -22 Build/test-quay.log;exit 1; }
Build/QuaySweep "$PWD/Game/Content/River" "$PWD/Reports/quay-sweep"
python3 -B Tools/quay-report.py
