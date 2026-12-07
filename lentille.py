"""Small refracted backdrop for the dock. Pixels stay in anonymous RAM."""
import math
import os
import struct
import zlib

def chunk(tag, data):
    return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))

def png(width,height,scanlines):
    header=struct.pack(">IIBBBBB",width,height,8,6,0,0,0)
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",header)
            +chunk(b"IDAT",zlib.compress(scanlines,1))+chunk(b"IEND",b""))

def refract(width,height,pixels,strength):
    """Warp near the two long rims; keep the central face transparent."""
    assert width>=64 and height>=32 and 0<strength<=1
    n=min(1024,width-30)
    left=(width-n)//2
    ramp=32
    sides=bytes(min(255,round(255*min(i,n-1-i)/ramp)) for i in range(n))
    seq=bytearray((4*n+1)*height)
    empty=bytes(4*n)
    for y in range(height):
        upper=y < height/2
        distance=y if upper else height-1-y
        width_edge=height*.31
        if distance>=width_edge:
            row=empty
        else:
            t=distance/width_edge
            weight=(1-t)**1.35
            # A normal that rotates as the face meets the rim. The curved
            # x offset bends vertical lines rather than merely brightening them.
            tangent=math.sin(math.pi*t*.97)**1.25
            dx=round((1 if upper else -1)*14*strength*tangent*(1-.38*t))
            dy=round((1 if upper else -1)*12*strength*weight)
            yy=max(0,min(height-1,y+dy))
            start=3*(yy*width+left+dx)
            rgb=bytes(pixels[start:start+3*n])
            row=bytearray(4*n)
            row[0::4]=rgb[0::3]
            row[1::4]=rgb[1::3]
            row[2::4]=rgb[2::3]
            alpha=min(.92,1.3*strength)*(1-t**1.4)*min(1.,.55+distance*.23)
            row[3::4]=sides.translate(bytes(round(i*alpha) for i in range(256)))
        offset=y*(4*n+1)+1
        seq[offset:offset+4*n]=row
    return n,png(n,height,seq)

class MemoryLens:
    def __init__(self):
        self.fds=[]
        self.index=0
        try:
            for _ in range(2):
                self.fds.append(os.memfd_create("apple-glass-optics",os.MFD_CLOEXEC))
            # Make sure GIO in Waybar can address an inherited descriptor.
            if not all(os.path.exists(f"/proc/self/fd/{fd}") for fd in self.fds):
                raise OSError("descripteurs RAM non accessibles")
        except (OSError,AttributeError):
            self.close()
            raise

    def put(self, width, height, pixels, strength):
        n,image=refract(width,height,pixels,strength)
        fd=self.fds[self.index]
        self.index=(self.index+1)%len(self.fds)
        pos=0
        while pos<len(image):
            sent=os.pwrite(fd,image[pos:],pos)
            if sent<=0: raise OSError("écriture de la lentille interrompue")
            pos+=sent
        os.ftruncate(fd,len(image))
        return n,f"file:///proc/self/fd/{fd}"

    def close(self):
        for fd in self.fds: os.close(fd)
        self.fds.clear()
