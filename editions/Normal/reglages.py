"""Small GTK3 panel, using the same installed GTK library as Waybar."""
from pathlib import Path
import ctypes as C
import fcntl
import json
import os
import tempfile
import matiere
import lentille
import fond_panneau
import queue
import threading
import time

RANGES={"espacement": (0,10,2), "arrondi": (0,34,26),
        "transparence": (0,100,100), "reflets": (0,100,65), "nettete": (0,100,100)}
DEFAULTS={k:v[2] for k,v in RANGES.items()} | {"neige": True}

def snow_enabled(prefs, available):
    return available and prefs["neige"]

def read(path, default=None):
    if default is None: default=DEFAULTS
    try:
        data=json.loads(Path(path).read_text())
        if not isinstance(data,dict): return dict(default)
    except (OSError,ValueError):
        return dict(default)
    result={k:max(lo,min(hi,data[k])) if type(data.get(k)) is int else default[k]
            for k,(lo,hi,_) in RANGES.items()}
    result["neige"]=data["neige"] if type(data.get("neige")) is bool else default.get("neige",True)
    if "nettete" not in data and type(data.get("clear")) is bool:
        result["nettete"]=100 if data["clear"] else 0
    return result

def write(path, data):
    path=Path(path)
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False) as file:
        tmp=Path(file.name)
        try:
            json.dump(data,file)
            file.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)

def style(p):
    return f"""
window#waybar.apple-dock-auto .modules-center {{ border-radius: {p['arrondi']}px; }}
.apple-dock-auto #taskbar button, .apple-dock-auto #custom-finder,
.apple-dock-auto #custom-browser, .apple-dock-auto #custom-terminal,
.apple-dock-auto #custom-apps {{ margin-left: {p['espacement']}px; margin-right: {p['espacement']}px; }}
"""

