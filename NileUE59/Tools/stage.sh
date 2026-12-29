#!/bin/bash
# Build and stage this project only. No upload, external store, team identity or notarization.
set -euo pipefail
cd "$(dirname "$0")/.."
engine="${UE59_ENGINE:-/Users/Shared/Epic Games/UE_5.9/Engine}"
project="$PWD/Game/Nile.uproject"
target="${1:-TwoStars}"
cfg="${2:-Development}"
mkdir -p Build
opts=(BuildCookRun "-project=$project" -nop4 -utf8output -nocompileeditor -skipbuildeditor -nocompile -nocompileuat -installed -unattended -NoAnalytics -platform=Mac -architecture=arm64 -target=Nile "-clientconfig=$cfg" -cook -stage -pak -iostore -package -prereqs -nodebuginfo -noP4 -NoSign -NoSubmit -NoCodeSign -NoCrashReporter "-AdditionalCookerOptions=-SkipZenStore -culture=en -NoAnalytics -NoSound -unattended -NoSplash -NoP4")
case "$target" in
    TwoStars) opts+=("-map=/Game/NileGame/Maps/TwoStars");;
    Entry) opts+=("-map=/Engine/Maps/Entry");;
    *) exit 64;;
esac
exec bash "$engine/Build/BatchFiles/RunUAT.sh" "${opts[@]}" > "$PWD/Build/stage-$cfg.log" 2>&1
