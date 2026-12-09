from pathlib import Path
from unittest import TestCase
from tempfile import TemporaryDirectory
import demarrage

class StartupTests(TestCase):
    def test_enable_is_idempotent_and_disable_keeps_other_edits(self):
        for kind,old in [(".lua","local terminal = 'kitty'\n"),(".conf","$terminal = kitty\n")]:
            command="python3 '/home/test/App Glass/demarrage.py' --session"
            enabled=demarrage.updated(old,kind,command)
            self.assertEqual(enabled,demarrage.updated(enabled,kind,command))
            self.assertIn(command,enabled)
            self.assertEqual(demarrage.updated(enabled+"\n",kind,None),old+"\n")
    def test_refuses_partial_or_edited_block(self):
        with self.assertRaises(ValueError):
            demarrage.updated("-- apple-glass-noel-autostart BEGIN\n",".lua",None)
        enabled=demarrage.updated("",".lua","python3 /tmp/demo --session")
        with self.assertRaises(ValueError):
            demarrage.updated(enabled.replace("end)","  reset_windows()\nend)"),".lua",None)
    def test_write_saves_backup_and_preserves_mode(self):
        with TemporaryDirectory() as d:
            config=Path(d)/"hyprland.lua"
            config.write_text("-- perso\n")
            config.chmod(0o640)
            new=demarrage.updated(config.read_text(),".lua","python3 /tmp/demo --session")
            self.assertTrue(demarrage.rewrite(config,"-- perso\n",new))
            self.assertEqual(config.read_text(),new)
            backup,=Path(d).glob("*.avant-noel.*")
            self.assertEqual(backup.read_text(),"-- perso\n")
            self.assertEqual(config.stat().st_mode & 0o777,0o640)
