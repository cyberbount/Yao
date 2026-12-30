"""Verify PE import-table closure and strict CLI Qt-independence for Yao Windows bundles."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pefile

WINDOWS_SYSTEM_DLLS = frozenset({
    "advapi32.dll",
    "bcrypt.dll",
    "cfgmgr32.dll",
    "comctl32.dll",
    "comdlg32.dll",
    "crypt32.dll",
    "d2d1.dll",
    "d3d11.dll",
    "dbghelp.dll",
    "dnsapi.dll",
    "dwmapi.dll",
    "dwrite.dll",
    "dxgi.dll",
    "gdi32.dll",
    "imm32.dll",
    "iphlpapi.dll",
    "kernel32.dll",
    "mpr.dll",
    "netapi32.dll",
    "normaliz.dll",
    "ntdll.dll",
    "ole32.dll",
    "oleaut32.dll",
    "opengl32.dll",
    "powrprof.dll",
    "psapi.dll",
    "rpcrt4.dll",
    "secur32.dll",
    "setupapi.dll",
    "shcore.dll",
    "shell32.dll",
    "shlwapi.dll",
    "ucrtbase.dll",
    "uiautomationcore.dll",
    "user32.dll",
    "userenv.dll",
    "uxtheme.dll",
    "version.dll",
    "winhttp.dll",
    "winmm.dll",
    "winspool.drv",
    "ws2_32.dll",
    "wtsapi32.dll",
})

QT_PREFIXES = ("pyside6", "shiboken6", "qt6", "qt5")


def audit_bundle(
    bundle_dir: Path, *, forbid_qt: bool = False
) -> tuple[int, list[tuple[str, str]], list[tuple[str, str]], list[str], list[tuple[str, str]], list[str]]:
    bundled = {
        p.name.lower()
        for p in bundle_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in {".dll", ".pyd", ".exe"}
    }
    sys32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    sys_dlls = {p.name.lower() for p in sys32.glob("*.dll")} if sys32.is_dir() else set()

    def is_system(name: str) -> bool:
        low = name.lower()
        return (
            low in sys_dlls
            or low in WINDOWS_SYSTEM_DLLS
            or low.startswith(("api-ms-win-", "ext-ms-win-"))
        )

    missing_hard: list[tuple[str, str]] = []
    missing_delay: list[tuple[str, str]] = []
    qt_files: list[str] = []
    qt_pe_imports: list[tuple[str, str]] = []
    qt6_literal_hits: list[str] = []
    pe_count = 0

    for p in sorted(bundle_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = str(p.relative_to(bundle_dir))
        if forbid_qt and p.name.lower().startswith(QT_PREFIXES):
            qt_files.append(rel)
        if p.suffix.lower() not in {".exe", ".dll", ".pyd"}:
            continue
        pe_count += 1
        if forbid_qt:
            raw = p.read_bytes()
            if b"Qt6" in raw:
                qt6_literal_hits.append(rel)
        pe = pefile.PE(str(p), fast_load=True)
        try:
            pe.parse_data_directories(
                directories=[
                    pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                    pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"],
                ]
            )
            if hasattr(pe, "DIRECTORY_ENTRY_IMPORT"):
                for entry in pe.DIRECTORY_ENTRY_IMPORT:
                    dll = entry.dll.decode("ascii", errors="replace")
                    if forbid_qt and dll.lower().startswith(QT_PREFIXES):
                        qt_pe_imports.append((rel, dll))
                    if dll.lower() not in bundled and not is_system(dll):
                        missing_hard.append((rel, dll))
            if hasattr(pe, "DIRECTORY_ENTRY_DELAY_IMPORT"):
                for entry in pe.DIRECTORY_ENTRY_DELAY_IMPORT:
                    dll = entry.dll.decode("ascii", errors="replace")
                    if forbid_qt and dll.lower().startswith(QT_PREFIXES):
                        qt_pe_imports.append((rel, dll))
                    if dll.lower() not in bundled and not is_system(dll):
                        missing_delay.append((rel, dll))
        finally:
            pe.close()
    return pe_count, missing_hard, missing_delay, qt_files, qt_pe_imports, qt6_literal_hits


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gui-dir", required=True)
    parser.add_argument("--cli-dir", required=True)
    args = parser.parse_args()

    failed = False
    gui_dir = Path(args.gui_dir).resolve()
    cli_dir = Path(args.cli_dir).resolve()

    g_cnt, g_hard, g_delay, _, _, _ = audit_bundle(gui_dir, forbid_qt=False)
    print(
        f"PE closure [Yao GUI]: {g_cnt} binaries, "
        f"{len(g_hard)} missing hard, {len(g_delay)} missing delay"
    )
    for rel, dll in g_hard:
        print(f"  ERROR GUI HARD MISSING: {rel} -> {dll}")
        failed = True
    for rel, dll in g_delay:
        print(f"  ERROR GUI DELAY MISSING: {rel} -> {dll}")
        failed = True

    # Verify required GUI assets (4 JetBrains Mono fonts + YAF_FORMAT_SPEC.md)
    fonts = sorted((gui_dir / "_internal" / "ui" / "assets" / "fonts").glob("JetBrainsMono-*.ttf"))
    spec_doc = gui_dir / "_internal" / "docs" / "YAF_FORMAT_SPEC.md"
    print(f"GUI assets: {len(fonts)} JetBrains Mono fonts, YAF_FORMAT_SPEC.md={spec_doc.is_file()}")
    if len(fonts) != 4 or not spec_doc.is_file():
        print("  ERROR GUI MISSING REQUIRED FONTS OR YAF_FORMAT_SPEC.md")
        failed = True

    c_cnt, c_hard, c_delay, c_qt_files, c_qt_pe, c_qt_strings = audit_bundle(
        cli_dir, forbid_qt=True
    )
    print(
        f"PE closure [yao-cli]: {c_cnt} binaries, "
        f"{len(c_hard)} missing hard, {len(c_delay)} missing delay, "
        f"qt_files={len(c_qt_files)}, qt_pe_imports={len(c_qt_pe)}, "
        f"raw_Qt6_string_hits={c_qt_strings}"
    )
    for rel, dll in c_hard:
        print(f"  ERROR CLI HARD MISSING: {rel} -> {dll}")
        failed = True
    for rel, dll in c_delay:
        print(f"  ERROR CLI DELAY MISSING: {rel} -> {dll}")
        failed = True
    if c_qt_files or c_qt_pe:
        print(f"  ERROR CLI QT VIOLATION: files={c_qt_files}, pe_imports={c_qt_pe}")
        failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
