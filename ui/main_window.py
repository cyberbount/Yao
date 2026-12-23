"""Functional desktop shell: dashboard, backup, restore, history and settings."""

from __future__ import annotations

import csv
import os
import platform
import sqlite3
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QStandardPaths, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from yao.errors import TaskCancelledError, YaoError
from yao.folder_backup import create_folder_backup as create_backup
from yao.folder_backup import read_folder_metadata
from yao.folder_backup import restore_folder_backup as restore_backup
from yao.permissions import (
    current_device_id,
    device_profile,
    missing_device_grants,
    preflight_permissions,
)
from yao.sources import _is_wsl, normalize_user_path, scan_sources
from yao.state import StateStore

from .branding import APP_NAME, YaoLogoWidget, brand_icon
from .dialogs import (
    AuthDialog,
    ChangePasswordDialog,
    DeviceInspectorDialog,
    PermissionDialog,
    _DeviceScanWorker,
    resolve_ui_font,
)
from .pages import build_pages
from .picker import PathPickerDialog
from .splash import show_startup_splash
from .widgets import attach_password_toggle, format_bytes, volumes

_WEEKDAYS_VI = (
    "Thứ Hai",
    "Thứ Ba",
    "Thứ Tư",
    "Thứ Năm",
    "Thứ Sáu",
    "Thứ Bảy",
    "Chủ Nhật",
)


def build_stylesheet(dark: bool = False) -> str:
    """Build Light (Day) or Dark (Night) rounded stylesheet using JetBrains Mono."""
    if dark:
        bg = "#131318"
        surface = "#1D1D25"
        soft = "#262630"
        input_bg = "#17171E"
        border = "#33323F"
        ink = "#F4EFF2"
        muted = "#A49EA9"
        side_bg = "#1A1A22"
        side_card = "#252530"
        side_border = "#3A3947"
        sec_bg = "#33232B"
        sec_hover = "#452D38"
        sec_ink = "#F2CEDB"
        metric_ink = "#E48AA7"
        disabled_bg = "#25242C"
        disabled_ink = "#6C6772"
        header_bg = "#24242E"
        grid_line = "#2E2D38"
        scroll_handle = "#474554"
    else:
        bg = "#F4F0EA"
        surface = "#FFFCF8"
        soft = "#FAF6F1"
        input_bg = "#FFFFFF"
        border = "#E2DBD6"
        ink = "#29282B"
        muted = "#777174"
        side_bg = "#242429"
        side_card = "#323039"
        side_border = "#4B4754"
        sec_bg = "#EADDE1"
        sec_hover = "#DFC8D0"
        sec_ink = "#70263D"
        metric_ink = "#70263D"
        disabled_bg = "#E9E3E1"
        disabled_ink = "#A59BA0"
        header_bg = "#F4F0EA"
        grid_line = "#EEE7E4"
        scroll_handle = "#D5CCC7"

    return f"""
QWidget {{
    color: {ink};
    font-size: 12px;
    font-family: "JetBrains Mono", monospace;
}}
QMainWindow, QDialog, QMessageBox, QWidget#root, QWidget#page, QScrollArea, QStackedWidget {{
    background: {bg};
}}
QFrame#card QStackedWidget,
QFrame#card QWidget#transparent-pane,
QDialog QStackedWidget#transparent-stack,
QDialog QWidget#transparent-pane,
QDialog QScrollArea#transparent-scroll,
QDialog QScrollArea#transparent-scroll > QWidget > QWidget {{
    background: transparent;
}}
QFrame#sidebar {{
    background: {side_bg};
    border: 1px solid {side_border};
    border-radius: 22px;
}}
QLabel#brand {{ color: #FFFCF8; font-size: 26px; font-weight: 700; }}
QLabel#side-caption {{ color: #B6AFB3; font-size: 10px; }}
QFrame#side-clock {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #352731, stop:1 {side_card});
    border: 1px solid #593949;
    border-radius: 16px;
}}
QLabel#clock-time {{ color: #FFFCF8; font-size: 18px; font-weight: 700; }}
QLabel#clock-date {{ color: #E2C6D0; font-size: 11px; }}
QLabel#clock-engine {{ color: #C5A8B3; font-size: 10px; font-weight: 600; }}
QFrame#side-account {{
    background: {side_card};
    border: 1px solid {side_border};
    border-radius: 16px;
}}
QLabel#side-user {{ color: #FFFCF8; font-size: 12px; font-weight: 600; }}
QPushButton#side-btn {{
    color: #FFFCF8;
    background: #4C4650;
    border: none;
    border-radius: 11px;
    padding: 8px 12px;
    font-size: 11px;
}}
QPushButton#side-btn:hover {{ background: #70263D; }}
QPushButton#nav {{
    text-align: left;
    color: #C9C1C2;
    background: transparent;
    border: none;
    padding: 12px 14px;
    border-radius: 13px;
    font-weight: 500;
}}
QPushButton#nav:checked {{ color: #FFFCF8; background: #70263D; font-weight: 700; }}
QPushButton#nav:hover {{ background: #454047; color: #FFFCF8; }}
QLabel#page-title {{ font-size: 23px; font-weight: 700; }}
QLabel#section-title {{ font-size: 14px; font-weight: 700; }}
QLabel#muted {{ color: {muted}; }}
QLabel#metric {{ font-size: 22px; font-weight: 700; color: {metric_ink}; }}
QLabel#pill {{
    background: {sec_bg};
    color: {sec_ink};
    border-radius: 10px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#hero-pill {{
    background: rgba(255, 252, 248, 0.16);
    color: #FFFCF8;
    border-radius: 10px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 700;
}}
QFrame#card, QFrame#taskbar {{
    background: {surface};
    border: 1px solid {border};
    border-radius: 18px;
}}
QFrame#soft-box {{
    background: {soft};
    border: 1px solid {border};
    border-radius: 14px;
}}
QFrame#hero {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #70263D, stop:1 #8D3550);
    border-radius: 20px;
}}
QFrame#hero QLabel {{ color: #FFFCF8; background: transparent; }}
QLabel#hero-title {{ font-size: 20px; font-weight: 700; }}
QLineEdit, QComboBox, QListWidget, QTableWidget {{
    background: {input_bg};
    color: {ink};
    border: 1px solid {border};
    border-radius: 12px;
    padding: 9px 12px;
}}
QLineEdit:focus, QComboBox:focus, QListWidget:focus {{
    border: 1.5px solid #70263D;
}}
QComboBox::drop-down {{
    border: none;
    width: 28px;
}}
QPushButton {{
    color: {sec_ink};
    background: {sec_bg};
    border: none;
    border-radius: 12px;
    padding: 10px 15px;
    font-weight: 600;
}}
QPushButton:hover {{ background: {sec_hover}; }}
QPushButton#primary {{ color: #FFFCF8; background: #70263D; font-weight: 700; }}
QPushButton#primary:hover {{ background: #842E4A; }}
QPushButton:disabled {{ color: {disabled_ink}; background: {disabled_bg}; }}
QProgressBar {{
    border: none;
    background: {sec_bg};
    border-radius: 6px;
    min-height: 10px;
    max-height: 10px;
}}
QProgressBar::chunk {{ background: #70263D; border-radius: 6px; }}
QHeaderView::section {{
    background: {header_bg};
    color: {muted};
    border: none;
    padding: 9px;
    border-radius: 6px;
}}
QTableWidget {{
    gridline-color: {grid_line};
    selection-background-color: {sec_bg};
    selection-color: {ink};
}}
QCheckBox {{ spacing: 10px; padding: 3px 2px; }}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 6px;
    border: 1.5px solid #9D949B;
    background: {input_bg};
}}
QCheckBox::indicator:hover {{ border-color: #70263D; }}
QCheckBox::indicator:checked {{
    background: #70263D;
    border-color: #70263D;
}}
QTabWidget::pane {{
    border: 1px solid {border};
    border-radius: 14px;
    background: {surface};
}}
QTabBar::tab {{
    background: {sec_bg};
    color: {sec_ink};
    border-radius: 10px;
    padding: 8px 16px;
    margin-right: 6px;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    background: #70263D;
    color: #FFFCF8;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 4px;
}}
QScrollBar::handle:vertical {{
    background: {scroll_handle};
    border-radius: 5px;
    min-height: 28px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
"""


