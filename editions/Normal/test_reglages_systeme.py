import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).parent

class SystemSettingsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.env = {**os.environ, "PATH": tmp.name, "APPLE_GLASS_DIR": str(ROOT)}
        self.config = json.loads((ROOT / "haut.json").read_text())

    def stub(self, *names):
        for name in names:
            path = self.directory / name
            path.write_text('#!/bin/bash\nprintf "%s\\n" "${0##*/}" "$@"\n')
            path.chmod(0o755)

    def click(self, module):
        return subprocess.check_output(
            ["/bin/bash", str(ROOT / "reglages-systeme.sh"), {"network":"wifi", "bluetooth":"bluetooth", "pulseaudio":"audio"}[module]],
            env=self.env, text=True,
        ).splitlines()

    def test_wifi_opens_tui_or_editor(self):
        self.stub("nmtui", "foot", "nm-connection-editor")
        (self.directory / "bash").symlink_to("/bin/bash")
        self.assertEqual(self.click("network"), ["foot", "-e", "nmtui"])
        (self.directory / "foot").unlink()
        self.assertEqual(self.click("network"), ["nm-connection-editor"])

    def test_bluetooth_and_audio_prefer_graphical_managers(self):
        (self.directory / "bash").symlink_to("/bin/bash")
        self.stub("blueman-manager", "bluetoothctl", "pavucontrol", "pwvucontrol")
        self.assertEqual(self.click("bluetooth"), ["blueman-manager"])
        self.assertEqual(self.click("pulseaudio"), ["pavucontrol"])

    def test_missing_tool_provides_feedback(self):
        (self.directory / "bash").symlink_to("/bin/bash")
        self.stub("notify-send")
        args = self.click("pulseaudio")
        self.assertEqual(args[0], "notify-send")
        self.assertIn("pavucontrol", args[-1])

    def test_bluetooth_without_controller_has_no_label(self):
        self.assertEqual(self.config["bluetooth"]["format-no-controller"], "")
        self.assertIn("backlight", self.config["modules-right"])

if __name__ == "__main__":
    unittest.main()
