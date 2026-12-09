"""Integration tests with a simulated Arch toolchain; never load the plugin."""
import os
from pathlib import Path
import tempfile
import subprocess
import unittest

ROOT=Path(__file__).parent

@unittest.skipIf(os.geteuid()==0,"Le lanceur refuse root volontairement.")
class LocalBuildTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.bins=self.root/"bin"
        self.bins.mkdir()
        self.log=self.root/"make.log"
        self.env={**os.environ,"PATH":str(self.bins)+":"+os.environ["PATH"],
                  "HYPRLAND_INSTANCE_SIGNATURE":"test","XDG_CACHE_HOME":str(self.root/"cache"),
                  "LOCAL_TEST_BUILD_LOG":str(self.log)}
        self.fake("hyprctl",'echo "Hyprland 0.57.2 at commit 11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947 clean"')
        self.fake("pkg-config",'if [ "$1" = --modversion ]; then echo 0.57.2; fi')
        self.fake("make",'printf "%s\\n" test >> "$LOCAL_TEST_BUILD_LOG"; printf "module fictif" > "$2/hyprglass.so"')
        self.fake("ldd",'echo "libhyprgraphics.so.6 => /usr/lib/libhyprgraphics.so.6"')
        for command in ("gcc","g++","wayland-scanner"):
            self.fake(command,":")

    def fake(self,name,code):
        p=self.bins/name
        p.write_text("#!/bin/sh\nset -eu\n"+code+"\n")
        p.chmod(0o755)

    def build(self):
        return subprocess.run(["bash",str(ROOT/"compiler-lentille.sh")],env=self.env,
                              text=True,capture_output=True,timeout=12)

    def test_build_uses_bundled_sources_and_reuses_checked_cache(self):
        first=self.build()
        self.assertEqual(first.returncode,0,first.stderr)
        module=Path(first.stdout.strip())
        self.assertEqual(module.read_text(),"module fictif")
        second=self.build()
        self.assertEqual(first.stdout,second.stdout)
        self.assertEqual(self.log.read_text().splitlines(),["test"])

    def test_unknown_abi_is_rejected_before_build(self):
        self.fake("hyprctl",'echo "Hyprland 0.57.3"')
        result=self.build()
        self.assertNotEqual(result.returncode,0)
        self.assertIn("Aucune compilation",result.stderr)
        self.assertFalse(self.log.exists())

    def test_missing_soname_prevents_module_delivery(self):
        self.fake("ldd",'echo "libhyprgraphics.so.5 => not found"')
        result=self.build()
        self.assertNotEqual(result.returncode,0)
        self.assertIn("libhyprgraphics.so.5",result.stderr)
        self.assertEqual(result.stdout,"")
