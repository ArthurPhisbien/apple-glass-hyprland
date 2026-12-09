import ctypes as C
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import noel
import matiere
import reglages
from test_reglages import Library

class HolidayTests(TestCase):
    def test_snow_moves_below_bar_and_above_dock(self):
        for size in [(1920,1080),(3840,2160),(720,480),(240,190)]:
            model=noel.Snow(*size)
            self.assertLessEqual(len(model.flakes),54)
            before=[(f.x,f.y) for f in model.flakes]
            for _ in range(75):
                list(model.step(.05))
            if before:
                self.assertNotEqual(before,[(f.x,f.y) for f in model.flakes])
            for f in model.flakes:
                self.assertTrue(0<=f.x<size[0] and model.top<=f.y<model.bottom)
                self.assertTrue(0<=model.alpha(f)<=.60)

    def test_flakes_fade_independently_not_in_a_single_wave(self):
        model=noel.Snow(1920,1080)
        self.assertEqual(sum(model.alpha(f) for f in model.flakes),0)
        for _ in range(10): list(model.step(.05))
        visible=sum(model.alpha(f)>0 for f in model.flakes)
        self.assertGreater(visible,0)
        self.assertLess(visible,len(model.flakes))

    def test_overlay_maps_sprite_only_to_the_dock_monitor(self):
        anchor={"monitor":[1920,0],"x":2932,"y":954}
        self.assertIsNone(noel.local_perch(anchor,(0,0)))
        self.assertEqual(noel.local_perch(anchor,(1920,0)),(1012,954))

    def test_guirlande_is_only_drawn_inside_the_top_bar(self):
        svg=Path(__file__).with_name("icones")/"guirlande-neon.svg"
        for live in (False,True):
            style=matiere.css(reglages.DEFAULTS,"top",live=live,decoration=svg.resolve().as_uri())
            self.assertIn("window#waybar.apple-menu > box",style)
            self.assertEqual(style.count("guirlande-neon.svg"),1)
            self.assertIn("background-repeat: repeat-x",style)
            self.assertIn("background-position: center center",style)
            self.assertIn("336px 25px",style)
            self.assertNotIn("padding",style)
            self.assertNotIn("guirlande",matiere.css(reglages.DEFAULTS,"top",live=live))
            self.assertNotIn("guirlande",matiere.css(reglages.DEFAULTS,"dock",live=live,decoration=svg.resolve().as_uri()))

    def test_animation_only_changes_background_and_can_be_disabled(self):
        icons=Path(__file__).parent.resolve()/"icones"
        first,other=((icons/item).as_uri() for item in ("guirlande-neon.svg","guirlande-fondu.svg"))
        for live in (False,True):
            static=matiere.css(reglages.DEFAULTS,"top",live=live,decoration=first)
            animated=matiere.css(reglages.DEFAULTS,"top",live=live,decoration=first,alternate=other)
            self.assertTrue(animated.startswith(static))
            self.assertNotIn("@keyframes",static)
            self.assertNotIn("padding",animated)
            self.assertIn("animation-duration: 8s;",animated)
            self.assertIn("animation-timing-function: ease-in-out;",animated)
            self.assertIn(other,animated)
            self.assertNotIn(other,matiere.css(reglages.DEFAULTS,"dock",decoration=first,alternate=other))

    def test_overlay_sets_empty_input_region_before_show(self):
        log=[]
        class MainLoop:
            def __call__(self,*args):
                cb=next(args[1] for name,args in log if name=="g_timeout_add")
                cb(None)
        class Driver(Library):
            def __getattr__(self,name):
                return MainLoop() if name=="gtk_main" else super().__getattr__(name)
        with tempfile.TemporaryDirectory() as d,patch.object(noel.C,"CDLL",side_effect=lambda _:Driver(log)):
            state=Path(d)/"pause"
            state.write_text("0")
            noel.decorate(state)
        calls=[name for name,_ in log]
        self.assertLess(calls.index("gdk_window_input_shape_combine_region"),calls.index("gtk_widget_show"))
        self.assertLess(calls.index("gdk_window_set_pass_through"),calls.index("gtk_widget_show"))
        self.assertIn(("gtk_layer_set_keyboard_mode",(1,0)),log)
        self.assertIn(("gtk_layer_set_exclusive_zone",(1,-1)),log)

    def test_actual_cairo_layer_contains_only_snow_and_keeps_margins_clear(self):
        P,I=C.c_void_p,C.c_int
        p=noel.Painter()
        lib=p.lib
        make=noel.native(lib,"cairo_image_surface_create",(I,I,I),P)
        context=noel.native(lib,"cairo_create",(P,),P)
        flush=noel.native(lib,"cairo_surface_flush",(P,))
        data=noel.native(lib,"cairo_image_surface_get_data",(P,),P)
        drop=noel.native(lib,"cairo_destroy",(P,))
        free=noel.native(lib,"cairo_surface_destroy",(P,))
        w,h=640,300
        surface=make(0,w,h)
        cr=context(surface)
        try:
            model=noel.Snow(w,h)
            for _ in range(50): list(model.step(.05))
            p.paint_frame(cr,model)
            flush(surface)
            pixels=C.string_at(data(surface),w*h*4)
            self.assertFalse(any(pixels[:w*80*4]))
            self.assertTrue(any(pixels[w*80*4:w*190*4]))
            self.assertFalse(any(pixels[w*195*4:]))
            p.paint_frame(cr,None)
            flush(surface)
            self.assertFalse(any(C.string_at(data(surface),w*h*4)))
        finally:
            drop(cr); free(surface)
