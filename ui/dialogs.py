"""Dialogs for local account authentication, password updates and device permissions."""

from __future__ import annotations

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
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
from yao.permissions import PermissionCheck, current_device_id
from yao.state import StateStore

from .branding import APP_NAME, YaoLogoWidget, load_jetbrains_mono


def resolve_ui_font(point_size: int = 10) -> QFont:
    """Load bundled JetBrains Mono fonts and return the configured UI font."""
    return load_jetbrains_mono(point_size)


class _AuthWorker(QObject):
    """Run Argon2id account registration or verification off the GUI thread."""

    succeeded = Signal(str)
    failed = Signal(str)
    done = Signal()

    def __init__(self, store: StateStore, mode: str, username: str, password: str) -> None:
        super().__init__()
        self.store = store
        self.mode = mode
        self.username = username
        self.password = password

    @Slot()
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
            self.done.emit()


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
        self._server = LocalAuthServer(
            store,
            device_label=self._device_label,
            on_authenticated=self._browser_authenticated.emit,
        )
        self.setWindowTitle(f"{APP_NAME} · Mở khóa thiết bị")
        self.setModal(True)
        self.resize(500, 470)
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
            "Mở Chrome & Xác thực ngay", objectName="primary"
        )
        self.open_browser_button.clicked.connect(self._open_browser)
        inside.addWidget(self.open_browser_button)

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
        inside.setContentsMargins(20, 18, 20, 18)
        inside.setSpacing(10)

        toggle_row = QHBoxLayout()
        self.login_mode_btn = QPushButton("Đăng nhập")
        self.login_mode_btn.setCheckable(True)
        self.register_mode_btn = QPushButton("Tạo tài khoản")
        self.register_mode_btn.setCheckable(True)
        self.login_mode_btn.clicked.connect(lambda: self._set_local_mode("login"))
        self.register_mode_btn.clicked.connect(lambda: self._set_local_mode("register"))
        toggle_row.addWidget(self.login_mode_btn)
        toggle_row.addWidget(self.register_mode_btn)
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

        self.to_chrome_button = QPushButton("← Quay lại xác thực qua Chrome")
        self.to_chrome_button.clicked.connect(lambda: self.mode_stack.setCurrentIndex(0))
        layout.addWidget(self.to_chrome_button)
        layout.addStretch()
        self._set_local_mode(self._local_mode)
        return page

    def _build_login_pane(self) -> QWidget:
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(8)
        self.login_user = QLineEdit()
        self.login_user.setPlaceholderText("Tên tài khoản")
        self.login_pass = QLineEdit()
        self.login_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.login_pass.setPlaceholderText("Mật khẩu tài khoản")
        self.login_pass.returnPressed.connect(self._submit_login)
        layout.addWidget(QLabel("Tên tài khoản", objectName="muted"))
        layout.addWidget(self.login_user)
        layout.addWidget(QLabel("Mật khẩu", objectName="muted"))
        layout.addWidget(self.login_pass)
        self.login_button = QPushButton("Đăng nhập tại đây", objectName="primary")
        self.login_button.clicked.connect(self._submit_login)
        layout.addWidget(self.login_button)
        return pane

    def _build_register_pane(self) -> QWidget:
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(8)
        self.reg_user = QLineEdit()
        self.reg_user.setPlaceholderText("Tên tài khoản (3–40 ký tự)")
        self.reg_pass = QLineEdit()
        self.reg_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.reg_pass.setPlaceholderText("Mật khẩu (tối thiểu 6 ký tự)")
        self.reg_confirm = QLineEdit()
        self.reg_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.reg_confirm.setPlaceholderText("Nhập lại mật khẩu")
        self.reg_confirm.returnPressed.connect(self._submit_register)
        layout.addWidget(QLabel("Tên tài khoản mới", objectName="muted"))
        layout.addWidget(self.reg_user)
        layout.addWidget(QLabel("Mật khẩu", objectName="muted"))
        layout.addWidget(self.reg_pass)
        layout.addWidget(QLabel("Xác nhận mật khẩu", objectName="muted"))
        layout.addWidget(self.reg_confirm)
        self.register_button = QPushButton(
            "Tạo tài khoản & Đăng nhập", objectName="primary"
        )
        self.register_button.clicked.connect(self._submit_register)
        layout.addWidget(self.register_button)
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
            self.chrome_badge.setText("Đang chờ Chrome…")
            self.browser_status.setText(
                f"Đã mở {browser_name}. Hoàn tất đăng nhập/tạo tài khoản để tự động quay lại."
            )
        else:
            self.chrome_badge.setText("Mở thủ công")
            self.browser_status.setText(
                "Không tự mở được trình duyệt; hãy sao chép link trên và dán vào Chrome."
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
        self._auth_thread = QThread(self)
        self._auth_worker = _AuthWorker(self.store, mode, username, password)
        self._auth_worker.moveToThread(self._auth_thread)
        self._auth_thread.started.connect(self._auth_worker.run)
        self._auth_worker.succeeded.connect(self._on_local_auth_ok)
        self._auth_worker.failed.connect(self._on_local_auth_error)
        self._auth_worker.done.connect(self._auth_worker.deleteLater)
        self._auth_worker.done.connect(self._auth_thread.quit)
        self._auth_thread.finished.connect(self._cleanup_auth_thread)
        self._auth_thread.start()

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
        if self._auth_thread is not None:
            self._auth_thread.deleteLater()
        self._auth_thread = None
        self._auth_worker = None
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
        self.current_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.current_edit.setPlaceholderText("Mật khẩu hiện tại")
        self.new_edit = QLineEdit()
        self.new_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_edit.setPlaceholderText("Mật khẩu mới (tối thiểu 6 ký tự)")
        self.confirm_edit = QLineEdit()
        self.confirm_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_edit.setPlaceholderText("Nhập lại mật khẩu mới")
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
