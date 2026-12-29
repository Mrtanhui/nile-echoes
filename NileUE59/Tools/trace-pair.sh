#!/bin/bash
# Full-resolution A/B. Run one process at a time. Captures include the real
# Metal render; this is not a wall-clock or display-rate test.
set -euo pipefail
cd "$(dirname "$0")/.."
id="${1:?fresh measurement name}"
[[ "$id" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
[[ ! -e "Reports/$id" ]] || exit 64
mkdir "Reports/$id"
for pass in before-a after-a after-b before-b; do
    label="$id-$pass"
    date -u +"%FT%TZ $label" | tee -a "Reports/$id/runs.txt"
    /usr/bin/time -l bash Tools/bench.sh "${pass%-*}" "$label" 1920 540 motion 1 \
        > "Reports/$id/$pass.out" 2> "Reports/$id/$pass.time"
    tail -1 "Reports/$id/$pass.out"
done
for suffix in a b; do
    python3 Tools/compare-motion.py "Reports/$id-before-$suffix" "Reports/$id-after-$suffix" \
        > "Reports/$id/result-$suffix.txt"
done
python3 Tools/pair.py "Reports/$id"
