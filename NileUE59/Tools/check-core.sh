#!/bin/bash
# All runs below use private fixture profiles; never point the test harness at player saves.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p Build
xcrun clang++ -std=c++20 -O2 Tools/Adaptive.cpp -o Build/Adaptive
Build/Adaptive | tee Reports/adaptive.txt
for group in check smoke live-photo;do
    if ! bash "Bridge/$group.sh" >"Build/test-$group.log" 2>&1; then
        tail -15 "Build/test-$group.log" | cut -c1-210;exit 1
    fi
    echo "OK $group"
done
bash Tools/local-py.sh Bridge/verify.py |tail -6
