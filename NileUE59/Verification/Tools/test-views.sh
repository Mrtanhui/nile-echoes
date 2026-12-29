#!/bin/bash
# Each action is applied only to the fresh in-memory map. Never send keys
# to an existing window or invoke editor save/export actions in this test.
set -euo pipefail
cd "$(dirname "$0")/../.."
engine="${UE59_ENGINE:-/Users/Shared/Epic Games/UE_5.9/Engine}"
editor="$engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
test -x "$editor"
test -f Game/Nile.uproject
mkdir -p Build Reports
export NILE_VIEW_DIR
NILE_VIEW_DIR="$(mktemp -d "$PWD/Build/Views.XXXXXXXX")"
export PYTHONDONTWRITEBYTECODE=1
python3 -B Verification/Tools/verify_copy.py
shasum -a 256 Game/Content/NileGame/Maps/TwoStars.umap > "$NILE_VIEW_DIR/TwoStars.sha256"
for map in NileModern NileAncient;do
    export NILE_VIEW_ERA="$map"
    "$editor" "$PWD/Game/Nile.uproject" "-ExecutePythonScript=$PWD/Verification/Tools/test_views.py" -culture=en -NullRHI -nosplash -unattended -NoAutoSave -NoP4 -NoSound -NoAnalytics -NoCrashDialog -NoSourceControl -NoLiveCoding -noautocheckout "-ini:EditorSettings:[/Script/UnrealEd.AnalyticsPrivacySettings]:bSendUsageData=False" "-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol.ModelContextProtocolSettings]:bAutoStartServer=False" "-abslog=$NILE_VIEW_DIR/$map.log" -stdout -FullStdOutLogOutput > "$NILE_VIEW_DIR/$map-console.log" 2>&1 || {
        tail -15 "$NILE_VIEW_DIR/$map-console.log"|cut -c1-175; exit 1
    }
    python3 -B - <<'PY'
from pathlib import Path
import json,os
r=json.loads((Path(os.environ['NILE_VIEW_DIR'])/(os.environ['NILE_VIEW_ERA']+'.json')).read_text())
assert r['ok'],r.get('error')
print('OK',r['map'],'views',len(r['views']),'lights',len(r['lights']))
PY
done
shasum -a 256 -c "$NILE_VIEW_DIR/TwoStars.sha256"
python3 -B Verification/Tools/verify_copy.py
python3 -B - <<'PY'
import json,os
from pathlib import Path
records=[json.loads((Path(os.environ['NILE_VIEW_DIR'])/(key+'.json')).read_text())for key in ('NileModern','NileAncient')]
assert sum(len(x['views'])for x in records)==7 and all(x['ok']for x in records)
Path('Reports/native-menu.json').write_text(json.dumps(dict(maps=records,verified=True),ensure_ascii=False,indent=2))
print('PASS 7 camera actions and 3 light presets per map')
PY
