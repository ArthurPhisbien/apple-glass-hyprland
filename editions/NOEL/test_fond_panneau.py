import os
import unittest
from unittest.mock import patch
import fond_panneau as f
import lentille as l
from test_lentille import rgba

class SettingsLensTests(unittest.TestCase):
    def test_select_only_own_settings_geometry(self):
        shape={"namespace":"apple-glass-settings","pid":88,"x":-356,"y":44,"w":350,"h":368}
        layers={"DP-1":{"levels":{"2":[dict(shape,namespace="apple-menu"),dict(shape,pid=44),shape]}}}
        self.assertEqual(f.layer_rect(layers,88),(-356,44,350,368))
        self.assertIsNone(f.layer_rect(layers,99))

    def test_transparent_center_and_curved_edges(self):
        w,h=350,360
        row=b"\0\0\0"*175+b"\xff\xff\xff"+b"\0\0\0"*174
        _,blob=l.refract_panel(w,h,row*h,.85)
        x,height,data=rgba(blob)
        stride=4*w+1
        self.assertEqual((x,height),(w,h))
        self.assertEqual(data[(h//2)*stride+w//2*4+4],0)
        def line(y):
            return data[y*stride+1:(y+1)*stride][::4].index(255)
        self.assertLess(line(8),w//2)
        self.assertGreater(line(h-9),w//2)

if __name__=="__main__":
    unittest.main()