def panel(session):
    gtk=C.CDLL("libgtk-3.so.0")
    g=C.CDLL("libgobject-2.0.so.0")
    P,I,D,S=C.c_void_p,C.c_int,C.c_double,C.c_char_p
    def fn(lib,name,types=(),ret=None):
        f=getattr(lib,name)
        f.argtypes=list(types); f.restype=ret
        return f
    if not fn(gtk,"gtk_init_check",(P,P),I)(None,None):
        raise SystemExit("Impossible d’ouvrir les réglages GTK.")
    win=fn(gtk,"gtk_window_new",(I,),P)(0)
    fn(gtk,"gtk_window_set_title",(P,S))(win,"Réglages Apple Glass".encode())
    fn(gtk,"gtk_window_set_type_hint",(P,I))(win,1)
    fn(gtk,"gtk_window_set_default_size",(P,I,I))(win,350,-1)
    fn(gtk,"gtk_window_set_resizable",(P,I))(win,0)
    gdk=C.CDLL("libgdk-3.so.0")
    screen=fn(gtk,"gtk_widget_get_screen",(P,),P)(win)
    visual=fn(gdk,"gdk_screen_get_rgba_visual",(P,),P)(screen)
    if visual:
        fn(gtk,"gtk_widget_set_visual",(P,P))(win,visual)
    fn(gtk,"gtk_window_set_decorated",(P,I))(win,0)
    # Layer-shell reads Wayland directly: no normal window frame, shadow,
    # tiling or window animation can appear behind the settings panel.
    layer_mapped=False
    try:
        layer=C.CDLL("libgtk-layer-shell.so.0")
        if not fn(layer,"gtk_layer_is_supported",(),I)():
            raise OSError("layer-shell indisponible sur cet écran")
        fn(layer,"gtk_layer_init_for_window",(P,))(win)
        fn(layer,"gtk_layer_set_namespace",(P,S))(win,b"apple-glass-settings")
        fn(layer,"gtk_layer_set_layer",(P,I))(win,2)  # TOP
        fn(layer,"gtk_layer_set_exclusive_zone",(P,I))(win,0)
        anchor=fn(layer,"gtk_layer_set_anchor",(P,I,I))
        margin=fn(layer,"gtk_layer_set_margin",(P,I,I))
        for edge,pixels in ((1,9),(2,8)):  # RIGHT, TOP
            anchor(win,edge,1)
            margin(win,edge,pixels)
        fn(layer,"gtk_layer_set_keyboard_mode",(P,I))(win,2)  # ON_DEMAND
        layer_mapped=True
    except (OSError,AttributeError) as exc:
        print(f"Réglages : mode fenêtre de secours ({exc})",flush=True)
    set_name=fn(gtk,"gtk_widget_set_name",(P,S))
    set_name(win,b"glass-settings")
    provider=fn(gtk,"gtk_css_provider_new",(),P)()
    skin=Path(__file__).with_name("reglages.css").read_text()
    load_css=fn(gtk,"gtk_css_provider_load_from_data",(P,S,C.c_ssize_t,P),I)
    frame=None
    mem=None
    gpu=layer_mapped and os.environ.get("APPLE_GLASS_GPU")=="1"
    capture=layer_mapped and not gpu and os.environ.get("APPLE_GLASS_LENS")=="1"
    if capture:
        try: mem=lentille.MemoryLens()
        except (OSError,AttributeError): capture=False
    def load_style(css):
        css=css.encode()
        return bool(load_css(provider,css,len(css),None))
    def paint(p):
        lens=None
        if frame and mem and matiere.clear(p) and p["reflets"]:
            try: lens=mem.put(*frame,(p["reflets"]/100)*(.66+.34*p["nettete"]/100),panel=True)
            except OSError as exc: print(f"Lentille du panneau non chargée : {exc}",flush=True)
        return load_style(skin+matiere.css(p,"panel",lens=lens,live=gpu))
    initial=read(session)
    if capture:
        # Map a completely clear surface first so Hyprland can report its
        # exact position, and grim never takes a picture of the glass itself.
        loaded=load_style(skin+"""
window#glass-settings, window#glass-settings.background {
  background: none; border-color: transparent; box-shadow: none;
}
#glass-card {opacity:0;}
""")
        if not loaded:
            capture=False
            loaded=paint(initial)
    else:
        loaded=paint(initial)
    if loaded:
        fn(gtk,"gtk_style_context_add_provider_for_screen",(P,P,C.c_uint))(screen,provider,800)
    box_new=fn(gtk,"gtk_box_new",(I,I),P)
    box=box_new(1,8)
    set_name(box,b"glass-card")
    fn(gtk,"gtk_container_add",(P,P))(win,box)
    pack=fn(gtk,"gtk_box_pack_start",(P,P,I,I,C.c_uint))
    end=fn(gtk,"gtk_box_pack_end",(P,P,I,I,C.c_uint))
    label_new=fn(gtk,"gtk_label_new",(S,),P)
    mkbutton=fn(gtk,"gtk_button_new_with_label",(S,),P)
    align=fn(gtk,"gtk_widget_set_halign",(P,I))
    def label(parent,text):
        widget=label_new(text.encode()); align(widget,1); pack(parent,widget,0,0,0)
        return widget
    header=box_new(0,8)
    pack(box,header,0,0,0)
    set_name(label(header,"Personnaliser le verre"),b"glass-title")
    close=mkbutton("×".encode())
    set_name(close,b"glass-close")
    fn(gtk,"gtk_widget_set_tooltip_text",(P,S))(close,"Fermer les réglages".encode())
    end(header,close,0,0,0)
    set_name(label(box,"Dock, barre et fenêtres rapides."),b"glass-subtitle")
    scale=fn(gtk,"gtk_scale_new_with_range",(I,D,D,D),P)
    setval=fn(gtk,"gtk_range_set_value",(P,D))
    getval=fn(gtk,"gtk_range_get_value",(P,),D)
    controls={}
    names={"espacement":"Espacement des icônes","arrondi":"Arrondi des coins",
           "transparence":"Transparence du verre","reflets":"Reflets et réfraction",
           "nettete":"Netteté du fond · givré → Clear"}
    values=initial
    for k,caption in names.items():
        group=box_new(1,0); pack(box,group,0,0,0)
        label(group,caption)
        lo,hi,_=RANGES[k]
        controls[k]=scale(0,lo,hi,1)
        setval(controls[k],values[k]); pack(group,controls[k],0,0,0)
    snow=None
    updating=False
    if os.environ.get("APPLE_GLASS_SNOW_AVAILABLE")=="1":
        snow=fn(gtk,"gtk_check_button_new_with_label",(S,),P)("Afficher la neige".encode())
        toggle_snow=fn(gtk,"gtk_toggle_button_set_active",(P,I))
        snow_active=fn(gtk,"gtk_toggle_button_get_active",(P,),I)
        toggle_snow(snow,values["neige"])
        fn(gtk,"gtk_widget_set_tooltip_text",(P,S))(snow,"Flocons, neige déposée et bonhomme de neige. La guirlande reste visible.".encode())
        pack(box,snow,0,0,0)
    footer=box_new(0,8)
    pack(box,footer,0,0,0)
    status=label(footer,"Enregistré automatiquement")
    set_name(status,b"glass-status")
    btn=mkbutton("Réinitialiser".encode())
    end(footer,btn,0,0,0)
    settext=fn(gtk,"gtk_label_set_text",(P,S))
    callback=C.CFUNCTYPE(None,P,P)
    connect=fn(g,"g_signal_connect_data",(P,S,callback,P,P,I),C.c_ulong)
    callbacks=[]
    def on(widget,event,cb):
        ptr=callback(cb); callbacks.append(ptr); connect(widget,event.encode(),ptr,None,None,0)
    timer=C.CFUNCTYPE(I,P)
    glib=C.CDLL("libglib-2.0.so.0")
    schedule=fn(glib,"g_timeout_add",(C.c_uint,timer,P),C.c_uint)
    redraw_queued=False
    latest=initial
    @timer
    def redraw(_):
        nonlocal redraw_queued
        redraw_queued=False
        paint(latest)
        return 0
    def save(*_):
        nonlocal redraw_queued, latest
        if updating:
            return
        new={k:round(getval(w)) for k,w in controls.items()}
        new["neige"]=bool(snow_active(snow)) if snow else latest["neige"]
        latest=new
        if not redraw_queued:
            redraw_queued=True
            schedule(48,redraw,None)
        try:
            write(session,new)
            settext(status,"Enregistré automatiquement".encode())
        except OSError:
            settext(status,"Impossible d’enregistrer le réglage".encode())
    def reset(*_):
        nonlocal updating
        updating=True
        try:
            for k,w in controls.items(): setval(w,DEFAULTS[k])
            if snow: toggle_snow(snow,DEFAULTS["neige"])
        finally:
            updating=False
        save()
    for w in controls.values(): on(w,"value-changed",save)
    if snow: on(snow,"toggled",save)
    on(btn,"clicked",reset)
    quitmain=fn(gtk,"gtk_main_quit")
    on(win,"destroy",lambda *_:quitmain())
    destroy=fn(gtk,"gtk_widget_destroy",(P,))
    on(close,"clicked",lambda *_:destroy(win))
    keyval=fn(gdk,"gdk_event_get_keyval",(P,C.POINTER(C.c_uint)),I)
    key_callback=C.CFUNCTYPE(I,P,P,P)
    @key_callback
    def on_key(_window,event,_data):
        value=C.c_uint()
        if keyval(event,C.byref(value)) and value.value==0xff1b:
            destroy(win)
            return 1
        return 0
    on_event=C.cast(on_key,callback)
    connect(win,b"key-press-event",on_event,None,None,0)
    @timer
    def session_alive(_):
        if not session.is_file():
            quitmain()
            return 0
        return 1
    schedule(500,session_alive,None)
    fn(gtk,"gtk_widget_show_all",(P,))(win)
    if capture:
        result=queue.SimpleQueue()
        def run_capture():
            try: result.put(fond_panneau.grab())
            except Exception:
                result.put(None)
        threading.Thread(target=run_capture,daemon=True).start()
        deadline=time.monotonic()+.48
        @timer
        def display_capture(_):
            nonlocal frame
            try: frame=result.get_nowait()
            except queue.Empty:
                if time.monotonic()<deadline: return 1
            if frame is None:
                print("Lentille du panneau : capture locale indisponible.",flush=True)
            paint(read(session))
            return 0
        schedule(17,display_capture,None)
    try:
        fn(gtk,"gtk_main")()
    finally:
        if mem: mem.close()
        fn(g,"g_object_unref",(P,))(provider)


if __name__=="__main__":
    session=Path(os.environ["APPLE_GLASS_SESSION"])
    with (session.parent/"reglages.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(0)
        panel(session)
