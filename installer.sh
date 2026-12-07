#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
base="${XDG_DATA_HOME:-$HOME/.local/share}/apple-glass-hyprland"
dest="$base/9.8"
for cmd in python3 waybar wofi hyprctl flock; do
  command -v "$cmd" >/dev/null || { printf 'Dépendance manquante : %s\n' "$cmd" >&2; exit 1; }
done
mkdir -p -- "$base"
if [[ -e "$dest" || -L "$dest" ]]; then
  printf 'Déjà installé : %s\nLancer : bash %q\n' "$dest" "$dest/essayer.sh"
  exit 0
fi
stage=$(mktemp -d -- "$base/.install.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
files=(README.md LIS-MOI.txt essayer.sh installer.sh lanceur.sh profil.py fenetres.py raccourci.py applications.py contraste.py matiere.py lentille.py fond_panneau.py verre_gpu.py mouvement.py reglages.py dock.json haut.json verre.css wofi.css reglages.css)
for file in "${files[@]}"; do
  [[ -f "$src/$file" && ! -L "$src/$file" ]] || { printf 'Fichier manquant ou invalide : %s\n' "$file" >&2; exit 1; }
  cp -- "$src/$file" "$stage/$file"
done
chmod 755 "$stage/"*.sh
mv -T -n -- "$stage" "$dest"
printf 'Installation utilisateur : %s\nLancer : bash %q\n' "$dest" "$dest/essayer.sh"
