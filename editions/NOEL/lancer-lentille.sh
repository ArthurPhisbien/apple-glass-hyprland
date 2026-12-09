#!/usr/bin/env bash
# Explicit opt-in; the normal essayer.sh stays free of native plugins.
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
case "${1-}" in
  -h|--help)
    printf '%s\n' "Usage : bash lancer-lentille.sh [options d’essayer.sh]"       "Compile HyprGlass 1.2.0 pour Hyprland 0.57.2, puis le charge pour cet essai seulement."
    exit 0 ;;
esac
so=$(bash "$src/compiler-lentille.sh")
exec bash "$src/essayer.sh" --hyprglass "$so" "$@"
