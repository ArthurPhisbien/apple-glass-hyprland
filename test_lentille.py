"""Refraction bends the pixels near the rim, without painting the face."""
import os
import struct
import unittest
import zlib
import lentille

def rgba(blob):
    w,h=struct.unpack_from(">II",blob,16)
    n=struct.unpack_from(">I",blob,33)[0]
    return w,h,zlib.decompress(blob[41:41+n])

class LensTests(unittest.TestCase):
    def test_refraction_bends_a_line_and_leaves_middle_free(self):
        w,h=1920,59
        row=b"\0\0\0"*960+b"\xff\xff\xff"+b"\0\0\0"*959
        n,png=lentille.refract(w,h,row*h,.85)
        x,height,data=rgba(png)
        self.assertEqual((x,height),(n,h))
        stride=4*n+1
        self.assertEqual(sum(data[(h//2)*stride:(h//2+1)*stride]),0)
        def line(y):
            scan=data[y*stride+1:(y+1)*stride]
            return scan[::4].index(255)
        self.assertLess(line(8),n//2)
        self.assertGreater(line(h-9),n//2)

    @unittest.skipUnless(hasattr(os,"memfd_create"),"requires Linux memfd")
    def test_second_frame_does_not_replace_first_buffer(self):
        w,h=1920,59
        f=lentille.MemoryLens()
        try:
            n,uri1=f.put(w,h,b"\xaa"*3*w*h,.7)
            _,uri2=f.put(w,h,b"\x80"*3*w*h,.7)
            self.assertNotEqual(uri1,uri2)
            self.assertEqual(n,1024)
            self.assertEqual(os.pread(f.fds[0],8,0),b"\x89PNG\r\n\x1a\n")
        finally:
            f.close()

if __name__=="__main__":
    unittest.main()
