"""Small dashboard widgets driven only by recorded tasks and actual volumes."""

import os
from datetime import date, timedelta

from PySide6.QtCore import QPointF, QRectF, QStorageInfo, Qt
from PySide6.QtGui import (
    QAction,
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QFrame, QLabel, QLineEdit, QVBoxLayout, QWidget

from yao.devices import VIRTUAL_FILESYSTEMS, scan_storage_devices


def format_bytes(value: float | int) -> str:
    """Format byte size cleanly using binary IEC units."""
    number = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if number < 1024 or unit == "TiB":
            return f"{number:,.1f} {unit}" if unit != "B" else f"{int(number):,} B"
        number /= 1024
    return f"{number:,.1f} TiB"


def clear_layout(layout) -> None:
    """Remove and schedule deletion for all child widgets inside a Qt layout."""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.hide()
            widget.deleteLater()


def _posix_volumes():
    return [d for d in scan_storage_devices(include_host=False) if d.get("mounted", True)]


def volumes():
    if os.name == "posix":
        return _posix_volumes()
    result = {}
    for volume in QStorageInfo.mountedVolumes():
        volume.refresh()
        path = volume.rootPath()
        fs = bytes(volume.fileSystemType()).decode(errors="replace")
        if not volume.isValid() or not volume.isReady() or volume.bytesTotal() <= 0:
            continue
        if fs in VIRTUAL_FILESYSTEMS:
            continue
        result[path] = {
            "path": path,
            "host_path": path,
            "label": volume.displayName() or path,
            "kind": "Ổ đĩa",
            "model": "",
            "mounted": True,
            "needs_mount": False,
            "mount_hint": "",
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
                and row.get("task_status", row.get("status")) in ("success", "partial_success")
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
            axis_font = painter.font()
            axis_font.setPointSize(8)
            painter.setFont(axis_font)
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


def _eye_icon(revealed: bool) -> QIcon:
    """Render a vector eye icon (open or crossed-out) for password toggles."""
    pixmap = QPixmap(20, 20)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor("#777174"), 1.7)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    path = QPainterPath()
    path.moveTo(2.5, 10.0)
    path.cubicTo(5.5, 5.2, 14.5, 5.2, 17.5, 10.0)
    path.cubicTo(14.5, 14.8, 5.5, 14.8, 2.5, 10.0)
    painter.drawPath(path)
    painter.drawEllipse(QPointF(10.0, 10.0), 2.5, 2.5)
    if revealed:
        slash_pen = QPen(QColor("#70263D"), 1.9)
        slash_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(slash_pen)
        painter.drawLine(QPointF(3.5, 16.0), QPointF(16.5, 4.0))
    painter.end()
    return QIcon(pixmap)


def attach_password_toggle(edit: QLineEdit) -> QAction:
    """Attach an embedded show/hide password eye action to a QLineEdit."""
    edit.setEchoMode(QLineEdit.EchoMode.Password)
    action = QAction(_eye_icon(False), "Hiện mật khẩu", edit)
    action.setToolTip("Hiện hoặc ẩn mật khẩu")

    def toggle() -> None:
        showing = edit.echoMode() == QLineEdit.EchoMode.Normal
        if showing:
            edit.setEchoMode(QLineEdit.EchoMode.Password)
            action.setIcon(_eye_icon(False))
            action.setText("Hiện mật khẩu")
        else:
            edit.setEchoMode(QLineEdit.EchoMode.Normal)
            action.setIcon(_eye_icon(True))
            action.setText("Ẩn mật khẩu")

    action.triggered.connect(toggle)
    edit.addAction(action, QLineEdit.ActionPosition.TrailingPosition)
    return action
