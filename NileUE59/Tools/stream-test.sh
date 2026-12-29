#!/bin/bash
# Alternating control. Same process flags, same camera sequence, same executable.
set -euo pipefail
cd "$(dirname "$0")/.."
unset NILE_CUT_WIDTH
prefix="${1:?fresh comparison prefix}"
version="${2:?app or local-X}"
suite="${3:?standard or extended}"
[[ "$prefix" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
opts=()
case "$suite" in
  standard) length=3;loops=6;;
  extended) length=9;loops=4;opts=(-NileExtended);;
  brief) length=4;loops=2;opts=(-NileExtended);;
  *) exit 64;;
esac
shift 3
if [[ $# == 0 ]]; then set -- coldA warmA warmB coldB;fi
for id in "$@";do
    case "$id" in
        cold?) export NILE_COLD_ERAS=1 ;;
        warm?) unset NILE_COLD_ERAS ;;
        *) exit 64;;
    esac
    label="$prefix-$id";dir="Reports/$label";test ! -e "$dir"
    date -u +"%FT%TZ $label"
    bash Tools/qa-ue.sh "$label" "$version" "-NileRouteSeconds=$length" "-NileLoops=$loops" -NileMeasure -NileMemory -NileQuality=1 ${opts[@]+"${opts[@]}"} |tail -1
    if [[ "$id" = cold? ]];then
        if grep -q '^NILE STREAM requested' "$dir/console.log";then exit 1;fi
    else
        grep '^NILE STREAM' "$dir/console.log" |tail -2
        grep -q '^NILE STREAM requested' "$dir/console.log"
    fi
    python3 Tools/gpu.py "$dir" >"$dir/gpu.txt"
    python3 Tools/finish.py "$dir" >"$dir/verified.txt"
    if python3 Tools/display-coverage.py "$dir";then
        python3 Tools/evaluate.py "$dir" >"$dir/present.txt"
    fi
    python3 Tools/session.py "$dir" > "$dir/session.txt"
    python3 Tools/transitions.py "$dir" | tee "$dir/continuous.txt"
done
