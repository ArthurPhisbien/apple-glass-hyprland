"""Small click-through seasonal layer for the running Apple Glass preview."""
import argparse
import ctypes as C
import json
import os
from dataclasses import dataclass
from math import floor, pi, sin
from pathlib import Path
import random
import time

@dataclass
class Flake:
    x: float
    y: float
    radius: float
    speed: float
    phase: float
    alpha: float
    delay: float
    age: float = 0.

class Snow:
    def __init__(self,width,height,seed=12):
        self.width,self.height=width,height
        self.top=86
        self.bottom=max(self.top,height-114)
        rng=random.Random(seed)
        count=min(54,max(10,round(width*height/56000))) if self.bottom-self.top>60 else 0
        self.flakes=[Flake(rng.uniform(0,width),rng.uniform(self.top,self.bottom),
                          rng.uniform(.85,2.1),rng.uniform(23,61),
                          rng.uniform(0,2*pi),rng.uniform(.24,.60),rng.uniform(0,1.9)) for _ in range(count)]
    def step(self,dt):
        dt=max(0,min(.12,dt))
        for flake in self.flakes:
            before=(flake.x,flake.y)
            flake.age+=dt
            flake.phase+=dt*1.1
            flake.x=(flake.x+dt*(6+9*sin(flake.phase)))%self.width
            flake.y=self.top+(flake.y-self.top+flake.speed*dt)%(self.bottom-self.top)
            yield before,(flake.x,flake.y)
    def alpha(self,flake):
        fade=max(0.,min(1.,(flake.age-flake.delay)/1.25))
        fade=fade*fade*(3-2*fade)
        return fade*flake.alpha*min(1.0,(flake.y-self.top)/22,(self.bottom-flake.y)/30)

def native(lib,name,types=(),ret=None):
    f=getattr(lib,name)
    f.argtypes=list(types); f.restype=ret
    return f

class Painter:
    def __init__(self):
        self.lib=C.CDLL("libcairo.so.2")
        P,D,I=C.c_void_p,C.c_double,C.c_int
        for name,types in {
            "set_source_rgba":(D,D,D,D),"arc":(D,D,D,D,D),
            "paint":(),"paint_with_alpha":(D,),"fill":(),"set_operator":(I,),
        }.items():
            setattr(self,name,native(self.lib,"cairo_"+name,(P,*types)))
    def point(self,cr,x,y,r,color):
        self.set_source_rgba(cr,*color)
        self.arc(cr,x,y,r,0,2*pi)
        self.fill(cr)
    def paint_frame(self,cr,snow):
        self.set_operator(cr,0)  # CLEAR (only the GTK damage clip)
        self.paint(cr)
        self.set_operator(cr,2)  # OVER
        if snow:
            for flake in snow.flakes:
                self.point(cr,flake.x,flake.y,flake.radius,(.92,.96,1.,snow.alpha(flake)))

class Rect(C.Structure):
    _fields_=[(k,C.c_int) for k in ("x","y","width","height")]

def flake_damage(points):
    (x0,y0),(x1,y1)=points
    x0,y0,x1,y1=map(floor,(x0,y0,x1,y1))
    if abs(x0-x1)<=10 and abs(y0-y1)<=10:
        l,t=max(0,min(x0,x1)-4),max(0,min(y0,y1)-4)
        return ((l,t,max(x0,x1)+6-l,max(y0,y1)+6-t),)
    # A flake wrapping around the screen needs two small clips, not one
    # rectangle covering a full row or column of unchanged desktop.
    return tuple((max(0,x-4),max(0,y-4),10,10) for x,y in ((x0,y0),(x1,y1)))

class Damage:
    def __init__(self,cairo,render):
        P,I=C.c_void_p,C.c_int
        self.create=native(cairo,"cairo_region_create",(),P)
        self.free=native(cairo,"cairo_region_destroy",(P,))
        self.merge=native(cairo,"cairo_region_union_rectangle",(P,C.POINTER(Rect)),I)
        self.render=render
        self.rect=Rect()
    def flush(self,win,rects):
        if not rects: return
        region=self.create()
        try:
            for x,y,w,h in rects:
                self.rect.x,self.rect.y,self.rect.width,self.rect.height=x,y,w,h
                self.merge(region,C.byref(self.rect))
            self.render(win,region)
        finally:
            self.free(region)

