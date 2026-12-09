"""One glass material for the bars, settings and quick panels."""
import re

import contraste
import hiver

DOCK="window#waybar.apple-dock-auto .modules-center"
TOP="window#waybar.apple-menu > box"
PANEL="window#glass-settings.background, window#glass-settings"
QUICK="window#apple-quick.background, window#apple-quick"
FLOORS={"dock":.24, "top":.41, "panel":.48, "quick":.48}

def clear(prefs):
    return prefs["nettete"] >= 55

def twinkle(material,first,second):
    if not first or not second:
        return material
    image=re.search(r"background-image:\s*([^;]+);", material)[1]
    alternate=image.replace(f'url("{first}")',f'url("{second}")',1)
    return material+f"""
@keyframes apple-glass-noel-twinkle {{
  0% {{ background-image: {image}; }}
  50% {{ background-image: {alternate}; }}
  100% {{ background-image: {image}; }}
}}
{TOP} {{
  animation-name: apple-glass-noel-twinkle;
  animation-duration: 8s;
  animation-timing-function: ease-in-out;
  animation-iteration-count: infinite;
}}
"""

def css(prefs, surface, sample=None, lens=None, *, live=False, decoration=None, alternate=None, frost=False):
    target={"dock":DOCK,"top":TOP,"panel":PANEL,"quick":QUICK}[surface]
    if surface!="top":
        decoration=alternate=None
    frost=hiver.SNOW_CAP if frost and surface in ("dock","quick") else None
    def finish(material):
        if frost:
            return (hiver.dock_deposit(material) if surface=="dock"
                    else hiver.popup_deposit(material,target))
        return twinkle(material,decoration,alternate)
    if live:
        artwork=(f'url("{decoration}"); background-size: 336px 25px; '
                 'background-repeat: repeat-x; background-position: center center') if decoration else "none"
        if frost:
            artwork=(f'url("{frost}"); background-size: 196px 7px; '
                     'background-repeat: repeat-x; background-position: center top')
        radius=min(16,prefs["arrondi"]) if surface=="top" else prefs["arrondi"]
        floor={"dock":.11,"top":.12,"panel":.23,"quick":.23}[surface]
        alpha=floor+(.85-floor)*(1-prefs["transparence"]/100)
        # Keep a thin neutral base solely for legibility + the alpha mask.
        # All optical effects are drawn by HyprGlass behind the GTK pixels.
        material=f"""
{target} {{
  background-image: {artwork}; background-color: rgba(15,16,20,{alpha:.3f});
  border-radius: {radius}px; border-color: rgba(255,255,255,.13);
  box-shadow: none;
}}
"""
        return finish(material)
    width, regions=sample if surface=="dock" and sample else (None,None)
    # The veil strength is progressive; Hyprland blur is an on/off layer
    # rule. Never change the compositor’s global blur radius for this.
    veil=.24*(1-prefs["nettete"]/100)
    floor=1-(1-FLOORS[surface])*(1-veil)
    if regions is not None:
        regions=[(x,1-(1-alpha)*(1-veil)) for x,alpha in regions]
    material=contraste.css(100-prefs["transparence"],width,regions,prefs["reflets"],
                           target=target,floor=floor,lens=lens,decoration=decoration,frost=frost)
    radius=min(16,prefs["arrondi"]) if surface=="top" else prefs["arrondi"]
    light=prefs["reflets"]/100
    if surface in ("dock","panel","quick"): light*=.56
    lines=[f"border-radius: {radius}px;",
           f"border-color: rgba(255,255,255,{.18+.31*light:.3f});",
           f"box-shadow: inset 0 1px rgba(255,255,255,{.75*light:.3f}), "
           f"inset 0 -1px rgba(255,255,255,{.30*light:.3f});"]
    material+=f"\n{target} {{ {' '.join(lines)} }}\n"
    return finish(material)

def top_spacing(prefs):
    gap=prefs["espacement"]
    return f"""
window#waybar.apple-menu #tray,
window#waybar.apple-menu #network,
window#waybar.apple-menu #pulseaudio,
window#waybar.apple-menu #battery,
window#waybar.apple-menu #clock,
window#waybar.apple-menu #custom-reglages {{ padding-left: {4+gap}px; padding-right: {4+gap}px; }}
window#waybar.apple-menu #workspaces button {{ margin-left: {gap//2}px; margin-right: {gap//2}px; }}
"""
