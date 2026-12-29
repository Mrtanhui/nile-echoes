#!/bin/bash
# Reuse installed CPU-only helpers in the local uv cache. No installation.
set -eu
if python3 -c 'import PIL, numpy' 2>/dev/null; then exec python3 "$@"; fi
for pyminor in 12 11 14; do
 py="$HOME/.local/share/uv/python/cpython-3.$pyminor-macos-aarch64-none/bin/python3"
 [ -x "$py" ] || continue
 for item in "$HOME"/.cache/uv/archive-v0/*/PIL/_imaging.cpython-3"$pyminor"-darwin.so; do [ -f "$item" ] && p="$(dirname "$(dirname "$item")")"; done
 for item in "$HOME"/.cache/uv/archive-v0/*/numpy/_core/_multiarray_umath.cpython-3"$pyminor"-darwin.so; do [ -f "$item" ] && n="$(dirname "$(dirname "$(dirname "$item")")")"; done
 if [ -n "${p:-}" ] && [ -n "${n:-}" ]; then export PYTHONPATH="$p:$n" PYTHONDONTWRITEBYTECODE=1; exec "$py" "$@"; fi
done
echo '请用已安装 Pillow 与 numpy 的 Python 运行。' >&2
exit 2
