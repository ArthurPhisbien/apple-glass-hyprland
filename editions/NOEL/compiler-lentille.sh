#!/usr/bin/env bash
# Build the pinned upstream source locally. Never modifies system packages or runs sudo.
set -euo pipefail
export LC_ALL=C
src=$(cd -- "$(dirname -- "$0")" && pwd)
revision="11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947"
commit="56714382e7ee6a46826bc8586f6d68b662c60c8a"
checksum="9df391d24a0a1c7fabbacbb9566bec49ecd07a677e19142536db48c17945b297"
archive="$src/tiers/hyprglass-1.2.0-source.tar.gz"

die() { printf '%s\n' "$*" >&2; exit 1; }
(( EUID != 0 )) || die "Lance ce script en utilisateur normal, sans sudo."
[[ -n ${HYPRLAND_INSTANCE_SIGNATURE:-} ]] || die "Ouvre un terminal dans la session Hyprland."

for cmd in hyprctl pkg-config make gcc g++ wayland-scanner tar sha256sum flock ldd; do
    command -v "$cmd" >/dev/null || die "Outil absent : $cmd. Voir le README pour les prérequis."
done
info=$(hyprctl version 2>&1) || die "$info"
[[ "$info" == *"$revision"* ]] ||
    die $'Ce paquet cible Hyprland 0.57.2 (commit 11cbc6c). Aucune compilation ni aucun chargement.\n'"$info"

deps=(hyprland hyprgraphics hyprutils hyprlang hyprcursor aquamarine pixman-1 libdrm wayland-server)
for dep in "${deps[@]}"; do
    pkg-config --exists "$dep" || die "En-têtes ou fichiers pkg-config manquants : $dep"
done
header_version=$(pkg-config --modversion hyprland)
[[ "$header_version" == "0.57.2" ]] ||
    die "En-têtes Hyprland $header_version, mais session 0.57.2 : aucune compilation."
printf '%s  %s\n' "$checksum" "$archive" | sha256sum -c --status ||
    die "Empreinte de l’archive source HyprGlass différente. Rien n’a été exécuté."

ident=$(printf '%s\n' "$info" "$(pkg-config --modversion "${deps[@]}")" "$checksum" | sha256sum)
ident=${ident%% *}
base="${XDG_CACHE_HOME:-$HOME/.cache}/apple-glass-hyprland/lentille"
mkdir -p -- "$base"
exec {lock}>"$base/.build.lock"
flock "$lock"

out="$base/hyprglass-1.2.0-$ident.so"
check_deps() {
    local result
    result=$(ldd "$1" 2>&1) || { printf '%s\n' "$result" >&2; return 1; }
    if [[ "$result" == *'not found'* ]]; then
        printf '%s\n' "$result" >&2
        return 1
    fi
}
if [[ -f "$out" && ! -L "$out" ]] && check_deps "$out"; then
    printf '%s\n' "$out"
    exit 0
fi
stage=$(mktemp -d -- "$base/.build.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
tar --extract --gzip --file "$archive" --directory "$stage" --no-same-owner --no-same-permissions
checkout="$stage/hyprglass-$commit"
[[ "$(cat "$checkout/.hyprland-version")" == "0.57.2" ]] || die "Archive incompatible."
printf '%s\n' "Compilation de HyprGlass avec les bibliothèques de ce PC…" >&2
make -C "$checkout" -j2 HYPRGLASS_VERSION=1.2.0 CXX=g++ CC=gcc >&2
[[ -s "$checkout/hyprglass.so" ]] || die "Le module HyprGlass n’a pas été produit."
check_deps "$checkout/hyprglass.so" || die "Une bibliothèque du module compilé reste introuvable. Aucun chargement."
chmod 700 -- "$checkout/hyprglass.so"
mv -T -- "$checkout/hyprglass.so" "$out"
printf '%s\n' "$out"
