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
    change_local_password,
    open_url_in_browser,
    register_local_user,
)
from yao.crypto import KdfParams
from yao.permissions import (
    current_device_id,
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


if __name__ == "__main__":
    unittest.main()