STYLESHEET = build_stylesheet(False)


class TaskWorker(QThread):
    progress = Signal(object, str)
    result = Signal(object)
    failed = Signal(str)
    stopped = Signal()

    def __init__(
        self, mode, source, destination, password, event, overwrite=False, parent=None
    ):
        super().__init__(parent)
        self.mode, self.source, self.destination = mode, source, destination
        self.password, self.cancel_event, self.overwrite = password, event, overwrite

    def run(self):
        last_emit = 0.0

        def progress(count, path):
            nonlocal last_emit
            now = time.monotonic()
            if now - last_emit > 0.08:
                self.progress.emit(count, path)
                last_emit = now

        try:
            kwargs = {"progress": progress, "cancelled": self.cancel_event.is_set}
            if self.mode == "scan":
                result = scan_sources(self.source, **kwargs)
            elif self.mode == "backup":
                result = create_backup(
                    self.source, self.destination, self.password, **kwargs
                )
            else:
                result = restore_backup(
                    self.source,
                    self.destination,
                    self.password,
                    overwrite=self.overwrite,
                    **kwargs,
                )
            self.result.emit(result)
        except TaskCancelledError:
            self.stopped.emit()
        except Exception as exc:  # noqa: BLE001 -- UI boundary reports unexpected worker errors and releases the thread.
            self.failed.emit(str(exc))
        finally:
            self.password = ""


