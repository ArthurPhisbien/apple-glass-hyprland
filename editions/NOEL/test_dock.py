"""A running settings panel must not be a dock reveal trigger."""
import fcntl
import json
import pathlib
import signal
import tempfile
import unittest
from unittest.mock import patch
import profil
import contraste

class DockTests(unittest.TestCase):
    def test_open_panel_alone_does_not_open_dock(self):
        screen=dict(name="DP-1",focused=True,x=0,y=0,width=1920,height=1080)
        callbacks={}
        sent=[]
        top_heights=[]
        clock=100.
        lock=None
        class Process:
            def __init__(self,args,**kw):
                nonlocal lock
                if args[-1].endswith('/haut.css'):
                    top_heights.append(json.loads(pathlib.Path(args[2]).read_text())["height"])
                    self_css=pathlib.Path(args[-1]).read_text()
                    assert "guirlande-neon.svg" in self_css
                    assert "padding-bottom: 17px" not in self_css
                if args[-1].endswith('/dock.css'):
                    session=pathlib.Path(kw["env"]["APPLE_GLASS_SESSION"])
                    lock=(session.parent/"reglages.lock").open("a")
                    fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
            def poll(self): return None
            def terminate(self): pass
            def wait(self,**kw): pass
            def send_signal(self,sig): sent.append((clock,sig))
        def sleep(seconds):
            nonlocal clock
            clock+=seconds
        def ipc(path,cmd):
            if cmd=='monitors': return [screen]
            if cmd=='activewindow': return {"fullscreen":0}
            if clock>103.2: callbacks[signal.SIGINT](signal.SIGINT,None)
            return {"x":960,"y":1079 if 102.2<clock<102.45 else 470}
        try:
            with tempfile.TemporaryDirectory() as t, patch.dict(profil.os.environ,{"XDG_STATE_HOME":t}), patch.object(profil,'original_waybar',return_value=[]), patch.object(profil.signal,'signal',side_effect=lambda n,f: callbacks.update({n:f})),patch.object(profil,'ipc',side_effect=ipc),patch.object(profil.subprocess,'Popen',side_effect=Process),patch.object(profil.fenetres,'start',return_value=None),patch.object(profil.fenetres,'dock_effect'),patch.object(profil.fenetres,'tiled_edges'),patch.object(profil.time,'sleep',side_effect=sleep),patch.object(profil.time,'monotonic',side_effect=lambda:clock):
                profil.preview(None,[screen],"test",False,None,0,False,holiday=True,snow=False)
        finally:
            if lock: lock.close()
        self.assertEqual([sig for _,sig in sent],[signal.SIGUSR1,signal.SIGUSR2])
        self.assertGreater(sent[0][0],102.2)
        self.assertEqual(top_heights,[32])


    def test_workspace_switch_keeps_dock_open_without_screen_capture(self):
        clock=200.
        callbacks={}
        signals=[]
        opens=[]
        screen=dict(name="DP-1",focused=True,x=0,y=0,width=1920,height=1080)
        seen=set()
        class Process:
            def __init__(self,args,**kw):
                self.css=pathlib.Path(args[-1])
                assert "pass_fds" not in kw
            def poll(self): return None
            def terminate(self): pass
            def wait(self,**kw): pass
            def send_signal(self,sig):
                signals.append(sig)
                if sig==signal.SIGUSR1: opens.append(self.css)
        def sleep(seconds):
            nonlocal clock
            clock+=seconds
        def ipc(path,cmd):
            workspace=1 if clock<202.12 else 2
            seen.add(workspace)
            if cmd=="monitors": return [dict(screen,activeWorkspace={"id":workspace})]
            if cmd=="activewindow": return {"workspace":{"id":workspace},"fullscreen":0}
            if opens and workspace==2:
                css=opens[-1].read_text()
                self.assertIn("linear-gradient",css)
                self.assertIn("neige-deposee.svg",css)
                self.assertNotIn("/proc/",css)
                self.assertEqual(signals,[signal.SIGUSR1])
            if clock>203: callbacks[signal.SIGINT](signal.SIGINT,None)
            return {"x":960,"y":1079}
        with tempfile.TemporaryDirectory() as t, patch.dict(profil.os.environ,{"XDG_STATE_HOME":t}), patch.object(profil,'original_waybar',return_value=[]), patch.object(profil.signal,'signal',side_effect=lambda n,f: callbacks.update({n:f})),patch.object(profil,'ipc',side_effect=ipc),patch.object(profil.shutil,'which',return_value="/mock/grim"),patch.object(contraste,'sample',side_effect=AssertionError("Dock must never capture")),patch.object(profil.subprocess,'Popen',side_effect=Process),patch.object(profil.fenetres,'start',return_value=None),patch.object(profil.fenetres,'dock_effect'),patch.object(profil.fenetres,'tiled_edges'),patch.object(profil.time,'sleep',side_effect=sleep),patch.object(profil.time,'monotonic',side_effect=lambda:clock):
            # Keep decorative snow enabled without starting the real GTK child.
            class Holiday:
                def poll(self): return None
                def terminate(self): pass
                def wait(self,**kw): pass
            with patch.object(profil.subprocess,'Popen',side_effect=lambda args,**kw: Holiday() if args[1].endswith("noel.py") else Process(args,**kw)):
                profil.preview(None,[screen],"test",True,None,0,False,holiday=True)
        self.assertEqual(seen,{1,2})
        self.assertEqual(signals,[signal.SIGUSR1])

if __name__=="__main__":
    unittest.main()
