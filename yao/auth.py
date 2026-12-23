"""Local Argon2id accounts and localhost browser authentication callback."""

from __future__ import annotations

import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import shutil
import sqlite3
import threading
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from .crypto import KdfParams, b64decode, b64encode, derive_key, new_salt
from .sources import _is_wsl
from .state import StateStore

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,40}$")
_MIN_PASSWORD_LEN = 6
_GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
_GOOGLE_USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"


def _find_browser_executable() -> str | None:
    if _is_wsl():
        candidates = [
            Path("/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"),
            Path("/mnt/c/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
            Path("/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"),
            Path("/mnt/c/Program Files/Microsoft/Edge/Application/msedge.exe"),
            Path("/mnt/c/Program Files/Mozilla Firefox/firefox.exe"),
            Path("/mnt/c/Program Files (x86)/Mozilla Firefox/firefox.exe"),
            Path("/mnt/c/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe"),
        ]
        users_dir = Path("/mnt/c/Users")
        if users_dir.is_dir():
            candidates.extend(
                users_dir.glob(
                    "*/AppData/Local/Google/Chrome/Application/chrome.exe"
                )
            )
            candidates.extend(
                users_dir.glob(
                    "*/AppData/Local/BraveSoftware/Brave-Browser/Application/brave.exe"
                )
            )
        for path in candidates:
            if path.is_file():
                return str(path)
        wslview = shutil.which("wslview")
        if wslview:
            return wslview
        explorer = Path("/mnt/c/Windows/explorer.exe")
        if explorer.is_file():
            return str(explorer)
    for name in (
        "google-chrome",
        "chromium",
        "chromium-browser",
        "chrome",
        "msedge",
        "firefox",
        "brave-browser",
        "opera",
    ):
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


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def build_google_auth_url(
    *, client_id: str, redirect_uri: str, state: str, code_verifier: str
) -> str:
    """Build an RFC 7636 PKCE Google OAuth 2.0 authorization URL."""
    if not client_id.strip():
        raise ValueError("Chưa cấu hình Google OAuth Client ID.")
    query = urlencode(
        {
            "client_id": client_id.strip(),
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "code_challenge": _pkce_challenge(code_verifier),
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
    )
    return f"{_GOOGLE_AUTH_ENDPOINT}?{query}"


def _https_json_request(url: str, *, data: bytes | None = None, headers: dict | None = None) -> dict:
    if not url.startswith("https://"):
        raise ValueError("Chỉ chấp nhận kết nối HTTPS tới Google OAuth.")
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:  # nosec B310 -- scheme validated above
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ValueError(f"Google OAuth từ chối yêu cầu ({exc.code}): {detail[:180]}") from exc
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Không thể kết nối tới Google OAuth: {exc}") from exc


def exchange_google_code(
    *,
    code: str,
    client_id: str,
    redirect_uri: str,
    code_verifier: str,
    client_secret: str = "",
) -> dict[str, str]:
    """Exchange a Google OAuth authorization code for verified user email/profile."""
    payload = {
        "code": code,
        "client_id": client_id.strip(),
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": code_verifier,
    }
    if client_secret.strip():
        payload["client_secret"] = client_secret.strip()
    token_data = _https_json_request(
        _GOOGLE_TOKEN_ENDPOINT,
        data=urlencode(payload).encode("utf-8"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    access_token = token_data.get("access_token")
    if not access_token:
        raise ValueError("Google OAuth không trả về access_token hợp lệ.")
    profile = _https_json_request(
        _GOOGLE_USERINFO_ENDPOINT,
        headers={"Authorization": f"Bearer {access_token}"},
    )
    email = str(profile.get("email") or "").strip().casefold()
    if not email:
        raise ValueError("Không lấy được địa chỉ email từ tài khoản Google.")
    return {"email": email, "name": str(profile.get("name") or email)}


def ensure_google_local_user(
    store: StateStore, email: str, *, params: KdfParams | None = None
) -> str:
    """Create or return a local profile bound to a verified Google email."""
    username = f"google:{email.strip().casefold()}"
    if store.get_user(username):
        return username
    kdf = params or KdfParams()
    salt = new_salt()
    random_secret = secrets.token_urlsafe(32)
    digest = derive_key(random_secret, salt, kdf)
    try:
        store.create_user(username, b64encode(salt), b64encode(digest), kdf.as_dict())
    except sqlite3.IntegrityError:
        return username
    return username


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
      padding: 28px 18px;
      background: var(--bg);
      color: var(--ink);
      font-family: "JetBrains Mono", "Inter", "Segoe UI", "Lato", monospace;
    }}
    .shell {{
      width: 100%;
      max-width: 460px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 24px;
      padding: 28px;
      box-shadow: 0 20px 44px rgba(39, 39, 43, 0.10);
    }}
    .badge {{
      display: inline-block;
      background: #EADDE1;
      color: var(--plum);
      font-size: 11px;
      font-weight: 700;
      padding: 6px 12px;
      border-radius: 999px;
      margin-bottom: 14px;
      max-width: 100%;
      overflow-wrap: anywhere;
    }}
    h1 {{ margin: 0 0 8px; font-size: 22px; letter-spacing: -0.3px; }}
    p.sub {{ margin: 0 0 18px; color: var(--muted); font-size: 13px; line-height: 1.55; }}
    .error {{
      background: var(--danger-bg);
      color: var(--danger-ink);
      border-radius: 12px;
      padding: 10px 14px;
      font-size: 12px;
      margin-bottom: 16px;
      line-height: 1.45;
    }}
    .section {{
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 20px;
      background: #FFFDFB;
    }}
    .section h2 {{ margin: 0 0 14px; font-size: 15px; }}
    .field {{ margin-bottom: 12px; }}
    label {{ display: block; font-size: 12px; color: var(--muted); margin: 0 0 6px; font-weight: 600; }}
    .pw-wrap {{
      position: relative;
      display: flex;
      align-items: center;
    }}
    input[type=text], input[type=password] {{
      width: 100%;
      padding: 10px 13px;
      border: 1px solid var(--border);
      border-radius: 12px;
      font-size: 13px;
      font-family: inherit;
      background: #FFFFFF;
    }}
    .pw-wrap input {{ padding-right: 54px; }}
    .eye-btn {{
      position: absolute;
      right: 6px;
      width: auto;
      margin: 0;
      padding: 5px 9px;
      border-radius: 8px;
      background: #EFE7E4;
      color: var(--ink);
      font-size: 11px;
      font-weight: 600;
    }}
    .eye-btn:hover {{ background: #DFC8D0; }}
    input:focus {{ outline: 2px solid #DFC8D0; border-color: var(--plum); }}
    button {{
      width: 100%;
      margin-top: 10px;
      padding: 11px 16px;
      border: none;
      border-radius: 12px;
      background: var(--plum);
      color: #FFFCF8;
      font-weight: 700;
      font-size: 13px;
      font-family: inherit;
      cursor: pointer;
    }}
    button:hover {{ background: var(--plum-hover); }}
    .secondary {{
      background: #EADDE1;
      color: var(--plum);
    }}
    .secondary:hover {{ background: #DFC8D0; }}
    .google-btn {{
      display: block;
      text-align: center;
      text-decoration: none;
      width: 100%;
      margin-top: 14px;
      padding: 11px 16px;
      border-radius: 12px;
      border: 1px solid var(--border);
      background: #FFFFFF;
      color: var(--ink);
      font-weight: 700;
      font-size: 13px;
    }}
    .google-btn:hover {{ background: #F5F0EC; }}
    .tabs {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 6px;
      background: #EDE5E0;
      padding: 4px;
      border-radius: 14px;
      margin-bottom: 16px;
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
    """Ephemeral 127.0.0.1 HTTP server for browser-based local login, registration and Google OAuth PKCE."""

    def __init__(
        self,
        store: StateStore,
        *,
        device_label: str,
        on_authenticated: Callable[[str], None] | None = None,
        kdf_params: KdfParams | None = None,
        google_client_id: str = "",
        google_client_secret: str = "",
    ) -> None:
        self.store = store
        self.device_label = device_label
        self.on_authenticated = on_authenticated
        self.kdf_params = kdf_params
        self.google_client_id = google_client_id.strip()
        self.google_client_secret = google_client_secret.strip()
        self.state = secrets.token_urlsafe(24)
        self.google_state = secrets.token_urlsafe(24)
        self.google_verifier = secrets.token_urlsafe(48)
        self._codes: dict[str, str] = {}
        self._lock = threading.Lock()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port = 0

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/auth?state={self.state}"

    @property
    def google_redirect_uri(self) -> str:
        return f"http://127.0.0.1:{self.port}/oauth/google/callback"

    def google_auth_url(self) -> str:
        return build_google_auth_url(
            client_id=self.google_client_id,
            redirect_uri=self.google_redirect_uri,
            state=self.google_state,
            code_verifier=self.google_verifier,
        )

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
                google_btn = ""
                if server_ref.google_client_id:
                    g_url = html.escape(server_ref.google_auth_url())
                    google_btn = (
                        f'<a class="google-btn" href="{g_url}">'
                        "Đăng nhập bằng tài khoản Google</a>"
                    )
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
                      <div class="field">
                        <label>Tên tài khoản</label>
                        <input type="text" name="username" required autocomplete="username" placeholder="Nhập tên tài khoản" />
                      </div>
                      <div class="field">
                        <label>Mật khẩu</label>
                        <div class="pw-wrap">
                          <input type="password" id="login-pw" name="password" required autocomplete="current-password" placeholder="Nhập mật khẩu" />
                          <button type="button" class="eye-btn" onclick="togglePw('login-pw', this)">Hiện</button>
                        </div>
                      </div>
                      <button type="submit">Đăng nhập &amp; Mở Yao</button>
                    </form>
                  </div>
                  <div class="section {reg_hide}" id="pane-register">
                    <h2>Tạo tài khoản mới</h2>
                    <form method="post" action="/auth/register">
                      <input type="hidden" name="state" value="{state_val}" />
                      <div class="field">
                        <label>Tên tài khoản (3–40 ký tự)</label>
                        <input type="text" name="username" required autocomplete="username" placeholder="Ví dụ: cyberbount" />
                      </div>
                      <div class="field">
                        <label>Mật khẩu (tối thiểu 6 ký tự)</label>
                        <div class="pw-wrap">
                          <input type="password" id="reg-pw" name="password" required autocomplete="new-password" placeholder="Tối thiểu 6 ký tự" />
                          <button type="button" class="eye-btn" onclick="togglePw('reg-pw', this)">Hiện</button>
                        </div>
                      </div>
                      <div class="field">
                        <label>Nhập lại mật khẩu</label>
                        <div class="pw-wrap">
                          <input type="password" id="reg-cf" name="confirm" required autocomplete="new-password" placeholder="Xác nhận mật khẩu" />
                          <button type="button" class="eye-btn" onclick="togglePw('reg-cf', this)">Hiện</button>
                        </div>
                      </div>
                      <button type="submit">Tạo tài khoản &amp; Mở Yao</button>
                    </form>
                  </div>
                  {google_btn}
                  <script>
                    function switchAuthTab(tab) {{
                      var isLogin = tab === 'login';
                      document.getElementById('pane-login').classList.toggle('hidden', !isLogin);
                      document.getElementById('pane-register').classList.toggle('hidden', isLogin);
                      document.getElementById('btn-login').classList.toggle('active', isLogin);
                      document.getElementById('btn-reg').classList.toggle('active', !isLogin);
                    }}
                    function togglePw(id, btn) {{
                      var input = document.getElementById(id);
                      var show = input.type === 'password';
                      input.type = show ? 'text' : 'password';
                      btn.textContent = show ? 'Ẩn' : 'Hiện';
                    }}
                  </script>
                """
                return _render_html("Yao · Đăng nhập trình duyệt", body)

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                req_state = (params.get("state") or [""])[0]
                if parsed.path == "/oauth/google/callback":
                    if not server_ref.google_client_id or not hmac.compare_digest(
                        req_state, server_ref.google_state
                    ):
                        self._send_html(
                            HTTPStatus.FORBIDDEN,
                            "Phiên Google OAuth không hợp lệ",
                            "<h1>Phiên Google OAuth không hợp lệ</h1><p class='sub'>Vui lòng thử lại từ ứng dụng Yao.</p>",
                        )
                        return
                    oauth_err = (params.get("error") or [""])[0]
                    if oauth_err:
                        self._send_html(
                            HTTPStatus.BAD_REQUEST,
                            "Google từ chối đăng nhập",
                            f"<h1>Đăng nhập Google bị hủy</h1><p class='sub'>{html.escape(oauth_err)}</p>",
                        )
                        return
                    code = (params.get("code") or [""])[0]
                    try:
                        profile = exchange_google_code(
                            code=code,
                            client_id=server_ref.google_client_id,
                            redirect_uri=server_ref.google_redirect_uri,
                            code_verifier=server_ref.google_verifier,
                            client_secret=server_ref.google_client_secret,
                        )
                        username = ensure_google_local_user(
                            server_ref.store,
                            profile["email"],
                            params=server_ref.kdf_params,
                        )
                    except ValueError as exc:
                        self._send_html(
                            HTTPStatus.BAD_REQUEST,
                            "Lỗi Google OAuth",
                            f"<h1>Không thể xác thực Google</h1><p class='sub'>{html.escape(str(exc))}</p>",
                        )
                        return
                    if server_ref.on_authenticated:
                        server_ref.on_authenticated(username)
                    self._send_html(
                        HTTPStatus.OK,
                        "Đăng nhập Google thành công",
                        f"<div class='badge'>Yao · Google OAuth</div>"
                        f"<h1>Xin chào, {html.escape(profile['name'])}!</h1>"
                        f"<p class='sub'>Đã đăng nhập bằng {html.escape(profile['email'])}. Bạn có thể đóng tab trình duyệt này.</p>",
                    )
                    return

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
