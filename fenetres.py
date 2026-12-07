"""Reversible Hyprland Lua appearance overlay; never edits a configuration file."""
import json
import math
import re
import subprocess

PROFILE = {
    "decoration.rounding": 12,
    "general.border_size": 0,
    "decoration.shadow.range": 22,
    "decoration.shadow.render_power": 3,
    "decoration.blur.size": 8,
    "decoration.blur.passes": 2,
}
GAP = "general.gaps_out"
BLUR = {"decoration.blur.enabled": True, "decoration.blur.xray": False}
LEAVES = {"windowsIn": (4.2, "popin 82%"), "windowsOut": (2.9, "popin 88%"),
          "windowsMove": (5.0, None), "fadeIn": (3.3, None), "fadeOut": (2.9, None)}

def ctl(*args):
    return subprocess.run(["hyprctl", *args], capture_output=True, text=True,
                          timeout=3, check=True).stdout.strip()

def apply_lua(code):
    answer = ctl("eval", code)
    if answer.lower() != "ok":
        raise RuntimeError(answer or "Réglage non confirmé par Hyprland.")

def gaps(value):
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str) or not re.fullmatch(r"\s*\d+(?:\s+\d+){0,3}\s*", value):
        raise ValueError("Format des marges Hyprland non reconnu.")
    a=list(map(int,value.split()))
    if max(a)>1000:
        raise ValueError("Marges Hyprland inattendues.")
    if len(a)==1: a*=4
    if len(a)==2: a*=2
    if len(a)==3: a.append(a[1])
    return " ".join(map(str,a))

def query(key):
    data=json.loads(ctl("-j","getoption",key))
    if key==GAP:
        return gaps(next((data[x] for x in ("css","custom","str","int") if x in data), None))
    if key in BLUR:
        b=data.get("bool",data.get("int"))
        if type(b) is bool or (type(b) is int and b in (0,1)): return bool(b)
        raise ValueError(f"Option de flou non reconnue : {key}")
    if type(data.get("int")) is not int:
        raise ValueError(f"Option Hyprland non reconnue : {key}")
    return data["int"]

def set_values(values):
    if not values: return
    if not values.keys() <= set(PROFILE)|BLUR.keys()|{GAP}:
        raise ValueError("Option de décor non validée.")
    def value(key,v):
        if key==GAP: return json.dumps(gaps(v))
        if key in BLUR:
            if type(v) is not bool: raise ValueError("Valeur de flou non valide.")
            return "true" if v else "false"
        if type(v) is not int: raise ValueError("Valeur de décor non validée.")
        return str(v)
    apply_lua("hl.config({"+",".join(f'["{k}"]={value(k,v)}' for k,v in values.items())+"})")

def read_animations():
    data=json.loads(ctl("-j","animations"))
    return {entry["name"]: entry for entry in data[0] if isinstance(entry,dict) and entry.get("name") in LEAVES}

def valid_animation(row):
    return (row.get("overridden") is True and row.get("enabled") is True
            and type(row.get("speed")) in (int,float) and math.isfinite(row["speed"]) and 0 < row["speed"] < 100
            and re.fullmatch(r"[A-Za-z0-9_ -]{1,60}",str(row.get("bezier","")))
            and re.fullmatch(r"[A-Za-z0-9_% .-]{0,80}",str(row.get("style",""))))

def set_animations(rows):
    if not rows: return
    parts=[]
    for name,row in rows.items():
        if name not in LEAVES or not valid_animation(row):
            raise ValueError("Animation non validée.")
        parts.append('hl.animation({leaf='+json.dumps(name)+',enabled=true,speed='+str(row["speed"])
                     +',bezier='+json.dumps(row["bezier"])+',style='+json.dumps(row["style"])+'})')
    apply_lua("\n".join(parts))

def restore(state):
    before, profile, originals, animations=state
    problems=[]
    try:
        changed={}
        for key, old in before.items():
            if query(key)==profile[key] and old!=profile[key]: changed[key]=old
        set_values(changed)
    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc: problems.append(str(exc))
    try:
        if originals:
            current=read_animations()
            original={n:old for n,old in originals.items()
                      if all(current.get(n,{}).get(k)==animations[n].get(k) for k in ("enabled","speed","style","bezier"))}
            set_animations(original)
    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError,TypeError,KeyError) as exc: problems.append(str(exc))
    if problems: raise RuntimeError("; ".join(problems))

def start(auto_hide=False):
    profile=dict(PROFILE)
    # The bottom strip owns its space in fixed mode; remove the extra outer gap.
    if not auto_hide: profile[GAP]="0 0 0 0"
    before={}
    for key,value in dict(profile,**BLUR).items():
        if key==GAP: continue
        try:
            before[key]=query(key)
            profile[key]=value
        except (ValueError,OSError,subprocess.SubprocessError):
            profile.pop(key,None)
            print(f"Option non disponible, laissée intacte : {key}",flush=True)
    if GAP in profile:
        try: before[GAP]=query(GAP)
        except (ValueError,OSError,subprocess.SubprocessError):
            profile.pop(GAP)
            print("Fond de dock activé ; les marges externes n’ont pas été modifiées.",flush=True)
    originals={}
    animations={}
    try:
        set_values(profile)
        if any(query(key)!=value for key,value in profile.items()):
            raise RuntimeError("Hyprland n’a pas appliqué tous les réglages.")
        try:
            for n,row in read_animations().items():
                if not valid_animation(row): continue
                speed,style=LEAVES[n]
                originals[n]=row.copy()
                animations[n]=dict(row,speed=speed,style=row["style"] if style is None else style)
            set_animations(animations)
        except (ValueError,RuntimeError,OSError,subprocess.SubprocessError,TypeError,KeyError) as exc:
            print(f"Décor actif ; animations d’origine si non reconnues : {exc}",flush=True)
    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError):
        restore((before,profile,originals,animations))
        raise
    return (before,profile,originals,animations)

def dock_effect(enabled=True, clear=True):
    # Omit an explicit rule if clearing after a config reload.
    if not enabled:
        apply_lua("""
if __arch_glass_v93_clear then __arch_glass_v93_clear:set_enabled(false) end
if __arch_glass_v93_frost then __arch_glass_v93_frost:set_enabled(false) end
""")
        return
    active,inactive=("clear","frost") if clear else ("frost","clear")
    apply_lua(f"""
if not __arch_glass_v93_{active} then
  __arch_glass_v93_{active} = hl.layer_rule({{
    name = "arch-glass-v93-{active}",
    match = {{ namespace = "^(apple-dock-auto|apple-menu|apple-glass-settings)$" }},
    no_anim = true,
    blur = {str(not clear).lower()},
    ignore_alpha = 0.02
  }})
end
if __arch_glass_v93_{inactive} then __arch_glass_v93_{inactive}:set_enabled(false) end
__arch_glass_v93_{active}:set_enabled(true)
""")
