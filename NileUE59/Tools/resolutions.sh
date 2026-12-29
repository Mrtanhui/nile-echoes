#!/bin/bash
# Six moving shots per combination. No screenshots, monitor changes or profile reuse.
set -euo pipefail
cd "$(dirname "$0")/.."
tag="$1"
[[ "$tag" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
shift
if [[ "$#" = 0 ]];then set -- small tall wide detail detail40 detail30;fi
for test in "$@";do
    name="$tag-$test"; dir="Reports/$name"
    [[ ! -e "$dir" ]] || { echo "Choose a new name";exit 64; }
    q=1;rate=60;size=2560x1440
    case "$test" in
        small) size=1280x720;;
        tall) size=1728x1118;;
        wide) ;;
        detail) q=2;;
        detail40) q=2;rate=40;;
        detail30) q=2;rate=30;;
        *) exit 64;;
    esac
    echo "$name $size / q$q / $rate"
    bash Tools/qa-ue.sh "$name" app -NileMeasure -NileRouteSeconds=9 -NileLoops=1 "-NileTestSize=$size" "-NileQuality=$q" "-NileRate=$rate" | tail -1
    python3 Tools/gpu.py "$dir" > "$dir/gpu.txt"
    python3 Tools/finish.py "$dir" | tee "$dir/verified.txt" | tail -1
    if python3 Tools/display-coverage.py "$dir";then
        python3 Tools/evaluate.py "$dir" > "$dir/present.txt"
    fi
    python3 Tools/transitions.py "$dir" > "$dir/continuous.txt"
    python3 Tools/inspect-resolutions.py "$dir" "$size" "$q" "$rate"
done
