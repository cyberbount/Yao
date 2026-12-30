"""Generate Windows .ico and Inno Setup wizard BMP assets directly from ui.branding."""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QBrush,
    QColor,
    QFont,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
)

from ui.branding import draw_yao_emblem, load_jetbrains_mono  # noqa: E402


def _render_emblem_image(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    draw_yao_emblem(painter, QRectF(0, 0, size, size), glow=0.18)
    painter.end()
    return img


def _qimage_to_png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def _qimage_to_ico_dib_bytes(img: QImage) -> bytes:
    """Encode an ARGB32 QImage as a Windows ICO 32-bit BGRA DIB + 1-bit AND mask."""
    converted = img.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = converted.width(), converted.height()
    # BITMAPINFOHEADER: height is 2*h (XOR + AND masks)
    header = struct.pack(
        "<IIIHHIIIIII",
        40,  # biSize
        w,  # biWidth
        h * 2,  # biHeight (XOR + AND)
        1,  # biPlanes
        32,  # biBitCount
        0,  # biCompression = BI_RGB
        w * h * 4,  # biSizeImage
        0,
        0,
        0,
        0,
    )
    # Bottom-up BGRA rows (Format_ARGB32 on little-endian stores B, G, R, A in memory)
    xor_rows = bytearray()
    and_stride = ((w + 31) // 32) * 4
    and_rows = bytearray()
    for y in range(h - 1, -1, -1):
        row_bits = bytearray(and_stride)
        for x in range(w):
            px = converted.pixelColor(x, y)
            xor_rows.extend((px.blue(), px.green(), px.red(), px.alpha()))
            if px.alpha() == 0:
                row_bits[x // 8] |= 1 << (7 - (x % 8))
        and_rows.extend(row_bits)
    return header + bytes(xor_rows) + bytes(and_rows)


def build_ico(output_path: Path) -> None:
    sizes = (16, 24, 32, 48, 64, 128, 256)
    entries: list[tuple[int, bytes]] = []
    for sz in sizes:
        img = _render_emblem_image(sz)
        # Standard Microsoft ICO practice: classic 32-bit DIB for <=128px, PNG for 256px
        payload = _qimage_to_png_bytes(img) if sz >= 256 else _qimage_to_ico_dib_bytes(img)
        entries.append((sz, payload))

    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    dir_entries = bytearray()
    blobs = bytearray()
    for sz, payload in entries:
        dim = 0 if sz >= 256 else sz
        dir_entries.extend(
            struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(payload), offset)
        )
        blobs.extend(payload)
        offset += len(payload)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(header + bytes(dir_entries) + bytes(blobs))


def build_wizard_banner(output_path: Path) -> None:
    """164x314 24-bit BMP left-side banner for Inno Setup 6."""
    w, h = 164, 314
    img = QImage(w, h, QImage.Format.Format_RGB888)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    grad = QLinearGradient(0, 0, w, h)
    grad.setColorAt(0.0, QColor("#242429"))
    grad.setColorAt(0.55, QColor("#4A1B2B"))
    grad.setColorAt(1.0, QColor("#70263D"))
    painter.fillRect(0, 0, w, h, QBrush(grad))

    # Subtle decorative border accent
    painter.setPen(QPen(QColor(233, 201, 211, 55), 1))
    painter.drawLine(w - 1, 0, w - 1, h)

    # Yao emblem centered near top
    draw_yao_emblem(painter, QRectF(42, 46, 80, 80), glow=0.35)

    # Wordmark & subtitle
    title_font = QFont("JetBrains Mono", 18)
    title_font.setWeight(QFont.Weight.Bold)
    painter.setFont(title_font)
    painter.setPen(QColor("#FFFCF8"))
    painter.drawText(QRectF(0, 138, w, 34), Qt.AlignmentFlag.AlignCenter, "Yao")

    sub_font = QFont("JetBrains Mono", 8)
    sub_font.setWeight(QFont.Weight.DemiBold)
    painter.setFont(sub_font)
    painter.setPen(QColor("#E9C9D3"))
    painter.drawText(QRectF(8, 174, w - 16, 20), Qt.AlignmentFlag.AlignCenter, "ENCRYPTED BACKUP")

    meta_font = QFont("JetBrains Mono", 7)
    painter.setFont(meta_font)
    painter.setPen(QColor("#C8B5BC"))
    painter.drawText(
        QRectF(10, 232, w - 20, 64),
        Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
        "YAF v2 (.yaf)\nArgon2id · HKDF\nAES-256-GCM\nv0.2.0",
    )
    painter.end()
    img.save(str(output_path), "BMP")


def build_wizard_small(output_path: Path) -> None:
    """55x58 24-bit BMP top-right icon for Inno Setup 6."""
    w, h = 55, 58
    img = QImage(w, h, QImage.Format.Format_RGB888)
    img.fill(QColor("#FFFCF8"))
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    draw_yao_emblem(painter, QRectF(4, 5, 47, 47), glow=0.15)
    painter.end()
    img.save(str(output_path), "BMP")


def main() -> int:
    _app = QGuiApplication([])
    load_jetbrains_mono(10)
    assets_dir = ROOT / "packaging" / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    build_ico(assets_dir / "yao.ico")
    build_wizard_banner(assets_dir / "wizard_banner.bmp")
    build_wizard_small(assets_dir / "wizard_small.bmp")
    print("Generated Windows branding assets in", assets_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
