# -*- mode: python ; coding: utf-8 -*-
# Windows build. Run from the repo root:
#   pyinstaller --noconfirm --clean packaging/windows/nerdstalker.spec
import os

from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
PKG = os.path.join(ROOT, "src", "nerdstalker")

a = Analysis(
    [os.path.join(SPECPATH, "launcher.py")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=[],
    datas=[
        (os.path.join(PKG, "templates"), "nerdstalker/templates"),
        (os.path.join(PKG, "assets"), "nerdstalker/assets"),
    ],
    hiddenimports=collect_submodules("webview") + collect_submodules("clr_loader") + ["clr"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PyQt5", "PyQt6", "PySide2", "PySide6", "qtpy", "gi", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="nerdstalker",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(PKG, "assets", "icon.ico"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="nerdstalker",
)
