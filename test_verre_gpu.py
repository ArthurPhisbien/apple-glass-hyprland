"""Simulate the explicitly requested plugin without loading any binary."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import matiere
import reglages
import verre_gpu as gpu

def state(version="match",shaders="ready",reason=None):
    return {"schema":1,"versionCheck":version,"shaders":shaders,
            "features":{"layers":{"active":reason is None,"reason":reason}}}

class NativeTests(unittest.TestCase):
    def test_only_themes_layers_and_does_not_force_frames(self):
        prefs=reglages.DEFAULTS
        code=gpu.config(prefs,initial=True)
        for layer in gpu.LAYERS:
            self.assertIn(f'hg.layer("{layer}"',code)
        self.assertIn("live_resample=true",code)
        self.assertIn("force_live_resample=false",code)
        self.assertNotIn('hg.layer("*"',code)
        self.assertIn("xray = false",code)
        self.assertIn("fresnel_tint = 1",code)
        for surface in ("dock","top","panel"):
            css=matiere.css(prefs,surface,(99,[(0.,.61)]),lens=(90,"masked"),live=True)
            self.assertNotIn("url(",css)
            self.assertIn("background-image: none",css)

    def test_loaded_module_unloads_and_foreign_module_is_untouched(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"hyprglass.so"
            path.touch()
            with patch.object(gpu,'status',side_effect=[None,state(),state()]),patch.object(gpu.fenetres,'ctl',return_value='') as ctl,patch.object(gpu.fenetres,'apply_lua') as apply:
                with gpu.session(path) as live:
                    live.tune(reglages.DEFAULTS)
                    live.tune(reglages.DEFAULTS)
                    live.check()
                self.assertEqual(ctl.call_args_list[-1].args,("plugin","unload",str(path)))
                apply.assert_called_once()
            with patch.object(gpu,'status',side_effect=[None,state(version="unknown")]),patch.object(gpu.fenetres,'ctl',return_value='') as ctl:
                with self.assertRaises(RuntimeError):
                    with gpu.session(path): self.fail("loaded unverified ABI")
                self.assertEqual(ctl.call_args_list[-1].args,("plugin","unload",str(path)))
            with patch.object(gpu,'status',return_value=state()),patch.object(gpu.fenetres,'ctl',return_value='hyprglass') as ctl:
                with self.assertRaises(RuntimeError):
                    with gpu.session(path): self.fail("changed another session plugin")
                ctl.assert_called_once_with("plugin","list")

    def test_rejects_failed_shaders_and_inactive_layers(self):
        for bad in (state(shaders="failed"),state(reason="hook_missing"),state(version="skipped"),None):
            self.assertFalse(gpu.layers_ok(bad))

if __name__=="__main__":
    unittest.main()
