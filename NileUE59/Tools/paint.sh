#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p Build Reports
xcrun clang++ -std=c++20 -arch arm64 -fobjc-arc -O2 -framework CoreGraphics -framework CoreText -framework Foundation -framework ImageIO Tools/Plate.mm -o Build/Plate
Build/Plate Build/paint58.rgba Build/paint58.png
bash Tools/local-py.sh Tools/paint.py
