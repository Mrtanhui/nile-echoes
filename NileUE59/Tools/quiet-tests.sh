#!/bin/bash
# Repeat rendering/interaction checks without replacing any player media.
set -euo pipefail
cd "$(dirname "$0")/.."
prefix="${1:?unused suite id}"
[[ "$prefix" =~ ^[a-zA-Z0-9_-]+$ && ! -e "Reports/$prefix" ]] || exit 64
export NILE_OFFSCREEN=1
bash Tools/screen-tests.sh "$prefix" app gallery input lens lighting cast extra stills portrait
bash Tools/local-py.sh Tools/check-screens.py "$prefix"
bash Tools/windows.sh "$prefix"
if [[ -s Reports/pictures-stills/checkpoints.csv ]];then
    bash Tools/local-py.sh Tools/compare-release.py "$prefix"
fi
python3 -B Tools/verify-source.py
