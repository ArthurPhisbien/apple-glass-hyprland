import ctypes as C
import socket
import unittest
from unittest.mock import Mock
import evenements
import noel

class PerformanceTests(unittest.TestCase):
    def test_fragmented_fullscreen_event_and_disconnect(self):
        reader,writer=socket.socketpair()
        try:
            reader.setblocking(False)
            events=evenements.Events()
            events.socket=reader
            writer.sendall(b"openlayer>>dock\nfull")
            self.assertFalse(events.changes_focus())
            writer.sendall(b"screen>>1\n")
            self.assertTrue(evenements.fullscreen_due(events,.1,0.,snow=True))
            self.assertFalse(evenements.fullscreen_due(events,.2,.1,snow=True))
            writer.close()
            self.assertTrue(evenements.fullscreen_due(events,.3,.1,snow=True))
            self.assertFalse(events.online)
            self.assertTrue(evenements.fullscreen_due(events,.8,.3,snow=True))
        finally:
            reader.close()
            writer.close()

    def test_idle_ipc_frequency_and_immediate_reveal(self):
        event=Mock(online=True)
        event.changes_focus.return_value=False
        last=0.
        count=0
        for i in range(1,201):
            now=i/10
            if evenements.fullscreen_due(event,now,last,snow=True):
                count+=1
                last=now
        self.assertLessEqual(count,10)
        self.assertTrue(evenements.fullscreen_due(event,20.01,20.,near=True))

    def test_batch_does_not_invalidate_whole_screen_on_wrap(self):
        rects=noel.flake_damage(((4,95),(3839,96)))
        self.assertEqual(len(rects),2)
        self.assertTrue(all(w<=10 for _,_,w,_ in rects))
        self.assertEqual(len(noel.flake_damage(((100.2,57.4),(100.4,60.9)))),1)

    def test_one_gtk_redraw_for_a_full_frame_with_real_cairo(self):
        cairo=C.CDLL("libcairo.so.2")
        count_rect=noel.native(cairo,"cairo_region_num_rectangles",(C.c_void_p,),C.c_int)
        emitted=[]
        render=lambda _,region: emitted.append(count_rect(region))
        batch=noel.Damage(cairo,render)
        snow=noel.Snow(3840,2160)
        points=list(snow.step(.05))
        rects=[rect for item in points for rect in noel.flake_damage(item)]
        batch.flush(None,rects)
        self.assertEqual(len(points),54)
        self.assertGreater(emitted[0],0)
        self.assertEqual(len(emitted),1)
        batch.flush(None,[])
        self.assertEqual(len(emitted),1)
