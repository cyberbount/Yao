"""Security, integrity, path-safety, anti-DoS, and export-sanitization tests."""

import os
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path

from ui.main_window import MainWindow
from yao.archive import (
    HEADER_LIMIT,
    _safe_relative_path,
    create_backup,
    restore_backup,
)
from yao.auth import authenticate_local_user, register_local_user
from yao.crypto import KdfParams
from yao.errors import InvalidArchiveError, TaskCancelledError, UnsafePathError
from yao.folder_backup import create_folder_backup, restore_folder_backup
from yao.sources import scan_sources
from yao.state import StateStore

FAST_PARAMS = KdfParams(time_cost=1, memory_cost_kib=8 * 1024, parallelism=1)


class SecurityControlsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="yao-sec-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        (self.source / "secret.txt").write_text("Mật mã học & An toàn", encoding="utf-8")

    def test_empty_password_rejected_without_archive(self):
        archive = self.root / "empty.yao"
        with self.assertRaises(ValueError):
            create_backup(self.source, archive, "")
        self.assertFalse(archive.exists())

    def test_missing_source_or_archive_rejected_without_partial_output(self):
        archive = self.root / "missing.yao"
        with self.assertRaises(FileNotFoundError):
            create_backup(self.root / "does-not-exist", archive, "Yao!SecTest#2026")
        self.assertFalse(archive.exists())

        target = self.root / "restored"
        with self.assertRaises(FileNotFoundError):
            restore_backup(self.root / "absent.yao", target, "Yao!SecTest#2026")
        self.assertFalse(target.exists())

    def test_backup_inside_source_and_restore_into_backup_rejected(self):
        with self.assertRaises(ValueError):
            create_backup(self.source, self.source / "inside.yao", "Yao!SecTest#2026")

        backup_dir = self.root / "backup-folder"
        create_folder_backup(self.source, backup_dir, "Yao!SecTest#2026")
        with self.assertRaises(ValueError):
            restore_folder_backup(backup_dir, backup_dir, "Yao!SecTest#2026")

    def test_unsafe_relative_paths_rejected_against_traversal(self):
        for bad_path in (
            "",
            ".",
            "..",
            "../escape.txt",
            "a/../../escape.txt",
            "/etc/passwd",
            r"C:\Windows\System32\drivers\etc\hosts",
            "bad\x00name.txt",
        ):
            with self.subTest(bad_path=bad_path):
                with self.assertRaises(UnsafePathError):
                    _safe_relative_path(bad_path)

    def test_existing_file_and_partial_restore_conflict_protection(self):
        archive = self.root / "backup.yao"
        create_backup(self.source, archive, "Yao!SecTest#2026")

        conflict_target = self.root / "target"
        conflict_target.mkdir()
        (conflict_target / "secret.txt").write_text("existing", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            restore_backup(archive, conflict_target, "Yao!SecTest#2026", overwrite=False)
        self.assertEqual((conflict_target / "secret.txt").read_text(), "existing")

        # Multi-file atomic staging: conflict on second file must not leave first file behind.
        multi_source = self.root / "multi"
        multi_source.mkdir()
        (multi_source / "first.txt").write_text("first", encoding="utf-8")
        (multi_source / "second.txt").write_text("second", encoding="utf-8")
        multi_archive = self.root / "multi.yao"
        create_backup(multi_source, multi_archive, "Yao!SecTest#2026")

        atomic_target = self.root / "atomic-target"
        atomic_target.mkdir()
        (atomic_target / "second.txt").write_text("keep", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            restore_backup(multi_archive, atomic_target, "Yao!SecTest#2026", overwrite=False)
        self.assertFalse((atomic_target / "first.txt").exists())
        self.assertEqual((atomic_target / "second.txt").read_text(), "keep")
        self.assertEqual(list(self.root.glob(".yao-staging-*")), [])

    def test_existing_backup_folder_and_missing_metadata_rejected(self):
        backup_dir = self.root / "backup-folder"
        backup_dir.mkdir()
        (backup_dir / "keep.txt").write_text("keep", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            create_folder_backup(self.source, backup_dir, "Yao!SecTest#2026")
        self.assertEqual((backup_dir / "keep.txt").read_text(), "keep")

        with self.assertRaises(InvalidArchiveError):
            restore_folder_backup(backup_dir, self.root / "out", "Yao!SecTest#2026")

    def test_folder_metadata_and_archive_header_never_leak_secrets(self):
        secret_pw = "YaoSecretPass!98765"
        backup_dir = self.root / "sec-folder"
        create_folder_backup(self.source, backup_dir, secret_pw)
        metadata_raw = (backup_dir / "metadata.json").read_text(encoding="utf-8")
        self.assertNotIn(secret_pw, metadata_raw)
        self.assertNotIn("key", metadata_raw.lower())

        # Plaintext archive header should never expose password or derived key material.
        data_bytes = (backup_dir / "data.enc").read_bytes()
        self.assertNotIn(secret_pw.encode("utf-8"), data_bytes)
        self.assertNotIn("Mật mã học".encode(), data_bytes)

    def test_cancel_during_backup_cleans_temporary_artifacts_only(self):
        (self.source / "big.bin").write_bytes(b"a" * (2 * 1024 * 1024))
        backup_dir = self.root / "cancel-backup"
        cancelled = threading.Event()
        with self.assertRaises(TaskCancelledError):
            create_folder_backup(
                self.source,
                backup_dir,
                "Yao!SecTest#2026",
                cancelled=cancelled.is_set,
                progress=lambda count, path: cancelled.set(),
            )
        self.assertFalse(backup_dir.exists())
        self.assertEqual(list(self.root.glob(".yao-backup-*")), [])
        self.assertTrue((self.source / "big.bin").exists())

    def test_scan_isolates_unreadable_subdirectory(self):
        if os.name != "posix" or os.geteuid() == 0:
            self.skipTest("Requires non-root POSIX permissions")
        locked_dir = self.source / "System Volume Information"
        locked_dir.mkdir()
        locked_dir.chmod(0)
        self.addCleanup(lambda: locked_dir.chmod(0o700))
        result = scan_sources([self.source])
        self.assertEqual(result.files, 1)
        self.assertGreaterEqual(result.skipped, 1)

    def test_kdf_params_anti_dos_bounds_and_forged_header_rejected(self):
        for bad_dict in (
            {"time_cost": 0, "memory_cost_kib": 8192, "parallelism": 1, "hash_length": 32},
            {"time_cost": 21, "memory_cost_kib": 8192, "parallelism": 1, "hash_length": 32},
            {"time_cost": 1, "memory_cost_kib": 1024, "parallelism": 1, "hash_length": 32},
            {"time_cost": 1, "memory_cost_kib": 2 * 1024 * 1024, "parallelism": 1, "hash_length": 32},
            {"time_cost": 1, "memory_cost_kib": 8192, "parallelism": 32, "hash_length": 32},
            {"time_cost": 1, "memory_cost_kib": 8192, "parallelism": 1, "hash_length": 64},
            {"time_cost": "bad", "memory_cost_kib": 8192, "parallelism": 1, "hash_length": 32},
        ):
            with self.subTest(bad_dict=bad_dict):
                with self.assertRaises(ValueError):
                    KdfParams.from_dict(bad_dict)

        bad_magic = self.root / "bad_magic.yao"
        bad_magic.write_bytes(b"FAKE" + (16).to_bytes(4, "big") + b"{}")
        with self.assertRaises(InvalidArchiveError):
            restore_backup(bad_magic, self.root / "out1", "Yao!SecTest#2026")

        oversized_header = self.root / "oversized.yao"
        oversized_header.write_bytes(b"YAO1" + (HEADER_LIMIT + 1).to_bytes(4, "big"))
        with self.assertRaises(InvalidArchiveError):
            restore_backup(oversized_header, self.root / "out2", "Yao!SecTest#2026")

    def test_state_store_resists_sql_injection_payloads(self):
        store = StateStore(self.root / "state")
        register_local_user(store, "alice", "StrongPass!123", params=FAST_PARAMS)
        sqli_payload = "'; DROP TABLE users; --"
        with self.assertRaises(ValueError):
            authenticate_local_user(store, sqli_payload, "StrongPass!123")

        sqli_dest = "C:\\backup\\'; DELETE FROM history; --"
        sqli_source = "/data/' OR '1'='1"
        store.record(
            kind="backup",
            destination=sqli_dest,
            status="success",
            files=3,
            byte_count=512,
            seconds=0.42,
            message="ok'; UPDATE users SET username='hacked'; --",
            session_name="phiên'; DROP TABLE history;--",
            app_version="0.2.0",
            device_id="DEV-';SELECT 1;--",
            username="alice",
            source=sqli_source,
        )
        rows = store.history()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["destination"], sqli_dest)
        self.assertEqual(rows[0]["source"], sqli_source)
        self.assertIsNotNone(store.get_user("alice"))
        with closing(sqlite3.connect(store.path)) as db:
            tables = {
                r[0]
                for r in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
        self.assertTrue(
            {"settings", "history", "users", "device_permissions", "login_attempts"}.issubset(
                tables
            )
        )

    def test_csv_formula_injection_neutralized(self):
        sanitize = MainWindow._sanitize_csv_cell
        self.assertEqual(sanitize("=HYPERLINK(\"http://bad\")"), "'=HYPERLINK(\"http://bad\")")
        self.assertEqual(sanitize("+cmd|' /C calc'!A0"), "'+cmd|' /C calc'!A0")
        self.assertEqual(sanitize("-1+1"), "'-1+1")
        self.assertEqual(sanitize("@SUM(1+1)"), "'@SUM(1+1)")
        self.assertEqual(sanitize("\t=1+1"), "'\t=1+1")
        self.assertEqual(sanitize("  =2+2"), "'  =2+2")
        self.assertEqual(sanitize("\r=3+3"), "'\r=3+3")
        self.assertEqual(sanitize(123), 123)
        self.assertEqual(sanitize(45.67), 45.67)
        self.assertEqual(sanitize("/home/user/safe_path"), "/home/user/safe_path")


if __name__ == "__main__":
    unittest.main()
