#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p Intermediate Records
export PYTHONDONTWRITEBYTECODE=1
python3 Tools/allowed.py
python3 ../Art/Runtime/patch_detail.py --source '../../Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources/Data/detail.raw' --dest Intermediate/UE_detail.raw
"/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13" Tools/pack.py "$@" 2>&1 | tee Records/geometry.log
if [ -f Records/modern.json ]; then
  "/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13" -B Tools/portraits.py
  "/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13" -B Tools/glass_groups.py
  "/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13" -B Tools/photo_groups.py
fi
