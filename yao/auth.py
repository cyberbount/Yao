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
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa

from .auth_html import render_auth_form_page, render_html_document
from .crypto import (
    MIN_ACCOUNT_PASSWORD_LEN,
    KdfParams,
    b64decode,
    b64encode,
    derive_key,
    new_salt,
)
from .errors import (
    AccountRateLimitError,
    AuthError,
    OidcVerificationError,
    PasswordPolicyError,
)
from .sources import is_wsl
from .state import StateStore

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,40}$")
LOCAL_AUTH_SOURCE_KEY = "local"
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_DEFAULT_OAUTH_STATE_TTL_SECONDS = 300.0
_GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
_GOOGLE_JWKS_ENDPOINT = "https://www.googleapis.com/oauth2/v3/certs"
_GOOGLE_ISSUERS = frozenset({"https://accounts.google.com", "accounts.google.com"})
_SENSITIVE_OIDC_TOKENS = frozenset({"access_token", "id_token", "refresh_token"})


def _find_browser_executable() -> str | None:
    if is_wsl():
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


def resolve_local_source_key(client_address: str | None = None) -> str:
    """Map local Desktop and loopback browser clients to one shared rate-limit bucket."""
    cleaned = (client_address or "").strip().casefold()
    if not cleaned or cleaned in _LOOPBACK_HOSTS:
        return LOCAL_AUTH_SOURCE_KEY
    return cleaned


def validate_username(username: str) -> str:
    """Normalize and validate a local account username."""
    cleaned = username.strip()
    if not _USERNAME_RE.match(cleaned):
        raise AuthError(
            "Tên tài khoản cần dài 3–40 ký tự và chỉ gồm chữ, số, '.', '_', '-'."
        )
    return cleaned.casefold()


