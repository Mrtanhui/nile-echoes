#!/bin/bash
set -eu
cd "$(dirname "$0")"
bash prepare-tests.sh
if [[ ! -x Build/Smoke || libNileBridge.a -nt Build/Smoke || Smoke.mm -nt Build/Smoke ]]; then bash build.sh smoke; fi
out="$(mktemp -d "$PWD/Reports/smoke.XXXXXX")"
echo "$out"
if ! Build/Smoke "$PWD/Build/Resources" "$out" > "$out/run.log" 2>&1; then tail -32 "$out/run.log"; exit 1; fi
tail -26 "$out/run.log"
