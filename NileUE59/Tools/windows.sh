#!/bin/bash
# Size probes change only per-process launch parameters. They do not toggle
# the user's screen mode, desktop, audio settings or profile.
set -euo pipefail
cd "$(dirname "$0")/.."
prefix="${1:?fresh id}"
[[ "$prefix" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
for test in first small tall wide fixed;do
    name="$prefix-$test"
    [[ ! -e "Reports/$name" ]] || exit 64
    opts=()
    case "$test" in
        first) opts=(-NileAsInstalled -NileSpot=7);;
        small) opts=(-NileTestSize=1280x720 -NileSpot=8);;
        tall) opts=(-NileTestSize=1728x1118 -NileSpot=9);;
        wide) opts=(-NileTestSize=2560x1440 -NileSpot=7 -NileQuality=1);;
        fixed) opts=(-NileTestSize=2560x1440 -NileSpot=8 -NileQuality=2);;
    esac
    echo "$name"
    bash Tools/qa-ue.sh "$name" app -NileShots -NileSeconds=4.2 -NileMeasure "${opts[@]}" | tail -1
done
bash Tools/local-py.sh Tools/windows.py "$prefix"
