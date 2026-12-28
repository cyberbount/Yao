"""Tests for local Argon2id accounts, localhost Chrome callback auth and device permissions."""

import base64
import json
import os
import sqlite3
import stat
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

from yao.auth import (
    LocalAuthServer,
    authenticate_local_user,
    build_google_auth_url,
    change_local_password,
    ensure_google_local_user,
    exchange_google_code,
    open_url_in_browser,
    register_local_user,
    verify_google_id_token,
)
from yao.crypto import KdfParams, b64encode, derive_key, new_salt
from yao.devices import classify_storage_kind, scan_storage_devices
from yao.errors import (
    AccountRateLimitError,
    OidcVerificationError,
    PasswordPolicyError,
)
from yao.permissions import (
    current_device_id,
    device_profile,
    missing_device_grants,
    preflight_permissions,
)
from yao.state import StateStore

FAST_KDF = KdfParams(time_cost=1, memory_cost_kib=8192, parallelism=1)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class AuthAndPermissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="yao-auth-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = StateStore(self.root / "state")

    def test_register_authenticate_and_change_password(self):
        username = register_local_user(
            self.store, "Alice_01", "secret-pass", params=FAST_KDF
        )
        self.assertEqual(username, "alice_01")
        record = self.store.get_user("alice_01")
        self.assertIsNotNone(record)
        self.assertNotIn("secret-pass", record["password_hash"])
        self.assertEqual(
            authenticate_local_user(self.store, "Alice_01", "secret-pass"), "alice_01"
        )
        with self.assertRaises(ValueError):
            authenticate_local_user(self.store, "alice_01", "wrong-pass")
        with self.assertRaises(ValueError):
            register_local_user(self.store, "alice_01", "another-pass", params=FAST_KDF)

        change_local_password(
            self.store, "alice_01", "secret-pass", "new-secret", params=FAST_KDF
        )
        with self.assertRaises(ValueError):
            authenticate_local_user(self.store, "alice_01", "secret-pass")
        self.assertEqual(
            authenticate_local_user(self.store, "alice_01", "new-secret"), "alice_01"
        )

    def test_login_rate_limiting_and_reset_on_success(self):
        register_local_user(self.store, "lock_user", "right-pass", params=FAST_KDF)
        for _ in range(5):
            with self.assertRaises(ValueError) as wrong:
                authenticate_local_user(
                    self.store, "lock_user", "bad-pass", source_key="127.0.0.1"
                )
            self.assertIn("không đúng", str(wrong.exception))

        with self.assertRaises(ValueError) as locked:
            authenticate_local_user(
                self.store, "lock_user", "right-pass", source_key="127.0.0.1"
            )
        self.assertIn("quá 5 lần", str(locked.exception))

        # Another source or after window expiry can still authenticate and clears counter.
        self.assertEqual(
            authenticate_local_user(
                self.store, "lock_user", "right-pass", source_key="other-client"
            ),
            "lock_user",
        )
        self.store.clear_failed_logins("lock_user", "127.0.0.1")
        self.assertEqual(
            authenticate_local_user(
                self.store, "lock_user", "right-pass", source_key="127.0.0.1"
            ),
            "lock_user",
        )
        self.assertEqual(
            self.store.count_recent_failed_logins("lock_user", "127.0.0.1"), 0
        )

    def test_local_auth_server_register_and_single_use_callback(self):
        authenticated = []
        server = LocalAuthServer(
            self.store,
            device_label="TestDevice",
            on_authenticated=authenticated.append,
            kdf_params=FAST_KDF,
        )
        auth_url = server.start()
        self.addCleanup(server.stop)
        base = auth_url.split("/auth")[0]

        with self.assertRaises(urllib.error.HTTPError) as bad_state:
            urllib.request.urlopen(f"{base}/auth?state=wrong")
        self.assertEqual(bad_state.exception.code, 403)

        with urllib.request.urlopen(auth_url) as resp:
            self.assertEqual(resp.status, 200)
            html = resp.read().decode("utf-8")
        self.assertIn("Đăng nhập", html)
        self.assertIn("Tạo tài khoản", html)

        opener = urllib.request.build_opener(_NoRedirect)
        body = urllib.parse.urlencode(
            {
                "state": server.state,
                "username": "bob_user",
                "password": "password123",
                "confirm": "password123",
            }
        ).encode("utf-8")
        req = urllib.request.Request(f"{base}/auth/register", data=body, method="POST")
        with self.assertRaises(urllib.error.HTTPError) as redirect:
            opener.open(req)
        self.assertEqual(redirect.exception.code, 303)
        location = redirect.exception.headers["Location"]
        self.assertTrue(location.startswith("/callback?"))

        with urllib.request.urlopen(f"{base}{location}") as cb:
            self.assertEqual(cb.status, 200)
            self.assertIn("bob_user", cb.read().decode("utf-8"))
        self.assertEqual(authenticated, ["bob_user"])

        with self.assertRaises(urllib.error.HTTPError) as replay:
            urllib.request.urlopen(f"{base}{location}")
        self.assertEqual(replay.exception.code, 400)

    def test_preflight_permissions_and_persistent_grants(self):
        src_dir = self.root / "docs"
        src_dir.mkdir()
        src_file = src_dir / "note.txt"
        src_file.write_text("hello", encoding="utf-8")
        dest_dir = self.root / "backups" / "run1"

        report = preflight_permissions("backup", [str(src_file)], str(dest_dir))
        self.assertEqual(report.denied, [])
        self.assertEqual(len(report.allowed), 2)

        device_id = current_device_id()
        missing = missing_device_grants(self.store, "alice", device_id, report)
        self.assertEqual(len(missing), 2)

        self.store.grant_device_permissions(
            "alice",
            device_id,
            [("read", str(src_dir.resolve())), ("write", str(dest_dir.parent.resolve()))],
        )
        self.assertEqual(missing_device_grants(self.store, "alice", device_id, report), [])

        self.store.revoke_device_permissions("alice", device_id)
        self.assertEqual(
            len(missing_device_grants(self.store, "alice", device_id, report)), 2
        )

    def test_preflight_reports_missing_or_unreadable_source(self):
        missing_path = self.root / "does-not-exist"
        report = preflight_permissions("scan", [str(missing_path)])
        self.assertEqual(len(report.denied), 1)

        if os.name == "posix" and os.geteuid() != 0:
            locked = self.root / "locked.txt"
            locked.write_text("secret", encoding="utf-8")
            locked.chmod(0)
            self.addCleanup(lambda: locked.chmod(0o600))
            locked_report = preflight_permissions("scan", [str(locked)])
            self.assertEqual(len(locked_report.denied), 1)

    def test_open_url_in_browser_uses_detected_chrome_executable(self):
        with (
            patch.dict(os.environ, {}, clear=False),
            patch(
                "yao.auth._find_browser_executable",
                return_value="/mnt/c/Program Files/Google/Chrome/Application/chrome.exe",
            ),
            patch("yao.auth.webbrowser.BackgroundBrowser") as bg_cls,
        ):
            os.environ.pop("YAO_NO_AUTO_BROWSER", None)
            bg_cls.return_value.open.return_value = True
            opened, name = open_url_in_browser("http://127.0.0.1:1234/auth?state=abc")
        self.assertTrue(opened)
        self.assertEqual(name, "chrome.exe")
        bg_cls.assert_called_once_with(
            "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"
        )
        bg_cls.return_value.open.assert_called_once_with(
            "http://127.0.0.1:1234/auth?state=abc", new=2
        )

    def test_open_url_in_browser_falls_back_when_chrome_absent(self):
        with (
            patch.dict(os.environ, {}, clear=False),
            patch("yao.auth._find_browser_executable", return_value=""),
            patch("yao.auth.webbrowser.open", return_value=True) as wb_open,
        ):
            os.environ.pop("YAO_NO_AUTO_BROWSER", None)
            opened, name = open_url_in_browser("http://127.0.0.1:4321/auth?state=xyz")
        self.assertTrue(opened)
        self.assertEqual(name, "default")
        wb_open.assert_called_once_with("http://127.0.0.1:4321/auth?state=xyz", new=2)

    def test_device_profile_includes_real_machine_metadata(self):
        profile = device_profile()
        for key in ("hostname", "os_short", "arch", "cpus", "user", "fingerprint"):
            self.assertTrue(profile[key], f"Missing {key}")
        device_id = current_device_id()
        self.assertIn(profile["hostname"], device_id)
        self.assertIn(profile["fingerprint"], device_id)

    def test_google_oauth_pkce_url_and_callback_flow(self):
        auth_url = build_google_auth_url(
            client_id="client-123.apps.googleusercontent.com",
            redirect_uri="http://127.0.0.1:5000/oauth/google/callback",
            state="state123",
            code_verifier="verifier-secret-value-0123456789abcdef",
        )
        parsed = urllib.parse.urlparse(auth_url)
        qs = urllib.parse.parse_qs(parsed.query)
        self.assertEqual(parsed.netloc, "accounts.google.com")
        self.assertEqual(qs["client_id"], ["client-123.apps.googleusercontent.com"])
        self.assertEqual(qs["code_challenge_method"], ["S256"])

        authenticated: list[str] = []
        server = LocalAuthServer(
            self.store,
            device_label="TestPC",
            on_authenticated=authenticated.append,
            kdf_params=FAST_KDF,
            google_client_id="client-123.apps.googleusercontent.com",
        )
        auth_url = server.start()
        self.addCleanup(server.stop)
        base = auth_url.split("/auth")[0]
        with urllib.request.urlopen(auth_url) as resp:
            self.assertEqual(resp.status, 200)
            auth_html = resp.read().decode("utf-8")
        self.assertIn("togglePw", auth_html)
        self.assertIn("Đăng nhập bằng tài khoản Google", auth_html)

        with (
            patch(
                "yao.auth.exchange_google_code",
                return_value={
                    "iss": "https://accounts.google.com",
                    "sub": "10987654321",
                    "email": "google.user@gmail.com",
                    "email_verified": True,
                    "name": "Google User",
                },
            ),
            urllib.request.urlopen(
                f"{base}/oauth/google/callback?code=sample-code&state={server.google_state}"
            ) as cb,
        ):
            self.assertEqual(cb.status, 200)
            cb_html = cb.read().decode("utf-8")
        self.assertIn("google.user@gmail.com", cb_html)
        self.assertEqual(len(authenticated), 1)
        same_user = ensure_google_local_user(
            self.store,
            "Google.User@gmail.com",
            issuer="https://accounts.google.com",
            sub="10987654321",
            email_verified=True,
            params=FAST_KDF,
        )
        self.assertEqual(same_user, authenticated[0])

        with self.assertRaises(urllib.error.HTTPError) as replay_google:
            urllib.request.urlopen(
                f"{base}/oauth/google/callback?code=sample-code&state={server.google_state}"
            )
        self.assertEqual(replay_google.exception.code, 403)

    def test_storage_device_classification_and_host_usb_ssd_hdd_detection(self):
        self.assertEqual(classify_storage_kind(bus="USB", model="WIN8"), "USB")
        self.assertEqual(
            classify_storage_kind(bus="NVMe", model="WD Green SN3000 1TB"), "NVMe SSD"
        )
        self.assertEqual(classify_storage_kind(bus="SATA", media="SSD"), "SSD")
        self.assertEqual(classify_storage_kind(bus="SATA", media="HDD"), "HDD")

        fake_host = [
            {
                "letter": "G",
                "host_path": "G:\\",
                "label": "CCCOMA_X64F",
                "model": "WIN8",
                "bus": "USB",
                "kind": "USB",
                "removable": True,
                "total": 64 * 1024**3,
                "free": 60 * 1024**3,
            },
            {
                "letter": "H",
                "host_path": "H:\\",
                "label": "DATA_HDD",
                "model": "Seagate 2TB",
                "bus": "SATA",
                "kind": "HDD",
                "removable": False,
                "total": 2000 * 1024**3,
                "free": 1500 * 1024**3,
            },
        ]
        with (
            patch("yao.devices.is_wsl", return_value=True),
            patch("yao.devices.query_windows_volumes", return_value=fake_host),
        ):
            detected = scan_storage_devices(include_host=True)
        by_path = {d["path"]: d for d in detected}
        if os.name == "nt":
            self.assertIn("G:\\", by_path)
            self.assertEqual(by_path["G:\\"]["kind"], "USB")
            self.assertIn("H:\\", by_path)
            self.assertEqual(by_path["H:\\"]["kind"], "HDD")
        else:
            self.assertIn("/mnt/g", by_path)
            self.assertEqual(by_path["/mnt/g"]["kind"], "USB")
            self.assertIn("/mnt/h", by_path)
            self.assertEqual(by_path["/mnt/h"]["kind"], "HDD")

    def test_sqlite_posix_permissions_restricted_to_owner(self):
        if os.name != "posix":
            self.skipTest("POSIX file permission modes apply only on POSIX hosts")
        wal_path = Path(f"{self.store.path}-wal")
        shm_path = Path(f"{self.store.path}-shm")
        wal_path.write_bytes(b"")
        shm_path.write_bytes(b"")
        wal_path.chmod(0o644)
        shm_path.chmod(0o644)
        self.store.save_settings({"theme_check": "ok"})
        self.assertEqual(stat.S_IMODE(self.store.directory.stat().st_mode) & 0o077, 0)
        self.assertEqual(stat.S_IMODE(self.store.path.stat().st_mode) & 0o077, 0)
        self.assertEqual(stat.S_IMODE(wal_path.stat().st_mode) & 0o077, 0)
        self.assertEqual(stat.S_IMODE(shm_path.stat().st_mode) & 0o077, 0)

    def test_sqlite_non_destructive_legacy_migration(self):
        legacy_dir = self.root / "legacy_state"
        legacy_dir.mkdir(parents=True)
        db_path = legacy_dir / "state.sqlite3"
        conn = sqlite3.connect(db_path)
        with conn:
            conn.execute("""CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)""")
            conn.execute("""CREATE TABLE history (
                id INTEGER PRIMARY KEY, created TEXT NOT NULL, kind TEXT NOT NULL,
                destination TEXT NOT NULL, status TEXT NOT NULL, files INTEGER NOT NULL,
                bytes INTEGER NOT NULL, seconds REAL NOT NULL, message TEXT NOT NULL
            )""")
            conn.execute("""CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                kdf_params TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")
            conn.execute(
                "INSERT INTO users VALUES (1, 'old_local', 'c2FsdA==', 'aGFzaA==', ?, '2026-01-01T00:00:00')",
                ('{"time_cost": 3, "memory_cost_kib": 65536, "parallelism": 2, "hash_length": 32}',),
            )
            conn.execute(
                "INSERT INTO users VALUES (2, 'google:legacy.user@example.com', 'c2FsdA==', 'aGFzaA==', ?, '2026-01-01T00:00:00')",
                ('{"time_cost": 3, "memory_cost_kib": 65536, "parallelism": 2, "hash_length": 32}',),
            )
            conn.execute(
                "INSERT INTO history VALUES (1, '2026-01-01T01:00:00', 'backup', '/tmp/a', 'success', 2, 100, 0.5, 'ok')"
            )
            conn.execute(
                "INSERT INTO history VALUES (2, '2026-01-01T02:00:00', 'restore', '/tmp/b', 'success', 2, 100, 0.5, 'ok')"
            )
        conn.close()

        migrated = StateStore(legacy_dir)
        old_user = migrated.get_user("old_local")
        old_google = migrated.get_user("google:legacy.user@example.com")
        self.assertIsNotNone(old_user)
        self.assertEqual(old_user["auth_provider"], "local")
        self.assertIsNotNone(old_google)
        self.assertEqual(old_google["auth_provider"], "google")
        self.assertEqual(old_google["email"], "legacy.user@example.com")

        rows = {row["kind"]: row for row in migrated.history()}
        self.assertEqual(rows["backup"]["task_status"], "success")
        self.assertEqual(rows["backup"]["verification_status"], "not_verified")
        self.assertEqual(rows["restore"]["task_status"], "success")
        self.assertEqual(rows["restore"]["verification_status"], "legacy_unverified")

        migrated.record(
            kind="restore",
            destination="/tmp/c",
            task_status="partial_success",
            verification_status="verified",
            files=3,
            skipped=1,
            warnings=["Skipped locked file"],
        )
        newest = migrated.history()[0]
        self.assertEqual(newest["task_status"], "partial_success")
        self.assertEqual(newest["verification_status"], "verified")
        self.assertEqual(newest["skipped"], 1)
        self.assertEqual(newest["warnings"], ["Skipped locked file"])

    @staticmethod
    def _b64u(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")

    @classmethod
    def _make_rsa_jwks_and_signer(cls):
        priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pub = priv.public_key().public_numbers()
        n_bytes = pub.n.to_bytes((pub.n.bit_length() + 7) // 8, "big")
        e_bytes = pub.e.to_bytes((pub.e.bit_length() + 7) // 8, "big")
        jwks = {
            "keys": [
                {
                    "kty": "RSA",
                    "alg": "RS256",
                    "use": "sig",
                    "kid": "yao-test-kid-1",
                    "n": cls._b64u(n_bytes),
                    "e": cls._b64u(e_bytes),
                }
            ]
        }

        def sign_jwt(claims: dict, *, header_override: dict | None = None) -> str:
            hdr = {"alg": "RS256", "typ": "JWT", "kid": "yao-test-kid-1"}
            if header_override:
                hdr.update(header_override)
            head_b64 = cls._b64u(json.dumps(hdr).encode("utf-8"))
            pay_b64 = cls._b64u(json.dumps(claims).encode("utf-8"))
            signing_input = f"{head_b64}.{pay_b64}".encode("ascii")
            if hdr.get("alg") == "RS256":
                sig = priv.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
            else:
                sig = b"forged-non-rsa"
            return f"{head_b64}.{pay_b64}.{cls._b64u(sig)}"

        return jwks, sign_jwt

    def test_local_password_policy_non_retroactive_for_existing_users(self):
        with self.assertRaises(PasswordPolicyError):
            register_local_user(self.store, "new_user", "short7!", params=FAST_KDF)

        # Pre-existing legacy account with 6-char password remains able to log in.
        legacy_salt = new_salt()
        legacy_digest = derive_key("oldpw6", legacy_salt, FAST_KDF)
        self.store.create_user(
            "legacy_user",
            b64encode(legacy_salt),
            b64encode(legacy_digest),
            FAST_KDF.as_dict(),
        )
        self.assertEqual(
            authenticate_local_user(self.store, "legacy_user", "oldpw6"),
            "legacy_user",
        )
        with self.assertRaises(PasswordPolicyError):
            change_local_password(
                self.store, "legacy_user", "oldpw6", "short7!", params=FAST_KDF
            )
        change_local_password(
            self.store, "legacy_user", "oldpw6", "newlongpass8", params=FAST_KDF
        )
        self.assertEqual(
            authenticate_local_user(self.store, "legacy_user", "newlongpass8"),
            "legacy_user",
        )

    def test_rate_limit_unified_across_desktop_and_localhost_http(self):
        register_local_user(
            self.store, "shared_lock", "ValidPass123", params=FAST_KDF
        )
        for _ in range(4):
            with self.assertRaises(ValueError):
                authenticate_local_user(
                    self.store, "shared_lock", "WrongPass1", source_key="local"
                )

        server = LocalAuthServer(
            self.store, device_label="TestPC", kdf_params=FAST_KDF
        )
        auth_url = server.start()
        self.addCleanup(server.stop)
        base = auth_url.split("/auth")[0]

        # 5th failed attempt arrives over localhost HTTP and completes the shared bucket.
        body = urllib.parse.urlencode(
            {
                "state": server.state,
                "username": "shared_lock",
                "password": "WrongPass2",
            }
        ).encode("utf-8")
        req = urllib.request.Request(f"{base}/auth/login", data=body, method="POST")
        with self.assertRaises(urllib.error.HTTPError) as http_fail:
            urllib.request.urlopen(req)
        self.assertEqual(http_fail.exception.code, 400)

        # Now Desktop GUI (`source_key='local'`) is immediately locked out even with valid password.
        with self.assertRaises(AccountRateLimitError):
            authenticate_local_user(
                self.store, "shared_lock", "ValidPass123", source_key="local"
            )

    def test_oidc_id_token_jws_verification_and_claims_mock_jwks(self):
        """[Mock JWKS/RSA] Verify RS256 JWS signature, claims, and redaction."""
        jwks, sign_jwt = self._make_rsa_jwks_and_signer()
        now = 1_800_000_000.0
        base_claims = {
            "iss": "https://accounts.google.com",
            "sub": "sub-1234567890",
            "aud": "client-xyz.apps.googleusercontent.com",
            "iat": now - 10,
            "exp": now + 300,
            "nonce": "nonce-abc",
            "email": "Verified.User@gmail.com",
            "email_verified": True,
            "name": "Verified User",
        }
        good_jwt = sign_jwt(base_claims)
        verified = verify_google_id_token(
            good_jwt,
            client_id="client-xyz.apps.googleusercontent.com",
            jwks=jwks,
            expected_nonce="nonce-abc",
            now=now,
        )
        self.assertEqual(verified["sub"], "sub-1234567890")
        self.assertEqual(verified["email"], "verified.user@gmail.com")
        self.assertTrue(verified["email_verified"])

        # Forged alg=none, wrong aud, expired exp, wrong iss, unverified email, tampered payload.
        for bad_jwt in (
            sign_jwt(base_claims, header_override={"alg": "none"}),
            sign_jwt({**base_claims, "aud": "evil-client"}),
            sign_jwt({**base_claims, "exp": now - 120}),
            sign_jwt({**base_claims, "iss": "https://evil.example"}),
            sign_jwt({**base_claims, "nonce": "wrong-nonce"}),
            sign_jwt({**base_claims, "email_verified": False}),
            good_jwt[:-3] + "AAA",
        ):
            with self.assertRaises(OidcVerificationError):
                verify_google_id_token(
                    bad_jwt,
                    client_id="client-xyz.apps.googleusercontent.com",
                    jwks=jwks,
                    expected_nonce="nonce-abc",
                    now=now,
                )

        # Verify exchange_google_code uses id_token cryptographically (mocked HTTPS POST only).
        with patch(
            "yao.auth._https_json_request",
            return_value={
                "access_token": "secret-access-token",
                "id_token": sign_jwt(
                    {**base_claims, "iat": time.time() - 5, "exp": time.time() + 300}
                ),
            },
        ):
            exchanged = exchange_google_code(
                code="auth-code-1",
                client_id="client-xyz.apps.googleusercontent.com",
                redirect_uri="http://127.0.0.1:45555/oauth/google/callback",
                code_verifier="verifier-0123456789",
                expected_nonce="nonce-abc",
                jwks=jwks,
            )
        self.assertEqual(exchanged["sub"], "sub-1234567890")
        self.assertNotIn("id_token", exchanged)
        self.assertNotIn("access_token", exchanged)

    def test_oidc_state_ttl_single_use_and_concurrency(self):
        """[Mock JWKS] Ensure google_state allows at most one concurrent callback and honors TTL."""
        with self.assertRaises(OidcVerificationError):
            build_google_auth_url(
                client_id="client-xyz",
                redirect_uri="https://evil.example/oauth/google/callback",
                state="s1",
                code_verifier="v1",
            )

        jwks, sign_jwt = self._make_rsa_jwks_and_signer()
        authenticated: list[str] = []
        server = LocalAuthServer(
            self.store,
            device_label="TestPC",
            on_authenticated=authenticated.append,
            kdf_params=FAST_KDF,
            google_client_id="client-xyz.apps.googleusercontent.com",
            jwks=jwks,
        )
        auth_url = server.start()
        self.addCleanup(server.stop)
        base = auth_url.split("/auth")[0]

        valid_id_token = sign_jwt(
            {
                "iss": "https://accounts.google.com",
                "sub": "concurrent-sub-1",
                "aud": "client-xyz.apps.googleusercontent.com",
                "iat": time.time() - 5,
                "exp": time.time() + 300,
                "nonce": server.google_nonce,
                "email": "race@gmail.com",
                "email_verified": True,
                "name": "Race Tester",
            }
        )
        barrier = threading.Barrier(2)
        results: list[int] = []
        res_lock = threading.Lock()

        def hit_callback():
            barrier.wait(timeout=3)
            try:
                with urllib.request.urlopen(
                    f"{base}/oauth/google/callback?code=c1&state={server.google_state}"
                ) as resp:
                    status = resp.status
            except urllib.error.HTTPError as err:
                status = err.code
            with res_lock:
                results.append(status)

        with patch(
            "yao.auth._https_json_request",
            return_value={"id_token": valid_id_token},
        ):
            t1 = threading.Thread(target=hit_callback)
            t2 = threading.Thread(target=hit_callback)
            t1.start()
            t2.start()
            t1.join(timeout=5)
            t2.join(timeout=5)

        self.assertEqual(sorted(results), [200, 403])
        self.assertEqual(len(authenticated), 1)

        # Expired TTL state must be rejected with 403.
        expired_server = LocalAuthServer(
            self.store,
            device_label="TestPC",
            google_client_id="client-xyz",
            oauth_state_ttl=1.0,
        )
        exp_url = expired_server.start()
        self.addCleanup(expired_server.stop)
        expired_server._google_state_expires_at = time.monotonic() - 5.0
        exp_base = exp_url.split("/auth")[0]
        with self.assertRaises(urllib.error.HTTPError) as exp_err:
            urllib.request.urlopen(
                f"{exp_base}/oauth/google/callback?code=c1&state={expired_server.google_state}"
            )
        self.assertEqual(exp_err.exception.code, 403)

    def test_oidc_identity_binding_prevents_email_account_hijack(self):
        # Local password account named like an email or plain name must NEVER be hijacked.
        register_local_user(self.store, "alice", "LocalStrong99!", params=FAST_KDF)
        oauth_user = ensure_google_local_user(
            self.store,
            "alice@gmail.com",
            issuer="https://accounts.google.com",
            sub="sub-alice-oidc",
            email_verified=True,
            name="Alice Google",
            params=FAST_KDF,
        )
        self.assertNotEqual(oauth_user, "alice")
        rec = self.store.get_user_by_oauth("https://accounts.google.com", "sub-alice-oidc")
        self.assertIsNotNone(rec)
        self.assertEqual(rec["username"], oauth_user)

        # Same (issuer, sub) stays mapped to the same account even if email changes.
        same_user_new_email = ensure_google_local_user(
            self.store,
            "alice.renamed@gmail.com",
            issuer="https://accounts.google.com",
            sub="sub-alice-oidc",
            email_verified=True,
            params=FAST_KDF,
        )
        self.assertEqual(same_user_new_email, oauth_user)

        # Legacy pre-1C `google:<email>` record is NOT auto-claimed on email_verified=True alone.
        self.store.create_user(
            "google:old.google@gmail.com",
            b64encode(new_salt()),
            b64encode(derive_key("random-legacy-secret-32", new_salt(), FAST_KDF)),
            FAST_KDF.as_dict(),
            auth_provider="google",
            email="old.google@gmail.com",
        )
        unconfirmed = ensure_google_local_user(
            self.store,
            "old.google@gmail.com",
            issuer="https://accounts.google.com",
            sub="sub-migrated-99",
            email_verified=True,
            params=FAST_KDF,
        )
        self.assertNotEqual(unconfirmed, "google:old.google@gmail.com")
        legacy_untouched = self.store.get_user("google:old.google@gmail.com")
        self.assertEqual(legacy_untouched["oauth_sub"], "")

        # Explicit user-confirmed migration binds a separate unbound legacy record only for auth_provider='google'.
        self.store.create_user(
            "google:confirmed.old@gmail.com",
            b64encode(new_salt()),
            b64encode(derive_key("random-legacy-secret-32", new_salt(), FAST_KDF)),
            FAST_KDF.as_dict(),
            auth_provider="google",
            email="confirmed.old@gmail.com",
        )
        migrated = ensure_google_local_user(
            self.store,
            "confirmed.old@gmail.com",
            issuer="https://accounts.google.com",
            sub="sub-migrated-100",
            email_verified=True,
            params=FAST_KDF,
            confirm_legacy_migration=True,
        )
        self.assertEqual(migrated, "google:confirmed.old@gmail.com")
        bound = self.store.get_user("google:confirmed.old@gmail.com")
        self.assertEqual(bound["oauth_sub"], "sub-migrated-100")

        # Local accounts must never be migrated even if confirm_legacy_migration=True.
        self.store.create_user(
            "google:local_only@gmail.com",
            b64encode(new_salt()),
            b64encode(derive_key("LocalPass!2026", new_salt(), FAST_KDF)),
            FAST_KDF.as_dict(),
            auth_provider="local",
            email="local_only@gmail.com",
        )
        non_local = ensure_google_local_user(
            self.store,
            "local_only@gmail.com",
            issuer="https://accounts.google.com",
            sub="sub-local-block",
            email_verified=True,
            params=FAST_KDF,
            confirm_legacy_migration=True,
        )
        self.assertNotEqual(non_local, "google:local_only@gmail.com")
        self.assertEqual(
            self.store.get_user("google:local_only@gmail.com")["oauth_sub"], ""
        )

    def test_oidc_es256_crit_and_jwk_alg_enforcement(self):
        """[Mock JWKS/EC] Verify ES256 P-256 support, 'crit'/'b64' rejection, and JWK alg/key_ops checks."""
        priv_ec = ec.generate_private_key(ec.SECP256R1())
        pub_ec = priv_ec.public_key().public_numbers()
        x_bytes = pub_ec.x.to_bytes(32, "big")
        y_bytes = pub_ec.y.to_bytes(32, "big")
        ec_jwks = {
            "keys": [
                {
                    "kty": "EC",
                    "crv": "P-256",
                    "alg": "ES256",
                    "use": "sig",
                    "key_ops": ["verify"],
                    "kid": "yao-ec-1",
                    "x": self._b64u(x_bytes),
                    "y": self._b64u(y_bytes),
                }
            ]
        }

        now = 1_800_000_000.0
        claims = {
            "iss": "https://accounts.google.com",
            "sub": "ec-sub-42",
            "aud": "client-xyz.apps.googleusercontent.com",
            "iat": now - 5,
            "exp": now + 300,
            "email": "ec.user@gmail.com",
            "email_verified": True,
        }

        def sign_ec(hdr: dict, payload: dict) -> str:
            h_b = self._b64u(json.dumps(hdr).encode("utf-8"))
            p_b = self._b64u(json.dumps(payload).encode("utf-8"))
            signing_input = f"{h_b}.{p_b}".encode("ascii")
            der_sig = priv_ec.sign(signing_input, ec.ECDSA(hashes.SHA256()))
            r_val, s_val = decode_dss_signature(der_sig)
            raw_sig = r_val.to_bytes(32, "big") + s_val.to_bytes(32, "big")
            return f"{h_b}.{p_b}.{self._b64u(raw_sig)}"

        good_es256 = sign_ec({"alg": "ES256", "kid": "yao-ec-1", "typ": "JWT"}, claims)
        res = verify_google_id_token(
            good_es256,
            client_id="client-xyz.apps.googleusercontent.com",
            jwks=ec_jwks,
            now=now,
        )
        self.assertEqual(res["sub"], "ec-sub-42")

        # Reject RFC 7515 unsupported 'crit' extension, b64=false, JWK alg/key_ops mismatch, zero signature.
        with self.assertRaises(OidcVerificationError):
            verify_google_id_token(
                sign_ec({"alg": "ES256", "kid": "yao-ec-1", "crit": ["exp"]}, claims),
                client_id="client-xyz.apps.googleusercontent.com",
                jwks=ec_jwks,
                now=now,
            )
        with self.assertRaises(OidcVerificationError):
            verify_google_id_token(
                sign_ec({"alg": "ES256", "kid": "yao-ec-1", "b64": False}, claims),
                client_id="client-xyz.apps.googleusercontent.com",
                jwks=ec_jwks,
                now=now,
            )
        mismatched_jwks = {
            "keys": [{**ec_jwks["keys"][0], "alg": "RS256"}]
        }
        with self.assertRaises(OidcVerificationError):
            verify_google_id_token(
                good_es256,
                client_id="client-xyz.apps.googleusercontent.com",
                jwks=mismatched_jwks,
                now=now,
            )
        bad_ops_jwks = {
            "keys": [{**ec_jwks["keys"][0], "key_ops": ["encrypt"]}]
        }
        with self.assertRaises(OidcVerificationError):
            verify_google_id_token(
                good_es256,
                client_id="client-xyz.apps.googleusercontent.com",
                jwks=bad_ops_jwks,
                now=now,
            )
        head_p = ".".join(good_es256.split(".")[:2])
        with self.assertRaises(OidcVerificationError):
            verify_google_id_token(
                f"{head_p}.{self._b64u(b'\\x00' * 64)}",
                client_id="client-xyz.apps.googleusercontent.com",
                jwks=ec_jwks,
                now=now,
            )


if __name__ == "__main__":
    unittest.main()
