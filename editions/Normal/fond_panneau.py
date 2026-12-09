"""One local capture of a temporarily transparent settings layer."""
import json
import os
import shutil
import subprocess
import time
from contraste import ppm

def layer_rect(rows, pid):
    hits=[]
    if not isinstance(rows,dict):
        return None
    for monitor in rows.values():
        if not isinstance(monitor,dict): continue
        levels=monitor.get("levels")
        if not isinstance(levels,dict): continue
        for layers in levels.values():
            if not isinstance(layers,list): continue
            for obj in layers:
                if not isinstance(obj,dict): continue
                if obj.get("namespace")!="apple-glass-settings" or obj.get("pid",pid) not in (pid,0):
                    continue
                vals=[obj.get(key) for key in ("x","y","w","h")]
                if all(type(v) in (float,int) and abs(v)<=32000 for v in vals):
                    x,y,w,h=map(round,vals)
                    if 200<=w<=700 and 150<=h<=750:
                        hits.append((x,y,w,h))
    return hits[0] if len(hits)==1 else None

def grab():
    grim=shutil.which("grim")
    if not grim: return None
    end=time.monotonic()+.16
    rect=None
    while rect is None and time.monotonic()<end:
        try:
            ans=subprocess.run(("hyprctl","-j","layers"),stdin=subprocess.DEVNULL,
                               capture_output=True,timeout=.065,check=True)
            rect=layer_rect(json.loads(ans.stdout),os.getpid())
        except (OSError,ValueError,subprocess.SubprocessError):
            return None
        if rect is None: time.sleep(.025)
    if rect is None: return None
    x,y,w,h=rect
    try:
        job=subprocess.run((grim,"-s","1","-g",f"{x},{y} {w}x{h}","-t","ppm","-"),
                           stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           stdout=subprocess.PIPE,timeout=.26,check=True)
        wx,hx,pixels=ppm(job.stdout,max_height=750)
        return (w,h,pixels) if (wx,hx)==(w,h) else None
    except (OSError,ValueError,subprocess.SubprocessError):
        return None
