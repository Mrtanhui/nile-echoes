#!/bin/bash
# One Mac process at a time. No screenshots or disk writes during timed routes.
# On a sleeping or locked display only report submissions and verified completions.
set -euo pipefail
cd "$(dirname "$0")/.."
prefix="${1:?new group name}"; version="${2:-app}"; shift 2
[[ "$prefix" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
if [[ "$#" = 0 ]]; then set -- base extra; fi
for kind in "$@"; do
    name="$prefix-$kind"
    dir="Reports/$name"
    [[ ! -e "$dir" ]] || { echo "Choose a new name for $dir"; exit 64; }
    options=(-NileQuality=1)
    length=9;loops=1
    case "$kind" in
        quick) length=3;;
        base) loops=3;;
        extra) loops=3;options+=(-NileExtended);;
        single) ;;
        singleextra) options+=(-NileExtended);;
        ultra) options=(-NileQuality=2);;
        ultraextra) options=(-NileQuality=2 -NileExtended);;
        light) options=(-NileQuality=0);;
        30|40) options+=("-NileRate=$kind");;
        stock) options+=(-NileDefaultPacing);;
        soak) loops=12;options+=(-NileMemory);;
        soakextra) loops=8;options+=(-NileMemory -NileExtended);;
        repeatextra) loops=2;options+=(-NileMemory -NileExtended);;
        hour) length=15;loops=40;options+=(-NileMemory -NileExtended);;
        dual) options+=(-NileSeparateQueue);;
        *)echo "Unknown preset $kind";exit 64;;
    esac
    echo "$name • $loops x 6 x $length seconds"
    bash Tools/qa-ue.sh "$name" "$version" -NileMeasure "-NileRouteSeconds=$length" "-NileLoops=$loops" "${options[@]}" | tail -2
    python3 Tools/gpu.py "$dir" > "$dir/gpu.txt"
    python3 Tools/finish.py "$dir" | tee "$dir/verified.txt" | tail -1
    python3 Tools/session.py "$dir" > "$dir/session.txt"
    if python3 Tools/display-coverage.py "$dir";then
        python3 Tools/evaluate.py "$dir" | tee "$dir/present.txt" | tail -2
        python3 Tools/session.py "$dir" > "$dir/session.txt"
    else
        echo "Incomplete display coverage in $name. Presentation FPS not reported."
    fi
    python3 Tools/transitions.py "$dir" > "$dir/continuous.txt"
    if [[ "$kind" = "hour" ]];then python3 -B Tools/longevity.py "$dir";fi
done
