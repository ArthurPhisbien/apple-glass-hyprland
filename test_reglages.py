"""Regression test for opening the complete panel without a display server."""
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import reglages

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
        names=[args[1] for name,args in log if name=="gtk_widget_set_name"]
        self.assertEqual(names,[b"glass-settings",b"glass-card",b"glass-title",
                                b"glass-close",b"glass-subtitle",b"glass-status"])

if __name__=="__main__":
    unittest.main()
