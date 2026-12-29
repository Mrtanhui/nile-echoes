#!/bin/bash
set -eu
cd "$(dirname "$0")"
bash prepare-tests.sh
case "${1:-studio}" in
   studio) source="$PWD/Reports/endings/camera/Nile.json" ;;
   street|river|hero|night) source="$PWD/../../Nile-光影试玩-01/Blender-写实试渲/机位/$1.json" ;;
   *) exit 64 ;;
esac
out="$PWD/Reports/camera-${1:-studio}"
mkdir -p "$out"
python3 - "$source" "$out/Nile.json" "${2:-0}" <<'PY'
import json,sys
from pathlib import Path
d=json.loads(Path(sys.argv[1]).read_text())
d.update(name='Nile',samples=3,width=512,height=288,saveBlend=bool(int(sys.argv[3])))
Path(sys.argv[2]).write_text(json.dumps(d,ensure_ascii=False))
PY
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P "$PWD/Build/Resources/Blender/Photograph.py" -- "$out/Nile.json" > "$out/log.txt" 2>&1 || { tail -45 "$out/log.txt"; exit 1; }
grep -E 'SCENE |CYCLES |NILE ATLAS|LIVE ACTORS|Saved:' "$out/log.txt"
test -s "$out/Nile.png"
