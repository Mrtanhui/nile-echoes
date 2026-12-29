#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
folder="$PWD"
engine="${NILE_ENGINE:-/Users/Shared/Epic Games/UE_5.9/Engine}"
mkdir -p Records
bash "$engine/Build/BatchFiles/RunUBT.sh" NileWorkshopHostEditor Mac Development "-Project=$folder/WorkshopHost/NileWorkshopHost.uproject" -architecture=arm64 -NoHotReloadFromIDE -MaxParallelActions=2 -NoUBTMakefiles -NoUBA "-Log=$folder/Records/WorkshopEditor.log" 2>&1 | tee "$folder/Records/build.log"
