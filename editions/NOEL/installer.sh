#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
base="${XDG_DATA_HOME:-$HOME/.local/share}/apple-glass-hyprland"
dest="$base/NOEL-Suivi"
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
files=(alimentation.py alimentation.css indicateur_maj.py fiche.py fiche.css fiche_bind.py activer-noel.sh demarrage.py mise_a_jour.py verrouiller.sh verrou_bind.py Apercu-Verrouillage.jpg README.md LIS-MOI.txt essayer.sh installer.sh lancer-lentille.sh compiler-lentille.sh lanceur.sh reglages-systeme.sh rapide.py reseaux.py noel.py hiver.py evenements.py popup.css profil.py fenetres.py raccourci.py applications.py contraste.py matiere.py lentille.py fond_panneau.py verre_gpu.py mouvement.py reglages.py dock.json haut.json verre.css wofi.css reglages.css)
for file in "${files[@]}"; do
  [[ -f "$src/$file" && ! -L "$src/$file" ]] || { printf 'Fichier manquant ou invalide : %s\n' "$file" >&2; exit 1; }
  cp -- "$src/$file" "$stage/$file"
done
mkdir -- "$stage/icones"
for icon in alimentation maj-profil maj-telechargement maj-prete wifi ethernet bluetooth audio muet luminosite batterie verrouillage guirlande-neon guirlande-fondu neige-deposee neige-effacee bonhomme-noel; do
  file="icones/$icon.svg"
  [[ -f "$src/$file" && ! -L "$src/$file" ]] || { printf 'Icône manquante : %s\n' "$file" >&2; exit 1; }
  cp -- "$src/$file" "$stage/$file"
done
mkdir -- "$stage/tiers"
for file in tiers/hyprglass-1.2.0-source.tar.gz tiers/LICENSE-HyprGlass.txt; do
  [[ -f "$src/$file" && ! -L "$src/$file" ]] || { printf 'Source manquante : %s\n' "$file" >&2; exit 1; }
  cp -- "$src/$file" "$stage/$file"
done
mkdir -p -- "$stage/verrouillage/assets" "$stage/verrouillage/templates"
for file in verrouillage/verrouiller.sh verrouillage/date-fr.sh verrouillage/templates/ecran.conf verrouillage/assets/cadenas.png verrouillage/assets/normal.jpg verrouillage/assets/noel.jpg verrouillage/mode; do
  [[ -f "$src/$file" && ! -L "$src/$file" ]] || { printf 'Fichier de verrouillage manquant : %s\n' "$file" >&2; exit 1; }
  cp -- "$src/$file" "$stage/$file"
done
chmod 755 "$stage/"*.sh "$stage/verrouillage/"*.sh
mv -T -n -- "$stage" "$dest"
printf 'Installation utilisateur : %s\nLancer : bash %q\n' "$dest" "$dest/essayer.sh"
