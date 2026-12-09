import json
from unittest import TestCase
from unittest.mock import Mock,call
import rapide
from reseaux import Entry,wifi_entries,bluetooth_entries,listing

class NetworkListsTests(TestCase):
    def test_wifi_prioritizes_active_ap_and_handles_escaped_names(self):
        rows=wifi_entries(
            r"*:+Maison\:5G:AA\:BB\:CC\:00\:00\:01:47:WPA2" "\n"
            r":+Maison\:5G:AA\:BB\:CC\:00\:00\:02:100:WPA2" "\n"
            r":Invités:AA\:BB\:CC\:00\:00\:03:88:--" "\n"
            r":malformed:not-a-mac:20:--"
        )
        self.assertEqual([(x.name,x.hint,x.connected) for x in rows],
                         [("+Maison:5G","Connecté · 47 %",True),("Invités","Ouvert · 88 %",False)])

    def test_opening_wifi_list_does_not_change_connection_or_scan(self):
        run=Mock(side_effect=["enabled",""])
        listing(run,"wifi")
        self.assertEqual(run.call_args_list[0],call("nmcli","radio","wifi"))
        self.assertEqual(run.call_args_list[1].args[-2:],("--rescan","no"))
        run=Mock(side_effect=["enabled",""])
        listing(run,"wifi",("refresh",))
        self.assertEqual(run.call_args_list[1].args[-2:],("--rescan","yes"))

    def test_bt_connected_devices_and_safe_names(self):
        rows=bluetooth_entries("Device 11:22:33:44:55:66 P\u202eixel\nDevice 11:22:33:44:55:77 Clavier",
                               "Device 11:22:33:44:55:66 Pixel")
        self.assertEqual([(x.name,x.connected) for x in rows],[("Pixel",True),("Clavier",False)])

    def test_only_selected_valid_device_is_disconnected(self):
        run=Mock(side_effect=["","",""])
        listing(run,"bluetooth",("select",Entry("Test","11:22:33:44:55:66","Connecté",True)))
        run.assert_has_calls([call("bluetoothctl","--timeout","10","disconnect","11:22:33:44:55:66",timeout=12),
                              call("bluetoothctl","devices","Paired"),
                              call("bluetoothctl","devices","Connected")])
        run=Mock(return_value="")
        listing(run,"bluetooth",("select",Entry("Test","--bogus","Connecté",True)))
        self.assertEqual(run.call_count,2)

    def test_wifi_password_fallback_message_only_after_failed_activation(self):
        run=Mock(side_effect=[None,"enabled",""])
        status,_=listing(run,"wifi",("select",Entry("Test","11:22:33:44:55:66","Protégé",False)))
        self.assertIn("Autres options",status)
        self.assertEqual(run.call_args_list[0].args[-1],"11:22:33:44:55:66")

    def test_config_uses_same_popover_for_detail_links(self):
        cfg=json.loads((rapide.ROOT/"haut.json").read_text())
        self.assertIn("/rapide.py",cfg["network"]["on-click-right"])
        self.assertTrue(cfg["network"]["on-click-right"].endswith("wifi-list"))
        self.assertTrue(cfg["bluetooth"]["on-click-right"].endswith("bluetooth-list"))

    def test_details_are_built_inside_the_existing_panel(self):
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        from test_reglages import Library

        log=[]
        class MainLoop:
            def __call__(self,*args):
                # Render in a deterministic mock event loop.
                callback=next(args[1] for name,args in log if name=="g_timeout_add")
                callback(None)
        class Driver(Library):
            def __getattr__(self,name):
                return MainLoop() if name=="gtk_main" else super().__getattr__(name)
        from concurrent.futures import Future
        def completed(*args):
            job=Future()
            job.set_result(("Choisir un réseau",[Entry("Maison","11:22:33:44:55:66","Connecté",True)]))
            return job
        with tempfile.TemporaryDirectory() as t, patch.object(rapide.C,"CDLL",side_effect=lambda _:Driver(log)), patch("rapide.ThreadPoolExecutor") as executor:
            executor.return_value.submit.side_effect=completed
            session=Path(t)/"reglages.json"
            session.touch()
            rapide.popup(session,Path(t)/"rapide.json",("wifi-list","token"))
        self.assertEqual(sum(name=="gtk_window_new" for name,_ in log),1)
        self.assertIn(("gtk_label_new",(b"Maison",)),log)
        self.assertIn(("gtk_scrolled_window_set_max_content_height",(1,228)),log)
