"""One glass material for the bars, settings and quick panels."""
import contraste

DOCK="window#waybar.apple-dock-auto .modules-center"
TOP="window#waybar.apple-menu > box"
PANEL="window#glass-settings.background, window#glass-settings"
QUICK="window#apple-quick.background, window#apple-quick"
FLOORS={"dock":.24, "top":.41, "panel":.48, "quick":.48}

def clear(prefs):
    return prefs["nettete"] >= 55

def css(prefs, surface, sample=None, lens=None, *, live=False):
    target={"dock":DOCK,"top":TOP,"panel":PANEL,"quick":QUICK}[surface]
    if live:
        radius=min(16,prefs["arrondi"]) if surface=="top" else prefs["arrondi"]
        floor={"dock":.11,"top":.12,"panel":.23,"quick":.23}[surface]
        alpha=floor+(.85-floor)*(1-prefs["transparence"]/100)
        # Keep a thin neutral base solely for legibility + the alpha mask.
        # All optical effects are drawn by HyprGlass behind the GTK pixels.
        return f"""
{target} {{
  background-image: none; background-color: rgba(15,16,20,{alpha:.3f});
  border-radius: {radius}px; border-color: rgba(255,255,255,.13);
  box-shadow: none;
}}
"""
    width, regions=sample if surface=="dock" and sample else (None,None)
    # The veil strength is progressive; Hyprland blur is an on/off layer
    # rule. Never change the compositor’s global blur radius for this.
    veil=.24*(1-prefs["nettete"]/100)
    floor=1-(1-FLOORS[surface])*(1-veil)
    if regions is not None:
        regions=[(x,1-(1-alpha)*(1-veil)) for x,alpha in regions]
    material=contraste.css(100-prefs["transparence"],width,regions,prefs["reflets"],
                           target=target,floor=floor,lens=lens)
    radius=min(16,prefs["arrondi"]) if surface=="top" else prefs["arrondi"]
    light=prefs["reflets"]/100
    if surface in ("dock","panel","quick"): light*=.56
    lines=[f"border-radius: {radius}px;",
           f"border-color: rgba(255,255,255,{.18+.31*light:.3f});",
           f"box-shadow: inset 0 1px rgba(255,255,255,{.75*light:.3f}), "
           f"inset 0 -1px rgba(255,255,255,{.30*light:.3f});"]
    return material+f"\n{target} {{ {' '.join(lines)} }}\n"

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
