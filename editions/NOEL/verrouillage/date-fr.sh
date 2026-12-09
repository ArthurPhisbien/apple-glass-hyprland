#!/usr/bin/env bash
set -euo pipefail
jours=('' lundi mardi mercredi jeudi vendredi samedi dimanche)
mois=('' janvier février mars avril mai juin juillet août septembre octobre novembre décembre)
read -r semaine jour mois_num < <(date '+%u %d %m')
nom=${jours[10#$semaine]}
printf '%s %d %s\n' "${nom^}" "$((10#$jour))" "${mois[10#$mois_num]}"
