#!/bin/bash
set -eu
cd "$(dirname "$0")"
bash prepare-tests.sh
target=Build/LivePhoto
if [[ ! -x "$target" || NileBridge.mm -nt "$target" || LivePhoto.mm -nt "$target" || NileBridge.h -nt "$target" || -n "$(find Core -type f -newer "$target" -print -quit)" ]]; then
    bash build.sh photo
fi
out="$(mktemp -d "$PWD/Reports/live.XXXXXX")"
echo "$out"
if ! "$target" "$PWD/Build/Resources" "$out" > "$out/run.log" 2>&1; then
    tail -32 "$out/run.log"
    find "$out" -name 'Blender.log' -exec tail -28 {} \;
    exit 1
fi
job="$(cat "$out/job-path.txt")"
grep 'PASS' "$out/run.log"
grep -E 'SCENE |CYCLES |NILE ATLAS|LIVE ACTORS|Saved:' "$job/Blender.log"
if ! /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup "$job/Nile.blend" --python-exit-code 1 -P "$PWD/check-camera.py" > "$job/reopen.log" 2>&1; then
    tail -24 "$job/reopen.log"
    exit 1
fi
cat "$job/reopened.json"
