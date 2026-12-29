#!/bin/bash
set -eu
cd "$(dirname "$0")"
original="$PWD/../../Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources"
if [[ -f "$PWD/../Game/Content/River/Data/old/world.json" ]]; then
    original="$PWD/../Game/Content/River"
fi
test -f "$original/Data/old/world.json"
mkdir -p Build/Resources/Blender Reports
for path in "$original"/*; do
    name="${path##*/}"
    if [[ "$name" == "Blender" || "$name" == "Light.metal" || "$name" == "Workshop.json" || "$name" == "WorkshopAllowed.json" ]]; then continue; fi
    if [[ -L "Build/Resources/$name" && ! "Build/Resources/$name" -ef "$path" ]]; then
        ln -sfh "$path" "Build/Resources/$name"
    fi
    if [[ ! -e "Build/Resources/$name" ]]; then ln -s "$path" "Build/Resources/$name"; fi
done
cp Core/Light.metal Build/Resources/
cp Blender/*.py Build/Resources/Blender/
if [[ -f ../Verification/WorkshopAllowed.json ]]; then cp ../Verification/WorkshopAllowed.json Build/Resources/WorkshopAllowed.json; fi
printf '{"version":1,"objects":[]}\n' > Build/Resources/Workshop.json
