#!/bin/bash
# Match the original six camera movements using the unmodified optical-trial binary.
set -euo pipefail
cd "$(dirname "$0")/.."
id="${1:?fresh measurement id}"
[[ "$id" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
folder="$PWD/Reports/$id"
mkdir "$folder"
old="$PWD/../Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/MacOS/TwoStars"
test -x "$old"
# --present-test is silent and uses its own Slot inside the supplied directory.
"$old" --present-test "$folder" > "$folder/result.log" 2>&1
test -s "$folder/presented.csv"
grep -E '^RESULT|^ROUTE|^MEASURE' "$folder/result.log"
