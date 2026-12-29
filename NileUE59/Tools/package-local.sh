#!/bin/bash
# Build an offline, local Mac application, using this user's original game icon.
# This is a separate bundle, independent of the Mac App Store staging target.
# Uses an ad hoc signature without account, provisioning profile, server or debugger entitlements.
set -euo pipefail
cd "$(dirname "$0")/.."
revision="${1:?unique build id}"
[[ "$revision" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
folder="$PWD/Build/Local-$revision"
[[ ! -e "$folder" ]] || { echo "A build with this id already exists";exit 64; }
case "${2:-Shipping}" in
    Development) executable=Nile ;;
    Shipping) executable=Nile-Mac-Shipping ;;
    *) exit 64 ;;
esac
source="$PWD/Game/Saved/StagedBuilds/Mac/$executable.app"
if [[ ! -d "$source" && -d "$PWD/Game/Saved/StagedBuilds/Mac/Nile.app" ]]; then
    source="$PWD/Game/Saved/StagedBuilds/Mac/Nile.app"
fi
destination="$folder/尼罗河回声.app"
test -x "$source/Contents/MacOS/$executable"
mkdir "$folder"
cp -cR "$source" "$destination"
assets="$destination/Contents/UE/Nile/Content/River"
# Non-UFS art can be iterated independently of the cooked map.
for data in Light.metal Nile.metallib Groom-modern.raw Groom-old.raw Portrait-grade.raw;do
    if [ -f "Game/Content/River/$data" ];then cp "Game/Content/River/$data" "$assets/"; fi
done
cp Game/Content/River/Blender/*.py "$assets/Blender/"
mkdir -p "$assets/Cinema/Gallery"
cp Game/Content/River/Cinema/Gallery/*.jpg "$assets/Cinema/Gallery/"
cd "$destination/Contents"
test -s UE/Nile/Content/River/Light.metal
test -s UE/Nile/Content/River/Data/modern/world.raw
test -s UE/Nile/Content/River/Blender/Photograph.py
cp UE/Nile/Content/River/Nile.icns Resources/Nile.icns
python3 - <<'PY'
from pathlib import Path
import plistlib
path=Path('Info.plist')
data=plistlib.loads(path.read_bytes())
for key in ('CFBundleIconName','NSAppTransportSecurity'):
    data.pop(key,None)
data.update(CFBundleIdentifier="local.nile.echoes.ue59",CFBundleIconFile="Nile.icns",
    CFBundleName="尼罗河回声",CFBundleDisplayName="尼罗河回声 · 两颗星",
    CFBundleShortVersionString="4.0.0",CFBundleDevelopmentRegion="zh-Hans",
    NSHighResolutionCapable=True, NSSupportsAutomaticGraphicsSwitching=True)
path.write_bytes(plistlib.dumps(data))
PY
cd "$folder"
codesign --force --sign - --timestamp=none "$destination"
codesign --verify --strict --deep --verbose=2 "$destination" > codesign.log 2>&1
tail -2 codesign.log
du -sh "$destination"
