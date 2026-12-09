"""Replace only Super+F1 while the theme runs, preserving recovery."""
import json
import shlex
import shutil

import fenetres
import raccourci
from verrou_bind import Etat, ERRORS, ALLOWED, original_back, original_command, lua_bind

LABEL="[Aide] Afficher les raccourcis Apple Glass"

def matching():
    return [b for b in json.loads(fenetres.ctl("-j","binds"))
            if b.get("modmask")==64 and
            (str(b.get("key","")).casefold()=="f1" or b.get("keycode")==67)
            and b.get("submap","") in ("","reset","default")]

def ours(rows):
    return len(rows)==1 and rows[0].get("description")==LABEL

def install(root,session):
    if not shutil.which("wofi"):
        raise ValueError("Wofi absent")
    rows=matching()
    if len(rows)>1 or ours(rows):
        raise ValueError("Plusieurs associations Super+F1 ; laissées intactes")
    old=rows[0] if rows else {}
    key=old.get("key","F1")
    if str(key).casefold()!="f1" or old.get("keycode") or any(
        old.get(flag) for flag in raccourci.FLAGS if flag not in ALLOWED
    ):
        raise ValueError("Association spéciale ; laissée intacte")
    fallback=original_command(old)
    saved=lua_bind(key,fallback,old.get("description","") or "",old) if fallback else ""
    state=Etat(key,saved,bool(old) and not saved)
    command="python3 "+shlex.quote(str(root/"fiche.py"))+" "+shlex.quote(str(session))
    remove=raccourci.unset_code(key)
    target=lua_bind(key,command,LABEL,old)
    try:
        fenetres.apply_lua((remove+"\n" if old else "")+target)
        if not ours(matching()):
            raise RuntimeError("Hyprland n’a pas confirmé le remplacement")
    except ERRORS:
        live=matching()
        if ours(live):
            fenetres.apply_lua(remove)
        if old and (not live or ours(live)):
            original_back(state)
        raise
    return state

def restore(state):
    if not ours(matching()):
        return
    remove=raccourci.unset_code(state.key)
    if state.reload_fallback:
        fenetres.apply_lua(remove)
        original_back(state)
    else:
        fenetres.apply_lua(remove+("\n"+state.original if state.original else ""))
