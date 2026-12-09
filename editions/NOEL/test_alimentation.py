import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import alimentation as power

class PowerMenuTests(TestCase):
    def test_confirmation_dismissal_and_cancel_are_safe(self):
        for choices in ([None],["Éteindre",None],["Redémarrer","Annuler"]):
            with tempfile.TemporaryDirectory() as d:
                session=Path(d)/"prefs"
                session.touch()
                with patch.object(power,"choose",side_effect=choices),patch.object(power.subprocess,"run") as launch:
                    power.menu(session)
                launch.assert_not_called()

    def test_explicit_reboot_calls_only_system_reboot(self):
        with tempfile.TemporaryDirectory() as d:
            session=Path(d)/"prefs"
            session.touch()
            with patch.object(power,"choose",side_effect=["Redémarrer","Confirmer : Redémarrer"]) as select,patch.object(power.subprocess,"run") as launch:
                power.menu(session)
            self.assertEqual(select.call_args.args[2][0],"Annuler")
            launch.assert_called_once_with(["systemctl","reboot"],check=True)

    def test_session_loss_blocks_action_and_button_is_present(self):
        config=json.loads((power.ROOT/"haut.json").read_text())
        self.assertIn("custom/alimentation",config["modules-right"])
        with tempfile.TemporaryDirectory() as d,patch.object(power,"choose",return_value="Verrouiller"),patch.object(power.subprocess,"run") as launch:
            power.menu(Path(d)/"gone")
            launch.assert_not_called()
