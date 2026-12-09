"""Tests for the shared preview preferences, GTK callbacks and live refresh."""
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import matiere
import rapide
import reglages
from test_reglages import Library

class Panels(TestCase):
    def test_quick_material_shares_controls_with_settings_in_both_renderers(self):
        for gpu in (True,False):
            original=reglages.DEFAULTS
            changed=dict(original,arrondi=12,transparence=45,reflets=0,nettete=24)
            for surface in ('panel','quick'):
                a=matiere.css(original,surface,live=gpu)
                b=matiere.css(changed,surface,live=gpu)
                self.assertNotEqual(a,b)
                self.assertIn('border-radius: 12px',b)
            quick=rapide.popup_style('',changed,gpu=gpu)
            self.assertIn('window#apple-quick.background',quick)
            self.assertNotIn('url(',quick)

    def test_old_preferences_migrate_and_snow_boolean_round_trips(self):
        with tempfile.TemporaryDirectory() as d:
            session=Path(d)/'reglages.json'
            session.write_text('{"clear":false,"arrondi":99,"neige":0}')
            self.assertEqual(reglages.read(session)['nettete'],0)
            self.assertEqual(reglages.read(session)['arrondi'],34)
            self.assertTrue(reglages.read(session)['neige'])
            reglages.write(session,dict(reglages.DEFAULTS,neige=False))
            self.assertFalse(reglages.read(session)['neige'])
            self.assertFalse(reglages.snow_enabled(reglages.DEFAULTS,False))

    def test_open_popup_follows_preferences_without_remapping(self):
        log=[]
        class MainLoop:
            def __call__(self,*args):
                pulse=next(args[1] for name,args in log if name=='g_timeout_add')
                pulse(None)
                reglages.write(session,dict(reglages.DEFAULTS,arrondi=9,espacement=6,neige=False))
                pulse(None)
                pulse(None)
        class Driver(Library):
            def __getattr__(self,name):
                return MainLoop() if name=='gtk_main' else super().__getattr__(name)
        with tempfile.TemporaryDirectory() as d:
            session=Path(d)/'reglages.json'
            reglages.write(session,reglages.DEFAULTS)
            with patch.dict(rapide.os.environ,{'APPLE_GLASS_GPU':'0','APPLE_GLASS_SNOW_AVAILABLE':'0'}), patch.object(rapide.C,'CDLL',side_effect=lambda _:Driver(log)), patch.object(rapide,'fetch',return_value=('Wi-Fi activé',True,None)):
                rapide.popup(session,Path(d)/'rapide.json',('wifi','id'))
        css=[args[1].decode() for name,args in log if name=='gtk_css_provider_load_from_data']
        self.assertEqual(len(css),2)
        self.assertIn('border-radius: 26px',css[0])
        self.assertIn('border-radius: 9px',css[1])
        self.assertEqual([args[1] for name,args in log if name=='gtk_box_set_spacing'],[10,14])
        self.assertEqual(sum(name=='gtk_window_new' for name,_ in log),1)
