#!/bin/bash
set -eu
cd "$(dirname "$0")"
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
mkdir -p Build/Modules
flags=(-arch arm64 -mmacosx-version-min=14.0 -std=c++20 -O3 -fobjc-arc -fobjc-exceptions -fobjc-arc-exceptions -fexceptions -ffp-contract=fast -fmodules -fmodules-cache-path="$PWD/Build/Modules" -fvisibility=hidden -fvisibility-inlines-hidden -fno-common -Wno-deprecated-declarations -Wno-deprecated-anon-enum-enum-conversion -Wno-sign-compare)
frameworks=(-framework Metal -framework MetalKit -framework QuartzCore -framework Foundation -framework AppKit -framework AVFoundation -framework CoreVideo -framework CoreMedia -framework AudioToolbox -framework CoreGraphics -framework CoreText -framework ImageIO -lcompression)
build_library() {
   xcrun clang++ "${flags[@]}" -c NileBridge.mm -o "Build/NileBridge.$$.o"
   xcrun libtool -static -o "Build/libNileBridge.$$.a" "Build/NileBridge.$$.o"
   mv "Build/NileBridge.$$.o" Build/NileBridge.o
   mv "Build/libNileBridge.$$.a" libNileBridge.a
   file libNileBridge.a
}
case "${1:-library}" in
    library) build_library ;;
    check) xcrun clang++ "${flags[@]}" Verification.mm "${frameworks[@]}" -o Build/VerifyCore ;;
    smoke) xcrun clang++ "${flags[@]}" Smoke.mm libNileBridge.a "${frameworks[@]}" -o Build/Smoke ;;
    photo) xcrun clang++ "${flags[@]}" -DNILE_CAMERA_PREVIEW_TEST NileBridge.mm LivePhoto.mm "${frameworks[@]}" -o Build/LivePhoto ;;
    *) echo 'Usage: bash build.sh [library|check|smoke|photo]' >&2; exit 64 ;;
esac
