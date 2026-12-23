"""Small dashboard widgets driven only by recorded tasks and actual volumes."""

from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QRectF, QStorageInfo, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


def format_bytes(value):
    number = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if number < 1024 or unit == "TiB":
            return f"{number:,.1f} {unit}" if unit != "B" else f"{int(number):,} B"
        number /= 1024


def volumes():
    result = {}
    candidates = list(QStorageInfo.mountedVolumes())
    for letter in "abcdefghijklmnopqrstuvwxyz":
        path = Path("/mnt") / letter
        if path.is_dir():
            candidates.append(QStorageInfo(str(path)))
    for volume in candidates:
        volume.refresh()
        path = volume.rootPath()
        if path.startswith(("/usr/", "/sys/", "/proc/", "/dev/", "/tmp/", "/mnt/wsl")):
            continue
        if path.startswith("/run/") and not path.startswith("/run/media/"):
            continue
        fs = bytes(volume.fileSystemType()).decode(errors="replace")
        if not volume.isValid() or not volume.isReady() or volume.bytesTotal() <= 0:
            continue
        if fs in {
            "tmpfs",
            "devtmpfs",
            "proc",
            "sysfs",
            "squashfs",
            "cgroup",
            "cgroup2",
        }:
            continue
        result[path] = {
            "path": path,
            "label": volume.displayName() or path,
            "total": volume.bytesTotal(),
            "free": volume.bytesAvailable(),
        }
    return [result[path] for path in sorted(result)]


def card(title):
    frame = QFrame(objectName="card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(22, 20, 22, 20)
    layout.setSpacing(12)
    layout.addWidget(QLabel(title, objectName="section-title"))
    return frame, layout


class ActivityChart(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(190)
        self.rows = []
        self._dark = False

    def set_history(self, rows):
        self.rows = rows
        self.update()

    def set_dark_mode(self, dark: bool) -> None:
        self._dark = bool(dark)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        days = [date.today() - timedelta(days=i) for i in range(6, -1, -1)]
        counts = [
            sum(
                row["created"].startswith(day.isoformat())
                and row["status"] == "success"
                for row in self.rows
            )
            for day in days
        ]
        left, top, bottom = 20, 32, self.height() - 32
        width = (self.width() - 40) / 7
        grid_color = QColor("#34333E") if self._dark else QColor("#E7DFDB")
        muted_color = QColor("#A6A0AA") if self._dark else QColor("#777174")
        grid_pen = QPen(grid_color, 1, Qt.PenStyle.DashLine)
        painter.setPen(grid_pen)
        for step in range(4):
            y = top + (bottom - top) * step / 3
            painter.drawLine(left, int(y), self.width() - 20, int(y))
        maximum = max(max(counts), 1)
        for index, (day, count) in enumerate(zip(days, counts)):
            x = left + width * index
            height = (bottom - top - 16) * count / maximum
            if count:
                bar_rect = QRectF(
                    x + width * 0.24, bottom - height, width * 0.52, height
                )
                grad = QLinearGradient(bar_rect.topLeft(), bar_rect.bottomLeft())
                grad.setColorAt(0.0, QColor("#B9496B") if self._dark else QColor("#8D3550"))
                grad.setColorAt(1.0, QColor("#70263D"))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(grad)
                painter.drawRoundedRect(bar_rect, 7, 7)
            painter.setPen(muted_color)
            painter.drawText(
                QRectF(x, bottom + 8, width, 20),
                Qt.AlignmentFlag.AlignCenter,
                day.strftime("%d/%m"),
            )
            if count:
                painter.drawText(
                    QRectF(x, bottom - height - 24, width, 20),
                    Qt.AlignmentFlag.AlignCenter,
                    str(count),
                )
        if not any(counts):
            painter.setPen(muted_color)
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Chưa có tác vụ hoàn tất trong 7 ngày qua",
            )
