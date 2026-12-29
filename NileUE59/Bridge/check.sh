#!/bin/bash
set -eu
cd "$(dirname "$0")"
bash prepare-tests.sh
if [[ ! -x Build/VerifyCore || Verification.mm -nt Build/VerifyCore || -n "$(find Core Tests -type f -newer Build/VerifyCore -print -quit)" ]]; then bash build.sh check; fi
if [[ "$#" -eq 0 ]]; then set -- play ride district album boxing parser workshop story sides endings pilot; fi
for case_name in "$@"; do
    case "$case_name" in play|ride|district|album|boxing|story|sides|endings|pilot|parser|workshop) ;; *) exit 64 ;; esac
    out="$PWD/Reports/$case_name"
    mkdir -p "$out"
    if ! Build/VerifyCore "$PWD/Build/Resources" "$out" "$case_name" > "$out/run.log" 2>&1; then
       tail -32 "$out/run.log"; exit 1
    fi
    echo "Passed: $case_name"
    tail -3 "$out/run.log"
done
