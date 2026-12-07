"""Regression test for opening the complete panel without a display server."""
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import reglages
import matiere

class NativeFunction:
    def __init__(self,name,log):
        self.name=name
        self.log=log
    def __call__(self,*args):
        self.log.append((self.name,args))
        return 1

class Library:
    def __init__(self,log):
        self.log=log
    def __getattr__(self,name):
        return NativeFunction(name,self.log)

class PanelTests(unittest.TestCase):
    def test_build_reaches_visible_window(self):
        log=[]
        with tempfile.TemporaryDirectory() as t, patch.object(reglages.C,"CDLL",side_effect=lambda _:Library(log)):
            session=pathlib.Path(t)/"reglages.json"
            reglages.write(session,reglages.DEFAULTS)
            reglages.panel(session)
        calls=[name for name,_ in log]
        self.assertIn("gtk_widget_show_all",calls)
        self.assertIn("gtk_main",calls)
        self.assertEqual(calls.count("gtk_window_new"),1)
        self.assertNotIn("gtk_container_set_border_width",calls)
        self.assertEqual(calls.count("gtk_layer_init_for_window"),1)
        self.assertIn(("gtk_layer_set_namespace",(1,b"apple-glass-settings")),log)
        self.assertIn(("gtk_layer_set_exclusive_zone",(1,0)),log)
        css=pathlib.Path(reglages.__file__).with_name("reglages.css").read_text()
        inner=css.split("#glass-card {",1)[1].split("}",1)[0]
        self.assertIn("background: none;",inner)
        self.assertIn("border: 0;",inner)
        names=[args[1] for name,args in log if name=="gtk_widget_set_name"]
        self.assertEqual(names,[b"glass-settings",b"glass-card",b"glass-title",
                                b"glass-close",b"glass-subtitle",b"glass-status"])

    def test_shared_material_reacts_on_all_surfaces(self):
        default=reglages.DEFAULTS
        moved=dict(default,arrondi=10,transparence=45,reflets=0)
        for surface in ("dock","top","panel"):
            self.assertNotEqual(matiere.css(default,surface),matiere.css(moved,surface))
            self.assertIn("border-radius: 10px",matiere.css(moved,surface))

if __name__=="__main__":
    unittest.main()
