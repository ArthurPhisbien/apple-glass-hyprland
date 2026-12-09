"""Read-only, searchable view of the current Hyprland bindings."""
import ast
from collections import defaultdict
from html import escape
import json
import os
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
ALIASES.update({"print":"Impr. écran","mouse:272":"Clic gauche","mouse:273":"Clic droit",
                "xf86audioraisevolume":"Volume +","xf86audiolowervolume":"Volume −",
                "xf86audiomute":"Muet","xf86audiomicmute":"Micro muet",
                "xf86monbrightnessup":"Luminosité +","xf86monbrightnessdown":"Luminosité −",
                "xf86audioplay":"Lecture","xf86audionext":"Suivant","xf86audioprev":"Précédent"})
ORDER=("Applications","Fenêtre","Navigation","Bureaux","Souris","Captures","Système",
       "Barre","Accessibilité","Son","Écran","Multimédia","Aide")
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

def local_hints(path):
    # Keep local reference tips without importing or executing a user dotfile.
    try:
        with path.open("rb") as f:
            data=f.read(65537)
        if len(data)>65536:
            return []
        for node in ast.parse(data).body:
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="EXTRA" for t in node.targets):
                extras=ast.literal_eval(node.value)
                if isinstance(extras,(list,tuple)):
                    return [tuple(map(clean,row)) for row in extras[:50] if isinstance(row,(list,tuple))
                            and len(row)==3 and all(isinstance(part,str) and part.strip() for part in row)]
    except (OSError,SyntaxError,ValueError,TypeError,RecursionError):
        pass
    return []

def lines(rows,hints=()):
    groups=group_rows(rows)
    for category,combo,title in hints:
        if (combo,title) not in groups[category]:
            groups[category].append((combo,title))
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
    config=Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")
    hints=local_hints(config/"hypr/scripts/help.py")
    entries=list(lines(rows,hints)) or ["Aucun raccourci actif."]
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
