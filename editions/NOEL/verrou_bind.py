"""Branche le verrouillage sur Super+L uniquement durant l'essai."""
from dataclasses import dataclass
import json
from pathlib import Path
import shlex
import shutil
import subprocess

import fenetres
import raccourci

LABEL = "[Apple Glass] Verrouiller"
ALLOWED = {"locked", "release", "has_description", "hasDescription", "dont_inhibit", "dontInhibit"}
ERRORS = (OSError, ValueError, RuntimeError, subprocess.SubprocessError)

@dataclass(frozen=True)
class Etat:
    key: str
    original: str
    reload_fallback: bool


def matching():
    return [b for b in json.loads(fenetres.ctl("-j", "binds"))
            if b.get("modmask")==64 and
            (str(b.get("key","")).lower()=="l" or b.get("keycode")==46)
            and b.get("submap","") in ("","reset","default")]

def ours(rows):
    return len(rows)==1 and rows[0].get("description")==LABEL

def lua_bind(key,command,label,flags):
    q=raccourci.quoted
    fields=["description = "+q(label)] if label else []
    for k in ("locked","release","dont_inhibit"):
        if flags.get(k) or (k=="dont_inhibit" and flags.get("dontInhibit")):
            fields.append(k+" = true")
    return f'hl.bind({q("SUPER + "+key)}, hl.dsp.exec_cmd({q(command)}), {{'+", ".join(fields)+"})"

def original_command(row):
    if row.get("dispatcher") in ("exec","exec_cmd") and row.get("arg"):
        return row["arg"]
    return ""

def original_back(state):
    if state.reload_fallback:
        # IPC cannot serialize a Lua closure; the user's actual config recreates it.
        fenetres.ctl("reload")
    elif state.original:
        fenetres.apply_lua(state.original)

def install(root: Path, mode: str):
    if shutil.which("hyprlock") is None:
        raise ValueError("Hyprlock absent ; le raccourci d’origine est conservé")
    if mode not in ("normal","noel"):
        raise ValueError("Édition de verrouillage inconnue")
    run=root/"verrouillage/verrouiller.sh"
    subprocess.run(["bash",str(run),mode,"--config-seule"],check=True,capture_output=True,timeout=3)
    rows=matching()
    if len(rows)>1 or ours(rows):
        raise ValueError("Plusieurs associations Super+L ; aucune modification")
    old=rows[0] if rows else {}
    key=old.get("key","L")
    if key not in ("l","L") or old.get("keycode",0) or any(
        old.get(flag) for flag in raccourci.FLAGS if flag not in ALLOWED
    ):
        raise ValueError("Super+L utilise une association spéciale ; laissée intacte")
    fallback=original_command(old)
    saved=lua_bind(key,fallback,old.get("description","") or "",old) if fallback else ""
    state=Etat(key,saved,bool(old) and not saved)
    # hyprlock already running returns success; otherwise a failed launch is
    # forwarded to the existing session lock route without changing Hypridle.
    launch="bash "+shlex.quote(str(root/"verrouiller.sh"))
    command="APPLE_GLASS_LOCK_MODE="+mode+" "+launch+" --waybar || loginctl lock-session"
    target=lua_bind(key,command,LABEL,old)
    remove=raccourci.unset_code(key)
    try:
        # With one IPC call, there is no event-loop window between the commands.
        fenetres.apply_lua((remove+"\n" if old else "")+target)
        if not ours(matching()):
            raise RuntimeError("Hyprland n’a pas confirmé le remplacement")
    except ERRORS:
        live=matching()
        if ours(live): fenetres.apply_lua(remove)
        if (not live or ours(live)) and old: original_back(state)
        raise
    return state

def restore(state):
    if not ours(matching()):
        return
    remove=raccourci.unset_code(state.key)
    if state.reload_fallback:
        # Reload only after the overlay has finished restoring its own rules.
        fenetres.apply_lua(remove)
        original_back(state)
    else:
        fenetres.apply_lua(remove+("\n"+state.original if state.original else ""))
