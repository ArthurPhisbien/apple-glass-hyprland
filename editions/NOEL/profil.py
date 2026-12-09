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
import mouvement
import reglages
import rapide
import hiver
import evenements
import matiere
import verre_gpu
import raccourci
import verrou_bind
import fiche_bind
import indicateur_maj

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
    cli = argparse.ArgumentParser(description="Apple Glass NOËL : essai sans modifier tes dotfiles.")
    cli.add_argument("--sans-sondage",action="store_true",help="Désactiver la lentille photo du panneau de personnalisation (le dock reste en direct)")
    cli.add_argument("--verre",type=int,default=None,metavar="0–100",
                     help="Teinte du dock : 0 = clair, 100 = plus fumé (sinon : réglage enregistré)")
    cli.add_argument("--animation-ms", type=int, default=440, metavar="MS",
                     help="Durée du mouvement de 160 à 1000 ms, ou 0 pour le désactiver")
    cli.add_argument("--sans-raccourci",action="store_true",help="Laisser Super+Espace intact")
    cli.add_argument("--avec-marges",action="store_true",help="Garder le retrait habituel des fenêtres et de la barre")
    cli.add_argument("--sans-refraction",action="store_true",help="Désactiver la réfraction du panneau de personnalisation")
    cli.add_argument("--hyprglass",metavar="MODULE.so",help="Essai GPU sans capture, avec un module HyprGlass déjà obtenu et compatible")
    cli.add_argument("--sans-neige",action="store_true",help="Garder le fil lumineux sans animation de neige")
    cli.add_argument("--sans-guirlande",action="store_true",help="Garder la neige, sans fil lumineux dans la Waybar")
    cli.add_argument("--sans-clignotement",action="store_true",help="Garder le fond de Noël fixe")
    cli.add_argument("--sans-noel",action="store_true",help="Démarrer sans les décorations de Noël")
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
                preview(*args,live=native,holiday=not settings.sans_noel,snow=not settings.sans_neige,ribbon=not settings.sans_guirlande,twinkle=not settings.sans_clignotement,lock_shortcut=not settings.sans_super_l, help_shortcut=not settings.sans_fiche)
        else:
            preview(*args,holiday=not settings.sans_noel,snow=not settings.sans_neige,ribbon=not settings.sans_guirlande,twinkle=not settings.sans_clignotement,lock_shortcut=not settings.sans_super_l, help_shortcut=not settings.sans_fiche)

