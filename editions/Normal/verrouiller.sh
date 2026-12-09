#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
mode=auto
if [[ ${1-} == --waybar ]]; then
    mode=${APPLE_GLASS_LOCK_MODE:-auto}
    if ! command -v hyprlock >/dev/null 2>&1; then
        if command -v notify-send >/dev/null 2>&1; then
            notify-send 'Apple Glass : verrouillage' 'Le paquet Hyprlock est nécessaire.' || true
        fi
        printf '%s\n' 'Installe Hyprlock : sudo pacman -S hyprlock' >&2
        exit 3
    fi
    shift
fi
exec bash "$root/verrouillage/verrouiller.sh" "$mode" "$@"
