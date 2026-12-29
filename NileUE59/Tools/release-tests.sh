#!/bin/bash
# Run the installed-copy tests serially. No render jobs overlap frame measurements.
set -euo pipefail
cd "$(dirname "$0")/.."
tag="${1:?new suite id}"
[[ "$tag" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
test ! -e "Reports/$tag"
bash Tools/screen-tests.sh "$tag" app gallery input lens lighting cast extra stills portrait
bash Tools/local-py.sh Tools/check-screens.py "$tag"
bash Tools/local-py.sh Tools/plates.py Reports/plates "$tag"
NILE_SCREENS="$tag" bash Tools/local-py.sh Tools/collect-media.py play
bash Tools/windows.sh "$tag"
python3 Tools/check-package.py
python3 Tools/verify-source.py
