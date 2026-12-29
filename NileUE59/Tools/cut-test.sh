#!/bin/bash
# Vary only the entry-controller width on a rapid sequence of the same six camera changes.
# The isolated background QA profile is the only path that reads NILE_CUT_WIDTH.
set -euo pipefail
cd "$(dirname "$0")/.."
prefix="${1:?new prefix}"; flavor="${2:-app}";shift 2
[[ "$prefix" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
if [[ "$#" = 0 ]];then set -- off on; fi
for mode in "$@";do
    case "$mode" in
        off*) export NILE_CUT_WIDTH=0 ;;
        on*) unset NILE_CUT_WIDTH ;;
        compact*) export NILE_CUT_WIDTH=1376 ;;
        quality*) export NILE_CUT_WIDTH=1664 ;;
        *) exit 64 ;;
    esac
    label="$prefix-$mode";dir="Reports/$label";test ! -e "$dir"
    date -u +"%FT%TZ $label"
    bash Tools/qa-ue.sh "$label" "$flavor" -NileRouteSeconds=3 -NileLoops=6 -NileMeasure -NileQuality=1 | tail -1
    printf '%s\n' "${NILE_CUT_WIDTH:-default}" >"$dir/entry-width.txt"
    python3 Tools/gpu.py "$dir" >"$dir/gpu.txt"
    python3 Tools/finish.py "$dir" >"$dir/verified.txt"
    if python3 Tools/display-coverage.py "$dir"; then
        python3 Tools/evaluate.py "$dir" >"$dir/present.txt"
    fi
    python3 Tools/session.py "$dir" > "$dir/session.txt"
    python3 Tools/transitions.py "$dir" | tee "$dir/continuous.txt"
done