def validate_account_password(password: str) -> None:
    """Ensure newly registered or updated local account passwords meet minimum length."""
    if not isinstance(password, str) or len(password) < MIN_ACCOUNT_PASSWORD_LEN:
        raise PasswordPolicyError(
            f"Mật khẩu tài khoản mới cần ít nhất {MIN_ACCOUNT_PASSWORD_LEN} ký tự."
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
        store.create_user(
            normalized,
            b64encode(salt),
            b64encode(digest),
            kdf.as_dict(),
            auth_provider="local",
        )
    except sqlite3.IntegrityError as exc:
        raise AuthError(f"Tài khoản '{normalized}' đã tồn tại trên thiết bị này.") from exc
    return normalized


def authenticate_local_user(
    store: StateStore,
    username: str,
    password: str,
    *,
    source_key: str = LOCAL_AUTH_SOURCE_KEY,
    max_attempts: int = 5,
    window_seconds: int = 300,
) -> str:
    """Verify local credentials against the stored Argon2id hash with shared rate limiting.

    Existing accounts created prior to the 8-character policy continue authenticating
    without retroactive lockout; new registrations and password changes enforce >= 8 chars.
    """
    normalized = validate_username(username)
    if not password:
        raise AuthError("Vui lòng nhập mật khẩu.")
    resolved_source = resolve_local_source_key(source_key)
    remaining = store.login_lockout_remaining(
        normalized,
        resolved_source,
        max_attempts=max_attempts,
        window_seconds=window_seconds,
    )
    if remaining > 0:
        raise AccountRateLimitError(
            f"Bạn đã nhập sai mật khẩu quá {max_attempts} lần. "
            f"Vui lòng thử lại sau {remaining} giây."
        )
    record = store.get_user(normalized)
    if not record:
        store.record_failed_login(normalized, resolved_source)
        raise AuthError("Tên tài khoản hoặc mật khẩu không đúng.")
    salt = b64decode(record["password_salt"])
    expected = b64decode(record["password_hash"])
    params = KdfParams.from_dict(record["kdf_params"])
    actual = derive_key(password, salt, params)
    if not hmac.compare_digest(actual, expected):
        store.record_failed_login(normalized, resolved_source)
        raise AuthError("Tên tài khoản hoặc mật khẩu không đúng.")
    store.clear_failed_logins(normalized, resolved_source)
    return normalized


def change_local_password(
    store: StateStore,
    username: str,
    current_password: str,
    new_password: str,
    *,
    params: KdfParams | None = None,
    source_key: str = LOCAL_AUTH_SOURCE_KEY,
) -> None:
    """Verify the current password and store a newly salted Argon2id hash."""
    normalized = authenticate_local_user(
        store, username, current_password, source_key=source_key
    )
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


def _validate_loopback_redirect_uri(redirect_uri: str) -> str:
    """Ensure the OAuth redirect_uri uses loopback HTTP callback with strict path."""
    cleaned = redirect_uri.strip()
    parsed = urlparse(cleaned)
    if (
        parsed.scheme != "http"
        or (parsed.hostname or "").casefold() not in _LOOPBACK_HOSTS
        or not parsed.port
        or parsed.path != "/oauth/google/callback"
        or parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
    ):
        raise OidcVerificationError("redirect_uri Google OAuth không hợp lệ.")
    return cleaned


def _b64url_decode(segment: str) -> bytes:
    if not isinstance(segment, str) or not segment:
        raise OidcVerificationError("Định dạng Base64URL của JWT không hợp lệ.")
    padded = segment + ("=" * (-len(segment) % 4))
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise OidcVerificationError("Không thể giải mã Base64URL từ ID Token.") from exc


def _jwk_int(value: object) -> int:
    if not isinstance(value, str) or not value:
        raise OidcVerificationError("Tham số khóa JWK không hợp lệ.")
    raw = _b64url_decode(value)
    return int.from_bytes(raw, "big")


def _verify_jws_signature(
    alg: str, signing_input: bytes, signature: bytes, jwk: dict
) -> None:
    """Verify JWS RS256 or ES256 signature against a JWKS public key."""
    if jwk.get("use") not in (None, "sig"):
        raise OidcVerificationError("Khóa JWKS không dành cho mục đích ký số.")
    kty = jwk.get("kty")
    try:
        if alg == "RS256" and kty == "RSA":
            pub = rsa.RSAPublicNumbers(_jwk_int(jwk.get("e")), _jwk_int(jwk.get("n"))).public_key()
            pub.verify(signature, signing_input, padding.PKCS1v15(), hashes.SHA256())
            return
        if alg == "ES256" and kty == "EC" and jwk.get("crv") == "P-256":
            from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

            if len(signature) != 64:
                raise OidcVerificationError("Độ dài chữ ký ES256 không hợp lệ.")
            r = int.from_bytes(signature[:32], "big")
            s = int.from_bytes(signature[32:], "big")
            if r <= 0 or s <= 0:
                raise OidcVerificationError("Thành phần chữ ký ES256 không hợp lệ.")
            pub_ec = ec.EllipticCurvePublicNumbers(
                _jwk_int(jwk.get("x")),
                _jwk_int(jwk.get("y")),
                ec.SECP256R1(),
            ).public_key()
            pub_ec.verify(
                encode_dss_signature(r, s), signing_input, ec.ECDSA(hashes.SHA256())
            )
            return
    except InvalidSignature as exc:
        raise OidcVerificationError("Chữ ký ID Token không hợp lệ.") from exc
    except (ValueError, TypeError) as exc:
        raise OidcVerificationError("Khóa công khai JWKS không hợp lệ.") from exc
    raise OidcVerificationError(f"Thuật toán ký ID Token không được hỗ trợ: {alg}.")


def build_google_auth_url(
    *,
    client_id: str,
    redirect_uri: str,
    state: str,
    code_verifier: str,
    nonce: str = "",
) -> str:
    """Build an RFC 7636 PKCE Google OAuth 2.0 / OIDC authorization URL."""
    cleaned_client = client_id.strip()
    if not cleaned_client:
        raise OidcVerificationError("Chưa cấu hình Google OAuth Client ID.")
    safe_redirect = _validate_loopback_redirect_uri(redirect_uri)
    if not state.strip() or not code_verifier.strip():
        raise OidcVerificationError("Thiếu state hoặc PKCE code_verifier hợp lệ.")
    params_dict: dict[str, str] = {
        "client_id": cleaned_client,
        "redirect_uri": safe_redirect,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "code_challenge": _pkce_challenge(code_verifier),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    if nonce.strip():
        params_dict["nonce"] = nonce.strip()
    query = urlencode(params_dict)
    return f"{_GOOGLE_AUTH_ENDPOINT}?{query}"


def _https_json_request(
    url: str, *, data: bytes | None = None, headers: dict | None = None
) -> dict:
    if not url.startswith("https://"):
        raise OidcVerificationError("Chỉ chấp nhận kết nối HTTPS tới Google OAuth.")
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:  # nosec B310 -- scheme validated above
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        for token_key in _SENSITIVE_OIDC_TOKENS:
            if token_key in detail:
                detail = "token endpoint error (detail redacted)"
                break
        raise OidcVerificationError(
            f"Google OAuth từ chối yêu cầu ({exc.code}): {detail[:180]}"
        ) from exc
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        raise OidcVerificationError(
            f"Không thể kết nối tới Google OAuth: {type(exc).__name__}"
        ) from exc


def fetch_google_jwks(jwks_uri: str = _GOOGLE_JWKS_ENDPOINT) -> dict:
    """Download Google's OpenID Connect JSON Web Key Set over HTTPS."""
    jwks = _https_json_request(jwks_uri)
    if not isinstance(jwks, dict) or not isinstance(jwks.get("keys"), list):
        raise OidcVerificationError("JWKS trả về từ Google không đúng cấu trúc.")
    return jwks


def verify_google_id_token(
    id_token: str,
    *,
    client_id: str,
    jwks: dict | None = None,
    jwks_fetcher: Callable[[], dict] | None = None,
    expected_nonce: str | None = None,
    now: float | None = None,
    clock_skew_seconds: int = 60,
) -> dict[str, object]:
    """Cryptographically verify a Google OIDC ID Token and validate its core claims."""
    cleaned_client = client_id.strip()
    if not cleaned_client:
        raise OidcVerificationError("Thiếu Google Client ID để xác minh ID Token.")
    if not isinstance(id_token, str) or id_token.count(".") != 2:
        raise OidcVerificationError("ID Token không đúng định dạng JWT 3 phần.")
    header_b64, payload_b64, sig_b64 = id_token.split(".")
    try:
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        claims = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OidcVerificationError("Không thể phân tích JSON của ID Token.") from exc
    if not isinstance(header, dict) or not isinstance(claims, dict):
        raise OidcVerificationError("Cấu trúc header/claims của ID Token không hợp lệ.")

    alg = str(header.get("alg") or "")
    if alg not in ("RS256", "ES256"):
        raise OidcVerificationError(f"Thuật toán JWT bị từ chối: {alg or 'empty'}.")
    if header.get("crit"):
        raise OidcVerificationError("ID Token chứa header mở rộng 'crit' không được hỗ trợ.")
    if header.get("b64") is False:
        raise OidcVerificationError("ID Token với 'b64=false' không được hỗ trợ.")
    kid = str(header.get("kid") or "").strip()
    if not kid:
        raise OidcVerificationError("ID Token thiếu header 'kid'.")

    key_set = jwks if jwks is not None else (jwks_fetcher() if jwks_fetcher else fetch_google_jwks())
    keys = key_set.get("keys") if isinstance(key_set, dict) else None
    if not isinstance(keys, list):
        raise OidcVerificationError("Tập khóa JWKS không hợp lệ.")
    matched = next(
        (item for item in keys if isinstance(item, dict) and item.get("kid") == kid),
        None,
    )
    if matched is None:
        raise OidcVerificationError("Không tìm thấy khóa JWKS khớp với 'kid' của ID Token.")
    if matched.get("alg") and matched.get("alg") != alg:
        raise OidcVerificationError("Thuật toán khóa JWKS không khớp header 'alg' của ID Token.")
    if isinstance(matched.get("key_ops"), list) and "verify" not in matched["key_ops"]:
        raise OidcVerificationError("Khóa JWKS không cấp quyền thao tác 'verify'.")

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = _b64url_decode(sig_b64)
    _verify_jws_signature(alg, signing_input, signature, matched)

    issuer = str(claims.get("iss") or "").strip()
    if issuer not in _GOOGLE_ISSUERS:
        raise OidcVerificationError("Claim 'iss' của ID Token không khớp Google.")

    aud = claims.get("aud")
    if isinstance(aud, str):
        if aud != cleaned_client:
            raise OidcVerificationError("Claim 'aud' của ID Token không khớp Client ID.")
    elif isinstance(aud, list) and all(isinstance(x, str) for x in aud):
        if cleaned_client not in aud or (len(aud) > 1 and claims.get("azp") != cleaned_client):
            raise OidcVerificationError("Danh sách 'aud'/'azp' của ID Token không hợp lệ.")
    else:
        raise OidcVerificationError("Claim 'aud' của ID Token không hợp lệ.")
    if "azp" in claims and claims.get("azp") != cleaned_client:
        raise OidcVerificationError("Claim 'azp' của ID Token không khớp Client ID.")

    current_ts = time.time() if now is None else float(now)
    exp = claims.get("exp")
    if isinstance(exp, bool) or not isinstance(exp, (int, float)):
        raise OidcVerificationError("ID Token thiếu hoặc sai kiểu claim 'exp'.")
    if float(exp) < current_ts - clock_skew_seconds:
        raise OidcVerificationError("ID Token Google đã hết hạn.")

    if "iat" in claims:
        iat = claims["iat"]
        if isinstance(iat, bool) or not isinstance(iat, (int, float)):
            raise OidcVerificationError("Claim 'iat' của ID Token không hợp lệ.")
        if float(iat) > current_ts + clock_skew_seconds:
            raise OidcVerificationError("ID Token có thời điểm phát hành ở tương lai.")

    if "nbf" in claims:
        nbf = claims["nbf"]
        if isinstance(nbf, bool) or not isinstance(nbf, (int, float)):
            raise OidcVerificationError("Claim 'nbf' của ID Token không hợp lệ.")
        if float(nbf) > current_ts + clock_skew_seconds:
            raise OidcVerificationError("ID Token chưa tới thời điểm hiệu lực.")

    if expected_nonce:
        token_nonce = str(claims.get("nonce") or "")
        if not hmac.compare_digest(token_nonce, expected_nonce):
            raise OidcVerificationError("Claim 'nonce' của ID Token không khớp phiên.")

    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub.strip() or len(sub.strip()) > 255:
        raise OidcVerificationError("ID Token thiếu định danh người dùng 'sub' hợp lệ.")

    if claims.get("email_verified") is not True:
        raise OidcVerificationError(
            "Tài khoản Google chưa xác minh email (email_verified != true)."
        )
    email = str(claims.get("email") or "").strip().casefold()
    if not email or "@" not in email:
        raise OidcVerificationError("ID Token không chứa email hợp lệ.")

    return {
        "iss": issuer,
        "sub": sub.strip(),
        "email": email,
        "email_verified": True,
        "name": str(claims.get("name") or email),
    }


def exchange_google_code(
    *,
    code: str,
    client_id: str,
    redirect_uri: str,
    code_verifier: str,
    client_secret: str = "",
    expected_nonce: str | None = None,
    jwks: dict | None = None,
    jwks_fetcher: Callable[[], dict] | None = None,
) -> dict[str, object]:
    """Exchange an OAuth authorization code and verify the returned OIDC ID Token."""
    if not code.strip():
        raise OidcVerificationError("Thiếu authorization code từ Google OAuth.")
    safe_redirect = _validate_loopback_redirect_uri(redirect_uri)
    payload = {
        "code": code.strip(),
        "client_id": client_id.strip(),
        "redirect_uri": safe_redirect,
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
    id_token = token_data.get("id_token")
    if not isinstance(id_token, str) or not id_token.strip():
        raise OidcVerificationError("Google OAuth không trả về id_token hợp lệ để xác minh.")
    return verify_google_id_token(
        id_token.strip(),
        client_id=client_id,
        jwks=jwks,
        jwks_fetcher=jwks_fetcher,
        expected_nonce=expected_nonce,
    )


def _google_account_username(issuer: str, sub: str) -> str:
    safe_sub = re.sub(r"[^a-zA-Z0-9._-]", "_", sub.strip())
    if len(safe_sub) <= 32 and safe_sub:
        return f"google:{safe_sub}"
    digest = hashlib.sha256(f"{issuer}|{sub}".encode()).hexdigest()[:24]
    return f"google:{digest}"


def ensure_google_local_user(
    store: StateStore,
    email: str = "",
    *,
    issuer: str = "",
    sub: str = "",
    email_verified: bool = False,
    name: str = "",
    params: KdfParams | None = None,
    confirm_legacy_migration: bool = False,
) -> str:
    """Resolve a local Yao profile keyed by verified OIDC (issuer, sub).

    Never auto-merges into an existing local password account on email match alone,
    and never treats `email_verified=True` alone as sufficient proof to silently transfer
    ownership of a pre-1C `google:<email>` legacy record (`confirm_legacy_migration=False`
    keeps legacy records untouched and creates an isolated `(issuer, sub)` profile).
    """
    norm_issuer = issuer.strip()
    norm_sub = sub.strip()
    norm_email = email.strip().casefold()
    if norm_issuer not in _GOOGLE_ISSUERS or not norm_sub:
        raise OidcVerificationError("Thiếu cặp định danh OIDC (issuer, sub) hợp lệ.")
    if email_verified is not True:
        raise OidcVerificationError("Không liên kết tài khoản Google chưa xác minh email.")

    existing = store.get_user_by_oauth(norm_issuer, norm_sub)
    if existing:
        store.bind_oauth_identity(
            existing["username"],
            auth_provider="google",
            oauth_issuer=norm_issuer,
            oauth_sub=norm_sub,
            email=norm_email,
            email_verified=True,
            display_name=name or existing.get("display_name", ""),
        )
        return existing["username"]

    if confirm_legacy_migration and norm_email:
        legacy_username = f"google:{norm_email}"
        legacy = store.get_user(legacy_username)
        if (
            legacy
            and legacy.get("auth_provider") == "google"
            and not legacy.get("oauth_sub")
        ):
            store.bind_oauth_identity(
                legacy_username,
                auth_provider="google",
                oauth_issuer=norm_issuer,
                oauth_sub=norm_sub,
                email=norm_email,
                email_verified=True,
                display_name=name or legacy.get("display_name", ""),
            )
            return legacy_username

    username = _google_account_username(norm_issuer, norm_sub)
    if store.get_user(username):
        suffix = hashlib.sha256(f"{norm_issuer}|{norm_sub}".encode()).hexdigest()[:12]
        username = f"google:{suffix}"

    kdf = params or KdfParams()
    salt = new_salt()
    random_secret = secrets.token_urlsafe(32)
    digest = derive_key(random_secret, salt, kdf)
    try:
        store.create_user(
            username,
            b64encode(salt),
            b64encode(digest),
            kdf.as_dict(),
            auth_provider="google",
            oauth_issuer=norm_issuer,
            oauth_sub=norm_sub,
            email=norm_email,
            email_verified=True,
            display_name=name,
        )
    except sqlite3.IntegrityError:
        bound = store.get_user_by_oauth(norm_issuer, norm_sub)
        if bound:
            return bound["username"]
        raise
    return username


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
        oauth_state_ttl: float = _DEFAULT_OAUTH_STATE_TTL_SECONDS,
        jwks: dict | None = None,
        jwks_fetcher: Callable[[], dict] | None = None,
    ) -> None:
        self.store = store
        self.device_label = device_label
        self.on_authenticated = on_authenticated
        self.kdf_params = kdf_params
        self.google_client_id = google_client_id.strip()
        self.google_client_secret = google_client_secret.strip()
        self.oauth_state_ttl = max(1.0, float(oauth_state_ttl))
        self.jwks = jwks
        self.jwks_fetcher = jwks_fetcher
        self.state = secrets.token_urlsafe(24)
        self.google_state = secrets.token_urlsafe(24)
        self.google_verifier = secrets.token_urlsafe(48)
        self.google_nonce = secrets.token_urlsafe(24)
        now = time.monotonic()
        self._state_expires_at = now + self.oauth_state_ttl
        self._google_state_expires_at = now + self.oauth_state_ttl
        self._google_state_used = False
        self._codes: dict[str, tuple[str, float]] = {}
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
            nonce=self.google_nonce,
        )

    def _consume_google_state(self, req_state: str) -> bool:
        with self._lock:
            valid = (
                bool(self.google_client_id)
                and not self._google_state_used
                and time.monotonic() <= self._google_state_expires_at
                and bool(req_state)
                and hmac.compare_digest(req_state, self.google_state)
            )
            if valid:
                self._google_state_used = True
            return valid

    def _is_local_state_valid(self, req_state: str) -> bool:
        with self._lock:
            return (
                time.monotonic() <= self._state_expires_at
                and bool(req_state)
                and hmac.compare_digest(req_state, self.state)
            )

    def start(self) -> str:
        if self._httpd is not None:
            return self.url
        server_ref = self

        class AuthHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):  # noqa: A002 -- BaseHTTPRequestHandler signature
                return

            def _send_html(self, status: int, title: str, body: str) -> None:
                payload = render_html_document(title, body)
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)

            def _render_auth_form(
                self, error: str = "", active_tab: str | None = None
            ) -> bytes:
                return render_auth_form_page(
                    device_label=server_ref.device_label,
                    state=server_ref.state,
                    has_users=server_ref.store.has_users(),
                    error=error,
                    active_tab=active_tab,
                    google_auth_url=(
                        server_ref.google_auth_url() if server_ref.google_client_id else ""
                    ),
                )

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                req_state = (params.get("state") or [""])[0]
                if parsed.path == "/oauth/google/callback":
                    if not server_ref._consume_google_state(req_state):
                        self._send_html(
                            HTTPStatus.FORBIDDEN,
                            "Phiên Google OAuth không hợp lệ",
                            "<h1>Phiên Google OAuth đã sử dụng, hết hạn hoặc không hợp lệ</h1><p class='sub'>Vui lòng thử lại từ ứng dụng Yao.</p>",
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
                            expected_nonce=server_ref.google_nonce,
                            jwks=server_ref.jwks,
                            jwks_fetcher=server_ref.jwks_fetcher,
                        )
                        username = ensure_google_local_user(
                            server_ref.store,
                            str(profile["email"]),
                            issuer=str(profile["iss"]),
                            sub=str(profile["sub"]),
                            email_verified=bool(profile["email_verified"]),
                            name=str(profile.get("name") or ""),
                            params=server_ref.kdf_params,
                        )
                    except (ValueError, OidcVerificationError) as exc:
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
                        f"<h1>Xin chào, {html.escape(str(profile['name']))}!</h1>"
                        f"<p class='sub'>Đã xác thực qua {html.escape(str(profile['email']))}. Bạn có thể đóng tab trình duyệt này.</p>",
                    )
                    return

                if not server_ref._is_local_state_valid(req_state):
                    self._send_html(
                        HTTPStatus.FORBIDDEN,
                        "Phiên không hợp lệ",
                        "<h1>Phiên xác thực hết hạn hoặc không hợp lệ</h1><p class='sub'>Vui lòng mở lại liên kết từ ứng dụng Yao.</p>",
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
                    username = None
                    with server_ref._lock:
                        entry = server_ref._codes.pop(code, None)
                        if entry and time.monotonic() <= entry[1]:
                            username = entry[0]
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
                if not server_ref._is_local_state_valid(req_state):
                    self._send_html(
                        HTTPStatus.FORBIDDEN,
                        "Phiên không hợp lệ",
                        "<h1>Mã phiên không khớp hoặc đã hết hạn</h1>",
                    )
                    return
                username = (form.get("username") or [""])[0]
                password = (form.get("password") or [""])[0]
                try:
                    if parsed.path == "/auth/login":
                        client_ip = (
                            self.client_address[0]
                            if self.client_address
                            else "127.0.0.1"
                        )
                        authed = authenticate_local_user(
                            server_ref.store,
                            username,
                            password,
                            source_key=resolve_local_source_key(client_ip),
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
                    server_ref._codes[code] = (authed, time.monotonic() + 120.0)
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
