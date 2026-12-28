"""Yao branding, bundled JetBrains Mono loader and stylized Yao vector logo."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Property, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QWidget

APP_NAME = "Yao"
APP_TAGLINE = "ARGON2ID · AES-256-GCM"

_FONTS_LOADED = False


def load_jetbrains_mono(point_size: int = 10) -> QFont:
    """Register bundled JetBrains Mono TTF fonts and return the configured QFont."""
    global _FONTS_LOADED
    if not _FONTS_LOADED:
        font_dir = Path(__file__).resolve().parent / "assets" / "fonts"
        if not font_dir.is_dir() and hasattr(sys, "_MEIPASS"):
            font_dir = Path(sys._MEIPASS) / "ui" / "assets" / "fonts"
        if font_dir.is_dir():
            for ttf in sorted(font_dir.glob("*.ttf")):
                QFontDatabase.addApplicationFont(str(ttf))
        _FONTS_LOADED = True
    return QFont("JetBrains Mono", point_size)


def draw_yao_emblem(
    painter: QPainter,
    rect: QRectF,
    *,
    shimmer: float = -1.0,
    glow: float = 0.0,
) -> None:
    """Draw the stylized geometric 'Y' emblem inside a sleek dark-plum badge."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    side = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()

    if glow > 0.0:
        glow_pen = QPen(
            QColor(214, 110, 142, int(45 + 95 * glow)),
            max(1.5, side * 0.035),
        )
        painter.setPen(glow_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        pad = side * (0.06 - 0.03 * glow)
        painter.drawRoundedRect(
            rect.adjusted(pad, pad, -pad, -pad), side * 0.28, side * 0.28
        )

    box_size = side * 0.82
    box = QRectF(cx - box_size / 2, cy - box_size / 2, box_size, box_size)
    grad = QLinearGradient(box.topLeft(), box.bottomRight())
    grad.setColorAt(0.0, QColor("#9E3B59"))
    grad.setColorAt(0.55, QColor("#70263D"))
    grad.setColorAt(1.0, QColor("#36131F"))
    painter.setPen(QPen(QColor("#E9C9D3"), max(1.2, box_size * 0.035)))
    painter.setBrush(QBrush(grad))
    painter.drawRoundedRect(box, box_size * 0.28, box_size * 0.28)

    # Stylized geometric Y + orbital accent node
    s = box_size * 0.29
    stroke = QPen(QColor("#FFFCF8"), max(2.2, box_size * 0.105))
    stroke.setCapStyle(Qt.PenCapStyle.RoundCap)
    stroke.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(stroke)
    painter.drawLine(QPointF(cx - s, cy - s * 0.88), QPointF(cx, cy + s * 0.12))
    painter.drawLine(QPointF(cx + s, cy - s * 0.88), QPointF(cx, cy + s * 0.12))
    painter.drawLine(QPointF(cx, cy + s * 0.12), QPointF(cx, cy + s * 1.05))

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#F7D9E2"))
    dot_r = max(1.8, box_size * 0.055)
    painter.drawEllipse(QPointF(cx, cy - s * 1.02), dot_r, dot_r)

    if 0.0 <= shimmer <= 1.0:
        clip = QPainterPath()
        clip.addRoundedRect(box, box_size * 0.28, box_size * 0.28)
        painter.setClipPath(clip)
        sweep_x = box.left() + (box.width() + box_size * 0.6) * shimmer - box_size * 0.3
        sweep = QLinearGradient(
            QPointF(sweep_x - box_size * 0.2, box.top()),
            QPointF(sweep_x + box_size * 0.2, box.bottom()),
        )
        sweep.setColorAt(0.0, QColor(255, 255, 255, 0))
        sweep.setColorAt(0.5, QColor(255, 240, 245, 110))
        sweep.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(box, QBrush(sweep))
    painter.restore()


class YaoLogoWidget(QWidget):
    """Stylized Yao emblem + optional wordmark with Zcode-style shimmer animation."""

    def __init__(
        self,
        size: int = 44,
        *,
        show_wordmark: bool = False,
        light_text: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._emblem_size = size
        self._show_wordmark = show_wordmark
        self._light_text = light_text
        self._shimmer = -1.0
        self._glow = 0.0
        self._reveal = 1.0
        if show_wordmark:
            self.setFixedSize(int(size * 2.9), size)
        else:
            self.setFixedSize(size, size)

    def _get_shimmer(self) -> float:
        return self._shimmer

    def _set_shimmer(self, value: float) -> None:
        self._shimmer = float(value)
        self.update()

    shimmer = Property(float, _get_shimmer, _set_shimmer)

    def _get_glow(self) -> float:
        return self._glow

    def _set_glow(self, value: float) -> None:
        self._glow = float(value)
        self.update()

    glow = Property(float, _get_glow, _set_glow)

    def _get_reveal(self) -> float:
        return self._reveal

    def _set_reveal(self, value: float) -> None:
        self._reveal = max(0.0, min(1.0, float(value)))
        self.update()

    reveal = Property(float, _get_reveal, _set_reveal)

    def set_light_text(self, light_text: bool) -> None:
        self._light_text = light_text
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        emblem_rect = QRectF(0, 0, self._emblem_size, self._emblem_size)
        draw_yao_emblem(
            painter, emblem_rect, shimmer=self._shimmer, glow=self._glow
        )
        if not self._show_wordmark:
            return
        text_color = QColor("#FFFCF8") if self._light_text else QColor("#29282B")
        accent_color = QColor("#E29BB0") if self._light_text else QColor("#70263D")
        text_color.setAlphaF(self._reveal)
        accent_color.setAlphaF(self._reveal)

        font = QFont("JetBrains Mono", max(14, int(self._emblem_size * 0.42)))
        font.setWeight(QFont.Weight.Bold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.5)
        painter.setFont(font)

        left = self._emblem_size + int(self._emblem_size * 0.22)
        text_rect = QRectF(left, 0, self.width() - left, self.height())
        painter.setPen(text_color)
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            "Yao",
        )
        # Subtle underline accent bar under the wordmark
        bar_y = self.height() * 0.78
        bar_w = (self.width() - left - 12) * self._reveal
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent_color)
        painter.drawRoundedRect(QRectF(left, bar_y, max(4.0, bar_w * 0.48), 3.0), 1.5, 1.5)


def brand_icon(size: int = 64) -> QIcon:
    """Render the stylized Yao emblem into a QIcon."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    draw_yao_emblem(painter, QRectF(0, 0, size, size), glow=0.2)
    painter.end()
    return QIcon(pixmap)
