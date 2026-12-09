"""Waybar status for the Apple Glass Noël profile, not for system packages."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import mise_a_jour as maj

ROOT=Path(__file__).resolve().parent
TEXT={
    "idle":"Profil Noël à jour · cliquer pour vérifier GitHub",
    "checking":"Mise à jour du profil · recherche ou téléchargement en cours…",
    "preparing":"Mise à jour téléchargée · vérification des fichiers…",
    "ready":"Mise à jour téléchargée · reconnecte-toi pour l’appliquer",
    "paused":"Mises à jour du profil suspendues",
    "preview":"Profil Noël en essai · utilise activer-noel.sh pour activer le suivi",
    "error":"Mise à jour du profil indisponible · cliquer pour réessayer",
}

def tracked(state,root):
    return root==state.parent/"NOEL-Suivi" or (root.parent==state and maj.HASH.fullmatch(root.name))

def busy(state):
    try:
        with (state/"update.lock").open("rb") as lock:
            fcntl.flock(lock,fcntl.LOCK_SH|fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except OSError:
        pass
    return False

def flag(state,root=ROOT):
    if not tracked(state,root):
        return "preview"
    if (state/"pause").exists():
        return "paused"
    marker=state/"phase"
    try:
        phase=marker.read_text().strip() if time.time()-marker.stat().st_mtime<180 else ""
    except OSError:
        phase=""
    if busy(state):
        return "preparing" if phase=="preparing" else "checking"
    release=maj.choose(state,root)
    if release!=root:
        return "ready"
    if phase=="error":
        return "error"
    if not maj.revision(state/"commit"):
        return "preview-start"
    return "idle"

TEXT["preview-start"]="Suivi du profil activé · cliquer pour lancer une vérification"

def status(state,root=ROOT):
    phase=flag(state,root)
    return {"text":" ","class":phase,"tooltip":TEXT[phase]}

def watch(session):
    state=maj.state_dir().resolve()
    last=None
    while session.is_file():
        value=status(state)
        if value!=last:
            print(json.dumps(value,ensure_ascii=False),flush=True)
            last=value
        time.sleep(1)

def clicked(session):
    if not session.is_file():
        return
    state=maj.state_dir().resolve()
    phase=flag(state)
    message=TEXT[phase]
    if phase in ("idle","preview-start","error"):
        try:
            changed=maj.check(state,blocking=False)
            message=TEXT["ready"] if changed or flag(state)=="ready" else TEXT["idle"]
        except BlockingIOError:
            message=TEXT["checking"]
        except (OSError,ValueError,SyntaxError,subprocess.SubprocessError):
            message=TEXT["error"]
    if shutil.which("notify-send"):
        subprocess.run(["notify-send","Apple Glass · Profil Noël",message],check=False)

def css():
    ico=ROOT/"icones"
    target=".apple-menu #custom-maj-profil"
    paths={"idle":"maj-profil","checking":"maj-telechargement","preparing":"maj-telechargement",
           "ready":"maj-prete","error":"maj-profil","paused":"maj-profil","preview":"maj-profil",
           "preview-start":"maj-profil"}
    rules=[f'{target} {{ background-position:center; background-repeat:no-repeat; background-size:16px 16px; min-width:23px; }}']
    for state,icon in paths.items():
        opacity=.50 if state in ("idle","paused","preview","preview-start") else 1
        uri=(ico/f"{icon}.svg").as_uri()
        rules.append(f'{target}.{state} {{ background-image:url("{uri}"); opacity:{opacity}; }}')
    rules.append(f'''
@keyframes apple-maj-pulse {{ 0% {{ opacity:.48; }} 50% {{ opacity:1; }} 100% {{ opacity:.48; }} }}
{target}.checking, {target}.preparing {{ animation: apple-maj-pulse 1.8s ease-in-out infinite; }}
''')
    return "\n".join(rules)

if __name__=="__main__":
    current=os.environ.get("APPLE_GLASS_SESSION")
    if current:
        session=Path(current)
        if sys.argv[1:]==["--cliquer"]:
            clicked(session)
        elif not sys.argv[1:]:
            watch(session)
