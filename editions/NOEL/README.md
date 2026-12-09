# Apple Glass NOËL pour Hyprland

Thème de bureau réversible, inspiré du verre de macOS. Ce n’est ni macOS ni
son moteur natif de réfraction.

- Dock Clear au bord inférieur, avec animations d’ouverture et de fermeture.
- Barre de menus et lanceur Applications (Wofi). Super+Espace appelle le même
  lanceur si le raccourci d’origine peut être sauvegardé.
- Panneau ⚙ : espacement, arrondi, transparence, reflets et netteté du fond.
- Le dock affiche le fond en direct via le compositeur, même s’il reste ouvert
  pendant un changement de bureau. Aucune capture n’est faite pour le dock.

## Édition NOËL Optimisée

La Waybar conserve la hauteur du thème classique (32 px configurés).
Une guirlande se fond derrière les icônes et les textes au lieu d’ajouter
une bande. Deux groupes de lumières se relaient en fondu sur huit secondes,
sans coups de flash. La neige tombe entre la barre et le dock, sans
intercepter les clics ; elle se met en pause en plein écran.

Un liseré de neige se forme sur le bord du dock et des panneaux rapides
(Wi-Fi, Bluetooth, son, luminosité). Un petit bonhomme avec un bonnet rouge
est posé au-dessus du bord du dock, sans occuper un emplacement d’icône.
Le dépôt apparaît en fondu continu, sans varier de taille. Les flocons
apparaissent à des moments différents, plutôt que tous d’un coup.

- `bash essayer.sh` : neige et guirlande animée.
- `bash essayer.sh --sans-clignotement` : fond de Noël fixe.
- `bash essayer.sh --sans-guirlande` : neige seule.
- `bash essayer.sh --sans-neige` : fil lumineux seul.
- `bash essayer.sh --sans-noel` : thème Apple Glass classique.
- `Ctrl+C` : arrête l’essai et restaure la session d’origine.

La neige utilise GTK 3, GTK Layer Shell et Cairo. Si le support n’est pas
disponible, la barre et le dock restent utilisables. Cette édition ne remplace
pas un dossier déjà installé.

### Performance

- Les zones touchées par les flocons sont regroupées avant de demander
  un rafraîchissement par écran. La cadence visuelle reste à 20 i/s.
- En plein écran, la boucle d’animation s’arrête ; elle ne redémarre
  qu’une fois le décor à nouveau visible.
- Le dock écoute les événements Hyprland pour le plein écran et conserve
  une vérification périodique de secours. La lentille GPU conserve son
  plafond de 60 i/s et ne force pas de rafraîchissements en continu.

## Installation

Sur Arch Linux et dérivés, prévoir Hyprland avec la configuration Lua, Waybar,
Wofi, Python 3 et flock (util-linux). Grim est facultatif. Dans le dossier du
projet, depuis un terminal de ta session Hyprland :

```bash
bash installer.sh
bash "${XDG_DATA_HOME:-$HOME/.local/share}/apple-glass-hyprland/NOEL-Optimise/essayer.sh"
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

## Lentille en direct, sans image figée

Sur la version **Hyprland 0.57.2 (commit 11cbc6c)**, ferme l’ancien essai
(Ctrl+C), puis lance dans ce dossier :

```bash
bash lancer-lentille.sh
```

Le script compile [HyprGlass 1.2.0](https://github.com/hyprnux/hyprglass/tree/56714382e7ee6a46826bc8586f6d68b662c60c8a)
depuis l’archive source fournie, contre les en-têtes et bibliothèques
installés sur ce PC. Il ne réutilise pas l’ancien binaire qui demandait
`libhyprgraphics.so.5`. Aucun téléchargement, sudo, mise à niveau système,
lien symbolique ni désactivation des vérifications. Le module reste dans le
cache utilisateur et est chargé uniquement pour cet essai. Le premier lancement
peut prendre quelques minutes.

Prérequis de compilation : GCC C++23, Make, pkg-config et wayland-scanner,
les en-têtes de la version de Hyprland utilisée et ceux de ses bibliothèques.
Le script affiche la première dépendance absente. Ne mélange pas de paquets
d’une autre version juste pour le faire démarrer.

Si tu as déjà un module réellement compatible, lance directement :

```bash
bash essayer.sh --hyprglass /chemin/vers/hyprglass.so
```

HyprGlass déforme les pixels derrière le dock pendant les changements
de bureau, sans capture grim. Si la compatibilité ou le rendu des couches
n’est pas confirmé, l’essai GPU s’arrête au lieu d’afficher un faux résultat.
`bash essayer.sh` sans option reste le mode transparent classique, sans lentille
de dock. Ctrl+C décharge le module utilisé par cet essai.

### Écran verrouillé

Cadenas Waybar et commande bash verrouiller.sh. Le guide LIS-MOI.txt explique le test manuel et le branchement facultatif à Hypridle.


Fenêtres rapides
Les panneaux Apple Glass de la Waybar (Wi-Fi, réseaux, Bluetooth, appareils, son
et luminosité) suivent les réglages du verre en direct : arrondi, transparence,
reflets, netteté et espacement. Les outils système externes gardent leur apparence.
Dans l’édition Noël, ouvre ⚙ puis coche ou décoche « Afficher la neige ».
Le choix est conservé. La neige tombe ou disparaît avec ses dépôts et le bonhomme
du dock, sans modifier la guirlande ni l’illustration de l’écran verrouillé.
Avec `--sans-neige` ou `--sans-noel`, le bouton est masqué pour cet essai.

### Démarrage automatique
Exécuter `bash activer-noel.sh` après avoir fermé l’essai actuel. Reconnexion nécessaire. Le retrait se fait avec `bash activer-noel.sh --desactiver`. Si nécessaire, précise `--config CHEMIN` sur les deux commandes. Aucune compilation au démarrage ; `bash lancer-lentille.sh` reste facultatif pour un essai de réfraction GPU.
