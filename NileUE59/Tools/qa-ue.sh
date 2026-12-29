#!/bin/bash
# Local game-only QA. The game creates its own test profile under this new report directory.
set -euo pipefail
cd "$(dirname "$0")/.."
engine="${UE59_ENGINE:-/Users/Shared/Epic Games/UE_5.9/Engine}"
group="${1:?test id}"; shift
if ! [[ "$group" =~ ^[a-zA-Z0-9_-]+$ ]]; then exit 64; fi
kind="${1:-editor}"; shift
dir="$PWD/Reports/$group"
if [ -d "$dir" ]; then dir="$(mktemp -d "$PWD/Reports/$group.XXXXXX")"; else mkdir -p "$dir"; fi
case "$kind" in
    editor) command=("$engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$PWD/Game/Nile.uproject" -game) ;;
    stage) bundle="$PWD/Game/Saved/StagedBuilds/Mac/Nile-Mac-Shipping.app"
      if [ ! -e "$bundle" ]; then bundle="$PWD/Game/Saved/StagedBuilds/Mac/Nile.app"; fi;;
    app) bundle="$PWD/Delivery/尼罗河回声.app";;
    local-*) [[ "$kind" =~ ^local-[a-zA-Z0-9_-]+$ ]] || exit 64
      bundle="$PWD/Build/Local-${kind#local-}/尼罗河回声.app";;
    *) echo 'use editor | stage | app | local-id'; exit 2;;
esac
if [[ "$kind" != "editor" ]];then
    executable="$(plutil -extract CFBundleExecutable raw -o - "$bundle/Contents/Info.plist")"
    [[ "$executable" = "Nile" || "$executable" = "Nile-Mac-Shipping" ]] || exit 64
    command=("$bundle/Contents/MacOS/$executable")
fi
if [[ " $* " == *" -NileProbe=photo "* ]];then
    mkdir -p "$dir/TestProfile"
    python3 -c 'import plistlib, pathlib, sys; pathlib.Path(sys.argv[1]).write_bytes(plistlib.dumps(dict(version=1,quality=1,hero=0,sound=False,volume=0.,look=1.,follow=True,hint=True,editable=True,photoSize=(2 if "-NilePhoto4K" in sys.argv else 0 if "-NilePhotoDraft" in sys.argv else 1),spareGPU="-NilePhotoMetal" not in sys.argv)))' "$dir/TestProfile/Options.plist" "$@"
fi
printf '%s\n' "TEST DIR $dir" "MODE $kind"
test -x "${command[0]}"
display=(-windowed -ResX=1920 -ResY=1080 -ForceRes -culture=en)
for option in "$@";do
    case "$option" in
        -NileAsInstalled) display=() ;;
        -NileTestSize=*)
            dimensions="${option#*=}"
            [[ "$dimensions" =~ ^[0-9]{3,4}x[0-9]{3,4}$ ]] || exit 64
            width="${dimensions%x*}";height="${dimensions#*x}"
            ((width>=960 && width<=3072 && height>=540 && height<=1920)) || exit 64
            display=(-windowed "-ResX=$width" "-ResY=$height" -ForceRes)
            ;;
    esac
done
cache="$dir"
if [[ "${NILE_REEL_CACHE:-0}" = "1" && " $* " == *" -NileProbe=roll "* ]];then
    # Use a new, private transient directory for this recording only.
    base="$(python3 -c 'import tempfile;print(tempfile.gettempdir())')"
    cache="$(mktemp -d "$base/nile-frames-$group.XXXXXXXX")"
    printf '%s\n' "$cache" > "$dir/temporary-frames.txt"
fi
args=(${display[@]+"${display[@]}"} -noP4 -unattended -NoSplash -NoSound -NoScreenMessages -NoLiveCoding -NoAnalytics -NoCrashDialog "-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol.ModelContextProtocolSettings]:bAutoStartServer=False" -stdout -FullStdOutLogOutput -NoLogTimes -NoLoadingScreen -NoMessageBus -NoVerifyGC "-abslog=$dir/UE.log" "-NileReport=$cache")
if [[ "${NILE_OFFSCREEN:-0}" = 1 ]];then
    # Exercise UE and Metal without creating a visible game window. This
    # option is for screenshot/logic regression, never for display FPS.
    args+=(-RenderOffScreen -MetalOffscreenOnly)
fi
python3 -c 'import shlex,sys;print(shlex.join(sys.argv[1:]))' "${command[@]}" "${args[@]}" "$@" > "$dir/launch.txt"
set +e
"${command[@]}" "${args[@]}" "$@" > "$dir/console.log" 2>&1
rc=$?
set -e
if [[ "$cache" != "$dir" ]];then
    for file in "$cache"/*.csv "$cache"/*.json;do
        if [[ -f "$file" ]];then cp "$file" "$dir/";fi
    done
fi
if grep -Eqi 'NILE BOOT FAILED|NILE FRAME FAILED|Fatal error:|Assertion failed:|Ensure condition failed:' "$dir/console.log" || [[ ! -s "$dir/engine.csv" ]]; then
    if [ "$rc" = 0 ]; then rc=3; fi
fi
printf '%d\n' "$rc" > "$dir/exit.txt"
grep -Ei 'NILE (BOOT|IMPORT|READY|QA|CLOSE|PRESENTED|OBSERVER|FINISHED|FRAME FAILED)|fatal error|error:|ensure condition failed|assertion failed' "$dir/console.log" | tail -34 || true
echo "EXIT $rc"
exit "$rc"
