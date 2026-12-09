"""Stage fast-forward updates from the official public repository; no sudo."""
import argparse
import ast
from contextlib import contextmanager
import fcntl
import io
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile
import time

ROOT=Path(__file__).resolve().parent
REPO="https://github.com/ArthurPhisbien/apple-glass-hyprland.git"
BRANCH="refs/heads/main"
BASE="8110b593869198d4f95fec6a75f40239fdec5afc"
PREFIX=PurePosixPath("editions/NOEL")
REQUIRED=("essayer.sh","profil.py","dock.json","haut.json","verre.css","reglages.py",
          "verrouillage/templates/ecran.conf","verrouillage/assets/noel.jpg")
HASH=re.compile(r"[0-9a-f]{40}")
LIMIT=20*1024*1024

def state_dir():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")/"apple-glass-hyprland"/"suivi-noel"

def revision(path):
    try:
        value=path.read_text().strip()
        if HASH.fullmatch(value):
            return value
    except FileNotFoundError:
        pass
    return None

def atomic(path,text):
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False) as handle:
        scratch=Path(handle.name)
        try:
            handle.write(text)
            handle.close()
            scratch.replace(path)
        finally:
            scratch.unlink(missing_ok=True)

@contextmanager
def locked(state, *, blocking=True):
    state.mkdir(parents=True,exist_ok=True)
    with (state/"update.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        yield

def choose(state,fallback=ROOT):
    tree=revision(state/"version")
    if tree and (state/tree/"essayer.sh").is_file():
        return state/tree
    return fallback

def git(repo,*args):
    env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT="0")
    return subprocess.run(
        ["git","-C",str(repo),"-c","protocol.allow=never","-c","protocol.https.allow=always",
         "-c","http.followRedirects=false","-c","credential.helper=",
         "-c","fetch.fsckObjects=true","-c","core.hooksPath=/dev/null",*args],
        env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45,check=True).stdout

def unpack(data,stage):
    total=0
    count=0
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:") as archive:
        for member in archive:
            count+=1
            total+=member.size
            path=PurePosixPath(member.name)
            if count>500 or total>LIMIT or ".." in path.parts or path.is_absolute():
                raise ValueError("Archive Noël hors limites.")
            if member.isdir() and path in PREFIX.parents:
                continue
            if not path.is_relative_to(PREFIX) or not (member.isdir() or member.isfile()):
                raise ValueError("Fichier imprévu dans l’archive Noël.")
            output=stage.joinpath(*path.relative_to(PREFIX).parts)
            if member.isdir():
                output.mkdir(exist_ok=True,parents=True)
            else:
                output.parent.mkdir(exist_ok=True,parents=True)
                with output.open("xb") as file, archive.extractfile(member) as source:
                    shutil.copyfileobj(source,file)
                if member.mode & 0o111:
                    output.chmod(0o755)
    for name in REQUIRED:
        if not (stage/name).is_file() or not (stage/name).stat().st_size:
            raise ValueError(f"Archive Noël incomplète : {name}")
    for path in stage.rglob("*.py"):
        ast.parse(path.read_bytes(),filename=str(path))
    for path in stage.rglob("*.sh"):
        subprocess.run(["bash","-n",str(path)],check=True,timeout=5)

def set_phase(state, name):
    try:
        atomic(state/"phase",name+"\n")
    except OSError:
        pass  # Failure to report progress must not prevent a valid update.

def check(state, *, blocking=True):
    with locked(state,blocking=blocking):
        if (state/"pause").exists():
            return False
        set_phase(state,"checking")
        try:
            changed=stage_version(state)
        except (OSError,ValueError,SyntaxError,subprocess.SubprocessError):
            set_phase(state,"error")
            raise
        set_phase(state,"idle")
        return changed

def stage_version(state):
    repo=state/"depot"
    repo.mkdir(exist_ok=True)
    if not (repo/".git").is_dir():
        git(repo,"init","--template=")
    git(repo,"fetch","--no-tags","--no-recurse-submodules",REPO,BRANCH)
    commit=git(repo,"rev-parse","FETCH_HEAD^{commit}").decode().strip()
    prior=revision(state/"commit") or BASE
    git(repo,"merge-base","--is-ancestor",prior,commit)
    tree=git(repo,"rev-parse",f"{commit}:{PREFIX}").decode().strip()
    if not HASH.fullmatch(tree):
        raise ValueError("Révision Noël non reconnue.")
    dest=state/tree
    if not (dest/"essayer.sh").is_file():
        set_phase(state,"preparing")
        entries=git(repo,"ls-tree","-rl",commit,"--",str(PREFIX)).splitlines()
        sizes=[row.split(b"\t",1)[0].split()[-1] for row in entries]
        if not sizes or len(sizes)>500 or sum(int(s) for s in sizes)>LIMIT:
            raise ValueError("Taille de la mise à jour inattendue.")
        with tempfile.TemporaryDirectory(prefix=".preparation-",dir=state) as d:
            stage=Path(d)/"edition"
            stage.mkdir()
            unpack(git(repo,"archive",commit,"--",str(PREFIX)),stage)
            stage.rename(dest)
    changed=revision(state/"version")!=tree
    atomic(state/"version",tree+"\n")
    atomic(state/"commit",commit+"\n")
    return changed

def watch(state,endpoint):
    state.mkdir(parents=True,exist_ok=True)
    # Only one polling worker per user. Shut down when the originating
    # Hyprland socket disappears. An offline login still uses cached files.
    with (state/"veille.lock").open("a") as lock:
        for _ in range(13):
            if not endpoint.is_socket() or (state/"pause").exists():
                return
            try:
                fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(1)
        else:
            return
        next_check=0.
        while endpoint.is_socket() and not (state/"pause").exists():
            if time.monotonic()>=next_check:
                try:
                    if check(state):
                        print("Apple Glass : mise à jour prête pour la prochaine connexion.",flush=True)
                except (OSError,ValueError,SyntaxError,subprocess.SubprocessError) as exc:
                    print(f"Apple Glass : version actuelle conservée ({exc}).",flush=True)
                next_check=time.monotonic()+1800
            time.sleep(10)

def main():
    parser=argparse.ArgumentParser(description="Suivi des mises à jour de Noël.")
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--veille",type=Path,help=argparse.SUPPRESS)
    modes.add_argument("--verifier",action="store_true",help="Vérifier GitHub maintenant")
    modes.add_argument("--origine",action="store_true",help="Suspendre le suivi et revenir à la copie installée")
    modes.add_argument("--reprendre",action="store_true",help="Reprendre les mises à jour après une pause")
    args=parser.parse_args()
    state=state_dir()
    if args.veille:
        watch(state,args.veille)
    elif args.verifier:
        try:
            print("Mise à jour prête pour la prochaine connexion." if check(state) else
                  "Aucune mise à jour à appliquer (ou suivi suspendu).")
        except (OSError,ValueError,SyntaxError,subprocess.SubprocessError) as exc:
            parser.exit(1,f"Version actuelle conservée : {exc}\n")
    else:
        with locked(state):
            if args.origine:
                (state/"pause").touch()
                (state/"version").unlink(missing_ok=True)
            else:
                (state/"pause").unlink(missing_ok=True)
        print("Changement pris en compte à la prochaine connexion.")

if __name__=="__main__":
    main()
