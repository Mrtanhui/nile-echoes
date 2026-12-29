#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
engine="${UE59_ENGINE:-/Users/Shared/Epic Games/UE_5.9/Engine}"
exec "$engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$PWD/Game/Nile.uproject" "-ExecutePythonScript=$PWD/Tools/author_level.py" -culture=en -nosplash -unattended -NoP4 -NoSound -NoAnalytics -NoCrashDialog "-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol.ModelContextProtocolSettings]:bAutoStartServer=False" -NullRHI -NoLiveCoding "-abslog=$PWD/Build/author.log" -stdout -FullStdOutLogOutput > Build/author-std.log 2>&1
