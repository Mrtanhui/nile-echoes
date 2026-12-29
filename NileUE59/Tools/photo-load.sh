#!/bin/bash
# CPU vs Metal with the same night camera, 2560x1440 48-sample M-key preset.
# Use fresh test saves only. Never start an unrelated workload between these.
set -euo pipefail
cd "$(dirname "$0")/.."
prefix="${1:?fresh test group}"
[[ "$prefix" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
for item in cpuA metalA metalB cpuB;do test ! -e "Reports/$prefix-$item";done
for item in cpuA metalA metalB cpuB; do
    name="$prefix-$item"
    args=(-NileProbe=photo -NileShots -NileMeasure -NileSeconds=3200 -NileDriverPhoto)
    case "$item" in metal*) args+=(-NilePhotoMetal);;esac
    date -u +"%FT%TZ $name"
    bash Tools/qa-ue.sh "$name" app "${args[@]}" | tail -2
    bash Tools/check-photo.sh "$name"
    python3 -B Tools/photo_load.py --single "$name"
done
python3 -B Tools/photo_load.py "$prefix"
