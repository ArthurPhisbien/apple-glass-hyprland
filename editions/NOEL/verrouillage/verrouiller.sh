#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
usage() { printf '%s\n' 'Usage : bash verrouiller.sh normal|noel|auto [--config-seule]'; }
mode=${1:-auto}
case "$mode" in
  --help|-h) usage; exit 0 ;;
  auto)
    mode=normal
    if [[ -f "$here/mode" ]]; then
      IFS= read -r mode < "$here/mode" || true
    fi ;;
esac
case "$mode" in normal|noel) ;; *) usage >&2; exit 2 ;; esac
case "${2-}" in ''|--config-seule) ;; *) usage >&2; exit 2 ;; esac
(( $# <= 2 )) || { usage >&2; exit 2; }
# Hyprlang and the command in the date widget must both see a literal, safe path.
case $here in *[$'\r\n"\x60$#\\']*) printf '%s\n' 'Chemin incompatible : utilise un dossier sans guillemets, dièse ni symbole dollar.' >&2; exit 2;; esac
fond="$here/assets/$mode.jpg"
date_cmd="$here/date-fr.sh"
icone="$here/assets/cadenas.png"
template="$here/templates/ecran.conf"
for f in "$fond" "$date_cmd" "$icone" "$template"; do
  [[ -s "$f" ]] || { printf 'Archive incomplète : %s\n' "$f" >&2; exit 2; }
done
render() {
  local l
  while IFS= read -r l || [[ -n "$l" ]]; do
    case $l in
      '    path = @FOND@') printf '    path = %s\n' "$fond" ;;
      '    path = @ICONE@') printf '    path = %s\n' "$icone" ;;
      '    text = cmd[update:60000] bash "@DATE@"') printf '    text = cmd[update:60000] bash "%s"\n' "$date_cmd" ;;
      *) printf '%s\n' "$l" ;;
    esac
  done < "$template"
}
if [[ ${2-} == --config-seule ]]; then render; exit 0; fi
if ! command -v hyprlock >/dev/null 2>&1; then
  printf '%s\n' 'Hyprlock est absent. Installe le paquet officiel hyprlock (sur Arch : sudo pacman -S hyprlock).' >&2
  exit 3
fi
if [[ -z ${WAYLAND_DISPLAY:-} || -z ${HYPRLAND_INSTANCE_SIGNATURE:-} || ! -d ${XDG_RUNTIME_DIR:-} || ! -O $XDG_RUNTIME_DIR ]]; then
  printf '%s\n' 'Lance ce script depuis un terminal de ta session Hyprland.' >&2; exit 4
fi
[[ "$XDG_RUNTIME_DIR" != *[$'\n\r']* ]] || exit 4
umask 077
exec 8>"$XDG_RUNTIME_DIR/apple-glass-verrouillage.guard"
flock -n 8 || exit 0
if pgrep -u "$UID" -x hyprlock >/dev/null; then exit 0; fi
conf=$(mktemp "$XDG_RUNTIME_DIR/apple-glass-hyprlock.XXXXXX.conf")
trap 'rm -f -- "$conf"' EXIT
render > "$conf"
hyprlock --config "$conf"
