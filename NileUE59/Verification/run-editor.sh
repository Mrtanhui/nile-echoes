#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
engine="${NILE_ENGINE:-/Users/Shared/Epic Games/UE_5.9/Engine}"
bin="$engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
stage="${1:-probe}"
mkdir -p Records
if [ "$stage" = "build" ]; then
    for pass in atlas materials assets glass studio build_level verify; do
        bash "$PWD/run-editor.sh" "$pass"
    done
    exit 0
fi
if [ "$stage" = "capture" ]; then
    for pass in capture_modern capture_old; do
        bash "$PWD/run-editor.sh" "$pass"
    done
    python3 -B Tools/evidence.py
    python3 -B Tools/gallery.py
    exit 0
fi
export NILE_STAGE="$stage" NILE_VERIFY_ROOT="$PWD" PYTHONDONTWRITEBYTECODE=1
launch=("-ExecutePythonScript=$PWD/Tools/editor.py")
case "$stage" in
    materials|studio) mode=(-AllowCommandletRendering -RenderOffscreen); launch=(-run=pythonscript "-script=$PWD/Tools/editor.py") ;;
    probe|atlas|assets|glass|paper) mode=(-nullrhi); launch=(-run=pythonscript "-script=$PWD/Tools/editor.py") ;;
    verify|test_export|build_level) mode=(-nullrhi) ;;
    capture_modern|capture_old|capture_sphinx) mode=(-RenderOffscreen) ;;
    *) echo 'Unknown stage' >&2; exit 64;;
esac
stamp="$(date +%y%m%d-%H%M%S)"
export NILE_RESULT="Records/$stage-$stamp.json"
log="$PWD/Records/$stage-$stamp.log"
echo "$NILE_RESULT" > Records/"$stage".latest
"$bin" "$PWD/WorkshopHost/NileWorkshopHost.uproject" "${launch[@]}" -culture=en "-ini:EditorSettings:[/Script/UnrealEd.AnalyticsPrivacySettings]:bSendUsageData=False" "-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol.ModelContextProtocolSettings]:bAutoStartServer=False" -nosplash -unattended -NoP4 -NoSound -NoAnalytics -NoCrashDialog -NoSourceControl -NoLiveCoding -noautocheckout "-ABSLOG=$log" -stdout -FullStdOutLogOutput "${mode[@]}" 2>&1 | grep --line-buffered -E 'NILE_|Error:|Traceback|Fatal error|failed to compile|aborted|EXC_BAD_ACCESS|Script stack'
python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));assert d.get("success"),d.get("error","failure")' "$NILE_RESULT"
