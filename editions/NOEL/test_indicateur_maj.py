from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import indicateur_maj as badge
import mise_a_jour as maj

class StatusTests(TestCase):
    def test_idle_running_ready_pause_and_preview(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            state=base/"suivi-noel"
            state.mkdir()
            root=base/"NOEL-Suivi"
            self.assertEqual(badge.flag(state,root),"preview-start")
            self.assertEqual(badge.flag(state,base/"un-zip"),"preview")
            (state/"commit").write_text("1"*40)
            self.assertEqual(badge.flag(state,root),"idle")
            with maj.locked(state):
                self.assertEqual(badge.flag(state,root),"checking")
                maj.set_phase(state,"preparing")
                self.assertEqual(badge.flag(state,root),"preparing")
            version="b"*40
            cached=state/version
            cached.mkdir()
            (cached/"essayer.sh").touch()
            (state/"version").write_text(version)
            self.assertEqual(badge.flag(state,root),"ready")
            self.assertEqual(badge.flag(state,cached),"idle")
            (state/"pause").touch()
            self.assertEqual(badge.flag(state,cached),"paused")

    def test_ready_click_never_logs_out_or_downloads_again(self):
        with tempfile.TemporaryDirectory() as d:
            session=Path(d)/"prefs"
            session.touch()
            with patch.object(badge,"flag",return_value="ready"),patch.object(badge.maj,"check") as check,patch.object(badge.shutil,"which",return_value=True),patch.object(badge.subprocess,"run") as call:
                badge.clicked(session)
            check.assert_not_called()
            self.assertEqual(call.call_args.args[0][0],"notify-send")
