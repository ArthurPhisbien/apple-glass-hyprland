"""One session-local GTK popover; hardware actions require a user click."""
import ctypes as C
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import matiere
import reglages
import reseaux

ROOT = Path(__file__).parent
TITLES = {"wifi": ("Wi-Fi", "wifi"), "bluetooth": ("Bluetooth", "bluetooth"),
          "audio": ("Son", "audio"), "luminosite": ("Luminosité", "luminosite")}
DETAILS = {"wifi-list": "wifi", "bluetooth-list": "bluetooth"}
TITLES.update({"wifi-list": ("Réseaux Wi-Fi", "wifi"), "bluetooth-list": ("Appareils Bluetooth", "bluetooth")})
ADVANCED = {"wifi": "Gérer les réseaux…", "bluetooth": "Gérer les appareils…",
            "audio": "Choisir la sortie audio…"}

def icon_css():
    selectors = {"#network":"wifi", "#network.ethernet":"ethernet",
                 "#bluetooth":"bluetooth", "#pulseaudio":"audio",
                 "#pulseaudio.muted":"muet", "#backlight":"luminosite", "#battery":"batterie",
                 "#custom-alimentation":"alimentation",
                 "#custom-verrouillage":"verrouillage"}
    base = ", ".join(f".apple-menu {sel}" for sel in selectors if "." not in sel)
    icons = "".join(f'.apple-menu {sel} {{background-image:url("{(ROOT / "icones" / (name+".svg")).resolve().as_uri()}");}}\n'
                    for sel, name in selectors.items())
    # No fixed text needed, but a non-empty label keeps the native module mapped.
    return f"{base} {{background-position:center;background-repeat:no-repeat;background-size:16px 16px;min-width:20px;}}\n" + icons

def run(*args,timeout=3):
    try:
        p = subprocess.run(args,capture_output=True,text=True,errors="replace",timeout=timeout,
                           env={**os.environ,"LC_ALL":"C"},check=False)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError,subprocess.TimeoutExpired):
        return None

def read_state(mode):
    if mode == "wifi":
        answer = run("nmcli","radio","wifi")
        if answer in ("enabled","disabled"):
            on = answer == "enabled"
            # Occupies just one status line; no scanning or password handling.
            active = run("nmcli","-t","-f","ACTIVE,SSID","device","wifi","list","--rescan","no") if on else ""
            name = next((line[4:].replace(r"\:",":").replace(r"\\","\\")
                         for line in (active or "").splitlines() if line.startswith("yes:")), "")
            return (name[:120] or ("Wi-Fi activé" if on else "Wi-Fi désactivé"), on, None)
        return ("État indisponible via NetworkManager",None,None)
    if mode == "bluetooth":
        ans = run("bluetoothctl","show") or ""
        m = re.search(r"^\s*Powered:\s+(yes|no)\s*$",ans,re.M)
        if m:
            on = m[1] == "yes"
            return ("Bluetooth activé" if on else "Bluetooth désactivé",on,None)
        return ("Aucun contrôleur Bluetooth disponible",None,None)
    if mode == "audio":
        ans = run("wpctl","get-volume","@DEFAULT_AUDIO_SINK@") or ""
        m = re.search(r"Volume:\s*([0-9]+(?:\.[0-9]+)?)",ans)
        if m:
            volume = round(float(m[1])*100)
            muted = "[MUTED]" in ans
            return ("Son coupé" if muted else f"Volume : {volume} %",muted,min(100,volume))
    if mode == "luminosite":
        ans = run("brightnessctl","-c","backlight","-m") or ""
        m = re.search(r",([0-9]+)%,",ans)
        if m:
            value = int(m[1])
            return (f"Luminosité : {value} %",None,max(5,min(100,value)))
        return ("Curseur indisponible : brightnessctl requis",None,None)
    return ("Aucune sortie audio disponible via wpctl",None,None)

