#!/usr/bin/env python3
"""Session-only Hyprland theme preview. No dotfiles or services are changed."""
import argparse
import fenetres
import fcntl
import json
import os
import re
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
import tempfile
import contraste
import mouvement
import reglages
import rapide
import matiere
import lentille
import verre_gpu
import raccourci
import verrou_bind
import fiche_bind

ROOT = Path(__file__).resolve().parent

def ipc(path, command):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(.18)
        sock.connect(str(path))
        sock.sendall(("j/" + command).encode())
        chunks = []
        while (part := sock.recv(65536)):
            chunks.append(part)
        return json.loads(b"".join(chunks))

def size(m):
    scale = m.get("scale", 1) or 1
    w, h = m["width"], m["height"]
    if m.get("transform", 0) % 2:
        w, h = h, w
    return (w / scale, h / scale)

def dock_wanted(monitors, cursor, shown):
    for m in monitors:
        w, h = size(m)
        x, y = cursor["x"] - m["x"], cursor["y"] - m["y"]
        if not (0 <= x < w and 0 <= y < h):
            continue
        if not shown:
            return y >= h - 2 and abs(x - w / 2) <= min(260, w / 3)
        return y >= h - 109 and abs(x - w / 2) <= min(490, w / 2)
    return False

def true_fullscreen(win):
    value = win.get("fullscreen",0) if isinstance(win,dict) else 0
    if isinstance(value,bool): return value
    return type(value) is int and bool(value & 2)

def original_waybar(display):
    result = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdecimal():
            continue
        try:
            if proc.stat().st_uid != os.getuid() or (proc / "comm").read_text().strip() != "waybar":
                continue
            if os.fsencode("WAYLAND_DISPLAY=" + display) not in (proc / "environ").read_bytes().split(b"\0"):
                continue
            exe = (proc / "exe").readlink()
            if exe.name != "waybar" or not exe.is_file():
                continue
            argv = (proc / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
            cwd = (proc / "cwd").readlink()
            result.append((int(proc.name), [str(exe), *map(os.fsdecode, argv[1:])], cwd))
        except (FileNotFoundError, ProcessLookupError, PermissionError, OSError):
            continue
    return result

def alive(pid):
    try:
        return (Path("/proc") / str(pid) / "stat").read_text().split(") ", 1)[1][0] != "Z"
    except (OSError, ValueError, IndexError):
        return False

def stop_child(proc):
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()

def run():
    cli = argparse.ArgumentParser(description="Essaie le thème sans modifier tes dotfiles.")
    cli.add_argument("--sans-sondage",action="store_true",help="Pas de lecture d’écran ; verre teinté uniforme")
    cli.add_argument("--verre",type=int,default=None,metavar="0–100",
                     help="Teinte du dock : 0 = clair, 100 = plus fumé (sinon : réglage enregistré)")
    cli.add_argument("--animation-ms", type=int, default=440, metavar="MS",
                     help="Durée du mouvement de 160 à 1000 ms, ou 0 pour le désactiver")
    cli.add_argument("--sans-raccourci",action="store_true",help="Laisser Super+Espace intact")
    cli.add_argument("--avec-marges",action="store_true",help="Garder le retrait habituel des fenêtres et de la barre")
    cli.add_argument("--sans-refraction",action="store_true",help="Garder le contraste adaptatif et couper la lentille")
    cli.add_argument("--hyprglass",metavar="MODULE.so",help="Essai GPU sans capture, avec un module HyprGlass déjà obtenu et compatible")
    cli.add_argument("--sans-fiche",action="store_true",help="Laisser Super+F1 intact")
    cli.add_argument("--sans-super-l",action="store_true",help="Laisser Super+L intact")
    settings=cli.parse_args()
    if settings.animation_ms and not 160 <= settings.animation_ms <= 1000:
        cli.error("--animation-ms doit valoir 0 ou être compris entre 160 et 1000")
    if settings.verre is not None and not 0 <= settings.verre <= 100:
        cli.error("--verre doit être compris entre 0 et 100")

    runtime = os.environ.get("XDG_RUNTIME_DIR", "")
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "")
    display = os.environ.get("WAYLAND_DISPLAY", "")
    if not (runtime and signature and display):
        raise SystemExit("Ouvre ce terminal dans ta session Hyprland, pas dans un TTY.")
    if not shutil.which("waybar") or not shutil.which("wofi"):
        raise SystemExit("Waybar et Wofi sont requis. Aucun fichier n’a été changé.")
    endpoint = Path(runtime) / "hypr" / signature / ".socket.sock"
    monitors = ipc(endpoint, "monitors")
    probe = ipc(endpoint, "cursorpos")
    if not monitors or not {"x", "y"} <= probe.keys():
        raise SystemExit("Impossible de lire la session Hyprland. Aucun fichier n’a été changé.")
    lock_path = Path(runtime) / "arch-apple-glass.lock"
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Un essai tourne déjà. Ctrl+C dans son terminal pour revenir.")
        args=(endpoint,monitors,display,not settings.sans_sondage,settings.verre,
              settings.animation_ms,not settings.sans_raccourci,not settings.avec_marges,
              not settings.sans_refraction)
        if settings.hyprglass:
            if settings.sans_refraction:
                cli.error("--hyprglass et --sans-refraction sont incompatibles")
            with verre_gpu.session(settings.hyprglass) as native:
                preview(*args,live=native,lock_shortcut=not settings.sans_super_l, help_shortcut=not settings.sans_fiche)
        else:
            preview(*args,lock_shortcut=not settings.sans_super_l, help_shortcut=not settings.sans_fiche)

