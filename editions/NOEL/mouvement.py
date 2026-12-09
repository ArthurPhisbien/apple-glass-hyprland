"""Finite GTK animations for the normal Clear dock, without geometry jitter."""
from math import cos, exp, sin, sqrt

from hiver import DOCK_ACCUMULATION

TARGET = 'window#waybar.apple-dock-auto .modules-center'
REST = 13
TRAVEL = 23
TOTAL = 36

def clamp(x):
    return min(1.,max(0.,x))

def smooth(x):
    x=clamp(x)
    return x*x*(3-2*x)

def spring(t):
    # Unit-mass damped spring, starting from rest. Ease the tiny residual
    # displacement to zero near the end so that there is no final snap.
    damping = .30
    frequency = 12.5
    k = sqrt(1-damping**2)
    a = frequency*k*t
    return exp(-damping*frequency*t)*(cos(a)+damping/k*sin(a))*(1-smooth((t-.8)/.2))

def frames(kind, number, ms, points, delay=0, extra=""):
    name=f"glass-{kind}-{number}"
    body="\n".join(f"  {t}% {{ opacity: {opacity:.3f}; margin-top: {y:.2f}px; margin-bottom: {TOTAL-y:.2f}px; }}"
                   for t,opacity,y in points)
    return f"""
@keyframes {name} {{
{body}
}}
{TARGET} {{
    animation: {name} {ms}ms linear {delay}ms 1 both{extra};
}}
"""

def reveal_points(fraction=None):
    if fraction is None:
        return [(p,smooth(p/19),REST+TRAVEL*spring(p/100)) for p in range(0,101,4)]
    f=smooth(fraction)
    return [(p,1-f*(1-smooth(p/50)),REST+TRAVEL*f*spring(p/100))
            for p in range(0,101,4)]

def reveal_css(number, ms, fraction=None, *, frost=False):
    if not ms: return ""
    return frames("open",number,ms if fraction is None else max(135,round(ms*.58)),
                  reveal_points(fraction),delay=60 if fraction is None else 0,
                  extra=", "+DOCK_ACCUMULATION if frost and fraction is None else "")

def close_ms(open_ms):
    return min(360,max(150,round(open_ms*.67)))

def close_css(number, ms):
    return frames("close",number,ms,
                  [(p,1-smooth(p/100),REST+TRAVEL*smooth(p/100)) for p in range(0,101,5)])

HOVER = """
.apple-dock-auto #taskbar button image {
  -gtk-icon-transform: scale(1);
  transition: -gtk-icon-transform 160ms ease-out;
}
.apple-dock-auto #taskbar button:hover image {
  -gtk-icon-transform: scale(1.16);
}
.apple-dock-auto #taskbar button:active image {
  -gtk-icon-transform: scale(.96);
}
.apple-dock-auto #custom-finder:hover,
.apple-dock-auto #custom-browser:hover,
.apple-dock-auto #custom-terminal:hover,
.apple-dock-auto #custom-apps:hover {
  color: #fff;
  text-shadow: 0 0 5px rgba(255,255,255,.55);
}
"""
