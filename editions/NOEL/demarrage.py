"""Install Christmas Glass into the user's session, with exact rollback."""
import argparse
import ctypes
import fcntl
import json
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import tempfile
import sys
import time

ROOT=Path(__file__).resolve().parent
TAG="apple-glass-noel-autostart"
EDITION="NOEL-Suivi"

def config_file(explicit):
    config=Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")/"hypr"
    choices=[config/n for n in ("hyprland.lua","hyprland.conf") if (config/n).is_file()]
    if explicit is None and len(choices)!=1:
        raise ValueError("Indique le fichier utilisé par Hyprland avec --config CHEMIN (.lua ou .conf).")
    path=Path(explicit).expanduser() if explicit else choices[0]
    if path.suffix not in (".lua",".conf"):
        raise ValueError("Le fichier de configuration doit se terminer par .lua ou .conf.")
    path=path.resolve(strict=True)
    metadata=path.stat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid!=os.getuid():
        raise ValueError("La configuration doit être un fichier normal appartenant à ton compte.")
    return path

def stanza(kind, command):
    # Only ASCII-safe path syntax enters hyprlang, which does its own variable substitution.
    if any(c in command for c in '\r\n\0'):
        raise ValueError("Le chemin de lancement contient un caractère non compatible.")
    if kind==".lua":
        return ("--", 'hl.on("hyprland.start", function()\n  hl.exec_cmd('+
                json.dumps(command,ensure_ascii=False)+')\nend)')
    if any(c in command for c in '$#'):
        raise ValueError("Choisis un dossier sans $ ni # pour Hyprlang.")
    return "#","exec-once = "+command

def updated(original, kind, command):
    prefix="--" if kind==".lua" else "#"
    begin=f"{prefix} {TAG} BEGIN"
    end=f"{prefix} {TAG} END"
    lines=original.splitlines(keepends=True)
    starts=[i for i,line in enumerate(lines) if line.rstrip('\r\n')==begin]
    ends=[i for i,line in enumerate(lines) if line.rstrip('\r\n')==end]
    if starts or ends:
        if len(starts)!=1 or len(ends)!=1 or starts[0]>=ends[0]:
            raise ValueError("Le bloc de démarrage a été modifié. Aucun changement appliqué.")
        a,b=starts[0],ends[0]
        block="".join(lines[a+1:b])
        head=headline(kind)
        if not block.startswith(head) or (kind==".lua" and not block.endswith("\nend)\n")) or len(block.splitlines())!=(3 if kind==".lua" else 1):
            raise ValueError("Le bloc de démarrage contient d’autres lignes. Aucun changement appliqué.")
        lines[a:b+1]=[]
    if command is None:
        return "".join(lines)
    _,body=stanza(kind,command)
    saved="".join(lines)
    divider="\n" if saved and not saved.endswith("\n") else ""
    return saved+divider+f"{begin}\n{body}\n{end}\n"

def headline(kind):
    return 'hl.on("hyprland.start", function()\n  hl.exec_cmd(' if kind==".lua" else "exec-once = "

def rewrite(path, original, new):
    if new==original:
        return False
    mode=stat.S_IMODE(path.stat().st_mode)
    with tempfile.NamedTemporaryFile(prefix=path.name+".avant-noel.",dir=path.parent,delete=False) as copy:
        copy.write(original.encode())
    print(f"Sauvegarde : {copy.name}")
    with tempfile.NamedTemporaryFile(prefix=".apple-glass-",dir=path.parent,delete=False) as output:
        stage=Path(output.name)
        try:
            os.fchmod(output.fileno(),mode)
            output.write(new.encode())
            output.flush()
            if path.read_bytes()!=original.encode():
                raise RuntimeError("La configuration a changé en parallèle. Relance la commande.")
            stage.replace(path)
        finally:
            stage.unlink(missing_ok=True)
    return True

def preflight():
    for name in ("hyprctl","waybar","wofi","hyprlock","flock","git"):
        if not shutil.which(name):
            raise RuntimeError(f"Dépendance absente : {name}. Rien n’a été changé.")
    for name in ("libgtk-3.so.0","libgtk-layer-shell.so.0"):
        ctypes.CDLL(name)

def start_session():
    # Allow a normally autostarted Waybar to appear before the preview takes over.
    import profil
    import mise_a_jour
    display=os.environ.get("WAYLAND_DISPLAY")
    if not display or not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return
    deadline=time.monotonic()+2
    while time.monotonic()<deadline and not profil.original_waybar(display):
        time.sleep(.15)
    state=mise_a_jour.state_dir()
    selected=mise_a_jour.choose(state)
    runtime=os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        endpoint=Path(runtime)/"hypr"/os.environ["HYPRLAND_INSTANCE_SIGNATURE"]/".socket.sock"
        try:
            subprocess.Popen([sys.executable,str(ROOT/"mise_a_jour.py"),"--veille",str(endpoint)],
                             stdin=subprocess.DEVNULL,start_new_session=True)
        except OSError as exc:
            print(f"Suivi de Noël indisponible : {exc}",flush=True)
    os.execvp("bash",["bash",str(selected/"essayer.sh"),"--sans-sondage"])

def main():
    cli=argparse.ArgumentParser(description="Activer Noël à chaque connexion Hyprland, sans sudo.")
    cli.add_argument("--config",help="Fichier hyprland.lua ou hyprland.conf réellement utilisé")
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--desactiver",action="store_true",help="Retirer seulement le démarrage de Noël")
    mode.add_argument("--session",action="store_true",help=argparse.SUPPRESS)
    args=cli.parse_args()
    if args.session:
        start_session()
        return
    try:
        # Keep the syntax of the selected config, even if it is a dotfiles symlink.
        path=config_file(args.config)
        kind=Path(args.config).suffix if args.config else path.suffix
        if kind not in (".lua",".conf"):
            raise ValueError("Passe explicitement le lien .lua ou .conf via --config.")
        base=Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share").absolute()
        dest=base/"apple-glass-hyprland"/EDITION
        # The file lock serializes changes from multiple invocations of this installer.
        with (path.parent/".apple-glass-noel.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            original=path.read_bytes().decode()
            command=None if args.desactiver else "python3 "+shlex.quote(str(dest/"demarrage.py"))+" --session"
            new=updated(original,kind,command)
            if not args.desactiver:
                preflight()
                subprocess.run(["bash",str(ROOT/"installer.sh")],check=True)
                if not (dest/"demarrage.py").is_file() or dest.is_symlink():
                    raise RuntimeError("Une ancienne installation occupe la destination. Elle n’a pas été écrasée.")
            rewrite(path,original,new)
            print("Noël désactivé à la prochaine connexion." if args.desactiver else
                  "Noël se lancera à la prochaine connexion Hyprland. Déconnecte-toi puis reconnecte-toi pour vérifier.")
    except (ValueError,OSError,RuntimeError,subprocess.CalledProcessError) as exc:
        cli.exit(1,f"Activation interrompue : {exc}\n")

if __name__=="__main__":
    main()
