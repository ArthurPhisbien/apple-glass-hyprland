"""Seasonal trim. Frost fades at a fixed size; the mascot is a separate overlay."""
from pathlib import Path
import re

ICONS=Path(__file__).resolve().with_name("icones")
SNOW_CAP=(ICONS/"neige-deposee.svg").as_uri()
SNOW_GHOST=(ICONS/"neige-effacee.svg").as_uri()
DOCK_ACCUMULATION="glass-depot 2.4s linear 160ms 1 both"

def accumulation(name,images):
    ghost=images.replace(f'url("{SNOW_CAP}")',f'url("{SNOW_GHOST}")',1)
    return f"""
@keyframes {name} {{
  0% {{ background-image: {ghost}; }}
  100% {{ background-image: {images}; }}
}}
"""

def dock_deposit(material):
    images=re.search(r"background-image:\s*([^;]+);", material)[1]
    return material+accumulation("glass-depot",images)

def popup_deposit(material, target):
    images=re.search(r"background-image:\s*([^;]+);",material)[1]
    return material+accumulation("glass-popup-depot",images)+f"""
{target} {{ animation: glass-popup-depot 2.4s linear 1 both; }}
"""

def perch(monitor, layer_rows, logical_size, dock_height, top_margin):
    """Anchor a small figure over the stable capsule, not inside its icon row."""
    mx,my=int(monitor["x"]),int(monitor["y"])
    mw,mh=map(round,logical_size)
    middle=mx+mw//2
    top=my+mh-dock_height+top_margin
    row=layer_rows.get(monitor.get("name"),{}) if isinstance(layer_rows,dict) else {}
    levels=row.get("levels",{}) if isinstance(row,dict) else {}
    for entries in levels.values() if isinstance(levels,dict) else ():
        if not isinstance(entries,list): continue
        for item in entries:
            if not isinstance(item,dict) or item.get("namespace")!="apple-dock-auto":
                continue
            values=[item.get(key) for key in ("x","y","w","h")]
            if not all(type(v) in (float,int) and abs(v)<=32000 for v in values): continue
            sx,sy,sw,sh=map(round,values)
            if sw>=min(mw,160) and 45<=sh<=160 and abs(sy+sh-my-mh)<15:
                middle=sx+sw//2
                top=sy+top_margin
                break
    # The user can set the dock gap to zero, but four fixed launchers still
    # make the centre row wider than 190 px. Put the feet at the snowy lip.
    return {"monitor":[mx,my],"x":middle+52,"y":top-41}
