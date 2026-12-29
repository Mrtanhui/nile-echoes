#!/bin/bash
# Open the development project's three maps in a fresh, non-rendering editor. Never author or save an asset.
set -euo pipefail
cd "$(dirname "$0")/.."
engine="${NILE_ENGINE:-/Users/Shared/Epic Games/UE_5.9/Engine}"
editor="$engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
export NILE_PROJECT_AUDIT="$PWD" PYTHONDONTWRITEBYTECODE=1
export NILE_AUDIT_RUN="$(date +%s)-$$"
mkdir -p Records
project="$PWD/../Game/Nile.uproject"
test -f "$project"
test -x "$editor"
python3 -B Tools/verify_copy.py
log="$PWD/Records/ProjectReadback.log"
"$editor" "$project" "-ExecutePythonScript=$PWD/Tools/check_project.py" -culture=en -NullRHI -nosplash -unattended -NoAutoSave -NoP4 -NoSound -NoAnalytics -NoCrashDialog -NoSourceControl -NoLiveCoding -noautocheckout "-ini:EditorSettings:[/Script/UnrealEd.AnalyticsPrivacySettings]:bSendUsageData=False" "-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol.ModelContextProtocolSettings]:bAutoStartServer=False" "-abslog=$log" -stdout -FullStdOutLogOutput > "$PWD/Records/ProjectReadback-console.log" 2>&1 || {
    tail -35 "$PWD/Records/ProjectReadback-console.log"
    exit 1
}
python3 -B - <<'PY'
import json,hashlib,os
from pathlib import Path
p=Path('Records/ProjectReadback.json')
result=json.loads(p.read_text())
assert result.get('run')==os.environ['NILE_AUDIT_RUN'], 'No fresh result from this editor session'
assert result['ok'],result.get('error')
for rel,digest in result['maps_sha256'].items():
    assert hashlib.sha256((Path('../Game/Content')/rel).read_bytes()).hexdigest()==digest,rel
print(result['engine'],list(result['maps']),'=>',p.resolve())
PY
python3 -B Tools/verify_copy.py
