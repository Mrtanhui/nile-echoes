#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
log="$PWD/Build/reopen-delivery.log"
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --disable-autoexec -t 4 --python-exit-code 1 -P "$PWD/Tools/reopen-release.py" -- "$@" >"$log" 2>&1 || {
    tail -14 "$log" |cut -c1-187;exit 1
}
grep -E '^(OK |PASS )' "$log"