def local_perch(model,origin):
    if not isinstance(model,dict) or model.get("monitor")!=list(origin):
        return None
    x,y=model.get("x"),model.get("y")
    if type(x) is int and type(y) is int:
        return x-origin[0],y-origin[1]
    return None

def read_scene(path):
    raw=path.read_text().strip()
    if raw in ("0","1"):
        return raw=="1",None
    data=json.loads(raw)
    return data["pause"] is True,data.get("perch")

def decorate(state):
    P,I,S=C.c_void_p,C.c_int,C.c_char_p
    gtk,gdk,layer,g,glib = (C.CDLL(n) for n in ("libgtk-3.so.0","libgdk-3.so.0",
                            "libgtk-layer-shell.so.0","libgobject-2.0.so.0","libglib-2.0.so.0"))
    def fn(name,types=(),ret=None):
        lib = next(lib for prefix,lib in (("gtk_layer_",layer),("gtk_",gtk),("gdk_",gdk),
                    ("g_signal_",g),("g_timeout_",glib)) if name.startswith(prefix))
        return native(lib,name,types,ret)
    if not fn("gtk_init_check",(P,P),I)(None,None) or not fn("gtk_layer_is_supported",(),I)():
        raise RuntimeError("GTK Layer Shell indisponible : décor de Noël ignoré.")
    painter=Painter()
    pixlib=C.CDLL("libgdk_pixbuf-2.0.so.0")
    snowman=native(pixlib,"gdk_pixbuf_new_from_file",(S,P),P)(
        os.fsencode(Path(__file__).with_name("icones")/"bonhomme-noel.svg"),None)
    set_pixbuf=fn("gdk_cairo_set_source_pixbuf",(P,P,C.c_double,C.c_double))
    fall_pos=None
    screen=fn("gdk_screen_get_default",(),P)()
    visual=fn("gdk_screen_get_rgba_visual",(P,),P)(screen)
    if not visual:
        raise RuntimeError("Écran sans surface transparente : décor de Noël ignoré.")
    display=fn("gdk_display_get_default",(),P)()
    count=fn("gdk_display_get_n_monitors",(P,),I)(display)
    get_monitor=fn("gdk_display_get_monitor",(P,I),P)
    callbacks=[]
    windows=[]
    def on(widget,event,cb,typ):
        callback=typ(cb); callbacks.append(callback)
        fn("g_signal_connect_data",(P,S,P,P,P,I),C.c_ulong)(
            widget,event,C.cast(callback,P),None,None,0)
    show=fn("gtk_widget_show",(P,))
    hide=fn("gtk_widget_hide",(P,))
    get_width=fn("gtk_widget_get_allocated_width",(P,),I)
    get_height=fn("gtk_widget_get_allocated_height",(P,),I)
    damage=Damage(painter.lib,fn("gtk_widget_queue_draw_region",(P,P)))
    region=native(painter.lib,"cairo_region_create",(),P)
    free=native(painter.lib,"cairo_region_destroy",(P,))
    gwindow=fn("gtk_widget_get_window",(P,),P)
    shape=fn("gdk_window_input_shape_combine_region",(P,P,I,I))
    passthrough=fn("gdk_window_set_pass_through",(P,I))
    def ignore_clicks(win):
        gw=gwindow(win)
        if not gw:
            raise RuntimeError("Impossible de garantir des clics traversants.")
        empty=region()
        try:
            shape(gw,empty,0,0)
            passthrough(gw,1)
        finally:
            free(empty)
    def create(idx):
        win=fn("gtk_window_new",(I,),P)(0)
        fn("gtk_widget_set_visual",(P,P))(win,visual)
        fn("gtk_widget_set_app_paintable",(P,I))(win,1)
        fn("gtk_window_set_decorated",(P,I))(win,0)
        fn("gtk_window_set_accept_focus",(P,I))(win,0)
        fn("gtk_layer_init_for_window",(P,))(win)
        fn("gtk_layer_set_namespace",(P,S))(win,b"apple-glass-noel")
        monitor=get_monitor(display,idx)
        fn("gtk_layer_set_monitor",(P,P))(win,monitor)
        def origin():
            rect=Rect()
            fn("gdk_monitor_get_geometry",(P,C.POINTER(Rect)))(monitor,C.byref(rect))
            return (rect.x,rect.y)
        geometry=origin()
        fn("gtk_layer_set_layer",(P,I))(win,2)  # TOP; no keyboard input
        fn("gtk_layer_set_exclusive_zone",(P,I))(win,-1)
        fn("gtk_layer_set_keyboard_mode",(P,I))(win,0)
        for side in range(4):
            fn("gtk_layer_set_anchor",(P,I,I))(win,side,1)
        current=[None]
        man=[None,0.]
        def draw(widget,cr,_):
            w,h=get_width(widget),get_height(widget)
            if w>0 and h>0 and (not current[0] or (w,h)!=(current[0].width,current[0].height)):
                current[0]=Snow(w,h,12+idx)
            painter.paint_frame(cr,current[0])
            if snowman and man[0] and man[1]>0:
                x,y=man[0]
                set_pixbuf(cr,snowman,x,y)
                painter.paint_with_alpha(cr,man[1])
            return 1
        on(win,b"draw",draw,C.CFUNCTYPE(I,P,P,P))
        # The input region is empty before the surface is visible, not after.
        fn("gtk_widget_realize",(P,))(win)
        ignore_clicks(win)
        windows.append((win,current,geometry,man))
    for idx in range(count):
        create(idx)
    if not windows: return
    quitmain=fn("gtk_main_quit")
    paused=True
    last=time.monotonic()
    watcher=None
    frame_running=False
    timer=C.CFUNCTYPE(I,P)
    schedule=fn("g_timeout_add",(C.c_uint,timer,P),C.c_uint)
    @timer
    def frame(_):
        nonlocal last,frame_running
        if paused:
            frame_running=False
            return 0
        now=time.monotonic()
        dt=now-last; last=now
        for win,model,origin,man in windows:
            rects=[]
            wanted=local_perch(fall_pos,origin)
            previous=tuple(man)
            if wanted is not None:
                man[0]=wanted
                man[1]=min(1.,man[1]+dt*5.5)
            else:
                man[1]=max(0.,man[1]-dt*10.)
                if man[1]==0.: man[0]=None
            if tuple(man)!=previous:
                for x,y in dict.fromkeys(point for point in (previous[0],man[0]) if point is not None):
                    rects.append((max(0,x-2),max(0,y-2),38,48))
            if model[0]:
                for points in model[0].step(dt):
                    rects.extend(flake_damage(points))
            damage.flush(win,rects)
        return 1
    @timer
    def watch(_):
        nonlocal paused,last,watcher,frame_running,fall_pos
        try:
            stamp=state.stat()
            mark=(stamp.st_ino,stamp.st_mtime_ns)
            if mark==watcher: return 1
            pause,fall_pos=read_scene(state)
            watcher=mark
        except OSError:
            quitmain(); return 0
        except (ValueError,TypeError,KeyError):
            pause=True; fall_pos=None
        if pause!=paused:
            paused=pause
            for win,_,_,_ in windows:
                (hide if paused else show)(win)
        if not paused and not frame_running:
            last=time.monotonic()
            frame_running=bool(schedule(50,frame,None))
        return 1
    schedule(80,watch,None)
    try:
        fn("gtk_main")()
    finally:
        if snowman:
            native(g,"g_object_unref",(P,))(snowman)

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("state",type=Path)
    args=cli.parse_args()
    try:
        decorate(args.state)
    except (OSError,AttributeError,RuntimeError) as exc:
        print(f"Apple Glass NOËL : {exc}",flush=True)