def preview(endpoint, monitors, display, adapt=True, level=None, motion_ms=440, shortcut=True, edge=True, refraction=True, live=None, *, holiday=False, snow=True, ribbon=True, twinkle=True, lock_shortcut=None, help_shortcut=None):
    if lock_shortcut is None: lock_shortcut=shortcut
    if help_shortcut is None: help_shortcut=shortcut
    old = original_waybar(display)
    if len(old) > 1:
        raise SystemExit("Plusieurs Waybar tournent dans cette session. Rien n’a été changé.")
    state = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "arch-apple-glass"
    state.mkdir(parents=True, exist_ok=True)
    snow_available=holiday and snow
    env = dict(os.environ, APPLE_GLASS_DIR=str(ROOT), APPLE_GLASS_SNOW_AVAILABLE="1" if snow_available else "0",
               APPLE_GLASS_LOCK_MODE="noel" if holiday else "normal")
    flags = dict(stdout=None, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, start_new_session=True)
    children = []
    holiday_child = None
    events=evenements.Events(endpoint)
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
    top_icons=rapide.icon_css()+indicateur_maj.css()
    base_css=top_base
    if motion_ms:
        base_css += mouvement.HOVER
    prefs_file = state/"dock-reglages.json"
    prefs = reglages.read(prefs_file)
    frost=reglages.snow_enabled(prefs,snow_available)
    if level is not None:
        prefs["transparence"] = 100-level
    if live:
        live.tune(prefs)
        live.check()
    def render_dock():
        # Never bake the desktop into CSS. Transparent GTK pixels are
        # composited by Hyprland over the current workspace, including
        # throughout its transition, without any grab or image cache.
        return base_css + reglages.style(prefs) + matiere.css(prefs,"dock",live=bool(live),frost=frost)
    garland=(ROOT/"icones"/"guirlande-neon.svg").as_uri() if holiday and ribbon else None
    other_lights=(ROOT/"icones"/"guirlande-fondu.svg").as_uri() if garland and twinkle else None
    def render_top():
        return top_base + matiere.css(prefs,"top",live=bool(live),decoration=garland,alternate=other_lights) + matiere.top_spacing(prefs) + top_icons
    material=render_dock()
    panel_lens=not live and adapt and refraction and bool(shutil.which("grim"))
    if live:
        print("Réfraction GPU HyprGlass active ; aucune capture grim.",flush=True)
    else:
        print("Dock en direct : transparence ou flou natif, sans capture du bureau.",flush=True)
    with tempfile.TemporaryDirectory(prefix="noel-optimise-",dir=state) as work, (state / "essai.log").open("a") as log:
        flags["stdout"] = log
        try:
            tmp=Path(work)
            settings_path=tmp/"reglages.json"
            reglages.write(settings_path,prefs)
            settings_stat=settings_path.stat()
            revision=(settings_stat.st_ino,settings_stat.st_mtime_ns)
            env["APPLE_GLASS_SESSION"]=str(settings_path)
            env["APPLE_GLASS_LENS"]="1" if panel_lens else "0"
            env["APPLE_GLASS_GPU"]="1" if live else "0"
            dock_css=tmp/"dock.css"
            dock_css.write_text(material)
            top_css=tmp/"haut.css"
            previous_top=render_top()
            top_css.write_text(previous_top)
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
            children.append(subprocess.Popen(["waybar","-c",str(cfg_path),"-s",str(dock_css)],**flags))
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
            holiday_state=tmp/"noel.json"
            last_scene=None
            deadline=None
            anchor=None
            def publish_scene(pause, perch=None):
                nonlocal last_scene
                scene={"pause":pause,"perch":perch}
                if scene!=last_scene:
                    reglages.write(holiday_state,scene)
                    last_scene=scene
            def start_snow():
                nonlocal full,last_full
                try:
                    full=true_fullscreen(ipc(endpoint,"activewindow"))
                except (KeyError,ValueError,OSError):
                    full=False
                last_full=time.monotonic()
                publish_scene(full)
                command=[sys.executable,str(ROOT/"noel.py"),str(holiday_state)]
                try:
                    return subprocess.Popen(command,**flags)
                except OSError as exc:
                    print(f"Décor saisonnier indisponible : {exc}",flush=True)
                    return None
            if frost:
                holiday_child=start_snow()
            last_css = material
            motion_id = 0
            close_at = None
            exit_ms = mouvement.close_ms(motion_ms) if motion_ms else 0
            animation=""
            dock = children[1]
            dock_monitors=[]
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
                        snow_now=reglages.snow_enabled(prefs,snow_available)
                        if frost!=snow_now:
                            frost=snow_now
                            # Do not let an older reveal retain its frost keyframes.
                            animation=animation.replace(", "+hiver.DOCK_ACCUMULATION,"")
                            if frost:
                                holiday_child=start_snow()
                            elif holiday_child is not None:
                                stop_child(holiday_child)
                                holiday_child=None
                        try:
                            reglages.write(prefs_file,prefs)
                        except OSError as exc:
                            print(f"Réglages de session uniquement : {exc}",flush=True)
                        top_now=render_top()
                        if top_now!=previous_top:
                            top_css.write_text(top_now)
                            previous_top=top_now
                        material=render_dock()
                        dock_now=material+animation
                        if dock_now!=last_css:
                            dock_css.write_text(dock_now)
                            last_css=dock_now
                try:
                    if now - last_monitors > 2:
                        monitors = ipc(endpoint, "monitors")
                        last_monitors = now
                    cursor = ipc(endpoint, "cursorpos")
                    dock_monitors = [m for m in monitors if m.get("name")==output]
                    want = dock_wanted(dock_monitors, cursor, shown)
                    snow_active=holiday_child is not None
                    if snow_active and now-last_full>.45 and holiday_child.poll() is not None:
                        holiday_child=None
                        snow_active=False
                    if evenements.fullscreen_due(events,now,last_full,shown,want,snow_active):
                        win = ipc(endpoint, "activewindow")
                        updated_full = true_fullscreen(win)
                        full=updated_full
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
                        deadline=time.monotonic()+max(.15,motion_ms*.58/1000)
                        motion_id += 1
                        animation=mouvement.reveal_css(motion_id,motion_ms,fraction)
                        last_css = material+animation
                        dock_css.write_text(last_css)
                    if not shown:
                        motion_id += 1
                        animation=mouvement.reveal_css(motion_id,motion_ms,frost=frost)
                        target_css=material+animation
                        if target_css!=last_css:
                            dock_css.write_text(target_css)
                            last_css=target_css
                            time.sleep(.06)
                        if not quitting:
                            dock.send_signal(signal.SIGUSR1)
                            shown = True
                            last_leave = time.monotonic()
                            deadline=last_leave+(.09+motion_ms/1000 if motion_ms else .09)
                            anchor=None
                elif shown:
                    if full or (not motion_ms and now - last_leave >= .17):
                        dock.send_signal(signal.SIGUSR2)
                        shown = False
                        close_at = None
                    elif close_at is not None and now - close_at >= exit_ms / 1000 + .09:
                        dock.send_signal(signal.SIGUSR2)
                        shown = False
                        close_at = None
                    elif motion_ms and close_at is None and now - last_leave >= .20:
                        motion_id += 1
                        animation=mouvement.close_css(motion_id,exit_ms)
                        last_css=material+animation
                        dock_css.write_text(last_css)
                        close_at=now
                if holiday_child is not None:
                    stable=shown and not full and close_at is None and deadline is not None and now>=deadline
                    if stable and anchor is None and dock_monitors:
                        m=dock_monitors[0]
                        try: layers=ipc(endpoint,"layers")
                        except (OSError,ValueError): layers={}
                        anchor=hiver.perch(m,layers,size(m),cfg["height"],mouvement.REST)
                    publish_scene(full,anchor if stable else None)
                time.sleep(.05 if close_at is not None else .10)
        finally:
            events.close()
            if initial_bind is not None:
                try:
                    raccourci.restore(initial_bind)
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                    print(f"Vérifie Super+Espace ; hyprctl reload si nécessaire : {exc}",file=sys.stderr)
            if holiday_child is not None:
                stop_child(holiday_child)
            for p in reversed(children):
                stop_child(p)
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
