#!/bin/bash
# Reopen only an isolated UE QA album. No scripts stored in the .blend are run.
set -euo pipefail
cd "$(dirname "$0")/.."
id="${1:?UE QA group}"
[[ "$id" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
[[ "$(cat "Reports/$id/exit.txt")" = "0" ]]
jobs=( "$PWD/Reports/$id/TestProfile/Blender 相册/"*/Nile.blend )
[[ "${#jobs[@]}" = "1" && -s "${jobs[0]}" ]]
where="$(dirname "${jobs[0]}")"
test -s "$where/Nile.png"
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --disable-autoexec -t 4 \
    "$where/Nile.blend" --python-exit-code 1 -P "$PWD/Bridge/check-camera.py" > "$where/reopen.log" 2>&1 || {
        tail -18 "$where/reopen.log"
        exit 1
    }
bash Tools/local-py.sh - "$where" <<'PY'
from PIL import Image
from pathlib import Path
import json,numpy as np,sys
path=Path(sys.argv[1])
cfg=json.loads((path/'Nile.json').read_text())
info=json.loads((path/'reopened.json').read_text())
img=Image.open(path/'Nile.png')
flags=(path.parents[2]/'launch.txt').read_text(errors='replace').split()
width,samples=(3840,128) if '-NilePhoto4K' in flags else (1280,12) if '-NilePhotoDraft' in flags else (2560,48)
assert img.size==(cfg['width'],cfg['height'])==(width,width*9//16)
assert cfg['samples']==samples and info['packed']>0 and info['engine']=='CYCLES'
assert (path/'Nile.png').read_bytes()[:25][24]==16
if '-NileDriverPhoto' in flags:assert info['native_fixtures']>=1 and info['vehicle_spots']>=2
if '-NilePortraitPhoto' in flags:assert info['hair_curves']>1000 and info['focus']>0
if '-NileRiverPhoto' in flags:assert cfg['era']==0 and cfg['day']==1
if '-NilePhotoMetal' in flags:assert 'METAL' in (path/'Blender.log').read_text()
else:assert 'background CPU threads' in (path/'Blender.log').read_text()
rgb=np.asarray(img.convert('RGB'))
assert rgb.std()>9
print('PASS', img.size,cfg['samples'],'samples',info['objects'],'objects',info['packed'],'textures',
      info['native_fixtures'],'UE lamps',info['vehicle_spots'],'driving lamps, lens',info['focus'],info['aperture'])
PY
