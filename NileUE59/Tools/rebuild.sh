#!/bin/bash
# Build only this copy. Do not overwrite Delivery or sign into a developer account.
set -euo pipefail
cd "$(dirname "$0")/.."
tag="${1:-$(date '+%Y%m%d-%H%M%S')}"
[[ "$tag" =~ ^[a-zA-Z0-9_-]+$ && ! -e "Build/Local-$tag" ]] || { echo "Please supply a new, unused build tag.";exit 64; }
test -s Game/Content/NileGame/Maps/TwoStars.umap
test -s Game/Content/River/Data/modern/world.raw
test -s Game/Content/River/Data/old/world.raw
test -f "${UE59_ENGINE:-/Users/Shared/Epic Games/UE_5.9/Engine}/Build/BatchFiles/RunUAT.sh"
mkdir -p Build Reports
bash Tools/assets.sh release
bash Bridge/build.sh
bash Tools/relink.sh
bash Tools/stage.sh TwoStars Shipping || {
    tail -30 Build/stage-Shipping.log
    exit 1
}
bash Tools/package-local.sh "$tag" Shipping
python3 Tools/check-package.py "Build/Local-$tag/尼罗河回声.app"
echo "$PWD/Build/Local-$tag/尼罗河回声.app"
