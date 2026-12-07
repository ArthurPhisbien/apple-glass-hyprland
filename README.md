# Apple Glass pour Hyprland

Thème de bureau réversible, inspiré du verre de macOS. Ce n’est ni macOS ni
son moteur natif de réfraction.

- Dock Clear au bord inférieur, avec animations d’ouverture et de fermeture.
- Barre de menus et lanceur Applications (Wofi). Super+Espace appelle le même
  lanceur si le raccourci d’origine peut être sauvegardé.
- Panneau ⚙ : espacement, arrondi, transparence, reflets et mode Clear/givré.
- Contraste adaptatif local par zone si `grim` est installé ; aucune capture
  n’est enregistrée ni envoyée.

## Installation

Sur Arch Linux et dérivés, prévoir Hyprland avec la configuration Lua, Waybar,
Wofi, Python 3 et flock (util-linux). Grim est facultatif. Dans le dossier du
projet, depuis un terminal de ta session Hyprland :

```bash
bash installer.sh
bash "${XDG_DATA_HOME:-$HOME/.local/share}/apple-glass-hyprland/9.2.1/essayer.sh"
```

Tu peux aussi lancer directement `bash essayer.sh` sans installation. L’installateur
ne demande pas sudo, n’installe pas de dépendances, ne configure pas de démarrage
automatique et ne modifie aucun fichier dans `~/.config`. Arrête un essai précédent
avec Ctrl+C avant d’en démarrer un autre.

## Utilisation

Révèle le dock au milieu du bord inférieur. Le bouton ⚙ de la barre supérieure
permet d’ajuster le thème ; les préférences sont locales. Ctrl+C dans le terminal
restaure la session. Si tu veux garder ton raccourci tel quel, lance avec
`--sans-raccourci`. Si une liaison avancée est détectée, le script préfère la
laisser en place plutôt que de risquer de perdre la commande d’origine.

Voir [LIS-MOI.txt](LIS-MOI.txt) et `bash essayer.sh --help` pour les détails.
