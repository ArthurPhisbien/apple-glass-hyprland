"""Nonblocking, bounded listener for Hyprland's local socket2 notifications."""
import socket

AFFECTS_FULLSCREEN={
    b"fullscreen",b"activewindow",b"activewindowv2",b"workspace",b"workspacev2",
    b"activespecial",b"activespecialv2",b"focusedmon",b"focusedmonv2",
    b"closewindow",b"movewindowv2",b"moveworkspacev2",b"monitorremoved",
}
class Events:
    def __init__(self,endpoint=None):
        self.socket=None
        self.partial=b""
        if endpoint is None:
            return
        conn=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        try:
            conn.settimeout(.08)
            conn.connect(str(endpoint.with_name(".socket2.sock")))
            conn.setblocking(False)
            self.socket=conn
        except OSError:
            conn.close()

    @property
    def online(self):
        return self.socket is not None

    def close(self):
        if self.socket:
            self.socket.close()
        self.socket=None
        self.partial=b""

    def changes_focus(self):
        dirty=False
        if not self.online:
            return dirty
        for _ in range(4):
            try:
                data=self.socket.recv(8192)
            except BlockingIOError:
                break
            except OSError:
                self.close()
                return True
            if not data:
                self.close()
                return True
            *lines,self.partial=(self.partial+data).split(b"\n")
            if len(self.partial)>16384:
                self.partial=b""
                dirty=True
            dirty=dirty or any(line.split(b">>",1)[0] in AFFECTS_FULLSCREEN for line in lines)
        return dirty

def fullscreen_due(events, now, last, visible=False, near=False, snow=False):
    if visible or near or snow:
        # Use the event as a hint only; the queried window is authoritative.
        if (near and not visible) or events.changes_focus():
            return True
        period=2.0 if events.online else (.35 if near else .45)
        return now-last>period
    # Drain idle history so the next reveal doesn't get events from long ago.
    events.changes_focus()
    return False