def preview(endpoint, monitors, display, adapt=True, level=None, motion_ms=440, shortcut=True, edge=True, refraction=True, live=None, *, lock_shortcut=None, help_shortcut=None):
    if lock_shortcut is None: lock_shortcut=shortcut
    if help_shortcut is None: help_shortcut=shortcut
    old = original_waybar(display)
    if len(old) > 1:
        raise SystemExit("Plusieurs Waybar tournent dans cette session. Rien n’a été changé.")
    state = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "arch-apple-glass"
    state.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, APPLE_GLASS_DIR=str(ROOT), APPLE_GLASS_LOCK_MODE="normal", APPLE_GLASS_SNOW_AVAILABLE="0")
    flags = dict(stdout=None, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, start_new_session=True)
    children = []
    stopped_old = False
    former_look = None
    dock_rule = False
    tile_rule = False
    initial_bind = None
    initial_lock = None
    initial_help = None
    quitting = False
    def interrupt(_sig, _frame):
        nonlocal quitting
        quitting = True
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupt)
    out=next((m for m in monitors if m.get("focused")),monitors[0])
    output=out.get("name")
    if not isinstance(output,str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,100}",output):
        raise RuntimeError("Écran de test non identifié.")
    top_base=(ROOT/"verre.css").read_text()
    top_icons=rapide.icon_css()
    base_css=top_base
    if motion_ms:
        base_css += mouvement.HOVER
    prefs_file = state/"dock-reglages.json"
    prefs = reglages.read(prefs_file)
    if level is not None:
        prefs["transparence"] = 100-level
    if live:
        live.tune(prefs)
        live.check()
    lens_buffer=None
    def render(sample):
        lens=None
        if lens_buffer and sample and len(sample)==4 and sample[0]>=64 and matiere.clear(prefs) and prefs["reflets"]:
            width,_,height,pixels=sample
            strength=(prefs["reflets"]/100)*(.66+.34*prefs["nettete"]/100)
            try:
                lens=lens_buffer.put(width,height,pixels,strength)
            except OSError as exc:
                print(f"Lentille indisponible : {exc}",flush=True)
        return base_css + reglages.style(prefs) + matiere.css(prefs,"dock",sample[:2] if sample else None,lens,live=bool(live))
    def render_top():
        return top_base + matiere.css(prefs,"top",live=bool(live)) + matiere.top_spacing(prefs) + top_icons
    fallback_css = render(None)
    adapt=not live and adapt and bool(shutil.which("grim"))
    if live:
        print("Réfraction GPU HyprGlass active ; aucune capture grim.",flush=True)
    elif not adapt:
        print("Contraste fixe (grim absent ou sondage désactivé).",flush=True)
    with tempfile.TemporaryDirectory(prefix="v9.11-",dir=state) as work, (state / "essai.log").open("a") as log:
        flags["stdout"] = log
        try:
            tmp=Path(work)
            settings_path=tmp/"reglages.json"
            reglages.write(settings_path,prefs)
            settings_stat=settings_path.stat()
            revision=(settings_stat.st_ino,settings_stat.st_mtime_ns)
            env["APPLE_GLASS_SESSION"]=str(settings_path)
            env["APPLE_GLASS_LENS"]="1" if adapt and refraction else "0"
            env["APPLE_GLASS_GPU"]="1" if live else "0"
            dock_css=tmp/"dock.css"
            dock_css.write_text(fallback_css)
            top_css=tmp/"haut.css"
            top_css.write_text(render_top())
            cfg=json.loads((ROOT/"dock.json").read_text())
            cfg["output"]=[output]
            cfg_path=tmp/"dock.json"
            cfg_path.write_text(json.dumps(cfg))
            try:
                fenetres.dock_effect(clear=bool(live) or matiere.clear(prefs))
                dock_rule = True
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                print(f"Effet natif du dock indisponible : {exc}", flush=True)
            top_cfg=json.loads((ROOT/"haut.json").read_text())
            if not any(Path("/sys/class/backlight").glob("*/brightness")):
                top_cfg["modules-right"].remove("backlight")
            if edge:
                top_cfg.update({"margin-top":0,"margin-left":0,"margin-right":0})
            top_path=tmp/"haut.json"
            top_path.write_text(json.dumps(top_cfg))
            children.append(subprocess.Popen(["waybar","-c",str(top_path),"-s",str(top_css)],**flags))
            dock_flags=dict(flags)
            if adapt and refraction:
                try:
                    lens_buffer=lentille.MemoryLens()
                    dock_flags["pass_fds"]=tuple(lens_buffer.fds)
                except (OSError,AttributeError) as exc:
                    print(f"Lentille en RAM indisponible : {exc}",flush=True)
            children.append(subprocess.Popen(["waybar","-c",str(cfg_path),"-s",str(dock_css)],**dock_flags))
            time.sleep(1.7)
            if quitting:
                return
            if any(p.poll() is not None for p in children):
                raise RuntimeError(f"Waybar n’a pas chargé le thème. Voir {state / 'essai.log'}")
            if live: live.check()
            if old:
                pid, argv, cwd = old[0]
                # Reconfirm the exact same instance immediately before stopping it.
                if (pid, argv, cwd) not in original_waybar(display):
                    raise RuntimeError("La barre d’origine a changé pendant le démarrage.")
                os.kill(pid, signal.SIGTERM)
                stopped_old = True
                end = time.monotonic() + 2.5
                while alive(pid) and time.monotonic() < end:
                    time.sleep(.05)
                if alive(pid):
                    raise RuntimeError("La barre d’origine est toujours active. Essai arrêté.")
            try:
                former_look = fenetres.start(True,edge=edge)
                print("Décor des fenêtres appliqué pour cette session.", flush=True)
            except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
                print(f"Dock actif, mais décor des fenêtres non disponible : {exc}", flush=True)
            if edge:
                try:
                    fenetres.tiled_edges()
                    tile_rule=True
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                    print(f"Coins des fenêtres inchangés : {exc}",flush=True)
            if shortcut:
                try:
                    initial_bind=raccourci.install(ROOT)
                    print("Super+Espace : même lanceur que le bouton Applications.",flush=True)
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                    print(f"Super+Espace laissé à ta configuration : {exc}",flush=True)
            if lock_shortcut:
                try:
                    initial_lock=verrou_bind.install(ROOT,env["APPLE_GLASS_LOCK_MODE"])
                    print("Super+L : le même écran verrouillé que le cadenas Waybar.",flush=True)
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                    print(f"Super+L laissé à ta configuration : {exc}",flush=True)
            if help_shortcut:
                try:
                    initial_help=fiche_bind.install(ROOT,settings_path)
                    print("Super+F1 : raccourcis dans le style Apple Glass.",flush=True)
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                    print(f"Super+F1 laissé à ta configuration : {exc}",flush=True)
            print("Souris en bas au centre : dock. Ctrl+C ici : retour à l’origine.",flush=True)
            shown = False
            last_monitors = 0.
            last_leave = 0.
            failed = 0
            last_full = 0.
            full = False
            last_css = fallback_css
            warned = False
            motion_id = 0
            close_at = None
            exit_ms = mouvement.close_ms(motion_ms) if motion_ms else 0
            material = fallback_css
            animation=""
            overlay=None
            dock = children[1]
            while not quitting:
                if any(p.poll() is not None for p in children):
                    raise RuntimeError("Une barre de l’essai s’est arrêtée.")
                now = time.monotonic()
                settings_stat=settings_path.stat()
                updated=(settings_stat.st_ino,settings_stat.st_mtime_ns)
                if updated!=revision:
                    revision=updated
                    new=reglages.read(settings_path,prefs)
                    if new!=prefs:
                        if dock_rule and not live and matiere.clear(new)!=matiere.clear(prefs):
                            try:
                                fenetres.dock_effect(clear=matiere.clear(new))
                            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                                print(f"Mode de verre natif non modifié : {exc}",flush=True)
                        if live: live.tune(new)
                        prefs=new
                        try:
                            reglages.write(prefs_file,prefs)
                        except OSError as exc:
                            print(f"Réglages de session uniquement : {exc}",flush=True)
                        fallback_css=render(None)
                        top_css.write_text(render_top())
                        material=render(overlay)
                        last_css=material+animation
                        dock_css.write_text(last_css)
                try:
                    if now - last_monitors > 2:
                        monitors = ipc(endpoint, "monitors")
                        last_monitors = now
                    cursor = ipc(endpoint, "cursorpos")
                    dock_monitors = [m for m in monitors if m.get("name")==output]
                    want = dock_wanted(dock_monitors, cursor, shown)
                    if want and (not shown or now - last_full > .35):
                        win = ipc(endpoint, "activewindow")
                        full = true_fullscreen(win)
                        last_full = now
                    want = want and not full
                    failed = 0
                except (KeyError, ValueError, OSError):
                    failed += 1
                    want = False
                    if failed > 12:
                        raise RuntimeError("La connexion locale à Hyprland a été perdue.")
                if want:
                    last_leave = now
                    if close_at is not None:
                        # Keep the dock mapped if the pointer returns before the end.
                        fraction = (now - close_at - .03) / (exit_ms / 1000)
                        close_at = None
                        motion_id += 1
                        animation=mouvement.reveal_css(motion_id,motion_ms,fraction)
                        last_css = material+animation
                        dock_css.write_text(last_css)
                    if not shown:
                        overlay = None
                        if adapt and dock_monitors:
                            m=dock_monitors[0]
                            w,h=map(round,size(m))
                            overlay=contraste.sample(m["x"],m["y"]+h-84,w,59,keep_pixels=lens_buffer is not None)
                            if overlay is None and not warned:
                                print("Lecture de la zone indisponible : verre teinté de secours.",flush=True)
                                warned=True
                        material = render(overlay) if overlay is not None else fallback_css
                        motion_id += 1
                        animation=mouvement.reveal_css(motion_id,motion_ms)
                        target_css=material+animation
                        if target_css!=last_css:
                            dock_css.write_text(target_css)
                            last_css=target_css
                            time.sleep(.06)
                        if not quitting:
                            dock.send_signal(signal.SIGUSR1)
                            shown = True
                            last_leave = time.monotonic()
                elif shown:
                    if full or (not motion_ms and now - last_leave >= .17):
                        dock.send_signal(signal.SIGUSR2)
                        shown = False
                        overlay = None
                        close_at = None
                    elif close_at is not None and now - close_at >= exit_ms / 1000 + .09:
                        dock.send_signal(signal.SIGUSR2)
                        shown = False
                        overlay = None
                        close_at = None
                    elif motion_ms and close_at is None and now - last_leave >= .20:
                        motion_id += 1
                        animation=mouvement.close_css(motion_id,exit_ms)
                        last_css=material+animation
                        dock_css.write_text(last_css)
                        close_at=now
                time.sleep(.05 if close_at is not None else .10)
        finally:
            if initial_bind is not None:
                try:
                    raccourci.restore(initial_bind)
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                    print(f"Vérifie Super+Espace ; hyprctl reload si nécessaire : {exc}",file=sys.stderr)
            for p in reversed(children):
                stop_child(p)
            if lens_buffer:
                lens_buffer.close()
            if dock_rule:
                try:
                    fenetres.dock_effect(False)
                except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                    print(f"Règle temporaire du dock non désactivée : {exc}", file=sys.stderr)
            if tile_rule:
                try:
                    fenetres.tiled_edges(False)
                except (OSError,RuntimeError,subprocess.SubprocessError) as exc:
                    print(f"Coins des fenêtres : hyprctl reload si nécessaire ({exc})",file=sys.stderr)
            if former_look is not None:
                try:
                    fenetres.restore(former_look)
                except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
                    print(f"Recharge ton décor d’origine avec hyprctl reload : {exc}", file=sys.stderr)
            if initial_lock is not None:
                try:
                    verrou_bind.restore(initial_lock)
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                    print(f"Super+L : hyprctl reload si nécessaire ({exc})",file=sys.stderr)
            if initial_help is not None:
                try:
                    fiche_bind.restore(initial_help)
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                    print(f"Super+F1 : hyprctl reload si nécessaire ({exc})",file=sys.stderr)
            if stopped_old and not original_waybar(display):
                _, argv, cwd = old[0]
                subprocess.Popen(argv, cwd=cwd if cwd.is_dir() else Path.home(), **flags)
                print("Barre d’origine relancée. Tes fichiers n’ont pas été modifiés.", flush=True)

if __name__ == "__main__":
    try:
        run()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Essai interrompu : {exc}", file=sys.stderr)
        sys.exit(1)
