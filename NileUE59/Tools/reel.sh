#!/bin/bash
# Scripted motion using each actual UE draw. This is a frame export, not an FPS benchmark.
set -euo pipefail
cd "$(dirname "$0")/.."
prefix="${1:?choose new name}"; version="${2:-app}"; shift 2
[[ "$prefix" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
if [[ "$#" = 0 ]];then set -- base extra cast; fi
for part in "$@"; do
    name="$prefix-$part"
    dir="Reports/$name"
    [[ ! -e "$dir" ]] || exit 64
    other=()
    case "$part" in
        quick) count=18 ;;
        base) count=330 ;;
        extra) count=360;other=(-NileExtended);;
        cast) count=222;other=(-NileCast);;
        *) exit 64 ;;
    esac
    date -u +"%FT%TZ $name"
    NILE_REEL_CACHE=1 bash Tools/qa-ue.sh "$name" "$version" -NileProbe=roll "-NileMovieFrames=$count" -NileMovieRate=60 -NileBare -NileQuality=2 -NileSeconds=3600 ${other[@]+"${other[@]}"} | tail -2
    bash Tools/local-py.sh Tools/check-reel.py "$dir" "$count" "$part" | tail -2
done
