#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
assets="$PWD/Game/Content/River"
original="$PWD/../Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources"
if [ ! -d "$assets" ]; then mkdir -p Game/Content; cp -cR "$original" "$assets"; fi
[ ! -L "$assets" ] && [ ! "$assets" -ef "$original" ] || exit 3
bash Tools/metal.sh
cp Build/Nile.metallib "$assets/"
cp Bridge/Core/Light.metal "$assets/Light.metal"
cp Bridge/Blender/*.py "$assets/Blender/"
cp Verification/WorkshopAllowed.json "$assets/"
mkdir -p "$assets/Cinema/Gallery"
for image in street river hero night; do
    if [ -s "Art/Runtime/Gallery/$image.jpg" ]; then
        cp "Art/Runtime/Gallery/$image.jpg" "$assets/Cinema/Gallery/"
    elif [ "${1:-}" = "release" ];then echo "Missing Cycles gallery image $image";exit 1;fi
done
if [ -f Art/Runtime/NileSurface.py ]; then cp Art/Runtime/NileSurface.py "$assets/Blender/"; fi
if [ -d Art/Runtime/District ] && [ "${NILE_EXTRA_PROPS:-1}" = 1 ]; then
    cp Art/Runtime/District/Detail-* "$assets/"
else
    cp "$original"/Detail-* "$assets/"
fi
if [ ! -f "$assets/Workshop.json" ]; then printf '{"version":1,"objects":[]}\n' > "$assets/Workshop.json"; fi
if [ "${1:-update}" = "all" ]; then
 bash Tools/paint.sh
 bash Tools/local-py.sh Tools/tailor.py --apply
 bash Tools/local-py.sh Tools/atelier.py --apply
 bash Tools/local-py.sh Tools/groom.py
 python3 Tools/portraits.py
 cp Art/Runtime/Sky/West*.rgba16f "$assets/Sky/"
fi
if [ "${1:-update}" = "release" ]; then
 test -s "$assets/Blender/NileSurface.py"
 test -s "$assets/WorkshopAllowed.json"
 test -s "$assets/Groom-modern.raw"
 test -s "$assets/Groom-old.raw"
 test -s "$assets/Portrait-grade.raw"
 for i in 0 1 2 3; do test -s "$assets/Cinema/Gallery/person$i.jpg";done
 python3 - "$assets" <<'PY'
import sys,json
from pathlib import Path
p=Path(sys.argv[1])/'Data'
layers=json.loads((p/'atlas.json').read_text())['layers']
assert len(layers)==58 and all((p/name).stat().st_size==4194304*len(layers) for name in ('paint.raw','detail.raw')), 'Run Tools/assets.sh all'
PY
fi
cmp -s "$assets/Light.metal" Bridge/Core/Light.metal
