#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
group="${1:?label}"; shift
[[ "$group" =~ ^[a-zA-Z0-9]+$ ]]
files=( Reports/album-portrait/TestProfile/Blender*/20*/Nile.blend )
[[ "${#files[@]}" = 1 && -s "${files[0]}" ]]
mkdir -p "Reports/study-$group"
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --disable-autoexec -t 6 "${files[0]}" --python-exit-code 1 -P "$PWD/Tools/portrait-region.py" -- "$group" "$@" >"Reports/study-$group/blender.log" 2>&1 || {
    tail -16 "Reports/study-$group/blender.log";exit 1
}
tail -6 "Reports/study-$group/blender.log"
