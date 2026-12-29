#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p Build/MetalModules
xcrun -sdk macosx metal -std=metal3.1 -mmacosx-version-min=14.0 -fmodules-cache-path="$PWD/Build/MetalModules" -c Bridge/Core/Light.metal -o Build/Nile.air
xcrun -sdk macosx metallib Build/Nile.air -o Build/Nile.metallib
