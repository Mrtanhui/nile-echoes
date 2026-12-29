#!/bin/bash
# Rebuild the engine module and Mac shipping binary against the same static library.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p Build
# UBT can reuse an action graph that does not track edits inside a local .a.
# Force just the module entry point to rebuild when that library is newer.
test -s Bridge/libNileBridge.a
for image in Game/Binaries/Mac/{libUnrealEditor-Nile.dylib,Nile-Mac-Shipping}; do
    if [[ Bridge/libNileBridge.a -nt "$image" ]]; then
        touch Game/Source/Nile/Nile.cpp
        break
    fi
done
for pair in 'NileEditor Development' 'Nile Shipping'; do
    name=${pair% *}; config=${pair#* }; log="Build/$name-$config.log"
    if ! bash Tools/build-ue.sh "$name" "$config" > "$log" 2>&1; then
        grep -E -m 8 'error:|fatal|[Ee]rror[: ]|ERROR|failed' "$log" | cut -c1-230
        tail -8 "$log" | cut -c1-215
        exit 1
    fi
    grep -E 'Result:|Total time in|Output binary:' "$log" |tail -4
done
