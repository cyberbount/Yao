"""Tests for local Argon2id accounts, localhost Chrome callback auth and device permissions."""

import os
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest.mock import patch

from yao.auth import (
    LocalAuthServer,
    authenticate_local_user,
    build_google_auth_url,
    change_local_password,
    ensure_google_local_user,
    open_url_in_browser,
    register_local_user,
)
from yao.crypto import KdfParams
from yao.devices import classify_storage_kind, scan_storage_devices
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
                    "email": "Google.User@gmail.com",
                    "name": "Google User",
                    "sub": "10987654321",
                },
            ),
            urllib.request.urlopen(
                f"{base}/oauth/google/callback?code=sample-code&state={server.google_state}"
            ) as cb,
        ):
            self.assertEqual(cb.status, 200)
            cb_html = cb.read().decode("utf-8")
        self.assertIn("Google.User@gmail.com", cb_html)
        self.assertEqual(len(authenticated), 1)
        same_user = ensure_google_local_user(
            self.store, "Google.User@gmail.com", params=FAST_KDF
        )
        self.assertEqual(same_user, authenticated[0])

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
        self.assertIn("/mnt/g", by_path)
        self.assertEqual(by_path["/mnt/g"]["kind"], "USB")
        self.assertIn("/mnt/h", by_path)
        self.assertEqual(by_path["/mnt/h"]["kind"], "HDD")


if __name__ == "__main__":
    unittest.main()
