# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for Yao Desktop GUI (Windows x64 standard build)."""

from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
ICON_PATH = ROOT / "packaging" / "assets" / "yao.ico"
VERSION_PATH = ROOT / "packaging" / "version_info_gui.txt"

# UI only imports QtCore, QtGui, and QtWidgets — exclude unused heavy Qt subsystems.
UNUSED_QT_MODULES = [
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DExtras",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DRender",
    "PySide6.QtBluetooth",
    "PySide6.QtCharts",
    "PySide6.QtConcurrent",
    "PySide6.QtDataVisualization",
    "PySide6.QtDBus",
    "PySide6.QtDesigner",
    "PySide6.QtGraphs",
    "PySide6.QtGraphsWidgets",
    "PySide6.QtHelp",
    "PySide6.QtHttpServer",
    "PySide6.QtLocation",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtNetwork",
    "PySide6.QtNetworkAuth",
    "PySide6.QtNfc",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtPositioning",
    "PySide6.QtPrintSupport",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickControls2",
    "PySide6.QtQuickWidgets",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtSensors",
    "PySide6.QtSerialBus",
    "PySide6.QtSerialPort",
    "PySide6.QtSpatialAudio",
    "PySide6.QtSql",
    "PySide6.QtStateMachine",
    "PySide6.QtTest",
    "PySide6.QtTextToSpeech",
    "PySide6.QtUiTools",
    "PySide6.QtVirtualKeyboard",
    "PySide6.QtWebChannel",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebSockets",
    "PySide6.QtXml",
]

# Transitive Qt6 DLLs pulled by PySide6 hooks that QWidgets desktop UI never uses.
DROP_BINARY_NAMES = {
    "opengl32sw.dll",
    "qt6quick.dll",
    "qt6qml.dll",
    "qt6qmlmeta.dll",
    "qt6qmlmodels.dll",
    "qt6qmlworkerscript.dll",
    "qt6pdf.dll",
    "qt6opengl.dll",
    "qt6virtualkeyboard.dll",
    "qt6network.dll",
    "qtnetwork.pyd",
    "qpdf.dll",
    "qvirtualkeyboardplugin.dll",
    "qtuiotouchplugin.dll",
}

a = Analysis(
    [str(ROOT / "app.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / "ui" / "assets" / "fonts" / "*.ttf"), "ui/assets/fonts"),
        (str(ROOT / "docs" / "YAF_FORMAT_SPEC.md"), "docs"),
        (str(ROOT / "docs" / "reference_yaf_reader.py"), "docs"),
        (str(ROOT / "LICENSE"), "."),
    ],
    hiddenimports=[
        "argon2",
        "argon2.low_level",
        "_cffi_backend",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "PIL", "pytest", *UNUSED_QT_MODULES],
    noarchive=False,
    optimize=0,
)

# Trim unused heavy Qt runtime binaries/plugins safely
a.binaries = [
    item
    for item in a.binaries
    if Path(item[0]).name.lower() not in DROP_BINARY_NAMES
    and not item[0].lower().startswith(("pyside6\\plugins\\qml", "pyside6/plugins/qml"))
    and "platforminputcontexts" not in item[0].lower()
    and "networkinformation" not in item[0].lower()
    and "tls\\" not in item[0].lower()
    and "tls/" not in item[0].lower()
]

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
    icon=str(ICON_PATH) if ICON_PATH.is_file() else None,
    version=str(VERSION_PATH) if VERSION_PATH.is_file() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Yao",
)
