#!/usr/bin/env bash
# Ne change rien aux périphériques : ouvre seulement les outils déjà installés.
set -eu

available() { command -v "$1" >/dev/null 2>&1; }
terminal() {
  local shell
  for shell in foot kitty alacritty wezterm konsole ghostty xterm; do
    if available "$shell"; then
      if [[ "$shell" == wezterm ]]; then exec wezterm start -- "$@"; fi
      exec "$shell" -e "$@"
    fi
  done
}
case "${1-}" in
  wifi)
    if available nmtui; then terminal nmtui; fi
    if available nm-connection-editor; then exec nm-connection-editor; fi
    message='Pour choisir un réseau : nmtui (NetworkManager) et un terminal.'
    ;;
  bluetooth)
    if available blueman-manager; then exec blueman-manager; fi
    if available bluedevil-wizard; then exec bluedevil-wizard; fi
    if available bluetoothctl; then terminal bluetoothctl; fi
    message='Installe Blueman, ou utilise bluetoothctl dans un terminal si BlueZ est installé.'
    ;;
  audio)
    if available pavucontrol; then exec pavucontrol; fi
    if available pwvucontrol; then exec pwvucontrol; fi
    if available pavucontrol-qt; then exec pavucontrol-qt; fi
    message='Utilise la molette sur le volume. Pour choisir une sortie audio, installe pavucontrol.'
    ;;
  *) exit 2 ;;
esac
if available notify-send && notify-send 'Réglages Apple Glass' "$message"; then exit 0; fi
printf '%s\n' "$message" >&2
exit 1
