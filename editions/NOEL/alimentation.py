"""Session actions chosen locally in a separate, themed menu."""
import fcntl
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import matiere
import reglages

ROOT=Path(__file__).resolve().parent
ACTIONS=("Verrouiller","Mettre en veille","Fermer la session","Redémarrer","Éteindre")
CANCEL="Annuler"

def choose(css,prompt,entries,height):
    result=subprocess.run(["wofi","--dmenu","--conf","/dev/null","--style",str(css),
        "--width","380","--height",str(height),"--location","center","--prompt",prompt,
        "--cache-file","/dev/null","--no-custom-entry","--no-actions"],
        input="\n".join(entries)+"\n",text=True,capture_output=True,check=False)
    choice=result.stdout.strip()
    return choice if result.returncode==0 and choice in entries else None

def command(action):
    if action=="Verrouiller":
        return ["bash",str(ROOT/"verrouiller.sh"),"--waybar"]
    if action=="Fermer la session":
        if shutil.which("hyprshutdown"):
            return ["hyprshutdown"]
        return ["hyprctl","dispatch","hl.dsp.exit()"]
    if action in ACTIONS[1:]:
        return ["systemctl",{"Mettre en veille":"suspend","Redémarrer":"reboot","Éteindre":"poweroff"}[action]]
    raise ValueError("Action non reconnue.")

def style(prefs):
    material=matiere.css(prefs,"quick").replace(matiere.QUICK,"window")
    return (ROOT/"alimentation.css").read_text()+material

def menu(session):
    with tempfile.TemporaryDirectory(prefix="apple-glass-alimentation-") as work:
        css=Path(work)/"alimentation.css"
        css.write_text(style(reglages.read(session)))
        selected=choose(css,"Alimentation · Échap pour fermer",ACTIONS,302)
        if selected not in ACTIONS or not session.is_file():
            return
        if selected!="Verrouiller":
            yes=f"Confirmer : {selected}"
            prompt="Pense à enregistrer ton travail" if selected!="Mettre en veille" else "Mettre l’ordinateur en veille ?"
            if choose(css,prompt,(CANCEL,yes),140)!=yes or not session.is_file():
                return
        subprocess.run(command(selected),check=True)

def main():
    current=os.environ.get("APPLE_GLASS_SESSION")
    if not current:
        return
    session=Path(current)
    try:
        # Keep at most one power menu per session. Never power off from a preview that ended.
        with (session.parent/"alimentation.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            if session.is_file():
                menu(session)
    except (FileNotFoundError,BlockingIOError):
        return
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:
        print(f"Apple Glass · Alimentation : {exc}",flush=True)
        if shutil.which("notify-send"):
            subprocess.run(["notify-send","Apple Glass · Alimentation","Action refusée ou indisponible."],check=False)

if __name__=="__main__":
    main()