def action(mode, control, value):
    if control == "volume" and mode == "audio":
        return run("wpctl","set-volume","@DEFAULT_AUDIO_SINK@",f"{max(0,min(100,int(value)))}%")
    if control == "volume" and mode == "luminosite":
        return run("brightnessctl","-c","backlight","set",f"{max(5,min(100,int(value)))}%")
    if control == "toggle":
        if mode == "wifi":
            return run("nmcli","radio","wifi","off" if value else "on")
        if mode == "bluetooth":
            return run("bluetoothctl","power","off" if value else "on")
        if mode == "audio":
            return run("wpctl","set-mute","@DEFAULT_AUDIO_SINK@","0" if value else "1")
    return None

def fetch(mode, command):
    if mode in DETAILS:
        return reseaux.listing(run,DETAILS[mode],command)
    success = command is None or action(mode,*command) is not None
    status, on, volume = read_state(mode)
    return ("Action refusée ou indisponible" if not success else status,on,volume)

def read_request(path):
    try:
        data=json.loads(path.read_text())
        if data.get("mode") in TITLES and isinstance(data.get("token"),str):
            return data["mode"],data["token"]
    except (OSError,ValueError,AttributeError):
        pass
    return None

def launch_advanced(mode):
    subprocess.Popen(["bash",str(ROOT/"reglages-systeme.sh"),mode],
                     stdin=subprocess.DEVNULL,start_new_session=True)

def popup_style(skin, prefs, *, gpu=False, seasonal=False):
    return skin+matiere.css(prefs,"quick",live=gpu,frost=reglages.snow_enabled(prefs,seasonal))

