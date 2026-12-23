"""Local Argon2id accounts and localhost browser authentication callback."""

from __future__ import annotations

import hmac
import html
import os
import re
import secrets
import shutil
import sqlite3
import threading
import webbrowser
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .crypto import KdfParams, b64decode, b64encode, derive_key, new_salt
from .sources import _is_wsl
from .state import StateStore

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,40}$")
_MIN_PASSWORD_LEN = 6


def _find_browser_executable() -> str | None:
    if _is_wsl():
        candidates = [
            Path("/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"),
            Path("/mnt/c/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
            Path("/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"),
            Path("/mnt/c/Program Files/Microsoft/Edge/Application/msedge.exe"),
        ]
        users_dir = Path("/mnt/c/Users")
        if users_dir.is_dir():
            candidates.extend(
                users_dir.glob(
                    "*/AppData/Local/Google/Chrome/Application/chrome.exe"
                )
            )
        for path in candidates:
            if path.is_file():
                return str(path)
        wslview = shutil.which("wslview")
        if wslview:
            return wslview
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    return None


def open_url_in_browser(url: str) -> tuple[bool, str]:
    """Open an authentication URL in Chrome or the default system browser."""
    if os.environ.get("YAO_NO_AUTO_BROWSER") == "1":
        return False, "auto-open disabled"
    exe = _find_browser_executable()
    if exe:
        if webbrowser.BackgroundBrowser(exe).open(url, new=2):
            return True, Path(exe).name
    if webbrowser.open(url, new=2):
        return True, "default"
    return False, "unavailable"


def validate_username(username: str) -> str:
    """Normalize and validate a local account username."""
    cleaned = username.strip()
    if not _USERNAME_RE.match(cleaned):
        raise ValueError(
            "Tên tài khoản cần dài 3–40 ký tự và chỉ gồm chữ, số, '.', '_', '-'."
        )
    return cleaned.casefold()


def validate_account_password(password: str) -> None:
    """Ensure account passwords meet a minimum length."""
    if len(password) < _MIN_PASSWORD_LEN:
        raise ValueError(
            f"Mật khẩu tài khoản cần ít nhất {_MIN_PASSWORD_LEN} ký tự."
        )


def register_local_user(
    store: StateStore, username: str, password: str, *, params: KdfParams | None = None
) -> str:
    """Create a new local account using an Argon2id salted password hash."""
    normalized = validate_username(username)
    validate_account_password(password)
    kdf = params or KdfParams()
    salt = new_salt()
    digest = derive_key(password, salt, kdf)
    try:
        store.create_user(normalized, b64encode(salt), b64encode(digest), kdf.as_dict())
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"Tài khoản '{normalized}' đã tồn tại trên thiết bị này.") from exc
    return normalized


def authenticate_local_user(store: StateStore, username: str, password: str) -> str:
    """Verify local credentials against the stored Argon2id hash."""
    normalized = validate_username(username)
    if not password:
        raise ValueError("Vui lòng nhập mật khẩu.")
    record = store.get_user(normalized)
    if not record:
        raise ValueError("Tên tài khoản hoặc mật khẩu không đúng.")
    salt = b64decode(record["password_salt"])
    expected = b64decode(record["password_hash"])
    params = KdfParams.from_dict(record["kdf_params"])
    actual = derive_key(password, salt, params)
    if not hmac.compare_digest(actual, expected):
        raise ValueError("Tên tài khoản hoặc mật khẩu không đúng.")
    return normalized


def change_local_password(
    store: StateStore,
    username: str,
    current_password: str,
    new_password: str,
    *,
    params: KdfParams | None = None,
) -> None:
    """Verify the current password and store a newly salted Argon2id hash."""
    normalized = authenticate_local_user(store, username, current_password)
    validate_account_password(new_password)
    kdf = params or KdfParams()
    salt = new_salt()
    digest = derive_key(new_password, salt, kdf)
    store.update_user_password(
        normalized, b64encode(salt), b64encode(digest), kdf.as_dict()
    )


