"""Rebind only a single recoverable Super+Space action for this session."""
from pathlib import Path
import json
import os
import re
import shlex
import fenetres

LABEL = "[Apple Glass] Applications"
LUA_STR = r'"(?:[^"\\]|\\.)*"'
SOURCE = re.compile(r'^\s*(?:hl\.)?bind\(\s*(?:\w+\s*\.\.\s*)?"(?:\s*(?:SUPER\s*)?\+)?\s*space"\s*,\s*hl\.dsp\.exec_cmd\(\s*('+LUA_STR+r')\s*\)\s*,\s*('+LUA_STR+r')\s*\)\s*(?:--.*)?$',re.I|re.M)
FLAGS=("locked","mouse","release","repeat","longPress","non_consuming","nonConsuming","transparent","ignore_mods","ignoreMods","catch_all","catchAll","dont_inhibit","dontInhibit","has_description","hasDescription","multi_key","multiKey")
def matching():
    return [b for b in json.loads(fenetres.ctl("-j","binds"))
            if b.get("modmask")==64 and (str(b.get("key","")).lower()=="space" or b.get("keycode")==65)
            and b.get("submap","") in ("","reset","default")]

def quoted(value):
    if not isinstance(value,str) or len(value)>4096 or not value.isprintable():
        raise ValueError("Texte du raccourci non reconnu")
    return json.dumps(value,ensure_ascii=False)

def original(b):
    key=b.get("key","")
    if str(key).lower()!="space" or any(b.get(x) for x in FLAGS if x not in ("has_description","hasDescription")):
        raise ValueError("Le raccourci utilise des options particulières ; il reste inchangé")
    desc=b.get("description","") or ""
    if b.get("dispatcher") in ("exec","exec_cmd") and b.get("arg"):
        return key,b["arg"],desc
    source=Path(os.environ.get("XDG_CONFIG_HOME",str(Path.home()/".config")))/"hypr/lua/keybinds.lua"
    if not desc:
        raise ValueError("Raccourci Lua sans description vérifiable ; il reste inchangé")
    rows=[(json.loads(cmd),json.loads(label)) for cmd,label in SOURCE.findall(source.read_text())]
    matches=[cmd for cmd,label in rows if label==desc]
    if len(matches)==1:
        return key,matches[0],desc
    raise ValueError("Impossible de sauvegarder le raccourci existant")

def set_code(key, command, label):
    combo=quoted(f"SUPER + {key}")
    options=("{ description = "+quoted(label)+" }") if label else "{}"
    return f"hl.bind({combo}, hl.dsp.exec_cmd({quoted(command)}), {options})"

def unset_code(key):
    return f"hl.unbind({quoted(f'SUPER + {key}')})"

def ours(rows):
    return len(rows)==1 and rows[0].get("description")==LABEL

def install(root):
    rows=matching()
    if len(rows)>1 or ours(rows):
        raise ValueError("Plusieurs raccourcis ou un essai sont déjà configurés ; rien n’a été changé")
    old=original(rows[0]) if rows else None
    key=old[0] if old else "SPACE"
    old_code=set_code(*old) if old else ""
    target=set_code(key,"bash "+shlex.quote(str(root/"lanceur.sh")),LABEL)
    remove=unset_code(key)
    try:
        fenetres.apply_lua((remove+"\n" if old else "")+target)
        if not ours(matching()):
            raise RuntimeError("Hyprland n’a pas confirmé le remplacement")
    except Exception:
        live=matching()
        if ours(live): fenetres.apply_lua(remove+("\n"+old_code if old else ""))
        elif not live and old: fenetres.apply_lua(old_code)
        raise
    return key,old_code

def restore(state):
    key,old_code=state
    if ours(matching()):
        fenetres.apply_lua(unset_code(key)+("\n"+old_code if old_code else ""))
