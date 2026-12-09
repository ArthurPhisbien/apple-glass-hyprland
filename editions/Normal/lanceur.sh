#!/usr/bin/env bash
set -eu
root=$(cd -- "$(dirname -- "$0")" && pwd)
exec flock -n "${XDG_RUNTIME_DIR:?}/arch-apple-glass-wofi.lock" wofi --show drun --style "$root/wofi.css" --width 560 --height 400

