"""Read-only, searchable view of the current Hyprland bindings."""
from collections import defaultdict
from html import escape
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import fenetres
import matiere
import reglages

ROOT=Path(__file__).resolve().parent
MODS=((64,"Super"),(1,"Maj"),(4,"Ctrl"),(8,"Alt"),(16,"Mod2"),(32,"Mod3"),(128,"Mod5"))
ALIASES={"return":"Entrée","space":"Espace","escape":"Échap",
         "left":"←","right":"→","up":"↑","down":"↓","backspace":"Retour",
         "mouse_down":"Molette ↓","mouse_up":"Molette ↑","tab":"Tab"}
ORDER=("Applications","Fenêtre","Navigation","Bureaux","Système","Multimédia","Aide")
PLAIN={"exec":"Lancer une commande","exec_cmd":"Lancer une commande",
       "movefocus":"Changer de fenêtre","workspace":"Changer de bureau",
       "killactive":"Fermer la fenêtre","fullscreen":"Plein écran","lua":"Action configurée"}

def clean(text):
    return " ".join(str(text or "").split())[:160]

def group_rows(rows):
    groups=defaultdict(list)
    for row in rows:
        try:
            if row.get("catch_all") or row.get("catchAll"):
                key="Toute touche"
            else:
                key=clean(row.get("key")) or (f"Code {row['keycode']}" if row.get("keycode") else "")
            if not key:
                continue
            key=ALIASES.get(key.casefold(),key.upper() if len(key)==1 or re.fullmatch("f[0-9]+",key,re.I) else key)
            mods=[label for bit,label in MODS if int(row.get("modmask",0)) & bit]
            combo=" + ".join([*mods,key])
            desc=clean(row.get("description"))
            match=re.match(r"^\[([^\]]+)\]\s*(.+)",desc)
            category,title=match.groups() if match else ("Autres",desc)
            title=title or PLAIN.get(clean(row.get("dispatcher")),"Action configurée")
            submap=clean(row.get("submap"))
            if submap not in ("","reset","default"):
                category=f"Mode · {submap}"
            if row.get("release"):
                title+=" (au relâchement)"
            if (combo,title) not in groups[category]:
                groups[category].append((combo,title))
        except (AttributeError,TypeError,ValueError):
            continue
    return groups

def lines(rows):
    groups=group_rows(rows)
    order=sorted(groups,key=lambda name:(ORDER.index(name) if name in ORDER else len(ORDER),name.casefold()))
    for category in order:
        yield f'<span size="small" weight="bold" alpha="74%">{escape(category.upper())}</span>'
        for combo,title in groups[category]:
            # Align common combos without consuming the whole panel on a long one.
            key=escape(combo)
            pad=" "*max(1,23-len(combo))
            yield (f'  <span font_family="monospace"><span background="#30323b" weight="bold"> {key} </span>'
                   f'{pad}</span>  {escape(title)}')

def style(prefs):
    material=matiere.css(prefs,"quick").replace(matiere.QUICK,"window")
    return (ROOT/"fiche.css").read_text()+material

def show(session=None):
    rows=json.loads(fenetres.ctl("-j","binds"))
    if not isinstance(rows,list):
        raise ValueError("Liste Hyprland non reconnue.")
    entries=list(lines(rows)) or ["Aucun raccourci actif."]
    prefs=reglages.read(session) if session else reglages.DEFAULTS
    with tempfile.TemporaryDirectory(prefix="apple-glass-raccourcis-") as work:
        css=Path(work)/"raccourcis.css"
        css.write_text(style(prefs))
        args=["wofi","--dmenu","--conf","/dev/null","--style",str(css),
              "--width","720","--height","570","--location","center",
              "--prompt","Rechercher un raccourci…  ·  Échap pour fermer",
              "--cache-file","/dev/null","--insensitive","--allow-markup",
              "--parse-search","--no-custom-entry","--matching","multi-contains"]
        # Selection only dismisses this reference. Never interpret it as a command.
        result=subprocess.run(args,input="\n".join(entries)+"\n",text=True,stdout=subprocess.DEVNULL)
        if result.returncode not in (0,1):
            raise RuntimeError(f"Wofi a quitté avec le code {result.returncode}.")

if __name__=="__main__":
    try:
        show(Path(sys.argv[1]) if len(sys.argv)>1 else None)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
        print(f"Apple Glass · Raccourcis : {exc}",file=sys.stderr)
        sys.exit(1)
