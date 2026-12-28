"""Wayland-safe combo box and lightweight os.scandir file/folder picker."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from yao.sources import normalize_user_path

from .widgets import format_bytes, volumes


class SafeComboBox(QComboBox):
    """QComboBox that avoids QtWayland xdg_popup freezes on WSLg."""

    def showPopup(self) -> None:
        app = QApplication.instance()
        if app is not None and app.platformName() == "wayland":
            self._show_wayland_dialog()
            return
        super().showPopup()

    def _show_wayland_dialog(self) -> None:
        if self.count() == 0:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Chọn mục")
        dialog.setModal(True)
        dialog.resize(max(self.width(), 360), min(320, 72 + self.count() * 40))
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)
        list_widget = QListWidget()
        for idx in range(self.count()):
            list_widget.addItem(self.itemText(idx))
        if 0 <= self.currentIndex() < self.count():
            list_widget.setCurrentRow(self.currentIndex())

        def accept_row() -> None:
            row = list_widget.currentRow()
            if 0 <= row < self.count():
                self.setCurrentIndex(row)
            dialog.accept()

        list_widget.itemClicked.connect(lambda _item: accept_row())
        list_widget.itemActivated.connect(lambda _item: accept_row())
        layout.addWidget(list_widget, 1)

        cancel_btn = QPushButton("Đóng")
        cancel_btn.clicked.connect(dialog.reject)
        layout.addWidget(cancel_btn)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()


class PathPickerDialog(QDialog):
    """Fast, non-blocking directory/file/save picker backed by os.scandir."""

    def __init__(
        self,
        *,
        title: str,
        start_dir: str,
        mode: str,
        default_name: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.mode = mode  # "dir", "file", "files", "save"
        self.selected_paths: list[str] = []
        self._current_dir = self._resolve_initial_dir(start_dir)
        self._entries: list[tuple[bool, str, str, int]] = []
        self._dir_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon)
        self._file_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)

        self.setWindowTitle(title)
        self.setModal(True)
        self.resize(780, 520)
        self._build_ui(default_name)
        self._load_directory(self._current_dir)

    @staticmethod
    def _resolve_initial_dir(raw: str) -> Path:
        text = normalize_user_path(raw)
        if text:
            candidate = Path(text).expanduser()
            if candidate.is_dir():
                return candidate
            if candidate.parent.is_dir():
                return candidate.parent
        return Path.home()

    def _build_ui(self, default_name: str) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        top = QHBoxLayout()
        self.up_button = QPushButton("Lên")
        self.up_button.clicked.connect(self._go_up)
        top.addWidget(self.up_button)

        self.path_edit = QLineEdit(str(self._current_dir))
        self.path_edit.returnPressed.connect(self._go_to_typed)
        top.addWidget(self.path_edit, 1)

        go_button = QPushButton("Đi tới")
        go_button.clicked.connect(self._go_to_typed)
        top.addWidget(go_button)

        if self.mode in {"dir", "save"}:
            mkdir_btn = QPushButton("Thư mục mới")
            mkdir_btn.clicked.connect(self._create_subfolder)
            top.addWidget(mkdir_btn)
        root.addLayout(top)

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Lọc nhanh theo tên tệp / thư mục…")
        self.filter_edit.textChanged.connect(self._render_entries)
        root.addWidget(self.filter_edit)

        body = QHBoxLayout()
        body.setSpacing(12)

        sidebar = QFrame(objectName="soft-box")
        sidebar.setFixedWidth(185)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(10, 10, 10, 10)
        side_layout.setSpacing(6)
        side_layout.addWidget(QLabel("Ổ đĩa & Vị trí", objectName="muted"))

        quick_locations: list[tuple[str, str]] = [("Thư mục cá nhân", str(Path.home()))]
        seen = {str(Path.home())}
        for volume in volumes():
            vpath = volume["path"]
            if vpath not in seen:
                quick_locations.append((vpath, vpath))
                seen.add(vpath)
        for label, loc in quick_locations:
            btn = QPushButton(label)
            btn.setStyleSheet("text-align: left; padding: 8px 10px;")
            btn.clicked.connect(lambda _checked=False, p=loc: self._load_directory(Path(p)))
            side_layout.addWidget(btn)
        side_layout.addStretch()
        body.addWidget(sidebar)

        self.list_widget = QListWidget()
        if self.mode == "files":
            self.list_widget.setSelectionMode(
                QAbstractItemView.SelectionMode.ExtendedSelection
            )
        else:
            self.list_widget.setSelectionMode(
                QAbstractItemView.SelectionMode.SingleSelection
            )
        self.list_widget.itemDoubleClicked.connect(self._on_item_activated)
        self.list_widget.itemSelectionChanged.connect(self._update_status)
        body.addWidget(self.list_widget, 1)
        root.addLayout(body, 1)

        if self.mode == "save":
            name_row = QHBoxLayout()
            name_row.addWidget(QLabel("Tên tệp lưu:", objectName="muted"))
            self.filename_edit = QLineEdit(default_name)
            name_row.addWidget(self.filename_edit, 1)
            root.addLayout(name_row)

        footer = QHBoxLayout()
        self.status_label = QLabel("", objectName="muted")
        self.status_label.setWordWrap(True)
        footer.addWidget(self.status_label, 1)

        cancel_btn = QPushButton("Hủy")
        cancel_btn.clicked.connect(self.reject)
        footer.addWidget(cancel_btn)

        action_text = {
            "dir": "Chọn thư mục",
            "file": "Chọn tệp",
            "files": "Chọn tệp",
            "save": "Lưu tệp",
        }[self.mode]
        self.confirm_button = QPushButton(action_text, objectName="primary")
        self.confirm_button.clicked.connect(self._confirm)
        footer.addWidget(self.confirm_button)
        root.addLayout(footer)

    def _load_directory(self, directory: Path) -> None:
        if not directory.is_dir():
            QMessageBox.warning(self, "Không mở được", f"Thư mục không tồn tại: {directory}")
            return
        entries: list[tuple[bool, str, str, int]] = []
        try:
            with os.scandir(directory) as it:
                for entry in it:
                    name = entry.name
                    try:
                        is_dir = entry.is_dir(follow_symlinks=False)
                        size = 0 if is_dir else entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
                    if self.mode == "dir" and not is_dir:
                        continue
                    entries.append((is_dir, name, entry.path, size))
        except PermissionError:
            QMessageBox.warning(
                self, "Thiếu quyền đọc", f"Hệ điều hành từ chối đọc thư mục: {directory}"
            )
            return
        except OSError as exc:
            QMessageBox.warning(self, "Không đọc được", str(exc))
            return

        entries.sort(key=lambda item: (not item[0], item[1].casefold()))
        self._current_dir = directory
        self._entries = entries
        self.path_edit.setText(str(directory))
        self.filter_edit.clear()
        self._render_entries()

    def _render_entries(self) -> None:
        query = self.filter_edit.text().strip().casefold()
        self.list_widget.clear()
        for is_dir, name, path, size in self._entries:
            if query and query not in name.casefold():
                continue
            label = name if is_dir else f"{name}  ({format_bytes(size)})"
            item = QListWidgetItem(
                self._dir_icon if is_dir else self._file_icon, label
            )
            item.setData(Qt.ItemDataRole.UserRole, (is_dir, path, name))
            self.list_widget.addItem(item)
        self._update_status()

    def _update_status(self) -> None:
        selected = self.list_widget.selectedItems()
        if self.mode == "dir":
            if selected:
                _is_dir, path, _name = selected[0].data(Qt.ItemDataRole.UserRole)
                self.status_label.setText(f"Đang chọn: {path}")
            else:
                self.status_label.setText(f"Thư mục hiện tại: {self._current_dir}")
        elif self.mode == "file":
            files = [
                item.data(Qt.ItemDataRole.UserRole)[1]
                for item in selected
                if not item.data(Qt.ItemDataRole.UserRole)[0]
            ]
            self.status_label.setText(
                f"Đang chọn: {files[0]}"
                if files
                else "Chọn một tệp bản sao (.yaf, .yao) hoặc nhấn đúp để mở thư mục."
            )
        elif self.mode == "files":
            files = [
                item.data(Qt.ItemDataRole.UserRole)[1]
                for item in selected
                if not item.data(Qt.ItemDataRole.UserRole)[0]
            ]
            self.status_label.setText(
                f"Đã chọn {len(files)} tệp" if files else "Chọn một hoặc nhiều tệp (nhấn đúp để mở thư mục)."
            )
        else:
            if selected:
                is_dir, _path, name = selected[0].data(Qt.ItemDataRole.UserRole)
                if not is_dir:
                    self.filename_edit.setText(name)
            self.status_label.setText(f"Lưu tại: {self._current_dir}")

    def _on_item_activated(self, item: QListWidgetItem) -> None:
        is_dir, path, _name = item.data(Qt.ItemDataRole.UserRole)
        if is_dir:
            self._load_directory(Path(path))
        elif self.mode in {"file", "files"}:
            self.selected_paths = [path]
            self.accept()
        elif self.mode == "save":
            self._confirm()

    def _go_up(self) -> None:
        parent = self._current_dir.parent
        if parent != self._current_dir:
            self._load_directory(parent)

    def _go_to_typed(self) -> None:
        raw = normalize_user_path(self.path_edit.text())
        if raw:
            self._load_directory(Path(raw).expanduser())

    def _create_subfolder(self) -> None:
        name, ok = QInputDialog.getText(
            self, "Tạo thư mục mới", "Tên thư mục mới:"
        )
        cleaned = name.strip()
        if not ok or not cleaned:
            return
        if "/" in cleaned or "\\" in cleaned or cleaned in {".", ".."}:
            QMessageBox.warning(self, "Tên không hợp lệ", "Vui lòng nhập tên thư mục đơn giản.")
            return
        target = self._current_dir / cleaned
        try:
            target.mkdir(parents=False, exist_ok=False)
        except OSError as exc:
            QMessageBox.warning(self, "Không tạo được", str(exc))
            return
        self._load_directory(target)

    def _confirm(self) -> None:
        selected = self.list_widget.selectedItems()
        if self.mode == "dir":
            if selected:
                _is_dir, path, _name = selected[0].data(Qt.ItemDataRole.UserRole)
                self.selected_paths = [path]
            else:
                self.selected_paths = [str(self._current_dir)]
            self.accept()
            return

        if self.mode in {"file", "files"}:
            files = [
                item.data(Qt.ItemDataRole.UserRole)[1]
                for item in selected
                if not item.data(Qt.ItemDataRole.UserRole)[0]
            ]
            if not files and len(selected) == 1 and selected[0].data(Qt.ItemDataRole.UserRole)[0]:
                self._load_directory(Path(selected[0].data(Qt.ItemDataRole.UserRole)[1]))
                return
            if not files:
                prompt = (
                    "Hãy chọn một tệp bản sao (.yaf/.yao) để tiếp tục."
                    if self.mode == "file"
                    else "Hãy chọn ít nhất một tệp để tiếp tục."
                )
                QMessageBox.information(self, "Chưa chọn tệp", prompt)
                return
            self.selected_paths = [files[0]] if self.mode == "file" else files
            self.accept()
            return

        filename = self.filename_edit.text().strip()
        if not filename or "/" in filename or "\\" in filename:
            QMessageBox.warning(self, "Thiếu tên tệp", "Vui lòng nhập tên tệp hợp lệ.")
            return
        self.selected_paths = [str(self._current_dir / filename)]
        self.accept()
