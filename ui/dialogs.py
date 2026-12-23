"""Dialogs for local account authentication, password updates and device permissions."""

from __future__ import annotations

import os

from PySide6.QtCore import QThread, QTimer, Signal, Slot
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from yao.auth import (
    LocalAuthServer,
    authenticate_local_user,
    change_local_password,
    open_url_in_browser,
    register_local_user,
)
from yao.permissions import PermissionCheck, current_device_id, device_profile
from yao.state import StateStore

from .branding import APP_NAME, YaoLogoWidget, load_jetbrains_mono
from .widgets import attach_password_toggle, format_bytes, volumes


def resolve_ui_font(point_size: int = 10) -> QFont:
    """Load bundled JetBrains Mono fonts and return the configured UI font."""
    return load_jetbrains_mono(point_size)


class _AuthWorker(QThread):
    """Run Argon2id account registration or verification off the GUI thread."""

    succeeded = Signal(str)
    failed = Signal(str)

    def __init__(
        self, store: StateStore, mode: str, username: str, password: str, parent=None
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.mode = mode
        self.username = username
        self.password = password

    def run(self) -> None:
        try:
            if self.mode == "register":
                authed = register_local_user(self.store, self.username, self.password)
            else:
                authed = authenticate_local_user(
                    self.store, self.username, self.password
                )
            self.succeeded.emit(authed)
        except ValueError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # noqa: BLE001 -- report unexpected auth worker errors safely.
            self.failed.emit(str(exc))
        finally:
            self.password = ""


class AuthDialog(QDialog):
    """Streamlined authentication dialog with Chrome localhost SSO and background Argon2id."""

    _browser_authenticated = Signal(str)

    def __init__(self, store: StateStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self.authenticated_user: str = ""
        self._auto_opened = False
        self._auth_thread: QThread | None = None
        self._auth_worker: _AuthWorker | None = None
        self._local_mode = "login" if store.has_users() else "register"
        self._device_label = current_device_id()
        google_client_id = (
            os.environ.get("YAO_GOOGLE_CLIENT_ID")
            or store.setting("google_client_id", "")
        )
        google_client_secret = (
            os.environ.get("YAO_GOOGLE_CLIENT_SECRET")
            or store.setting("google_client_secret", "")
        )
        self._server = LocalAuthServer(
            store,
            device_label=self._device_label,
            on_authenticated=self._browser_authenticated.emit,
            google_client_id=google_client_id,
            google_client_secret=google_client_secret,
        )
        self.setWindowTitle(f"{APP_NAME} · Mở khóa thiết bị")
        self.setModal(True)
        self.resize(540, 560)
        self._browser_authenticated.connect(self._accept_from_browser)
        self._build_ui()
        self._server.start()
        self.auth_url_edit.setText(self._server.url)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        hero = QFrame(objectName="hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(18, 16, 18, 16)
        hero_layout.setSpacing(14)
        hero_layout.addWidget(YaoLogoWidget(48, show_wordmark=False))
        hero_text = QVBoxLayout()
        hero_text.setSpacing(3)
        hero_text.addWidget(
            QLabel(f"{APP_NAME} · Mở khóa thiết bị", objectName="hero-title")
        )
        device_note = QLabel(f"Thiết bị: {self._device_label}")
        device_note.setWordWrap(True)
        hero_text.addWidget(device_note)
        hero_layout.addLayout(hero_text, 1)
        root.addWidget(hero)

        self.mode_stack = QStackedWidget()
        self.mode_stack.addWidget(self._build_chrome_page())
        self.mode_stack.addWidget(self._build_local_page())
        root.addWidget(self.mode_stack, 1)

    def _build_chrome_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        card = QFrame(objectName="card")
        inside = QVBoxLayout(card)
        inside.setContentsMargins(20, 18, 20, 18)
        inside.setSpacing(10)

        head = QHBoxLayout()
        head.addWidget(QLabel("Xác thực qua Chrome", objectName="section-title"))
        head.addStretch()
        self.chrome_badge = QLabel("Sẵn sàng", objectName="pill")
        head.addWidget(self.chrome_badge)
        inside.addLayout(head)

        info = QLabel(
            "Mở liên kết cục bộ 127.0.0.1 trên Chrome để đăng nhập hoặc tạo tài khoản và tự động mở khóa ứng dụng."
        )
        info.setObjectName("muted")
        info.setWordWrap(True)
        inside.addWidget(info)

        url_row = QHBoxLayout()
        self.auth_url_edit = QLineEdit()
        self.auth_url_edit.setReadOnly(True)
        url_row.addWidget(self.auth_url_edit, 1)
        self.copy_url_button = QPushButton("Sao chép")
        self.copy_url_button.clicked.connect(self._copy_url)
        url_row.addWidget(self.copy_url_button)
        inside.addLayout(url_row)

        self.open_browser_button = QPushButton(
            "Mở trình duyệt & Xác thực ngay", objectName="primary"
        )
        self.open_browser_button.clicked.connect(self._open_browser)
        inside.addWidget(self.open_browser_button)

        self.google_login_button = QPushButton("Đăng nhập bằng Google (OAuth 2.0)")
        self.google_login_button.clicked.connect(self._start_google_login)
        inside.addWidget(self.google_login_button)

        self.browser_status = QLabel("Đang chờ xác thực…", objectName="muted")
        self.browser_status.setWordWrap(True)
        inside.addWidget(self.browser_status)
        layout.addWidget(card)

        self.to_local_button = QPushButton(
            "Hoặc đăng nhập / tạo tài khoản trực tiếp tại đây →"
        )
        self.to_local_button.clicked.connect(lambda: self.mode_stack.setCurrentIndex(1))
        layout.addWidget(self.to_local_button)
        layout.addStretch()
        return page

    def _build_local_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        card = QFrame(objectName="card")
        inside = QVBoxLayout(card)
        inside.setContentsMargins(22, 20, 22, 20)
        inside.setSpacing(12)

        toggle_row = QHBoxLayout()
        toggle_row.setSpacing(8)
        self.login_mode_btn = QPushButton("Đăng nhập")
        self.login_mode_btn.setCheckable(True)
        self.register_mode_btn = QPushButton("Tạo tài khoản")
        self.register_mode_btn.setCheckable(True)
        self.login_mode_btn.clicked.connect(lambda: self._set_local_mode("login"))
        self.register_mode_btn.clicked.connect(lambda: self._set_local_mode("register"))
        toggle_row.addWidget(self.login_mode_btn, 1)
        toggle_row.addWidget(self.register_mode_btn, 1)
        inside.addLayout(toggle_row)

        self.local_stack = QStackedWidget()
        self.local_stack.addWidget(self._build_login_pane())
        self.local_stack.addWidget(self._build_register_pane())
        inside.addWidget(self.local_stack)

        self.local_status = QLabel(
            "Xác thực Argon2id chạy ở luồng nền, không gây giật lag.",
            objectName="muted",
        )
        self.local_status.setWordWrap(True)
        inside.addWidget(self.local_status)
        layout.addWidget(card)

        self.to_chrome_button = QPushButton("← Quay lại xác thực qua trình duyệt")
        self.to_chrome_button.clicked.connect(lambda: self.mode_stack.setCurrentIndex(0))
        layout.addWidget(self.to_chrome_button)
        layout.addStretch()
        self._set_local_mode(self._local_mode)
        return page

    def _build_login_pane(self) -> QWidget:
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.setSpacing(10)
        self.login_user = QLineEdit()
        self.login_user.setPlaceholderText("Tên tài khoản")
        self.login_pass = QLineEdit()
        self.login_pass.setPlaceholderText("Mật khẩu tài khoản")
        attach_password_toggle(self.login_pass)
        self.login_pass.returnPressed.connect(self._submit_login)
        layout.addWidget(QLabel("Tên tài khoản", objectName="muted"))
        layout.addWidget(self.login_user)
        layout.addWidget(QLabel("Mật khẩu", objectName="muted"))
        layout.addWidget(self.login_pass)
        layout.addSpacing(4)
        self.login_button = QPushButton("Đăng nhập tại đây", objectName="primary")
        self.login_button.clicked.connect(self._submit_login)
        layout.addWidget(self.login_button)
        layout.addStretch()
        return pane

    def _build_register_pane(self) -> QWidget:
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.setSpacing(10)
        self.reg_user = QLineEdit()
        self.reg_user.setPlaceholderText("Tên tài khoản (3–40 ký tự)")
        self.reg_pass = QLineEdit()
        self.reg_pass.setPlaceholderText("Mật khẩu (tối thiểu 6 ký tự)")
        attach_password_toggle(self.reg_pass)
        self.reg_confirm = QLineEdit()
        self.reg_confirm.setPlaceholderText("Nhập lại mật khẩu")
        attach_password_toggle(self.reg_confirm)
        self.reg_confirm.returnPressed.connect(self._submit_register)
        layout.addWidget(QLabel("Tên tài khoản mới", objectName="muted"))
        layout.addWidget(self.reg_user)
        layout.addWidget(QLabel("Mật khẩu", objectName="muted"))
        layout.addWidget(self.reg_pass)
        layout.addWidget(QLabel("Xác nhận mật khẩu", objectName="muted"))
        layout.addWidget(self.reg_confirm)
        layout.addSpacing(4)
        self.register_button = QPushButton(
            "Tạo tài khoản & Đăng nhập", objectName="primary"
        )
        self.register_button.clicked.connect(self._submit_register)
        layout.addWidget(self.register_button)
        layout.addStretch()
        return pane

    def _set_local_mode(self, mode: str) -> None:
        self._local_mode = mode
        is_login = mode == "login"
        self.login_mode_btn.setChecked(is_login)
        self.register_mode_btn.setChecked(not is_login)
        self.login_mode_btn.setObjectName("primary" if is_login else "secondary")
        self.register_mode_btn.setObjectName("secondary" if is_login else "primary")
        self.login_mode_btn.style().unpolish(self.login_mode_btn)
        self.login_mode_btn.style().polish(self.login_mode_btn)
        self.register_mode_btn.style().unpolish(self.register_mode_btn)
        self.register_mode_btn.style().polish(self.register_mode_btn)
        self.local_stack.setCurrentIndex(0 if is_login else 1)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._auto_opened:
            self._auto_opened = True
            app = QApplication.instance()
            platform_name = app.platformName() if app else ""
            if platform_name not in {"offscreen", "minimal"}:
                QTimer.singleShot(150, self._open_browser)

    def _open_browser(self) -> None:
        opened, browser_name = open_url_in_browser(self._server.url)
        if opened:
            self.chrome_badge.setText(f"Đang chờ ({browser_name})…")
            self.browser_status.setText(
                f"Đã mở {browser_name}. Hoàn tất đăng nhập/tạo tài khoản để tự động quay lại."
            )
        else:
            self.chrome_badge.setText("Không có trình duyệt")
            self.browser_status.setText(
                "Máy không có trình duyệt khả dụng; bạn có thể sao chép link trên hoặc dùng form trực tiếp bên dưới."
            )

    def _start_google_login(self) -> None:
        client_id = self._server.google_client_id
        if not client_id:
            entered, ok = QInputDialog.getText(
                self,
                "Cấu hình Google OAuth 2.0",
                "Nhập Google OAuth Desktop Client ID (dạng *.apps.googleusercontent.com):",
            )
            if not ok or not entered.strip():
                return
            client_id = entered.strip()
            self._server.google_client_id = client_id
            self.store.save_settings({"google_client_id": client_id})
        url = self._server.google_auth_url()
        opened, browser_name = open_url_in_browser(url)
        if opened:
            self.chrome_badge.setText("Đang chờ Google…")
            self.browser_status.setText(
                f"Đã mở Google Sign-In trên {browser_name}. Chọn tài khoản Google để quay lại Yao."
            )
        else:
            self.chrome_badge.setText("Không có trình duyệt")
            self.browser_status.setText(
                "Không tự mở được trình duyệt cho Google Sign-In; hãy kiểm tra trình duyệt mặc định hoặc đăng nhập cục bộ."
            )

    def _copy_url(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self._server.url)
        self.browser_status.setText("Đã sao chép liên kết xác thực vào bộ nhớ tạm.")

    @Slot(str)
    def _accept_from_browser(self, username: str) -> None:
        self.chrome_badge.setText("Đã xác thực!")
        self.authenticated_user = username
        self.accept()

    def _set_local_busy(self, busy: bool, status: str) -> None:
        self.login_button.setEnabled(not busy)
        self.register_button.setEnabled(not busy)
        self.to_chrome_button.setEnabled(not busy)
        self.local_status.setText(status)

    def _run_local_auth(self, mode: str, username: str, password: str) -> None:
        if self._auth_thread is not None:
            return
        self._set_local_busy(True, "Đang xử lý Argon2id trên luồng nền…")
        worker = _AuthWorker(self.store, mode, username, password, parent=self)
        self._auth_thread = worker
        self._auth_worker = worker
        worker.succeeded.connect(self._on_local_auth_ok)
        worker.failed.connect(self._on_local_auth_error)
        worker.finished.connect(self._cleanup_auth_thread)
        worker.start()

    @Slot(str)
    def _on_local_auth_ok(self, username: str) -> None:
        self.authenticated_user = username
        self.accept()

    @Slot(str)
    def _on_local_auth_error(self, message: str) -> None:
        self.local_status.setText(message)
        QMessageBox.warning(self, "Không thể xác thực", message)

    @Slot()
    def _cleanup_auth_thread(self) -> None:
        thread = self._auth_thread
        self._auth_thread = None
        self._auth_worker = None
        if thread is not None:
            thread.wait(2000)
            thread.deleteLater()
        self._set_local_busy(
            False, "Xác thực Argon2id chạy ở luồng nền, không gây giật lag."
        )

    def _submit_login(self) -> None:
        self._run_local_auth("login", self.login_user.text(), self.login_pass.text())

    def _submit_register(self) -> None:
        password = self.reg_pass.text()
        if password != self.reg_confirm.text():
            QMessageBox.warning(
                self, "Mật khẩu chưa khớp", "Vui lòng nhập lại đúng mật khẩu."
            )
            return
        self._run_local_auth("register", self.reg_user.text(), password)

    def done(self, result: int) -> None:
        if self._auth_thread is not None:
            self._auth_thread.quit()
            self._auth_thread.wait(3000)
        self._server.stop()
        super().done(result)


class PermissionDialog(QDialog):
    """Explicit user consent dialog for device read/write access before running tasks."""

    def __init__(
        self,
        *,
        username: str,
        device_id: str,
        action_label: str,
        checks: list[PermissionCheck],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Phê duyệt quyền đọc / ghi thiết bị")
        self.setModal(True)
        self.resize(560, 420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel("Yêu cầu phê duyệt quyền truy cập", objectName="section-title")
        layout.addWidget(title)

        summary = QLabel(
            f"Tài khoản: {username}\nThiết bị: {device_id}\nTác vụ: {action_label}"
        )
        summary.setObjectName("muted")
        summary.setWordWrap(True)
        layout.addWidget(summary)

        note = QLabel(
            f"{APP_NAME} cần bạn cho phép thực hiện các quyền đọc/ghi dưới đây trước khi thao tác dữ liệu:"
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        self.list_widget = QListWidget()
        for item in checks:
            scope_text = "QUYỀN ĐỌC (READ)" if item.scope == "read" else "QUYỀN GHI (WRITE)"
            self.list_widget.addItem(f"[{scope_text}]  {item.path}")
        layout.addWidget(self.list_widget, 1)

        self.remember_checkbox = QCheckBox(
            "Ghi nhớ phê duyệt quyền cho các đường dẫn này trên thiết bị"
        )
        self.remember_checkbox.setChecked(True)
        layout.addWidget(self.remember_checkbox)

        buttons = QHBoxLayout()
        buttons.addStretch()
        self.deny_button = QPushButton("Từ chối")
        self.deny_button.clicked.connect(self.reject)
        self.allow_button = QPushButton("Cho phép & Tiếp tục", objectName="primary")
        self.allow_button.clicked.connect(self.accept)
        buttons.addWidget(self.deny_button)
        buttons.addWidget(self.allow_button)
        layout.addLayout(buttons)

    @property
    def remember_grant(self) -> bool:
        return self.remember_checkbox.isChecked()


class ChangePasswordDialog(QDialog):
    """Dialog allowing an authenticated local user to rotate their account password."""

    def __init__(
        self, store: StateStore, username: str, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.username = username
        self.setWindowTitle("Đổi mật khẩu tài khoản")
        self.setModal(True)
        self.resize(420, 300)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(10)
        layout.addWidget(
            QLabel(f"Tài khoản: {username}", objectName="section-title")
        )
        self.current_edit = QLineEdit()
        self.current_edit.setPlaceholderText("Mật khẩu hiện tại")
        attach_password_toggle(self.current_edit)
        self.new_edit = QLineEdit()
        self.new_edit.setPlaceholderText("Mật khẩu mới (tối thiểu 6 ký tự)")
        attach_password_toggle(self.new_edit)
        self.confirm_edit = QLineEdit()
        self.confirm_edit.setPlaceholderText("Nhập lại mật khẩu mới")
        attach_password_toggle(self.confirm_edit)
        layout.addWidget(QLabel("Mật khẩu hiện tại", objectName="muted"))
        layout.addWidget(self.current_edit)
        layout.addWidget(QLabel("Mật khẩu mới", objectName="muted"))
        layout.addWidget(self.new_edit)
        layout.addWidget(QLabel("Xác nhận mật khẩu mới", objectName="muted"))
        layout.addWidget(self.confirm_edit)

        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton("Hủy")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Lưu mật khẩu mới", objectName="primary")
        save.clicked.connect(self._save)
        row.addWidget(cancel)
        row.addWidget(save)
        layout.addLayout(row)

    def _save(self) -> None:
        new_pw = self.new_edit.text()
        if new_pw != self.confirm_edit.text():
            QMessageBox.warning(
                self, "Mật khẩu chưa khớp", "Mật khẩu mới nhập lại chưa khớp."
            )
            return
        try:
            change_local_password(
                self.store, self.username, self.current_edit.text(), new_pw
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Không thể đổi mật khẩu", str(exc))
            return
        QMessageBox.information(
            self, "Thành công", "Đã cập nhật mật khẩu tài khoản."
        )
        self.accept()


class DeviceInspectorDialog(QDialog):
    """Interactive modal showing real machine metadata, connected drives/USB and permission grants."""

    def __init__(
        self,
        *,
        store: StateStore,
        username: str,
        on_browse_drive=None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.username = username or "local"
        self.on_browse_drive = on_browse_drive
        self._profile = device_profile()
        self._device_id = current_device_id()
        self.setWindowTitle(f"Thiết bị · {self._profile['hostname']}")
        self.setModal(True)
        self.resize(680, 540)
        self._build_ui()
        self._populate_drives()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        hero = QFrame(objectName="hero")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(20, 16, 20, 16)
        hero_layout.setSpacing(4)
        hero_layout.addWidget(
            QLabel(
                f"Thiết bị: {self._profile['hostname']}",
                objectName="hero-title",
            )
        )
        meta = QLabel(
            f"Hệ điều hành: {self._profile['os_short']} · {self._profile['arch']} ({self._profile['cpus']} CPU logic)\n"
            f"Mã máy: {self._profile['fingerprint']} · Người dùng OS: {self._profile['user']} · Tài khoản Yao: {self.username}"
        )
        meta.setWordWrap(True)
        hero_layout.addWidget(meta)
        root.addWidget(hero)

        header_row = QHBoxLayout()
        header_row.addWidget(
            QLabel("Ổ đĩa & Thiết bị lưu trữ đang kết nối (kể cả USB mới cắm)", objectName="section-title")
        )
        header_row.addStretch()
        refresh_btn = QPushButton("Quét lại ổ đĩa")
        refresh_btn.clicked.connect(self._populate_drives)
        header_row.addWidget(refresh_btn)
        root.addLayout(header_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        container = QWidget()
        self.drives_layout = QVBoxLayout(container)
        self.drives_layout.setContentsMargins(0, 0, 0, 0)
        self.drives_layout.setSpacing(10)
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        footer = QHBoxLayout()
        footer.addWidget(
            QLabel(
                "Cấp hoặc thu hồi quyền đọc/ghi nhanh theo từng phân vùng / USB.",
                objectName="muted",
            )
        )
        footer.addStretch()
        close_btn = QPushButton("Đóng", objectName="primary")
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        root.addLayout(footer)

    def _populate_drives(self) -> None:
        while self.drives_layout.count():
            item = self.drives_layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        grants = self.store.list_device_permissions(self.username, self._device_id)
        granted_read = {g["path"] for g in grants if g["scope"] == "read"}
        granted_write = {g["path"] for g in grants if g["scope"] == "write"}

        for vol in volumes():
            vpath = vol["path"]
            has_read = vpath in granted_read
            has_write = vpath in granted_write
            box = QFrame(objectName="soft-box")
            row = QHBoxLayout(box)
            row.setContentsMargins(14, 12, 14, 12)
            row.setSpacing(12)

            left = QVBoxLayout()
            left.setSpacing(6)
            title_row = QHBoxLayout()
            title_row.addWidget(QLabel(vpath, objectName="section-title"))
            if has_read and has_write:
                status_text = "Đã cấp READ / WRITE"
            elif has_read:
                status_text = "Đã cấp READ"
            else:
                status_text = "Chưa phê duyệt"
            title_row.addWidget(QLabel(status_text, objectName="pill"))
            title_row.addStretch()
            left.addLayout(title_row)

            left.addWidget(
                QLabel(
                    f"Trống {format_bytes(vol['free'])} / Tổng {format_bytes(vol['total'])}",
                    objectName="muted",
                )
            )
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setRange(0, 100)
            bar.setValue(round(100 * (1 - vol["free"] / vol["total"])))
            left.addWidget(bar)
            row.addLayout(left, 1)

            actions = QVBoxLayout()
            actions.setSpacing(6)
            toggle_btn = QPushButton(
                "Thu hồi quyền" if (has_read or has_write) else "Phê duyệt READ/WRITE"
            )
            toggle_btn.clicked.connect(
                lambda _c=False, p=vpath, granted=(has_read or has_write): self._toggle_drive_grant(
                    p, granted
                )
            )
            actions.addWidget(toggle_btn)

            if self.on_browse_drive is not None:
                browse_btn = QPushButton("Duyệt ổ này →", objectName="primary")
                browse_btn.clicked.connect(
                    lambda _c=False, p=vpath: self._browse_selected(p)
                )
                actions.addWidget(browse_btn)
            row.addLayout(actions)
            self.drives_layout.addWidget(box)
        self.drives_layout.addStretch()

    def _toggle_drive_grant(self, path: str, currently_granted: bool) -> None:
        if currently_granted:
            all_grants = self.store.list_device_permissions(
                self.username, self._device_id
            )
            keep = [
                (g["scope"], g["path"])
                for g in all_grants
                if g["path"] != path
            ]
            self.store.revoke_device_permissions(self.username, self._device_id)
            if keep:
                self.store.grant_device_permissions(
                    self.username, self._device_id, keep
                )
        else:
            self.store.grant_device_permissions(
                self.username, self._device_id, [("read", path), ("write", path)]
            )
        self._populate_drives()

    def _browse_selected(self, path: str) -> None:
        self.accept()
        if self.on_browse_drive is not None:
            self.on_browse_drive(path)
