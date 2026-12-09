import json
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import fiche
import fiche_bind

class FicheTests(TestCase):
    def test_keeps_categories_and_shows_undescribed_bind_without_command(self):
        rows=[{"key":"Return","modmask":64,"description":"[Applications] Terminal & <shell>"},
              {"key":"Left","modmask":65,"dispatcher":"movefocus","arg":"l"},
              {"keycode":47,"modmask":4,"dispatcher":"exec","arg":"secret-shell-argument"}]
        text="\n".join(fiche.lines(rows))
        for key in ("APPLICATIONS","Super + Entrée","Terminal &amp; &lt;shell&gt;",
                    "Super + Maj + ←","Changer de fenêtre","Ctrl + Code 47"):
            self.assertIn(key,text)
        self.assertNotIn("secret-shell-argument",text)

    def test_keeps_local_hints_without_running_the_old_script(self):
        with tempfile.TemporaryDirectory() as d:
            help_file=Path(d)/"help.py"
            help_file.write_text("raise RuntimeError('ne pas lancer')\nEXTRA=[('Tactile','Geste','Changer de bureau')]")
            hints=fiche.local_hints(help_file)
            self.assertIn("Changer de bureau"," ".join(fiche.lines([],hints)))
            help_file.write_text("EXTRA=get_dynamic_entries()")
            self.assertEqual(fiche.local_hints(help_file),[])

    def test_search_is_read_only_and_ignores_local_wofi_config(self):
        rows=[{"key":"Q","modmask":64,"description":"[Fenêtre] Fermer"}]
        def run(args,**kw):
            self.assertEqual(args[0],"wofi")
            self.assertEqual(args[args.index("--conf")+1],"/dev/null")
            self.assertNotIn("shell",kw)
            self.assertIn("Super + Q",kw["input"])
            self.assertIn("border-radius: 26px",Path(args[args.index("--style")+1]).read_text())
            return type("Exit",(),{"returncode":1})()
        with patch.object(fiche.fenetres,"ctl",return_value=json.dumps(rows)),patch.object(fiche.subprocess,"run",side_effect=run) as launch:
            fiche.show()
        launch.assert_called_once()

    def test_restores_only_f1_while_other_bindings_are_untouched(self):
        old={"key":"F1","modmask":64,"dispatcher":"exec","arg":"old-help","description":"Aide"}
        new=dict(old,description=fiche_bind.LABEL)
        with patch.object(fiche_bind,"matching",side_effect=[[old],[new],[new]]),patch.object(fiche_bind.shutil,"which",return_value="/bin/wofi"),patch.object(fiche_bind.fenetres,"apply_lua") as apply:
            state=fiche_bind.install(Path("/tmp/Glass theme"),Path("/tmp/prefs.json"))
            fiche_bind.restore(state)
        first,last=[call.args[0] for call in apply.call_args_list]
        self.assertIn("SUPER + F1",first)
        self.assertIn("fiche.py",first)
        self.assertIn("old-help",last)
        self.assertNotIn("F2",first)