def _render_html(title: str, body: str) -> bytes:
    page = f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)}</title>
  <style>
    :root {{
      --bg: #F4F0EA;
      --card: #FFFCF8;
      --plum: #70263D;
      --plum-hover: #842E4A;
      --ink: #29282B;
      --muted: #777174;
      --border: #E5DDD8;
      --danger-bg: #FDECEE;
      --danger-ink: #8E2434;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 24px;
      background: var(--bg);
      color: var(--ink);
      font-family: "Inter", "Segoe UI", "Lato", "Noto Sans", sans-serif;
    }}
    .shell {{
      width: 100%;
      max-width: 480px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 22px;
      padding: 28px;
      box-shadow: 0 18px 42px rgba(39, 39, 43, 0.08);
    }}
    .badge {{
      display: inline-block;
      background: #EADDE1;
      color: var(--plum);
      font-size: 12px;
      font-weight: 700;
      padding: 6px 12px;
      border-radius: 999px;
      margin-bottom: 12px;
    }}
    h1 {{ margin: 0 0 6px; font-size: 24px; }}
    p.sub {{ margin: 0 0 18px; color: var(--muted); font-size: 14px; line-height: 1.5; }}
    .error {{
      background: var(--danger-bg);
      color: var(--danger-ink);
      border-radius: 12px;
      padding: 10px 14px;
      font-size: 13px;
      margin-bottom: 16px;
    }}
    .section {{
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 18px;
      margin-top: 14px;
      background: #FFFDFB;
    }}
    .section h2 {{ margin: 0 0 12px; font-size: 16px; }}
    label {{ display: block; font-size: 12px; color: var(--muted); margin: 10px 0 5px; }}
    input[type=text], input[type=password] {{
      width: 100%;
      padding: 10px 12px;
      border: 1px solid var(--border);
      border-radius: 12px;
      font-size: 14px;
      font-family: inherit;
      background: #FFFFFF;
    }}
    input:focus {{ outline: 2px solid #DFC8D0; border-color: var(--plum); }}
    button {{
      width: 100%;
      margin-top: 14px;
      padding: 11px 16px;
      border: none;
      border-radius: 12px;
      background: var(--plum);
      color: #FFFCF8;
      font-weight: 700;
      font-size: 14px;
      font-family: inherit;
      cursor: pointer;
    }}
    button:hover {{ background: var(--plum-hover); }}
    .secondary {{
      background: #EADDE1;
      color: var(--plum);
    }}
    .secondary:hover {{ background: #DFC8D0; }}
    .tabs {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 6px;
      background: #EDE5E0;
      padding: 4px;
      border-radius: 14px;
      margin-bottom: 14px;
    }}
    .tab-btn {{
      margin: 0;
      padding: 9px 12px;
      border-radius: 10px;
      background: transparent;
      color: var(--muted);
      font-size: 13px;
    }}
    .tab-btn.active {{
      background: var(--plum);
      color: #FFFCF8;
    }}
    .hidden {{ display: none; }}
  </style>
</head>
<body>
  <div class="shell">{body}</div>
</body>
</html>"""
    return page.encode("utf-8")


class LocalAuthServer:
    """Ephemeral 127.0.0.1 HTTP server for browser-based local login and registration."""

    def __init__(
        self,
        store: StateStore,
        *,
        device_label: str,
        on_authenticated: Callable[[str], None] | None = None,
        kdf_params: KdfParams | None = None,
    ) -> None:
        self.store = store
        self.device_label = device_label
        self.on_authenticated = on_authenticated
        self.kdf_params = kdf_params
        self.state = secrets.token_urlsafe(24)
        self._codes: dict[str, str] = {}
        self._lock = threading.Lock()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port = 0

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/auth?state={self.state}"

    def start(self) -> str:
        if self._httpd is not None:
            return self.url
        server_ref = self

        class AuthHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):  # noqa: A002 -- BaseHTTPRequestHandler signature
                return

            def _send_html(self, status: int, title: str, body: str) -> None:
                payload = _render_html(title, body)
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)

            def _render_auth_form(
                self, error: str = "", active_tab: str | None = None
            ) -> bytes:
                err_html = (
                    f'<div class="error">{html.escape(error)}</div>' if error else ""
                )
                has_users = server_ref.store.has_users()
                tab = active_tab or ("login" if has_users else "register")
                hint = (
                    "Đăng nhập bằng tài khoản cục bộ hoặc tạo tài khoản mới trên thiết bị."
                    if has_users
                    else "Chưa có tài khoản trên thiết bị này. Hãy tạo tài khoản mới trước."
                )
                state_val = html.escape(server_ref.state)
                login_cls = "active" if tab == "login" else ""
                reg_cls = "active" if tab == "register" else ""
                login_hide = "" if tab == "login" else "hidden"
                reg_hide = "" if tab == "register" else "hidden"
                body = f"""
                  <div class="badge">Yao · {html.escape(server_ref.device_label)}</div>
                  <h1>Xác thực truy cập Yao</h1>
                  <p class="sub">{html.escape(hint)}</p>
                  {err_html}
                  <div class="tabs">
                    <button type="button" class="tab-btn {login_cls}" id="btn-login" onclick="switchAuthTab('login')">Đăng nhập</button>
                    <button type="button" class="tab-btn {reg_cls}" id="btn-reg" onclick="switchAuthTab('register')">Tạo tài khoản</button>
                  </div>
                  <div class="section {login_hide}" id="pane-login">
                    <h2>Đăng nhập tài khoản</h2>
                    <form method="post" action="/auth/login">
                      <input type="hidden" name="state" value="{state_val}" />
                      <label>Tên tài khoản</label>
                      <input type="text" name="username" required autocomplete="username" />
                      <label>Mật khẩu</label>
                      <input type="password" name="password" required autocomplete="current-password" />
                      <button type="submit">Đăng nhập &amp; Mở Yao</button>
                    </form>
                  </div>
                  <div class="section {reg_hide}" id="pane-register">
                    <h2>Tạo tài khoản mới</h2>
                    <form method="post" action="/auth/register">
                      <input type="hidden" name="state" value="{state_val}" />
                      <label>Tên tài khoản (3–40 ký tự)</label>
                      <input type="text" name="username" required autocomplete="username" />
                      <label>Mật khẩu (tối thiểu 6 ký tự)</label>
                      <input type="password" name="password" required autocomplete="new-password" />
                      <label>Nhập lại mật khẩu</label>
                      <input type="password" name="confirm" required autocomplete="new-password" />
                      <button type="submit">Tạo tài khoản &amp; Mở Yao</button>
                    </form>
                  </div>
                  <script>
                    function switchAuthTab(tab) {{
                      var isLogin = tab === 'login';
                      document.getElementById('pane-login').classList.toggle('hidden', !isLogin);
                      document.getElementById('pane-register').classList.toggle('hidden', isLogin);
                      document.getElementById('btn-login').classList.toggle('active', isLogin);
                      document.getElementById('btn-reg').classList.toggle('active', !isLogin);
                    }}
                  </script>
                """
                return _render_html("Yao · Đăng nhập trình duyệt", body)

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                req_state = (params.get("state") or [""])[0]
                if not hmac.compare_digest(req_state, server_ref.state):
                    self._send_html(
                        HTTPStatus.FORBIDDEN,
                        "Phiên không hợp lệ",
                        "<h1>Phiên xác thực không hợp lệ</h1><p class='sub'>Vui lòng mở lại liên kết từ ứng dụng Yao.</p>",
                    )
                    return
                if parsed.path == "/auth":
                    payload = self._render_auth_form()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(payload)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                if parsed.path == "/callback":
                    code = (params.get("code") or [""])[0]
                    with server_ref._lock:
                        username = server_ref._codes.pop(code, None)
                    if not username:
                        self._send_html(
                            HTTPStatus.BAD_REQUEST,
                            "Mã xác thực hết hạn",
                            "<h1>Mã xác thực đã được sử dụng hoặc không hợp lệ</h1><p class='sub'>Hãy quay lại ứng dụng Yao để thử lại.</p>",
                        )
                        return
                    if server_ref.on_authenticated:
                        server_ref.on_authenticated(username)
                    self._send_html(
                        HTTPStatus.OK,
                        "Đăng nhập thành công",
                        f"<div class='badge'>Yao · Đã xác thực</div>"
                        f"<h1>Xin chào, {html.escape(username)}!</h1>"
                        f"<p class='sub'>Ứng dụng desktop Yao đã được mở khóa. Bạn có thể đóng tab trình duyệt này.</p>",
                    )
                    return
                self._send_html(
                    HTTPStatus.NOT_FOUND,
                    "Không tìm thấy",
                    "<h1>Không tìm thấy trang</h1>",
                )

            def do_POST(self) -> None:
                parsed = urlparse(self.path)
                length = int(self.headers.get("Content-Length") or "0")
                if length <= 0 or length > 16384:
                    self._send_html(
                        HTTPStatus.BAD_REQUEST,
                        "Yêu cầu không hợp lệ",
                        "<h1>Dữ liệu gửi lên không hợp lệ</h1>",
                    )
                    return
                raw = self.rfile.read(length).decode("utf-8", errors="replace")
                form = parse_qs(raw, keep_blank_values=True)
                req_state = (form.get("state") or [""])[0]
                if not hmac.compare_digest(req_state, server_ref.state):
                    self._send_html(
                        HTTPStatus.FORBIDDEN,
                        "Phiên không hợp lệ",
                        "<h1>Mã phiên không khớp</h1>",
                    )
                    return
                username = (form.get("username") or [""])[0]
                password = (form.get("password") or [""])[0]
                try:
                    if parsed.path == "/auth/login":
                        authed = authenticate_local_user(
                            server_ref.store, username, password
                        )
                    elif parsed.path == "/auth/register":
                        confirm = (form.get("confirm") or [""])[0]
                        if password != confirm:
                            raise ValueError("Mật khẩu nhập lại chưa khớp.")
                        authed = register_local_user(
                            server_ref.store,
                            username,
                            password,
                            params=server_ref.kdf_params,
                        )
                    else:
                        self._send_html(
                            HTTPStatus.NOT_FOUND,
                            "Không tìm thấy",
                            "<h1>Không tìm thấy trang</h1>",
                        )
                        return
                except ValueError as exc:
                    err_tab = "register" if parsed.path == "/auth/register" else "login"
                    payload = self._render_auth_form(str(exc), active_tab=err_tab)
                    self.send_response(HTTPStatus.BAD_REQUEST)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(payload)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                code = secrets.token_urlsafe(24)
                with server_ref._lock:
                    server_ref._codes[code] = authed
                location = f"/callback?code={code}&state={server_ref.state}"
                self.send_response(HTTPStatus.SEE_OTHER)
                self.send_header("Location", location)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), AuthHandler)
        self._httpd = httpd
        self.port = httpd.server_address[1]
        self._thread = threading.Thread(
            target=lambda: httpd.serve_forever(poll_interval=0.05),
            daemon=True,
        )
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None