def popup(session, request, first):
    gtk,gdk,g,glib = (C.CDLL(n) for n in ("libgtk-3.so.0","libgdk-3.so.0","libgobject-2.0.so.0","libglib-2.0.so.0"))
    P,I,D,S=C.c_void_p,C.c_int,C.c_double,C.c_char_p
    def fn(lib,name,types=(),ret=None):
        f=getattr(lib,name)
        f.argtypes=list(types); f.restype=ret
        return f
    def use(name,types=(),ret=None):
        return fn(gtk,name,types,ret)
    if not use("gtk_init_check",(P,P),I)(None,None):
        raise RuntimeError("Impossible d’ouvrir le panneau GTK.")
    win=use("gtk_window_new",(I,),P)(0)
    use("gtk_window_set_decorated",(P,I))(win,0)
    use("gtk_window_set_resizable",(P,I))(win,0)
    use("gtk_window_set_default_size",(P,I,I))(win,322,-1)
    screen=use("gtk_widget_get_screen",(P,),P)(win)
    visual=fn(gdk,"gdk_screen_get_rgba_visual",(P,),P)(screen)
    if visual:
        use("gtk_widget_set_visual",(P,P))(win,visual)
    try:
        layer=C.CDLL("libgtk-layer-shell.so.0")
        if not fn(layer,"gtk_layer_is_supported",(),I)():
            raise OSError("layer-shell indisponible")
        fn(layer,"gtk_layer_init_for_window",(P,))(win)
        fn(layer,"gtk_layer_set_namespace",(P,S))(win,b"apple-glass-quick")
        fn(layer,"gtk_layer_set_layer",(P,I))(win,2)
        fn(layer,"gtk_layer_set_exclusive_zone",(P,I))(win,0)
        for side,margin in ((1,9),(2,8)):
            fn(layer,"gtk_layer_set_anchor",(P,I,I))(win,side,1)
            fn(layer,"gtk_layer_set_margin",(P,I,I))(win,side,margin)
        fn(layer,"gtk_layer_set_keyboard_mode",(P,I))(win,2)
    except (OSError,AttributeError):
        raise RuntimeError("Le panneau nécessite GTK Layer Shell et une session Wayland compatible.") from None
    name=use("gtk_widget_set_name",(P,S))
    name(win,b"apple-quick")
    provider=use("gtk_css_provider_new",(),P)()
    skin=(ROOT/"popup.css").read_text()
    gpu=os.environ.get("APPLE_GLASS_GPU")=="1"
    seasonal=os.environ.get("APPLE_GLASS_SNOW_AVAILABLE")=="1"
    load_css=use("gtk_css_provider_load_from_data",(P,S,C.c_ssize_t,P),I)
    revision=None
    appearance=None
    def sync_style():
        nonlocal revision,appearance
        try:
            entry=session.stat()
        except FileNotFoundError:
            return False
        stamp=entry.st_ino,entry.st_mtime_ns
        if stamp!=revision:
            prefs=reglages.read(session)
            if prefs!=appearance:
                css=popup_style(skin,prefs,gpu=gpu,seasonal=seasonal).encode()
                if not load_css(provider,css,len(css),None):
                    raise RuntimeError("Impossible de charger le style du panneau.")
                use("gtk_box_set_spacing",(P,I))(box,8+prefs["espacement"])
                appearance=prefs
            revision=stamp
        return True
    attach_css=use("gtk_style_context_add_provider_for_screen",(P,P,C.c_uint))
    detach_css=use("gtk_style_context_remove_provider_for_screen",(P,P))
    css_attached=False
    newbox=use("gtk_box_new",(I,I),P)
    pack=use("gtk_box_pack_start",(P,P,I,I,C.c_uint))
    end=use("gtk_box_pack_end",(P,P,I,I,C.c_uint))
    add=use("gtk_container_add",(P,P))
    newlabel=use("gtk_label_new",(S,),P)
    set_label=use("gtk_label_set_text",(P,S))
    set_button=use("gtk_button_set_label",(P,S))
    button=use("gtk_button_new_with_label",(S,),P)
    visible=use("gtk_widget_set_visible",(P,I))
    sensitive=use("gtk_widget_set_sensitive",(P,I))
    box=newbox(1,10); name(box,b"quick-card"); add(win,box)
    header=newbox(0,9); pack(box,header,0,0,0)
    icon=use("gtk_image_new",(),P)(); pack(header,icon,0,0,0)
    set_icon=use("gtk_image_set_from_file",(P,S))
    title=newlabel(b""); name(title,b"quick-title"); pack(header,title,0,0,0)
    close=button("×".encode()); name(close,b"quick-close"); end(header,close,0,0,0)
    use("gtk_widget_set_tooltip_text",(P,S))(close,b"Fermer")
    status=newlabel(b""); name(status,b"quick-status")
    use("gtk_label_set_xalign",(P,C.c_float))(status,0)
    use("gtk_label_set_ellipsize",(P,I))(status,3)
    pack(box,status,0,0,0)
    slider=use("gtk_scale_new_with_range",(I,D,D,D),P)(0,0,100,1)
    use("gtk_scale_set_draw_value",(P,I))(slider,0)
    pack(box,slider,0,0,0)
    toggle=button(b""); pack(box,toggle,0,0,0)
    advanced=button(b""); pack(box,advanced,0,0,0)
    scroller=use("gtk_scrolled_window_new",(P,P),P)(None,None)
    name(scroller,b"quick-scroller")
    use("gtk_scrolled_window_set_policy",(P,I,I))(scroller,2,1)  # NEVER, AUTOMATIC
    use("gtk_scrolled_window_set_propagate_natural_height",(P,I))(scroller,1)
    use("gtk_scrolled_window_set_max_content_height",(P,I))(scroller,228)
    use("gtk_scrolled_window_set_min_content_height",(P,I))(scroller,45)
    pack(box,scroller,0,0,0)
    listbox=use("gtk_list_box_new",(),P)(); name(listbox,b"quick-list"); add(scroller,listbox)
    use("gtk_list_box_set_selection_mode",(P,I))(listbox,0)
    footer=newbox(0,7); pack(box,footer,0,0,0)
    back=button(b"Retour"); pack(footer,back,0,0,0)
    refresh=button(b"Actualiser"); pack(footer,refresh,0,0,0)
    fallback=button(b""); end(footer,fallback,0,0,0)
    row_widgets=[]
    entries=[]
    getval=use("gtk_range_get_value",(P,),D)
    setval=use("gtk_range_set_value",(P,D))
    setrange=use("gtk_range_set_range",(P,D,D))
    quitmain=use("gtk_main_quit")
    callbacks=[]
    def on(widget,ev,cb,typ=C.CFUNCTYPE(None,P,P)):
        ptr=typ(cb); callbacks.append(ptr)
        fn(g,"g_signal_connect_data",(P,S,P,P,P,I),C.c_ulong)(
            widget,ev,C.cast(ptr,P),None,None,0)
    mode, token=first
    pending=None
    updating=False
    enabled=None
    delayed=None
    refresh_at=0
    worker=ThreadPoolExecutor(max_workers=1)
    def submit(command=None):
        nonlocal pending
        pending=worker.submit(fetch,mode,command)
        sensitive(toggle,0)
        if mode in DETAILS:
            sensitive(listbox,0); sensitive(refresh,0)
            if command is not None: set_label(status,("Actualisation…" if command[0]=="refresh" else "Connexion en cours…").encode())
    def load_mode():
        nonlocal enabled,delayed
        enabled=None; delayed=None
        caption,symbol=TITLES[mode]
        set_icon(icon,os.fsencode(ROOT/"icones"/(symbol+".svg")))
        set_label(title,caption.encode())
        use("gtk_window_set_title",(P,S))(win,caption.encode())
        set_label(status,"Chargement…".encode())
        visible(slider,0); visible(toggle,0)
        details=mode in DETAILS
        clear_rows()
        visible(scroller,0); visible(footer,int(details))
        visible(advanced,int(mode in ADVANCED))
        set_button(advanced,ADVANCED.get(mode,"").encode())
        if details:
            set_button(fallback,("Autres options…" if mode=="wifi-list" else "Ajouter un appareil…").encode())
        submit()
    def clear_rows():
        destroy=use("gtk_widget_destroy",(P,))
        for row in row_widgets:
            destroy(row)
        row_widgets.clear()
        entries.clear()
    def show_rows(result):
        info, devices=result
        set_label(status,info.encode())
        use("gtk_label_set_line_wrap",(P,I))(status,1)
        use("gtk_label_set_max_width_chars",(P,I))(status,38)
        clear_rows()
        newrow=use("gtk_list_box_row_new",(),P)
        align=use("gtk_label_set_xalign",(P,C.c_float))
        show=use("gtk_widget_show_all",(P,))
        for device in devices:
            row=newrow()
            outer=newbox(0,10); name(outer,b"quick-row")
            col=newbox(1,2)
            line=newlabel(device.name.encode())
            align(line,0)
            use("gtk_label_set_ellipsize",(P,I))(line,3)
            use("gtk_label_set_max_width_chars",(P,I))(line,31)
            detail=newlabel(device.hint.encode()); name(detail,b"quick-row-detail"); align(detail,0)
            pack(col,line,0,0,0); pack(col,detail,0,0,0)
            pack(outer,col,1,1,0)
            sign=newlabel(("✓" if device.connected else "›").encode())
            name(sign,b"quick-row-sign"); end(outer,sign,0,0,0)
            add(row,outer); add(listbox,row); show(row)
            row_widgets.append(row); entries.append(device)
        visible(scroller,int(bool(entries)))
        sensitive(listbox,1); sensitive(refresh,1)
    def apply_state(state):
        nonlocal updating,enabled
        if mode in DETAILS:
            show_rows(state)
            return
        info,enabled,value=state
        use("gtk_label_set_line_wrap",(P,I))(status,0)
        set_label(status,info.encode())
        visible(toggle,int(enabled is not None)); sensitive(toggle,1)
        if enabled is not None:
            caption=("Réactiver le son" if enabled else "Couper le son") if mode=="audio" else ("Désactiver" if enabled else "Activer")
            set_button(toggle,caption.encode())
        visible(slider,int(value is not None))
        if value is not None and delayed is None:
            updating=True
            setrange(slider,5 if mode=="luminosite" else 0,100)
            setval(slider,value)
            updating=False
    def queue_slider(*_):
        nonlocal delayed
        if not updating:
            delayed=(time.monotonic()+.16,round(getval(slider)))
    def clicked(*_):
        if pending is None and enabled is not None:
            submit(("toggle",enabled))
    def go(next_mode):
        nonlocal mode
        if pending: pending.cancel()
        mode=next_mode
        load_mode()
    def advanced_clicked(*_):
        if mode in ("wifi","bluetooth"):
            go(mode+"-list")
            return
        try:
            launch_advanced(DETAILS.get(mode,mode))
        except OSError:
            set_label(status,"Outil système indisponible".encode())
        else:
            quitmain()
    on(close,b"clicked",lambda *_:quitmain())
    on(win,b"destroy",lambda *_:quitmain())
    on(toggle,b"clicked",clicked)
    on(advanced,b"clicked",advanced_clicked)
    on(back,b"clicked",lambda *_:go(DETAILS[mode]))
    on(refresh,b"clicked",lambda *_:submit(("refresh",)) if pending is None and mode in DETAILS else None)
    on(fallback,b"clicked",advanced_clicked)
    def row_clicked(_,row,_data):
        if pending is None and mode in DETAILS:
            index=use("gtk_list_box_row_get_index",(P,),I)(row)
            if 0<=index<len(entries):
                entry=entries[index]
                if mode=="bluetooth-list" or not entry.connected:
                    submit(("select",entry))
    on(listbox,b"row-activated",row_clicked,C.CFUNCTYPE(None,P,P,P))
    on(slider,b"value-changed",queue_slider)
    keyval=fn(gdk,"gdk_event_get_keyval",(P,C.POINTER(C.c_uint)),I)
    def key(_win,event,_):
        value=C.c_uint()
        if keyval(event,C.byref(value)) and value.value==0xff1b:
            quitmain()
            return 1
        return 0
    on(win,b"key-press-event",key,C.CFUNCTYPE(I,P,P,P))
    timer=C.CFUNCTYPE(I,P)
    @timer
    def pulse(_):
        nonlocal mode,token,pending,refresh_at,delayed
        try:
            if not sync_style():
                quitmain(); return 0
        except (OSError,RuntimeError) as exc:
            print(f"Apple Glass : {exc}",file=sys.stderr)
            quitmain(); return 0
        new=read_request(request)
        if new and new[1]!=token:
            next_mode,token=new
            if next_mode==mode:
                quitmain(); return 0
            go(next_mode)
        if pending and pending.done():
            result=pending.result(); pending=None
            apply_state(result); refresh_at=time.monotonic()+3
        if pending is None:
            if delayed and time.monotonic()>=delayed[0]:
                _,level=delayed; delayed=None
                submit(("volume",level))
            elif mode not in DETAILS and delayed is None and time.monotonic()>=refresh_at:
                submit()
        return 1
    try:
        if not sync_style():
            return
        attach_css(screen,provider,800)
        css_attached=True
        use("gtk_widget_show_all",(P,))(win)
        load_mode()
        fn(glib,"g_timeout_add",(C.c_uint,timer,P),C.c_uint)(100,pulse,None)
        use("gtk_main")()
    finally:
        worker.shutdown(wait=False,cancel_futures=True)
        if css_attached: detach_css(screen,provider)
        fn(g,"g_object_unref",(P,))(provider)

def main(mode):
    session=Path(os.environ["APPLE_GLASS_SESSION"])
    if not session.is_file():
        return
    request=session.parent/"rapide.json"
    reglages.write(request,{"mode":mode,"token":uuid4().hex})
    with (session.parent/"rapide.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return
        first=read_request(request)
        if first:
            try: popup(session,request,first)
            except (OSError,RuntimeError,AttributeError) as exc:
                print(f"Apple Glass : {exc}",file=sys.stderr)
                if mode in ADVANCED or mode in DETAILS: launch_advanced(DETAILS.get(mode,mode))

if __name__=="__main__":
    if len(sys.argv)!=2 or sys.argv[1] not in TITLES:
        raise SystemExit(2)
    main(sys.argv[1])
