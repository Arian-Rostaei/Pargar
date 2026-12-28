# -*- mode: python -*-
# ساخت نسخهٔ ویندوز با PyInstaller (در محیط MSYS2 UCRT64)
import os

root = os.path.abspath(os.path.join(SPECPATH, ".."))

a = Analysis(
    [os.path.join(root, "pargar_launcher.py")],
    pathex=[root],
    hiddenimports=["pargar.main", "pargar.ui.window"],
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
    icon=os.path.join(root, "data", "pargar.ico"),
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Pargar")
