"""Optional session-owned HyprGlass integration. No installation or downloads."""
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import fenetres

LAYERS=("apple-dock-auto","apple-menu","apple-glass-settings","apple-glass-quick")

def status():
    try:
        row=json.loads(fenetres.ctl("-j","hyprglass","status"))
        return row if isinstance(row,dict) and row.get("schema")==1 else None
    except (OSError,ValueError,subprocess.SubprocessError):
        return None

def version_ok(row):
    return bool(row and row.get("versionCheck")=="match")

def layers_ok(row):
    if not version_ok(row) or row.get("shaders") not in ("ready","pending"):
        return False
    feature=row.get("features",{}).get("layers",{})
    return feature.get("active") is True and feature.get("reason") is None

def config(prefs, initial=False):
    ref=prefs["reflets"]/100
    clear=prefs["nettete"]/100
    code=['local hg = assert(hl.plugin.hyprglass, "HyprGlass absent")']
    if initial:
        code.append('hg.config({enabled=false, layers={enabled=true, live_resample=true, live_resample_fps=60, force_live_resample=false}})')
    code.append(f'''
hg.preset("apple_glass_live", {{
  inherits = "clear",
  xray = false,
  blur_strength = {(.02+1.35*(1-clear)**1.35):.3f},
  blur_iterations = 1,
  refraction_strength = {(1.05*ref):.3f},
  edge_height = {(37*ref):.3f},
  edge_thickness_px = 18,
  lens_distortion = {(.12*ref):.3f},
  fresnel_strength = {(.035*ref):.3f},
  fresnel_tint = 1,
  fresnel_reflection = {(.32*ref):.3f},
  specular_strength = 0,
  chromatic_aberration = {(.09*ref):.3f},
  glass_opacity = .93,
  saturation = 1,
  dark = {{adaptive_dim=.33}},
  light = {{adaptive_dim=.33}}
}})
''')
    if initial:
        for name in LAYERS:
            code.append(f'hg.layer("{name}", {{preset="apple_glass_live", mask_mode="contour", mask_threshold=.065, mask_feather=.035, live_resample=true}})')
    return "\n".join(code)

class LiveGlass:
    def __init__(self):
        self.last=None
    def tune(self,prefs):
        mark=(prefs["reflets"],prefs["nettete"])
        if self.last!=mark:
            fenetres.apply_lua(config(prefs,initial=self.last is None))
            self.last=mark
    def check(self):
        if not layers_ok(status()):
            raise RuntimeError("HyprGlass ne confirme pas le rendu des surfaces. Arrêt de l’essai GPU.")

@contextmanager
def session(module):
    p=Path(module).expanduser().resolve(strict=True)
    if not p.is_file() or p.suffix!=".so":
        raise ValueError("--hyprglass attend le chemin du module .so compatible")
    plugins=fenetres.ctl("plugin","list")
    if status() is not None or "hyprglass" in plugins.lower():
        raise RuntimeError("HyprGlass est déjà chargé ; ce profil n’écrase pas une configuration existante.")
    attempted=False
    try:
        attempted=True
        answer=fenetres.ctl("plugin","load",str(p))
        lowered=answer.casefold()
        if any(marker in lowered for marker in ("could not be loaded","cannot open shared object","undefined symbol","failed to load")):
            raise RuntimeError(f"Chargement HyprGlass refusé : {answer}")
        row=status()
        if not version_ok(row):
            explanation=""
            if row is not None:
                explanation=f" Diagnostic HyprGlass : {row.get('versionCheck','inconnu')}."
            else:
                try:
                    detail=fenetres.ctl("hyprglass","status")
                    if detail and "unknown request" not in detail.casefold():
                        explanation=f" {detail[:240]}"
                except (OSError,ValueError,subprocess.SubprocessError):
                    pass
            raise RuntimeError("HyprGlass ne confirme pas la compatibilité avec cette session."+explanation)
        yield LiveGlass()
    finally:
        if attempted:
            try: fenetres.ctl("plugin","unload",str(p))
            except (OSError,RuntimeError,subprocess.SubprocessError) as exc:
                print(f"HyprGlass : déchargement non confirmé ({exc})",flush=True)
