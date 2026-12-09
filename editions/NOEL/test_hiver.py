import json
from pathlib import Path
from unittest import TestCase
import hiver
import matiere
import mouvement
import reglages

ROOT=Path(__file__).parent

class WinterTrimTests(TestCase):
    def test_mascot_is_anchored_above_dock_on_the_selected_output(self):
        monitor={"x":1920,"y":0,"name":"DP-2"}
        layers={"DP-2":{"levels":{"2":[{"namespace":"apple-dock-auto","x":1920,"y":982,"w":1920,"h":98}]}}}
        perch=hiver.perch(monitor,layers,(1920,1080),98,13)
        self.assertEqual(perch,{"monitor":[1920,0],"x":2932,"y":954})
        self.assertLess(perch["y"]+40,982+13)
        self.assertEqual(hiver.perch(monitor,{},(1920,1080),98,13),perch)
        config=json.loads((ROOT/"dock.json").read_text())
        self.assertNotIn("bonhomme"," ".join(config["modules-center"]))
        self.assertEqual(config["height"],98)

    def test_snow_layers_preserve_glass_without_affecting_waybar(self):
        for live in (False,True):
            css=matiere.css(reglages.DEFAULTS,"dock",live=live,frost=True)
            self.assertIn("neige-deposee.svg",css)
            self.assertIn("196px 7px",css)
            self.assertIn("100% { background-image:",css)
            self.assertIn("neige-effacee.svg",css)
            self.assertNotIn("196px 1px",css)
            self.assertNotIn("neige-deposee",matiere.css(reglages.DEFAULTS,"top",live=live,frost=True))
            self.assertNotIn("neige-deposee",matiere.css(reglages.DEFAULTS,"dock",live=live))
        sample=(800,[(0,.2),(100,.6)])
        css=matiere.css(reglages.DEFAULTS,"dock",sample,(800,"file:///mire.svg"),frost=True)
        self.assertIn("file:///mire.svg",css)
        self.assertIn("800px 100%",css)

    def test_popup_single_surface_and_dock_reveal_share_deposit_effect(self):
        css=matiere.css(reglages.DEFAULTS,"quick",frost=True)
        self.assertIn("window#apple-quick.background",css)
        self.assertIn("linear-gradient",css)
        self.assertIn("glass-popup-depot 2.4s",css)
        self.assertIn("glass-open-3 440ms linear 60ms 1 both, glass-depot",mouvement.reveal_css(3,440,frost=True))
        self.assertEqual(mouvement.reveal_css(3,0,frost=True),"")
        self.assertNotIn("glass-depot",mouvement.reveal_css(3,440))
        self.assertNotIn("glass-depot",mouvement.close_css(4,240))
