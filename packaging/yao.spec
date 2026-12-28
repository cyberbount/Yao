# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for Yao Desktop GUI (Windows / Desktop builds)."""

from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent

a = Analysis(
    [str(ROOT / "app.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / "ui" / "assets" / "fonts" / "*.ttf"), "ui/assets/fonts"),
        (str(ROOT / "docs" / "YAF_FORMAT_SPEC.md"), "docs"),
    ],
    hiddenimports=[
        "argon2",
        "argon2.low_level",
        "_cffi_backend",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "PIL", "pytest"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Yao",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Yao",
)
