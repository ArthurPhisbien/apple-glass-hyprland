# Apple Glass pour Hyprland

Thème de bureau réversible, inspiré du verre de macOS. Ce n’est ni macOS ni
son moteur natif de réfraction.

- Dock Clear au bord inférieur, avec animations d’ouverture et de fermeture.
- Barre de menus et lanceur Applications (Wofi). Super+Espace appelle le même
  lanceur si le raccourci d’origine peut être sauvegardé.
- Panneau ⚙ : espacement, arrondi, transparence, reflets et netteté du fond.
- Contraste adaptatif local par zone si `grim` est installé ; aucune capture
  n’est enregistrée ni envoyée.

## Installation

Sur Arch Linux et dérivés, prévoir Hyprland avec la configuration Lua, Waybar,
Wofi, Python 3 et flock (util-linux). Grim est facultatif. Dans le dossier du
projet, depuis un terminal de ta session Hyprland :

```bash
bash installer.sh
bash "${XDG_DATA_HOME:-$HOME/.local/share}/apple-glass-hyprland/9.11/essayer.sh"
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

### Réglages rapides (V9.11)

Les libellés système sont remplacés par des icônes monochromes. Survole-les
pour lire les valeurs et l’état. Le clic ouvre le panneau Apple Glass sous
la barre ; reclique sur la même icône ou appuie sur Échap pour le fermer.
Le Wi-Fi (NetworkManager) et le Bluetooth (BlueZ) peuvent être activés ou
désactivés. Le volume (wpctl) et la luminosité (brightnessctl, si l’écran
expose un rétroéclairage) s’ajustent avec un curseur. La molette d’origine
reste utilisable sur les icônes du son et de la luminosité.

Le panneau s’ancre avec GTK Layer Shell (comme celui du dock). Les boutons « Gérer » et le clic droit sur le Wi-Fi et le Bluetooth ouvrent
la liste dans le même panneau. Le Wi-Fi affiche les réseaux, la force du
signal et l’état de connexion ; Actualiser lance un nouveau scan. Le
Bluetooth affiche les appareils jumelés et permet de les connecter ou
déconnecter. Lorsqu’un nouveau réseau exige un mot de passe, ou pour le
premier jumelage Bluetooth, les boutons en bas ouvrent les outils système
déjà installés. Le clic droit sur le son conserve l’accès au mixeur. ⚙ reste dédié au dock. Aucun paquet
n’est installé automatiquement et la Waybar d’origine reste intacte.

## Réfraction dynamique expérimentale

La V9.8 propose un backend GPU optionnel avec [HyprGlass](https://github.com/hyprnux/hyprglass).
Utilise uniquement un module HyprGlass compilé pour la version et le build exacts de ta
session (`hyprctl version`). Consulte les versions compatibles en amont et garde le
module déchargé avant cet essai.

```bash
bash essayer.sh --hyprglass /chemin/vers/hyprglass.so
```

Le script ne télécharge et n’installe pas le plugin ; il charge uniquement le
module fourni et tente de le décharger à la sortie. Il ne modifie pas une
configuration HyprGlass déjà chargée. Si les couches ou la compatibilité ne
sont pas confirmées, l’essai GPU s’arrête. Sans l’option, le rendu V9.7 reste
disponible. Lorsque le GPU est actif, le dock, la barre et le panneau suivent
le fond en direct (60 mises à jour/s maximum quand le fond change), sans
capture grim ni traitement d’image côté Python. Le curseur Netteté agit alors
sur le rayon du flou natif du plugin ; Reflets et réfraction dose la lentille.

### Écran verrouillé

Cadenas Waybar et commande bash verrouiller.sh. Le guide LIS-MOI.txt explique le test manuel et le branchement facultatif à Hypridle.


Fenêtres rapides
Les panneaux Apple Glass de la Waybar (Wi-Fi, réseaux, Bluetooth, appareils, son
et luminosité) suivent les réglages du verre en direct : arrondi, transparence,
reflets, netteté et espacement. Les outils système externes gardent leur apparence.
