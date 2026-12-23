"""Zcode-inspired animated startup splash screen for Yao."""

from __future__ import annotations

import math
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QLabel,
    QProgressBar,
    QVBoxLayout,
)

from .branding import APP_NAME, APP_TAGLINE, YaoLogoWidget, load_jetbrains_mono


class SplashScreen(QDialog):
    """Minimalist dark-stage splash with Zcode-style shimmer reveal."""

    def __init__(self, duration_ms: int = 1350, parent=None) -> None:
        super().__init__(parent)
        self._duration_ms = max(180, duration_ms)
        self._elapsed = 0
        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFont(load_jetbrains_mono(10))
        self.setModal(True)
        self.resize(500, 340)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        card = QFrame(objectName="splash-card")
        card.setStyleSheet(
            """
            QFrame#splash-card {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #141418, stop:1 #1F1B22);
                border: 1px solid #35303A;
                border-radius: 26px;
            }
            QLabel#splash-tag {
                color: #D7C2C9;
                font-family: "JetBrains Mono", monospace;
                font-size: 11px;
                font-weight: 600;
            }
            QLabel#splash-step {
                color: #9D969B;
                font-family: "JetBrains Mono", monospace;
                font-size: 12px;
            }
            QProgressBar {
                border: none;
                background: #2A2730;
                border-radius: 4px;
                min-height: 6px;
                max-height: 6px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #70263D, stop:0.5 #B9496B, stop:1 #F1CBD7);
                border-radius: 4px;
            }
            """
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(36, 36, 36, 32)
        layout.setSpacing(14)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.logo = YaoLogoWidget(78, show_wordmark=True, light_text=True)
        self.logo.reveal = 0.0
        self.logo.glow = 0.2
        layout.addWidget(self.logo, alignment=Qt.AlignmentFlag.AlignCenter)

        tag = QLabel(APP_TAGLINE, objectName="splash-tag")
        tag.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(tag)

        layout.addSpacing(12)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(320)
        layout.addWidget(self.progress, alignment=Qt.AlignmentFlag.AlignCenter)

        self.step_label = QLabel(
            "Khởi động lõi mật mã…", objectName="splash-step"
        )
        self.step_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.step_label)

        outer.addWidget(card)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._timer.isActive():
            self._timer.start(25)

    def _tick(self) -> None:
        self._elapsed += 25
        ratio = min(1.0, self._elapsed / self._duration_ms)
        self.progress.setValue(int(ratio * 100))
        self.logo.reveal = min(1.0, ratio / 0.45)
        self.logo.glow = 0.5 + 0.5 * math.sin(ratio * math.pi * 2.0)
        if 0.35 <= ratio <= 0.90:
            self.logo.shimmer = (ratio - 0.35) / 0.55
        else:
            self.logo.shimmer = -1.0

        if ratio < 0.40:
            self.step_label.setText("Khởi động Argon2id · AES-256-GCM…")
        elif ratio < 0.80:
            self.step_label.setText("Kiểm tra SQLite & phân vùng lưu trữ…")
        else:
            self.step_label.setText("Sẵn sàng mở không gian Yao")

        if ratio >= 1.0:
            self._timer.stop()
            self.accept()

    def closeEvent(self, event) -> None:
        self._timer.stop()
        super().closeEvent(event)


def show_startup_splash() -> None:
    """Display the Zcode-style startup splash in interactive graphical sessions."""
    app = QApplication.instance()
    platform_name = app.platformName() if app else ""
    if os.environ.get("YAO_NO_SPLASH") == "1" or platform_name in {
        "offscreen",
        "minimal",
    }:
        return
    splash = SplashScreen()
    try:
        splash.exec()
    finally:
        splash.deleteLater()
