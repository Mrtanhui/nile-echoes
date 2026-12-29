#!/bin/bash
# Independent private profiles. No renders overlap an interactive benchmark.
set -euo pipefail
cd "$(dirname "$0")/.."
group="${1:?test label}"
[[ "$group" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
shift
if [[ "$#" = 0 ]];then set -- draft car river portrait;fi
for item in "$@";do
    args=(-NileProbe=photo -NileShots -NileMeasure -NileSeconds=3200)
    case "$item" in
       draft) args+=(-NilePhotoDraft);;
       car) args+=(-NilePhotoMetal -NileDriverPhoto);;
       portrait) args+=(-NilePhotoMetal -NilePortraitPhoto -NilePhoto4K);;
       river) args+=(-NilePhotoMetal -NileRiverPhoto -NilePhoto4K);;
       *) exit 64;;
    esac
    label="$group-$item"
    test ! -e "Reports/$label"
    date -u +"%FT%TZ $label"
    bash Tools/qa-ue.sh "$label" app "${args[@]}" | tail -2
    bash Tools/check-photo.sh "$label"
    logs=(Reports/"$label"/TestProfile/Blender*/20*/Blender.log)
    grep 'CYCLES OK' "${logs[0]}" | awk '{print "elapsed",$(NF-1),$NF}'
done
