"""بارگذاری فونت وزیرمتن (همراه برنامه، مجوز OFL) و اعمال آن به کل رابط."""
from __future__ import annotations

import ctypes
import ctypes.util
import glob
import os
import sys

FAMILY = "Vazirmatn"


def font_dir() -> str:
    base = getattr(sys, "_MEIPASS", None)
    cands = []
    if base:
        cands.append(os.path.join(base, "pargar", "fonts"))
    cands.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts"))
    for c in cands:
        if os.path.isdir(c):
            return c
    return cands[-1]


def _files() -> list[str]:
    return sorted(glob.glob(os.path.join(font_dir(), "*.ttf")))


def register_before_gtk() -> None:
    """پیش از ساخته شدن پنجره صدا زده شود."""
    files = _files()
    if not files:
        return
    if os.name == "nt":
        try:
            gdi = ctypes.windll.gdi32
            for f in files:
                gdi.AddFontResourceExW(f, 0x10, 0)  # FR_PRIVATE
        except Exception:
            pass
    else:
        try:
            name = ctypes.util.find_library("fontconfig") or (
                "libfontconfig.1.dylib" if sys.platform == "darwin" else "libfontconfig.so.1")
            fc = ctypes.CDLL(name)
            fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            for f in files:
                fc.FcConfigAppFontAddFile(None, f.encode())
        except Exception:
            pass


def register_with_pango() -> None:
    """راه دوم برای Pango 1.56 به بعد (مک و ویندوز)."""
    try:
        import gi
        gi.require_version("PangoCairo", "1.0")
        from gi.repository import PangoCairo
        fm = PangoCairo.FontMap.get_default()
        if hasattr(fm, "add_font_file"):
            for f in _files():
                try:
                    fm.add_font_file(f)
                except Exception:
                    pass
    except Exception:
        pass


CSS = f"""
window, dialog, popover, label, entry, text, button, spinbutton, row, tooltip {{
  font-family: "{FAMILY}", sans-serif;
}}
.numeric {{ font-feature-settings: "tnum"; }}
.pnl-cell {{ padding: 6px 10px; border-radius: 6px; font-feature-settings: "tnum"; }}
.pnl-head {{ padding: 6px 10px; font-weight: 600; opacity: 0.75; }}
.pnl-spot {{ font-weight: 700; }}
.pnl-p3 {{ background: alpha(#26a269, 0.55); }}
.pnl-p2 {{ background: alpha(#26a269, 0.35); }}
.pnl-p1 {{ background: alpha(#26a269, 0.16); }}
.pnl-z  {{ background: alpha(currentColor, 0.05); }}
.pnl-n1 {{ background: alpha(#e01b24, 0.14); }}
.pnl-n2 {{ background: alpha(#e01b24, 0.32); }}
.pnl-n3 {{ background: alpha(#e01b24, 0.52); }}
"""


def apply_css() -> None:
    from gi.repository import Gdk, Gtk
    prov = Gtk.CssProvider()
    try:
        prov.load_from_string(CSS)
    except AttributeError:
        prov.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