class MainWindow(QMainWindow):
    def __init__(self, *, require_auth=False, require_permission_prompt=False):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} · Cyber Bount")
        self.setWindowIcon(brand_icon())
        self.resize(1260, 840)
        self.setMinimumSize(960, 660)
        self.setFont(resolve_ui_font(10))
        data_dir = os.environ.get("YAO_DATA_DIR") or str(
            Path(
                QStandardPaths.writableLocation(
                    QStandardPaths.StandardLocation.GenericDataLocation
                )
            )
            / "Yao"
        )
        self.store = StateStore(data_dir)
        self._dark_mode = self.store.setting("theme", "light") == "dark"
        self._require_auth = require_auth
        self._require_permission_prompt = require_permission_prompt
        self.current_user = ""
        self._thread = self._worker = None
        self._event = threading.Event()
        self._close_when_idle = False
        self._active = {}
        self._history = []
        self._busy_controls = []
        self._drive_checkboxes: dict[str, QCheckBox] = {}
        self._last_browse_dir = ""
        self._known_volume_sig = [(v["path"], v["total"]) for v in volumes()]
        self._host_devices: list[dict] = []
        self._known_host_sig: list[tuple[str, int, bool]] = []
        self._device_scan_worker: _DeviceScanWorker | None = None
        self._announce_next_host_scan = False
        self._build_ui()
        self._apply_theme(self._dark_mode)
        self._update_clock()
        self._refresh_account_status()
        self.refresh_dashboard()
        self.refresh_history()
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self.refresh_dashboard)
        self._refresh_timer.start(30000)
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._volume_timer = QTimer(self)
        self._volume_timer.timeout.connect(self._check_volume_changes)
        self._volume_timer.start(3000)
        self._host_probe_timer = QTimer(self)
        self._host_probe_timer.timeout.connect(self._start_host_device_probe)
        app = QApplication.instance()
        platform_name = app.platformName() if app else ""
        if platform_name not in {"offscreen", "minimal"}:
            self._host_probe_timer.start(8000)
            QTimer.singleShot(500, self._start_host_device_probe)

    def button(self, text, callback, *, primary=False, busy=False):
        button = QPushButton(text, objectName="primary" if primary else "secondary")
        button.clicked.connect(callback)
        if busy:
            self._busy_controls.append(button)
        return button

    def page(self, title, subtitle):
        content = QWidget(objectName="page")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setSpacing(18)
        layout.addWidget(QLabel(title, objectName="page-title"))
        caption = QLabel(subtitle, objectName="muted")
        caption.setWordWrap(True)
        layout.addWidget(caption)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        self.pages.addWidget(scroll)
        return layout

    def _build_ui(self):
        root = QWidget(objectName="root")
        outer = QHBoxLayout(root)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(14)

        sidebar = QFrame(objectName="sidebar")
        sidebar.setFixedWidth(240)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 20, 16, 16)
        side.setSpacing(10)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(4, 0, 4, 0)
        brand_row.addWidget(YaoLogoWidget(42, show_wordmark=True, light_text=True))
        brand_row.addStretch()
        side.addLayout(brand_row)
        side.addWidget(QLabel("", objectName="side-caption"))

        clock_box = QFrame(objectName="side-clock")
        clock_layout = QVBoxLayout(clock_box)
        clock_layout.setContentsMargins(12, 10, 12, 10)
        clock_layout.setSpacing(3)
        self.clock_time_label = QLabel("00:00:00", objectName="clock-time")
        self.clock_date_label = QLabel("", objectName="clock-date")
        self.clock_date_label.setWordWrap(True)
        self.engine_status_label = QLabel(
            "● AES-256-GCM · ARGON2ID", objectName="clock-engine"
        )
        clock_layout.addWidget(self.clock_time_label)
        clock_layout.addWidget(self.clock_date_label)
        clock_layout.addWidget(self.engine_status_label)
        side.addWidget(clock_box)

        side.addSpacing(4)
        self.nav_group = QButtonGroup(self)
        self.nav_buttons = []
        for index, title in enumerate(
            ("Tổng quan", "Sao lưu", "Khôi phục", "Lịch sử", "Cài đặt")
        ):
            button = QPushButton(title, objectName="nav")
            button.setCheckable(True)
            self.nav_group.addButton(button, index)
            self.nav_buttons.append(button)
            side.addWidget(button)

        side.addStretch()

        self.theme_button = QPushButton("◆ Chế độ Đêm", objectName="side-btn")
        self.theme_button.clicked.connect(self._toggle_theme)
        side.addWidget(self.theme_button)

        account_box = QFrame(objectName="side-account")
        account_layout = QVBoxLayout(account_box)
        account_layout.setContentsMargins(12, 12, 12, 12)
        account_layout.setSpacing(8)
        self.sidebar_user_label = QLabel("Chế độ cục bộ", objectName="side-user")
        self.sidebar_user_label.setWordWrap(True)
        account_layout.addWidget(self.sidebar_user_label)
        self.account_action_button = QPushButton("Đăng nhập", objectName="side-btn")
        self.account_action_button.clicked.connect(self._switch_or_logout_account)
        account_layout.addWidget(self.account_action_button)
        side.addWidget(account_box)
        side.addWidget(QLabel("v0.2.0 · Bount", objectName="side-caption"))
        outer.addWidget(sidebar)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(12)
        self.pages = QStackedWidget()
        right.addWidget(self.pages, 1)
        build_pages(self)

        taskbar = QFrame(objectName="taskbar")
        task_layout = QHBoxLayout(taskbar)
        task_layout.setContentsMargins(18, 12, 18, 12)
        self.status = QLabel("Sẵn sàng", objectName="muted")
        self.status.setWordWrap(True)
        task_layout.addWidget(self.status, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setMaximumWidth(150)
        self.progress.hide()
        task_layout.addWidget(self.progress)
        self.cancel_button = self.button("Hủy tác vụ", self._cancel)
        self.cancel_button.hide()
        task_layout.addWidget(self.cancel_button)
        right.addWidget(taskbar)
        outer.addLayout(right, 1)
        self.setCentralWidget(root)
        self.nav_group.idClicked.connect(self.navigate)
        self.navigate(0)

    def _update_clock(self):
        now = datetime.now()
        weekday = _WEEKDAYS_VI[now.weekday()]
        self.clock_time_label.setText(now.strftime("%H:%M:%S"))
        self.clock_date_label.setText(f"{weekday} · {now.strftime('%d/%m/%Y')}")

    def _apply_theme(self, dark: bool):
        self._dark_mode = bool(dark)
        sheet = build_stylesheet(self._dark_mode)
        self.setStyleSheet(sheet)
        if hasattr(self, "chart"):
            self.chart.set_dark_mode(self._dark_mode)
        if hasattr(self, "theme_button"):
            self.theme_button.setText(
                "☀ Chế độ Ngày" if self._dark_mode else "◆ Chế độ Đêm"
            )

    def _toggle_theme(self):
        self._apply_theme(not self._dark_mode)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(self._dark_mode))
        try:
            self.store.save_settings(
                {"theme": "dark" if self._dark_mode else "light"}
            )
        except (OSError, sqlite3.Error) as exc:
            self.status.setText(f"Không lưu được chế độ giao diện: {exc}")

    @Slot(int)
    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        self.pages.widget(index).verticalScrollBar().setValue(0)
        self.nav_buttons[index].setChecked(True)
        if index == 0:
            self.refresh_dashboard()
        elif index == 3:
            self.refresh_history()

    def path_row(self, layout, label, button_text, callback):
        layout.addWidget(QLabel(label, objectName="muted"))
        row = QHBoxLayout()
        edit = QLineEdit()
        self._busy_controls.append(edit)
        row.addWidget(edit, 1)
        row.addWidget(self.button(button_text, callback, busy=True))
        layout.addLayout(row)
        return edit

    def password(self, placeholder):
        edit = QLineEdit()
        edit.setEchoMode(QLineEdit.EchoMode.Password)
        edit.setPlaceholderText(placeholder)
        attach_password_toggle(edit)
        self._busy_controls.append(edit)
        return edit

    @staticmethod
    def table(headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        return table

    def _refresh_drives(self):
        self.drive_combo.clear()
        self._drive_checkboxes.clear()
        while self.drive_checks_layout.count():
            item = self.drive_checks_layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        host_by_path = {d["path"]: d for d in self._host_devices}
        for volume in volumes():
            path = volume["path"]
            enriched = host_by_path.get(path, volume)
            kind = enriched.get("kind") or volume.get("kind") or "Ổ đĩa"
            model = enriched.get("model") or enriched.get("volume_label") or ""
            tag = f"[{kind}{' · ' + model if model else ''}] " if kind else ""
            text = f"{path} · {tag}trống {format_bytes(volume['free'])}"
            self.drive_combo.addItem(text, path)
            checkbox = QCheckBox(text)
            checkbox.toggled.connect(
                lambda checked, p=path: self._on_drive_toggled(p, checked)
            )
            self._drive_checkboxes[path] = checkbox
            self.drive_checks_layout.addWidget(checkbox)
        for dev in self._host_devices:
            if not dev.get("needs_mount"):
                continue
            host_p = dev.get("host_path") or dev["path"]
            name = dev.get("label") or dev.get("model") or ""
            notice = QLabel(
                f"Phát hiện [{dev.get('kind', 'Thiết bị rời')}] {host_p} ({name} · trống {format_bytes(dev['free'])}) "
                f"— Chưa mount vào WSL: `{dev.get('mount_hint', '')}`",
                objectName="muted",
            )
            notice.setWordWrap(True)
            self.drive_checks_layout.addWidget(notice)
        self._sync_drive_checkboxes()

    def _sync_drive_checkboxes(self):
        listed = {
            self.source_list.item(i).text() for i in range(self.source_list.count())
        }
        for path, checkbox in self._drive_checkboxes.items():
            checkbox.blockSignals(True)
            checkbox.setChecked(path in listed)
            checkbox.blockSignals(False)

    def _on_drive_toggled(self, path, checked):
        if checked:
            self._add_paths([path])
            return
        for row in range(self.source_list.count() - 1, -1, -1):
            if self.source_list.item(row).text() == path:
                self.source_list.takeItem(row)
        self.scan_summary.setText("Nguồn đã thay đổi. Quét lại để cập nhật.")
        self.scan_table.hide()

    def _add_paths(self, paths):
        existing = {
            self.source_list.item(i).text() for i in range(self.source_list.count())
        }
        for path in paths:
            if path and path not in existing:
                self.source_list.addItem(path)
                existing.add(path)
        self._sync_drive_checkboxes()
        self.scan_summary.setText(
            "Nguồn đã thay đổi. Quét lại để cập nhật số tệp và dung lượng."
        )
        self.scan_table.hide()

    def _resolve_start_dir(self, directory=""):
        for raw in (directory, self._last_browse_dir, str(Path.home())):
            text = str(raw or "").strip()
            if not text:
                continue
            path = Path(normalize_user_path(text)).expanduser()
            if path.is_dir():
                return str(path)
            if path.parent.is_dir():
                return str(path.parent)
        return str(Path.home())

    def _use_lightweight_picker(self):
        app = QApplication.instance()
        platform_name = app.platformName() if app else ""
        if platform_name == "wayland":
            return True
        return _is_wsl() and platform_name not in {"offscreen", "minimal"}

    def _build_file_dialog(self, title, directory, *, file_mode, accept_mode):
        dialog = QFileDialog(self, title, self._resolve_start_dir(directory))
        dialog.setFileMode(file_mode)
        dialog.setAcceptMode(accept_mode)
        dialog.setOption(QFileDialog.Option.DontResolveSymlinks, True)
        if file_mode == QFileDialog.FileMode.Directory:
            dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
        if platform.system() != "Windows":
            dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)
        urls = [QUrl.fromLocalFile(str(Path.home()))]
        for volume in volumes():
            url = QUrl.fromLocalFile(volume["path"])
            if url not in urls:
                urls.append(url)
        dialog.setSidebarUrls(urls)
        return dialog

    def _dialog_open_files(self, title, directory=""):
        if self._use_lightweight_picker():
            picker = PathPickerDialog(
                title=title,
                start_dir=self._resolve_start_dir(directory),
                mode="files",
                parent=self,
            )
            try:
                if picker.exec() == QDialog.DialogCode.Accepted:
                    if picker.selected_paths:
                        self._last_browse_dir = str(Path(picker.selected_paths[0]).parent)
                    return picker.selected_paths
                return []
            finally:
                picker.deleteLater()
        dialog = self._build_file_dialog(
            title,
            directory,
            file_mode=QFileDialog.FileMode.ExistingFiles,
            accept_mode=QFileDialog.AcceptMode.AcceptOpen,
        )
        try:
            if dialog.exec() == QFileDialog.DialogCode.Accepted:
                paths = dialog.selectedFiles()
                if paths:
                    self._last_browse_dir = str(Path(paths[0]).parent)
                return paths
            return []
        finally:
            dialog.deleteLater()

    def _dialog_existing_dir(self, title, directory=""):
        if self._use_lightweight_picker():
            picker = PathPickerDialog(
                title=title,
                start_dir=self._resolve_start_dir(directory),
                mode="dir",
                parent=self,
            )
            try:
                if picker.exec() == QDialog.DialogCode.Accepted and picker.selected_paths:
                    self._last_browse_dir = picker.selected_paths[0]
                    return picker.selected_paths[0]
                return ""
            finally:
                picker.deleteLater()
        dialog = self._build_file_dialog(
            title,
            directory,
            file_mode=QFileDialog.FileMode.Directory,
            accept_mode=QFileDialog.AcceptMode.AcceptOpen,
        )
        try:
            if dialog.exec() == QFileDialog.DialogCode.Accepted:
                paths = dialog.selectedFiles()
                if paths:
                    self._last_browse_dir = paths[0]
                    return paths[0]
            return ""
        finally:
            dialog.deleteLater()

    def _dialog_save_file(self, title, default_path, name_filter):
        target = Path(default_path)
        if self._use_lightweight_picker():
            picker = PathPickerDialog(
                title=title,
                start_dir=self._resolve_start_dir(str(target.parent)),
                mode="save",
                default_name=target.name,
                parent=self,
            )
            try:
                if picker.exec() == QDialog.DialogCode.Accepted and picker.selected_paths:
                    self._last_browse_dir = str(Path(picker.selected_paths[0]).parent)
                    return picker.selected_paths[0]
                return ""
            finally:
                picker.deleteLater()
        dialog = self._build_file_dialog(
            title,
            str(target.parent),
            file_mode=QFileDialog.FileMode.AnyFile,
            accept_mode=QFileDialog.AcceptMode.AcceptSave,
        )
        dialog.selectFile(target.name)
        dialog.setNameFilter(name_filter)
        try:
            if dialog.exec() == QFileDialog.DialogCode.Accepted:
                paths = dialog.selectedFiles()
                if paths:
                    self._last_browse_dir = str(Path(paths[0]).parent)
                    return paths[0]
            return ""
        finally:
            dialog.deleteLater()

    def _choose_source(self):
        paths = self._dialog_open_files("Chọn một hoặc nhiều tệp")
        self._add_paths(paths)

    def _choose_folder(self):
        path = self._dialog_existing_dir("Chọn thư mục nguồn")
        if path:
            self._add_paths([path])

    def _browse_drive(self):
        drive = self.drive_combo.currentData() or ""
        path = self._dialog_existing_dir("Chọn thư mục từ ổ đĩa", drive)
        if path:
            self._add_paths([path])

    def _browse_drive_files(self):
        drive = self.drive_combo.currentData() or ""
        paths = self._dialog_open_files("Chọn tệp từ ổ đĩa", drive)
        self._add_paths(paths)

    def _add_drive(self):
        path = self.drive_combo.currentData()
        if path:
            self._add_paths([path])

    def _add_typed_source(self):
        path = normalize_user_path(self.source_edit.text())
        if path:
            self._add_paths([path])
            self.source_edit.clear()

    def _remove_sources(self):
        for item in self.source_list.selectedItems():
            self.source_list.takeItem(self.source_list.row(item))
        self._sync_drive_checkboxes()
        self.scan_summary.setText("Nguồn đã thay đổi. Quét lại để cập nhật.")
        self.scan_table.hide()

    def _clear_sources(self):
        self.source_list.clear()
        self._sync_drive_checkboxes()
        self.scan_summary.setText("Đã xóa danh sách nguồn.")
        self.scan_table.hide()

    def _sources(self):
        values = [
            self.source_list.item(i).text() for i in range(self.source_list.count())
        ]
        typed = normalize_user_path(self.source_edit.text())
        if typed:
            values.append(typed)
        return values

    def _choose_archive(self):
        base = self._dialog_existing_dir(
            "Chọn nơi chứa thư mục bản sao mới",
            self.archive_edit.text().strip() or self.store.setting("backup_dir"),
        )
        if base:
            self.archive_edit.setText(
                str(Path(base) / datetime.now().strftime("Ban-sao-%Y%m%d-%H%M%S"))
            )

    def _choose_restore_archive(self):
        path = self._dialog_existing_dir(
            "Chọn thư mục bản sao",
            self.restore_archive_edit.text().strip() or self.store.setting("backup_dir"),
        )
        if path:
            self.restore_archive_edit.setText(path)
            self._show_metadata()

    def _show_metadata(self):
        try:
            data = read_folder_metadata(self.restore_archive_edit.text())
            self.metadata_label.setText(
                f"Tạo lúc {data.get('created_at', '—')} · {data.get('files', '—')} tệp · {format_bytes(data.get('bytes_original', 0))}"
            )
        except (OSError, ValueError, TypeError, YaoError) as exc:
            self.metadata_label.setText(str(exc))

    def _choose_restore_destination(self):
        path = self._dialog_existing_dir(
            "Chọn thư mục khôi phục",
            self.restore_destination_edit.text().strip()
            or self.store.setting("restore_dir"),
        )
        if path:
            self.restore_destination_edit.setText(path)

    def _verify_device_permissions(self, mode, sources, destination=""):
        report = preflight_permissions(mode, sources, destination)
        if report.denied:
            lines = "\n".join(f"• {item.path}: {item.detail}" for item in report.denied)
            QMessageBox.warning(
                self,
                "Thiếu quyền đọc / ghi thiết bị",
                f"Không thể tiếp tục trên {report.device_id}:\n\n{lines}",
            )
            return False
        if self._require_permission_prompt:
            username = self.current_user or "local"
            missing = missing_device_grants(
                self.store, username, report.device_id, report
            )
            if missing:
                action_label = {
                    "scan": "Quét nguồn dữ liệu",
                    "backup": "Đọc nguồn & ghi thư mục bản sao",
                    "restore": "Đọc bản sao & ghi thư mục khôi phục",
                }[mode]
                dialog = PermissionDialog(
                    username=username,
                    device_id=report.device_id,
                    action_label=action_label,
                    checks=missing,
                    parent=self,
                )
                try:
                    if dialog.exec() != QDialog.DialogCode.Accepted:
                        self.status.setText(
                            "Đã hủy tác vụ vì chưa phê duyệt quyền thiết bị."
                        )
                        return False
                    if dialog.remember_grant:
                        self.store.grant_device_permissions(
                            username,
                            report.device_id,
                            [(item.scope, item.path) for item in missing],
                        )
                        self._refresh_account_status()
                finally:
                    dialog.deleteLater()
        return True

    def _start_scan(self):
        sources = self._sources()
        if not sources:
            QMessageBox.warning(
                self, "Chưa chọn nguồn", "Thêm tệp, thư mục hoặc ổ đĩa trước khi quét."
            )
            return
        if not self._verify_device_permissions("scan", sources):
            return
        self._run_task("scan", sources, "", "")

    def _start_backup(self):
        sources, destination, password = (
            self._sources(),
            normalize_user_path(self.archive_edit.text()),
            self.password_edit.text(),
        )
        if not sources or not destination or not password:
            QMessageBox.warning(
                self,
                "Thiếu thông tin",
                "Chọn nguồn, thư mục bản sao mới và nhập mật khẩu.",
            )
            return
        if password != self.confirm_password.text():
            QMessageBox.warning(
                self, "Mật khẩu chưa khớp", "Nhập lại đúng mật khẩu bảo vệ bản sao."
            )
            return
        if not self._verify_device_permissions("backup", sources, destination):
            return
        self._run_task("backup", sources, destination, password)

    def _start_restore(self):
        source, destination, password = (
            normalize_user_path(self.restore_archive_edit.text()),
            normalize_user_path(self.restore_destination_edit.text()),
            self.restore_password_edit.text(),
        )
        if not source or not destination or not password:
            QMessageBox.warning(
                self,
                "Thiếu thông tin",
                "Chọn thư mục bản sao, thư mục đích và nhập mật khẩu.",
            )
            return
        if not self._verify_device_permissions("restore", [source], destination):
            return
        overwrite = self.conflict_combo.currentIndex() == 1
        if (
            overwrite
            and QMessageBox.question(
                self,
                "Xác nhận ghi đè",
                "Tệp trùng tên trong thư mục đích sẽ được thay thế. Tiếp tục?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self._run_task("restore", source, destination, password, overwrite=overwrite)

    def _run_task(self, mode, source, destination, password, overwrite=False):
        if self._thread is not None:
            return
        self._active = {
            "mode": mode,
            "destination": destination,
            "start": time.monotonic(),
        }
        self._event = threading.Event()
        for control in self._busy_controls:
            control.setEnabled(False)
        for checkbox in self._drive_checkboxes.values():
            checkbox.setEnabled(False)
        self.progress.show()
        self.cancel_button.setEnabled(True)
        self.cancel_button.show()
        self.status.setText(
            {
                "scan": "Đang quét nguồn…",
                "backup": "Đang tạo bản sao…",
                "restore": "Đang khôi phục…",
            }[mode]
        )
        worker = TaskWorker(
            mode, source, destination, password, self._event, overwrite, parent=self
        )
        self._thread = worker
        self._worker = worker
        worker.progress.connect(self._on_progress)
        worker.result.connect(self._task_result)
        worker.failed.connect(self._task_failed)
        worker.stopped.connect(self._task_cancelled)
        worker.finished.connect(self._cleanup_task)
        worker.start()

    @Slot(object, str)
    def _on_progress(self, count, path):
        self.status.setText(f"{format_bytes(count)} · {path[-120:]}")

    @Slot(object)
    def _task_result(self, result):
        if self._active["mode"] == "scan":
            self.scan_summary.setText(
                f"{result.files:,} tệp · {result.directories:,} thư mục · {format_bytes(result.bytes_total)} · bỏ qua {result.skipped} liên kết/tệp đặc biệt"
            )
            self.scan_table.setRowCount(len(result.preview))
            for row, (name, size) in enumerate(result.preview):
                self.scan_table.setItem(row, 0, QTableWidgetItem(name))
                self.scan_table.setItem(row, 1, QTableWidgetItem(format_bytes(size)))
            self.scan_table.show()
            self.status.setText("Quét hoàn tất. Kiểm tra phạm vi trước khi sao lưu.")
            return
        count = (
            result.bytes_read
            if self._active["mode"] == "backup"
            else result.bytes_written
        )
        message = f"Hoàn tất {result.files:,} tệp · {format_bytes(count)} · {result.elapsed_seconds:.2f} giây"
        self._record("success", message, result.files, count)
        self.status.setText(message)
        if not self._close_when_idle:
            QMessageBox.information(self, "Hoàn tất", message)

    @Slot(str)
    def _task_failed(self, message):
        self._record("failed", message)
        self.status.setText(f"Không thể hoàn tất: {message}")
        if self._active["mode"] == "scan":
            self.scan_summary.setText(f"Quét chưa hoàn tất: {message}")
        if not self._close_when_idle:
            QMessageBox.critical(self, "Không thể hoàn tất", message)

    @Slot()
    def _task_cancelled(self):
        self._record("cancelled", "Người dùng hủy tác vụ")
        self.status.setText("Đã hủy tác vụ.")

    def _record(self, status, message, files=0, byte_count=0):
        if self._active["mode"] != "scan":
            try:
                self.store.record(
                    kind=self._active["mode"],
                    destination=self._active["destination"],
                    status=status,
                    files=files,
                    byte_count=byte_count,
                    seconds=time.monotonic() - self._active["start"],
                    message=message,
                )
            except (OSError, sqlite3.Error) as exc:
                self.status.setText(f"Không lưu được lịch sử: {exc}")

    @Slot()
    def _cleanup_task(self):
        thread = self._thread
        self._worker = self._thread = None
        if thread:
            thread.wait(2000)
            thread.deleteLater()
        for control in self._busy_controls:
            control.setEnabled(True)
        for checkbox in self._drive_checkboxes.values():
            checkbox.setEnabled(True)
        self.progress.hide()
        self.cancel_button.hide()
        if self.clear_passwords.isChecked():
            self.password_edit.clear()
            self.confirm_password.clear()
            self.restore_password_edit.clear()
        self.refresh_dashboard()
        self.refresh_history()
        if self._close_when_idle:
            self.close()

    def _cancel(self):
        self._event.set()
        self.cancel_button.setEnabled(False)
        self.status.setText(
            "Đang dừng… Nếu đã bắt đầu ghi vào đích, ứng dụng sẽ hoàn tất bước ghi."
        )

    def closeEvent(self, event):
        if self._thread is not None:
            self._close_when_idle = True
            self._cancel()
            event.ignore()
        else:
            self._refresh_timer.stop()
            self._clock_timer.stop()
            self._volume_timer.stop()
            self._host_probe_timer.stop()
            if (
                self._device_scan_worker is not None
                and self._device_scan_worker.isRunning()
            ):
                self._device_scan_worker.wait(3000)
            event.accept()

    def _scan_new_devices(self):
        self._announce_next_host_scan = True
        self.status.setText("Đang quét thiết bị lưu trữ mới (USB, SSD, HDD, phân vùng)…")
        self._start_host_device_probe()

    def _start_host_device_probe(self):
        if (
            self._device_scan_worker is not None
            and self._device_scan_worker.isRunning()
        ):
            return
        self._device_scan_worker = _DeviceScanWorker(include_host=True, parent=self)
        self._device_scan_worker.scanned.connect(self._on_host_devices_scanned)
        self._device_scan_worker.start()

    def _on_host_devices_scanned(self, devices: list[dict]):
        manual = self._announce_next_host_scan
        self._announce_next_host_scan = False
        if not devices:
            if manual:
                self.status.setText("Không phát hiện thêm thiết bị mới.")
            return
        new_sig = [(d["path"], int(d["total"]), bool(d.get("mounted", True))) for d in devices]
        old_paths = {p for p, _, _ in self._known_host_sig}
        added = [d for d in devices if d["path"] not in old_paths]
        changed = new_sig != self._known_host_sig
        self._host_devices = devices
        self._known_host_sig = new_sig
        if changed or manual:
            if hasattr(self, "drive_combo"):
                self._refresh_drives()
            self.refresh_dashboard()
        if added and (old_paths or manual):
            summary = ", ".join(
                f"{d.get('host_path') or d['path']} [{d.get('kind', 'Ổ đĩa')}]"
                for d in added
            )
            self.status.setText(f"Phát hiện thiết bị lưu trữ mới: {summary}")
        elif manual:
            removable = [
                f"{d.get('host_path') or d['path']} [{d.get('kind')}{' · chưa mount WSL' if d.get('needs_mount') else ''}]"
                for d in devices
                if d.get("removable") or d.get("needs_mount")
            ]
            if removable:
                self.status.setText(
                    f"Đã quét {len(devices)} ổ đĩa · Thiết bị ngoài: {', '.join(removable)}"
                )
            else:
                self.status.setText(
                    f"Đã quét xong {len(devices)} ổ đĩa / phân vùng (USB, SSD, HDD)."
                )

    def _check_volume_changes(self):
        current = volumes()
        sig = [(v["path"], v["total"]) for v in current]
        if sig == self._known_volume_sig:
            return
        old_paths = {p for p, _ in self._known_volume_sig}
        new_paths = {p for p, _ in sig}
        added = sorted(new_paths - old_paths)
        removed = sorted(old_paths - new_paths)
        self._known_volume_sig = sig
        if hasattr(self, "drive_combo"):
            self._refresh_drives()
        self.refresh_dashboard()
        if added:
            self.status.setText(
                f"Phát hiện ổ / phân vùng mới kết nối: {', '.join(added)}"
            )
        elif removed:
            self.status.setText(
                f"Đã ngắt kết nối ổ / phân vùng: {', '.join(removed)}"
            )

    def _open_device_inspector(self):
        def _browse_drive(path: str):
            self.navigate(1)
            chosen = self._dialog_existing_dir("Chọn thư mục từ thiết bị lưu trữ", path)
            if chosen:
                self._add_paths([chosen])

        dialog = DeviceInspectorDialog(
            store=self.store,
            username=self.current_user,
            on_browse_drive=_browse_drive,
            initial_devices=self._host_devices or None,
            parent=self,
        )
        try:
            dialog.exec()
            if dialog._devices:
                self._host_devices = list(dialog._devices)
        finally:
            dialog.deleteLater()
            if hasattr(self, "drive_combo"):
                self._refresh_drives()
            self.refresh_dashboard()

    def refresh_dashboard(self):
        if not hasattr(self, "metrics"):
            return
        rows = self.store.history()
        backup = [r for r in rows if r["kind"] == "backup" and r["status"] == "success"]
        restore = [
            r for r in rows if r["kind"] == "restore" and r["status"] == "success"
        ]
        profile = device_profile()
        device_id = current_device_id()
        account_key = self.current_user or "local"
        grants = self.store.list_device_permissions(account_key, device_id)
        for widget, value in zip(
            self.metrics,
            [
                str(len(backup)),
                format_bytes(sum(r["bytes"] for r in backup)),
                str(len(restore)),
                "100%" if (backup or restore) else "Sẵn sàng",
            ],
        ):
            widget.setText(value)
        user_text = self.current_user or "cục bộ"
        self.system_detail.setText(
            f"Thiết bị: {profile['hostname']} · {profile['os_short']} ({profile['arch']} · {profile['cpus']} CPU) · Mã {profile['fingerprint']}\n"
            f"Tài khoản: {user_text} · Đã cấp quyền {len(grants)} vùng lưu trữ"
        )
        self.chart.set_history(rows)
        while self.disk_layout.count():
            item = self.disk_layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        granted_paths = {row["path"] for row in grants}
        host_by_path = {d["path"]: d for d in self._host_devices}
        display_vols = list(volumes())
        seen_paths = {v["path"] for v in display_vols}
        for dev in self._host_devices:
            if dev["path"] not in seen_paths:
                display_vols.append(dev)
        for volume in display_vols:
            vpath = volume["path"]
            enriched = host_by_path.get(vpath, volume)
            kind = enriched.get("kind") or volume.get("kind") or "Ổ đĩa"
            host_p = enriched.get("host_path") or vpath
            label_p = f"{host_p} ({vpath})" if host_p != vpath and enriched.get("needs_mount") else vpath
            if enriched.get("needs_mount"):
                perm_tag = "Chưa mount WSL"
            elif vpath in granted_paths:
                perm_tag = "Đã cấp quyền"
            else:
                perm_tag = "Chưa phê duyệt"
            disk_lbl = QLabel(
                f"{label_p} [{kind}] · {format_bytes(volume['free'])} trống / {format_bytes(volume['total'])} · {perm_tag}",
                objectName="muted",
            )
            disk_lbl.setWordWrap(True)
            self.disk_layout.addWidget(disk_lbl)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setRange(0, 100)
            bar.setValue(round(100 * (1 - volume["free"] / volume["total"])))
            self.disk_layout.addWidget(bar)
        while self.recent_audit_layout.count():
            item = self.recent_audit_layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        for entry in rows[:3]:
            kind_label = "Sao lưu" if entry["kind"] == "backup" else "Khôi phục"
            status_label = {
                "success": "Hoàn tất",
                "failed": "Thất bại",
                "cancelled": "Đã hủy",
            }[entry["status"]]
            item_label = QLabel(
                f"• [{entry['created'][:19].replace('T', ' ')}] {kind_label} ({status_label}): {entry['message']}",
                objectName="muted",
            )
            item_label.setWordWrap(True)
            self.recent_audit_layout.addWidget(item_label)
        if rows:
            self.recent_label.setText(
                f"Gần nhất: {rows[0]['created']} · {rows[0]['message']}"
            )
            self.recent_label.show()
        else:
            self.recent_label.setText("Chưa có sự kiện nào được ghi nhận trên thiết bị này.")
            self.recent_label.show()

    def refresh_history(self):
        self._history = self.store.history()
        self.history_table.setRowCount(len(self._history))
        for row, entry in enumerate(self._history):
            values = [
                entry["created"][:19].replace("T", " "),
                "Sao lưu" if entry["kind"] == "backup" else "Khôi phục",
                {"success": "Hoàn tất", "failed": "Thất bại", "cancelled": "Đã hủy"}[
                    entry["status"]
                ],
                entry["files"],
                format_bytes(entry["bytes"]),
                f"{entry['seconds']:.2f}",
            ]
            for column, value in enumerate(values):
                self.history_table.setItem(row, column, QTableWidgetItem(str(value)))
        self._history_selection()

    def _selected_history(self):
        row = self.history_table.currentRow()
        return self._history[row] if 0 <= row < len(self._history) else None

    def _history_selection(self):
        entry = self._selected_history()
        self.history_open.setEnabled(bool(entry))
        self.history_restore.setEnabled(
            bool(entry and entry["kind"] == "backup" and entry["status"] == "success")
        )
        self.history_detail.setText(
            f"{entry['destination']}\n{entry['message']}"
            if entry
            else "Chọn một dòng để xem chi tiết."
        )

    def _open_history(self):
        entry = self._selected_history()
        if entry:
            path = Path(entry["destination"])
            QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(path if path.is_dir() else path.parent))
            )

    def _restore_history(self):
        entry = self._selected_history()
        if entry and self._thread is None:
            self.restore_archive_edit.setText(entry["destination"])
            self._show_metadata()
            self.navigate(2)

    def _export_history(self):
        path = self._dialog_save_file(
            "Xuất lịch sử", str(Path.home() / "lich-su-yao.csv"), "CSV (*.csv)"
        )
        if not path:
            return
        try:
            with Path(path).open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=[
                        "id",
                        "created",
                        "kind",
                        "destination",
                        "status",
                        "files",
                        "bytes",
                        "seconds",
                        "message",
                    ],
                )
                writer.writeheader()
                writer.writerows(self._history)
            self.status.setText(f"Đã xuất lịch sử: {path}")
        except OSError as exc:
            QMessageBox.warning(self, "Không thể xuất", str(exc))

    def _pick_setting(self, edit):
        path = self._dialog_existing_dir("Chọn thư mục mặc định", edit.text())
        if path:
            edit.setText(path)

    def _save_settings(self):
        try:
            self.store.save_settings(
                {
                    "backup_dir": normalize_user_path(self.default_backup.text()),
                    "restore_dir": normalize_user_path(self.default_restore.text()),
                    "clear_passwords": self.clear_passwords.isChecked(),
                    "google_client_id": self.google_client_id_edit.text().strip(),
                }
            )
            self.settings_status.setText("Đã lưu cài đặt trên máy này.")
        except (OSError, sqlite3.Error) as exc:
            self.settings_status.setText(f"Không lưu được: {exc}")

    def _refresh_account_status(self):
        device_id = current_device_id()
        account_key = self.current_user or "local"
        grants = self.store.list_device_permissions(account_key, device_id)
        if self.current_user:
            self.sidebar_user_label.setText(f"Tài khoản: {self.current_user}")
            self.account_action_button.setText("Đổi tài khoản")
        else:
            self.sidebar_user_label.setText("Chưa đăng nhập")
            self.account_action_button.setText("Đăng nhập / Đăng ký")
        if hasattr(self, "account_summary"):
            user_text = self.current_user or "Chưa đăng nhập"
            self.account_summary.setText(
                f"Tài khoản hiện tại: {user_text}\n"
                f"Thiết bị: {device_id}\n"
                f"Quyền đã phê duyệt trên thiết bị: {len(grants)} đường dẫn"
            )

    def authenticate(self):
        dialog = AuthDialog(self.store, self if self.isVisible() else None)
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted and dialog.authenticated_user:
                self.current_user = dialog.authenticated_user
                self._refresh_account_status()
                self.status.setText(f"Đã đăng nhập với tài khoản {self.current_user}.")
                return True
            return False
        finally:
            dialog.deleteLater()

    def _switch_or_logout_account(self):
        if self._thread is not None:
            QMessageBox.information(
                self, "Đang xử lý", "Vui lòng đợi tác vụ hiện tại hoàn tất trước."
            )
            return
        self.current_user = ""
        self._refresh_account_status()
        if not self.authenticate() and self._require_auth:
            self.close()

    def _change_account_password(self):
        if not self.current_user and not self.authenticate():
            return
        dialog = ChangePasswordDialog(self.store, self.current_user, self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def _revoke_device_permissions(self):
        account_key = self.current_user or "local"
        device_id = current_device_id()
        self.store.revoke_device_permissions(account_key, device_id)
        self._refresh_account_status()
        self.settings_status.setText(
            "Đã thu hồi toàn bộ quyền đọc/ghi đã ghi nhớ trên thiết bị này."
        )


def run():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)
    app.setOrganizationName("Yao")
    app.setApplicationName("Yao")
    app.setWindowIcon(brand_icon())
    app.setFont(resolve_ui_font(10))
    app.setStyleSheet(STYLESHEET)
    show_startup_splash()
    window = MainWindow(require_auth=True, require_permission_prompt=True)
    if not window.authenticate():
        window.close()
        window.deleteLater()
        return 0
    window.show()
    return app.exec()
