# Apple Glass pour Hyprland

| Édition | Contenu |
| --- | --- |
| [Normal](editions/Normal) | Dock Liquid Glass, Waybar, lanceur, panneaux synchronisés et verrouillage Normal. |
| [Noël](editions/NOEL) | Guirlande, neige réglable, panneaux synchronisés et verrouillage de Noël. |

Depuis le dossier de l’édition, `bash essayer.sh` lance un essai réversible (`Ctrl+C` pour arrêter). La version historique V9.8 reste disponible à la racine.

### Installer Noël à chaque ouverture de session

Dans une session Hyprland, après avoir arrêté l’essai précédent :

```bash
cd editions/NOEL
bash activer-noel.sh
```

Le script installe dans ton dossier utilisateur et ajoute un bloc de démarrage à la configuration Hyprland, dont il garde une sauvegarde. Il ne modifie ni l’écran de connexion ni les paquets système. Il faut Python 3, Waybar, Wofi, Hyprlock et GTK Layer Shell. Pas de compilation ni de chargement HyprGlass au démarrage : la lentille GPU reste un essai séparé avec `bash lancer-lentille.sh`.

Déconnecte-toi puis reconnecte-toi. Pour revenir au démarrage habituel, lance `bash activer-noel.sh --desactiver` et reconnecte-toi. Si ta configuration n’est pas à l’emplacement habituel, ajoute `--config /chemin/vers/hyprland.lua` aux deux commandes.

## Documentation historique (V9.8)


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
bash "${XDG_DATA_HOME:-$HOME/.local/share}/apple-glass-hyprland/9.8/essayer.sh"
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

### Mises à jour automatiques de Noël

Relance une fois `bash activer-noel.sh` depuis **la dernière version** (Git est requis), même si Noël est déjà configuré au démarrage. À chaque connexion Hyprland puis toutes les 30 minutes pendant la session, Noël vérifie la branche `main` de ce dépôt. Les changements apportés à `editions/NOEL` sont préparés sans interrompre le bureau et chargés à la connexion suivante. Une erreur de téléchargement ou une réécriture non linéaire de l’historique conserve la version en place. Les réglages personnels ne sont pas remplacés.

Depuis le dossier de l’édition, `python3 mise_a_jour.py --origine` suspend le suivi et revient à la copie installée à la prochaine connexion ; `python3 mise_a_jour.py --reprendre` le réactive. Aucun téléchargement de module exécutable HyprGlass n’est ajouté au démarrage.

### Fiche des raccourcis

**Super+F1** affiche les raccourcis actifs de Hyprland dans une fiche Apple Glass avec recherche. Les catégories et descriptions de ta config sont gardées ; la fiche n’exécute aucune action. Pour conserver le panneau d’origine pendant un essai : `bash essayer.sh --sans-fiche`.

### Alimentation et état des mises à jour

Les deux éditions ajoutent un bouton d’alimentation près de l’horloge. Les actions de sortie, veille, redémarrage et extinction demandent une confirmation. Le bouton de verrouillage reste séparé.

Sur Noël, l’icône des **mises à jour du profil** indique la recherche, le téléchargement et la version prête pour la prochaine connexion. Elle ne s’occupe pas des paquets Arch. Clique dessus pour déclencher une vérification quand le suivi est actif.
