#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
main="$PWD"
engine="${UE59_ENGINE:-/Users/Shared/Epic Games/UE_5.9/Engine}"
target="${1:-NileEditor}"
conf="${2:-Development}"
mkdir -p "$main/Build"
exec bash "$engine/Build/BatchFiles/Mac/Build.sh" "$target" Mac "$conf" "-Project=$main/Game/Nile.uproject" -architecture=arm64 -NoHotReloadFromIDE -MaxParallelActions=3 -NoUBA -WaitMutex "-Log=$main/Build/UBT-$target-$conf.log"
