"""A running settings panel must not be a dock reveal trigger."""
import fcntl
import pathlib
import signal
import tempfile
import unittest
from unittest.mock import patch
import profil

class DockTests(unittest.TestCase):
    def test_open_panel_alone_does_not_open_dock(self):
        screen=dict(name="DP-1",focused=True,x=0,y=0,width=1920,height=1080)
        callbacks={}
        sent=[]
        clock=100.
        lock=None
        class Process:
            def __init__(self,args,**kw):
                nonlocal lock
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
                profil.preview(None,[screen],"test",False,None,0,False)
        finally:
            if lock: lock.close()
        self.assertEqual([sig for _,sig in sent],[signal.SIGUSR1,signal.SIGUSR2])
        self.assertGreater(sent[0][0],102.2)

if __name__=="__main__":
    unittest.main()
