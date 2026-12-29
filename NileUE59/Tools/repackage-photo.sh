#!/bin/bash
# Update the editable portrait exporter in a fresh copy of this project's
# existing Shipping stage. Do not alter any installed application in place.
set -eu
cd "$(dirname "$0")/.."
build="${1:?new build label}"
[[ "$build" =~ ^[a-zA-Z0-9_-]+$ && ! -e "Build/Local-$build" ]] || exit 64
path=Game/Content/River/Blender/PortraitFinish.py
test ! -L "$path" && test -s "$path"
cmp -s Bridge/Blender/PortraitFinish.py "$path" || cp Bridge/Blender/PortraitFinish.py "$path"
bash Tools/package-local.sh "$build" Shipping
python3 Tools/check-package.py "Build/Local-$build/尼罗河回声.app"
