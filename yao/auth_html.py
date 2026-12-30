"""HTML templates for the localhost browser authentication flow."""

from __future__ import annotations

import html


def render_html_document(title: str, body: str) -> bytes:
    """Wrap body HTML in a complete UTF-8 standalone auth page."""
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


def render_auth_form_page(
    *,
    device_label: str,
    state: str,
    has_users: bool,
    error: str = "",
    active_tab: str | None = None,
    google_auth_url: str = "",
) -> bytes:
    """Render login/register browser form with CSRF state and optional Google sign-in."""
    err_html = f'<div class="error">{html.escape(error)}</div>' if error else ""
    tab = active_tab or ("login" if has_users else "register")
    hint = (
        "Đăng nhập bằng tài khoản cục bộ hoặc tạo tài khoản mới trên thiết bị."
        if has_users
        else "Chưa có tài khoản trên thiết bị này. Hãy tạo tài khoản mới trước."
    )
    state_val = html.escape(state)
    login_cls = "active" if tab == "login" else ""
    reg_cls = "active" if tab == "register" else ""
    login_hide = "" if tab == "login" else "hidden"
    reg_hide = "" if tab == "register" else "hidden"
    google_btn = ""
    if google_auth_url:
        g_url = html.escape(google_auth_url)
        google_btn = (
            f'<a class="google-btn" href="{g_url}">'
            "Đăng nhập bằng tài khoản Google</a>"
        )
    body = f"""
      <div class="badge">Yao · {html.escape(device_label)}</div>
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
            <input type="text" name="username" required autocomplete="username" placeholder="Ví dụ: ten_nguoi_dung" />
          </div>
          <div class="field">
            <label>Mật khẩu (tối thiểu 8 ký tự)</label>
            <div class="pw-wrap">
              <input type="password" id="reg-pw" name="password" required autocomplete="new-password" placeholder="Tối thiểu 8 ký tự" />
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
    return render_html_document("Yao · Đăng nhập trình duyệt", body)
