# -*- mode: python -*-
# ساخت نسخهٔ ویندوز با PyInstaller (در محیط MSYS2 UCRT64)
import os
import sys

root = os.path.abspath(os.path.join(SPECPATH, ".."))
sys.path.insert(0, root)

a = Analysis(
    [os.path.join(root, "pargar_launcher.py")],
    pathex=[root],
    hiddenimports=["pargar.main", "pargar.ui.window", "pargar.ui.fonts"],
    datas=[(os.path.join(root, "pargar", "fonts"), os.path.join("pargar", "fonts"))],
    hooksconfig={
        "gi": {
            "module-versions": {"Gtk": "4.0", "Gdk": "4.0", "Gsk": "4.0", "Adw": "1"},
            "icons": ["Adwaita", "hicolor"],
            "themes": ["Adwaita"],
            "languages": ["fa", "en_US"],
        },
    },
    excludes=["tkinter"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Pargar",
    icon=os.path.join(root, "data", "pargar.png" if sys.platform == "darwin" else "pargar.ico"),
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Pargar")

if sys.platform == "darwin":
    from pargar import __version__
    app = BUNDLE(
        coll,
        name="Pargar.app",
        icon=os.path.join(root, "data", "pargar.png"),
        bundle_identifier="io.github.Arian_Rostaei.Pargar",
        info_plist={
            "CFBundleDisplayName": "Pargar",
            "CFBundleShortVersionString": __version__,
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "13.0",
        },
    )
