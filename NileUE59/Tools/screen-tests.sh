#!/bin/bash
# Sequential tests avoid overloading the GPU or changing game saves.
set -euo pipefail
cd "$(dirname "$0")/.."
name="${1:?new id}"; version="${2:-app}"
[[ "$name" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
shift 2
for kind in "$@"; do
  dst="$name-$kind"
  [[ ! -d "Reports/$dst" ]] || { echo "Existing results $dst";exit 64; }
  args=("-NileShots" "-NileProbe=$kind" "-NileSeconds=225")
  case "$kind" in
    input|gallery) ;;
    lens|stills) args+=(-NileQuality=2);;
    portrait|lighting|cast) args+=(-NileBare -NileQuality=2);;
    extra) args=(-NileExtended -NileRouteSeconds=6 -NileLoops=1 -NileShots -NileMeasure -NileQuality=2 -NileBare) ;;
    extra1) args=(-NileExtended -NileRouteSeconds=5 -NileLoops=1 -NileShots -NileQuality=1) ;;
    *) exit 64 ;;
  esac
  echo "$dst"
  bash Tools/qa-ue.sh "$dst" "$version" "${args[@]}" | tail -2
  imgs=(Reports/"$dst"/*.png)
  echo "$dst ${#imgs[@]} screens"
  bash Tools/local-py.sh Tools/contact.py 340 3 Build/"$dst".jpg "${imgs[@]}"
done
