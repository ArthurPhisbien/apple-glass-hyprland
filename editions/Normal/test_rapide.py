import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import rapide
from test_reglages import Library

class QuickPopupTests(unittest.TestCase):
    def test_icon_assets_and_click_targets(self):
        conf = json.loads((rapide.ROOT / "haut.json").read_text())
        css = rapide.icon_css()
        for module in ("network","bluetooth","pulseaudio","backlight","battery"):
            self.assertEqual(conf[module]["format"]," ")
            self.assertIn(f"#{module}",css)
        for icon in ("wifi","ethernet","bluetooth","audio","muet","luminosite","batterie"):
            self.assertTrue((rapide.ROOT / "icones" / (icon+".svg")).is_file())
            self.assertIn(icon+".svg",css)
        for module,mode in zip(("network","bluetooth","pulseaudio","backlight"),rapide.TITLES):
            self.assertEqual(conf[module]["on-click"],f'python3 "$APPLE_GLASS_DIR/rapide.py" {mode}')

    def test_wifi_state_does_not_change_connection(self):
        with patch.object(rapide,"run",side_effect=["enabled",r"yes:Maison\:5G"]) as run:
            self.assertEqual(rapide.fetch("wifi",None),("Maison:5G",True,None))
        self.assertIn("--rescan",run.call_args.args)
        self.assertEqual(run.call_args.args[-1],"no")

    def test_audio_and_brightness_command_bounds(self):
        with patch.object(rapide,"run",return_value="") as run:
            rapide.action("luminosite","volume",0)
            self.assertEqual(run.call_args.args,("brightnessctl","-c","backlight","set","5%"))
            rapide.action("audio","volume",999)
            self.assertEqual(run.call_args.args[-1],"100%")
            rapide.action("audio","toggle",True)
            self.assertEqual(run.call_args.args,("wpctl","set-mute","@DEFAULT_AUDIO_SINK@","0"))

    def test_missing_tools_are_not_presented_as_working(self):
        with patch.object(rapide,"run",return_value=None):
            for mode in rapide.TITLES.keys() - rapide.DETAILS.keys():
                self.assertEqual(rapide.fetch(mode,None)[1:],(None,None))
            self.assertEqual(rapide.fetch("wifi",("toggle",True))[0],"Action refusée ou indisponible")

    def test_one_frameless_layer_at_the_top_right(self):
        log=[]
        with tempfile.TemporaryDirectory() as t, patch.object(rapide.C,"CDLL",side_effect=lambda _:Library(log)), patch.object(rapide,"fetch",return_value=("Wi-Fi activé",True,None)):
            session=Path(t)/"reglages.json"
            session.touch()
            rapide.popup(session,Path(t)/"rapide.json",("wifi","id"))
        calls=[name for name,_ in log]
        self.assertEqual(calls.count("gtk_window_new"),1)
        self.assertIn(("gtk_window_set_decorated",(1,0)),log)
        self.assertIn(("gtk_layer_set_namespace",(1,b"apple-glass-quick")),log)
        self.assertIn(("gtk_layer_set_exclusive_zone",(1,0)),log)
        self.assertIn(("gtk_layer_set_anchor",(1,1,1)),log)
        self.assertIn(("gtk_layer_set_anchor",(1,2,1)),log)
        self.assertIn("gtk_main",calls)

if __name__=="__main__":
    unittest.main()
