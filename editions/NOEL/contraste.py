"""One local, in-memory reading of a low screen strip per reveal."""
import re
import shutil
import subprocess

SPACE=b" \t\r\n\v\f"

def ppm(data,*,max_height=192):
    pos=0
    tokens=[]
    while len(tokens)<4:
        while pos<len(data) and data[pos] in SPACE: pos+=1
        if pos<len(data) and data[pos]==35:
            pos=data.find(b"\n",pos)+1
            if pos<=0: raise ValueError("Invalid PPM comment")
            continue
        end=pos
        while end<len(data) and data[end] not in SPACE: end+=1
        if end==pos or end>=len(data): raise ValueError("Invalid PPM header")
        tokens.append(data[pos:end])
        pos=end
    if tokens[0]!=b"P6" or tokens[3]!=b"255": raise ValueError("Unsupported PPM format")
    w,h=map(int,tokens[1:3])
    pos+=2 if data[pos:pos+2]==b"\r\n" else 1
    if not (32<=w<=16384 and 4<=h<=max_height and len(data)-pos==3*w*h):
        raise ValueError("Unexpected capture dimensions")
    return w,h,memoryview(data)[pos:]

def stops(w,h,pixels):
    count=min(160,max(4,round(w/14)))
    out=[]
    for i in range(count):
        x0=i*w//count; x1=(i+1)*w//count
        values=[]
        for y in range(1,h-1,4):
            for x in range(x0,x1,2):
                at=3*(y*w+x)
                r,g,b=pixels[at:at+3]
                values.append((54*r+183*g+19*b)/256)
        values.sort()
        luma=values[int((len(values)-1)*.70)]
        t=max(0.,min(1.,(luma-79)/153))
        out.append((100*(x0+x1)/2/w,.035+.575*t*t*(3-2*t)))
    return [(0.,out[0][1]),*out,(100.,out[-1][1])]

# Reflets nets sur la lèvre, diffuse sur la face. Aucun reflet sur le bureau.
RIM = (
    "radial-gradient(ellipse at 10% 0%,rgba(255,255,255,.32),rgba(255,255,255,.05) 42%,transparent 72%)",
    "radial-gradient(ellipse at 91% 100%,rgba(255,255,255,.21),transparent 66%)",
    "linear-gradient(180deg,rgba(255,255,255,.31),rgba(255,255,255,.06) 8%,transparent 30%,transparent 67%,rgba(12,13,16,.21) 96%,rgba(255,255,255,.18))",
)

LENS_RIM = (
    "radial-gradient(ellipse at 9% 0%,rgba(255,255,255,.10),transparent 59%)",
    "radial-gradient(ellipse at 90% 100%,rgba(255,255,255,.08),transparent 60%)",
    "linear-gradient(180deg,rgba(255,255,255,.10),transparent 14%,transparent 80%,rgba(12,13,16,.14) 97%,rgba(255,255,255,.09))",
)

def css(level, width=None, regions=None, reflets=65, *,
        target="window#waybar.apple-dock-auto .modules-center", floor=.24, lens=None, decoration=None, frost=None):
    mist = .90 * (level / 100)**1.08
    if regions is None:
        alpha = 1 - (1-floor) * (1-mist)
        tint = f"linear-gradient(rgba(18,19,23,{alpha:.3f}),rgba(18,19,23,{alpha:.3f}))"
    else:
        def with_mist(alpha):
            return 1 - (1 - alpha) * (1 - mist)
        stops_css = ", ".join(f"rgba(18,19,23,{with_mist(alpha):.3f}) {pct:.3f}%"
                             for pct, alpha in regions)
        tint = f"linear-gradient(90deg,{stops_css})"
    ratio=reflets/65
    is_panel="#glass-settings" in target or "#apple-quick" in target
    reflections=tuple(re.sub(r"rgba\(([^,]+,[^,]+,[^,]+),([.\d]+)\)",
                         lambda x: f"rgba({x[1]},{min(1.,float(x[2])*ratio):.3f})", layer)
                      for layer in (LENS_RIM if is_panel or target=="window#waybar.apple-dock-auto .modules-center" else RIM))
    layers=[*reflections,tint]
    sizes=["100% 100%"]*3+[f"{width}px 100%" if regions is not None else "100% 100%"]
    if lens:
        image_width,uri=lens
        if is_panel:
            layers.insert(3,f'url("{uri}")')
            sizes.insert(3,"100% 100%")
        else:
            layers.append(f'url("{uri}")')
            sizes.append(f"{image_width}px 100%")
    positions=["center center"]*len(layers)
    repeats=["no-repeat"]*len(layers)
    if decoration:
        layers.insert(0,f'url("{decoration}")')
        sizes.insert(0,"336px 25px")
        positions.insert(0,"center center")
        repeats.insert(0,"repeat-x")
    if frost:
        layers.insert(0,f'url("{frost}")')
        sizes.insert(0,"196px 7px")
        positions.insert(0,"center top")
        repeats.insert(0,"repeat-x")
    images=",\n    ".join(layers)
    position=", ".join(positions)
    repeat=", ".join(repeats)
    return (
        f"\n{target} {{"
        f"\n  background-image: {images};"
        f"\n  background-size: {', '.join(sizes)};"
        f"\n  background-position: {position};"
        f"\n  background-repeat: {repeat};\n}}\n"
    )

def sample(x,y,width,height,*,keep_pixels=False):
    exe=shutil.which("grim")
    if not exe: return None
    geometry=f"{int(x)},{int(y)} {int(width)}x{int(height)}"
    try:
        job=subprocess.run([exe,"-s","1","-g",geometry,"-t","ppm","-"],
                           stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           stdout=subprocess.PIPE,timeout=.28,check=True)
        w,h,p=ppm(job.stdout)
        if w!=width or h!=height: return None
        areas=stops(w,h,p)
        return (w,areas,h,p) if keep_pixels else (w,areas)
    except (OSError,ValueError,subprocess.SubprocessError):
        return None
