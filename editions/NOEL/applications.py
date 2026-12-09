"""Focus rather than spawn another window for pinned shortcuts."""
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

APPS = {
    "fichiers": ({"nautilus", "org.gnome.nautilus", "thunar", "org.xfce.thunar",
                  "dolphin", "org.kde.dolphin", "pcmanfm", "pcmanfm-qt", "nemo"}, None),
    "terminal": ({"kitty", "org.kde.kitty", "net.kovidgoyal.kitty"}, ("kitty",)),
    "navigateur": ({"chromium", "chromium-browser", "org.chromium.chromium"}, ("chromium",)),
}

def ctl(*args):
    return subprocess.run(("hyprctl", *args), capture_output=True, text=True,
                          timeout=2, check=True).stdout.strip()

def existing(windows, names):
    candidates = []
    for w in windows:
        if not isinstance(w, dict) or not w.get("mapped", True):
            continue
        if not any(str(w.get(k,"")).lower() in names for k in ("class","initialClass")):
            continue
        if re.fullmatch(r"0x[0-9a-fA-F]+", str(w.get("address",""))):
            candidates.append(w)
    def rank(w):
        item = w.get("focusHistoryID")
        return (int(bool(w.get("hidden"))), item if type(item) is int and item >= 0 else 10**8)
    return min(candidates, key=rank)["address"] if candidates else None

def click(app, runtime):
    lock_path = Path(runtime) / f"arch-apple-glass-v7-{app}.lock"
    names, cmd = APPS[app]
    with lock_path.open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        windows = json.loads(ctl("-j", "clients"))
        if not isinstance(windows, list):
            raise ValueError("Liste de fenêtres indisponible")
        address = existing(windows, names)
        if address:
            selector = "address:" + address
            try:
                focused = ctl("eval",f'hl.dispatch(hl.dsp.focus({{ window = "{selector}" }}))').lower() == "ok"
            except subprocess.CalledProcessError:
                focused = False
            if not focused and ctl("dispatch","focuswindow",selector).lower() != "ok":
                raise RuntimeError("La fenêtre existe, mais Hyprland n’a pas confirmé le focus")
            return "focus"
        now = time.monotonic()
        lock.seek(0)
        try:
            last = float(lock.read().strip())
        except ValueError:
            last = -1
        if 0 <= now - last < 5:
            return "pending"
        subprocess.Popen(cmd or ("xdg-open",str(Path.home())), stdin=subprocess.DEVNULL,
                         start_new_session=True)
        lock.seek(0)
        lock.truncate()
        lock.write(str(now))
        return "launch"

if __name__ == "__main__":
    if len(sys.argv)!=2 or sys.argv[1] not in APPS or not os.environ.get("XDG_RUNTIME_DIR"):
        sys.exit("Raccourci inconnu ou session graphique absente.")
    try:
        click(sys.argv[1], os.environ["XDG_RUNTIME_DIR"])
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
        sys.exit(f"Raccourci du dock : {e}")
