import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from yao.errors import InvalidArchiveError, TaskCancelledError
from yao.folder_backup import create_folder_backup, restore_folder_backup
from yao.sources import normalize_sources, normalize_user_path, scan_sources
from yao.state import StateStore


class FolderBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="yao-folders-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        (self.source / "note.txt").write_text("Dữ liệu thử", encoding="utf-8")
        self.backup = self.root / "backup-folder"

    def test_folder_roundtrip_and_metadata(self):
        create_folder_backup(self.source, self.backup, "password")
        self.assertEqual(
            {p.name for p in self.backup.iterdir()}, {"data.enc", "metadata.json"}
        )
        metadata = json.loads((self.backup / "metadata.json").read_text())
        self.assertEqual(metadata["files"], 1)
        self.assertNotIn("password", metadata)
        self.assertNotIn("key", metadata)
        restore_folder_backup(self.backup, self.root / "restored", "password")
        self.assertEqual(
            (self.root / "restored" / "note.txt").read_bytes(),
            (self.source / "note.txt").read_bytes(),
        )

    def test_multiple_sources_same_basename(self):
        other = self.root / "other" / "source"
        other.mkdir(parents=True)
        (other / "note.txt").write_text("other")
        create_folder_backup([self.source, other], self.backup, "password")
        restore_folder_backup(self.backup, self.root / "restored", "password")
        self.assertEqual(
            (self.root / "restored" / "source" / "note.txt").read_bytes(),
            (self.source / "note.txt").read_bytes(),
        )
        self.assertEqual(
            (self.root / "restored" / "source-2" / "note.txt").read_text(), "other"
        )

    def test_existing_backup_folder_not_overwritten(self):
        self.backup.mkdir()
        (self.backup / "keep.txt").write_text("keep")
        with self.assertRaises(FileExistsError):
            create_folder_backup(self.source, self.backup, "password")
        self.assertEqual((self.backup / "keep.txt").read_text(), "keep")

    def test_cancel_during_backup_removes_only_temporary_output(self):
        (self.source / "big.bin").write_bytes(b"a" * (2 * 1024 * 1024))
        cancelled = threading.Event()
        with self.assertRaises(TaskCancelledError):
            create_folder_backup(
                self.source,
                self.backup,
                "password",
                cancelled=cancelled.is_set,
                progress=lambda count, path: cancelled.set(),
            )
        self.assertFalse(self.backup.exists())
        self.assertEqual(list(self.root.glob(".yao-backup-*")), [])
        self.assertTrue((self.source / "big.bin").exists())

    def test_missing_metadata_rejected(self):
        self.backup.mkdir()
        with self.assertRaises(InvalidArchiveError):
            restore_folder_backup(self.backup, self.root / "restored", "password")

    def test_restore_cannot_target_backup_folder(self):
        create_folder_backup(self.source, self.backup, "password")
        with self.assertRaises(ValueError):
            restore_folder_backup(self.backup, self.backup, "password")

    def test_scan_counts_every_file_but_limits_preview_only(self):
        for i in range(270):
            (self.source / f"file-{i}.txt").write_bytes(b"abc")
        result = scan_sources([self.source])
        self.assertEqual(result.files, 271)
        self.assertEqual(len(result.preview), 250)
        self.assertEqual(
            result.bytes_total, 810 + (self.source / "note.txt").stat().st_size
        )

    def test_overlapping_sources_not_duplicated(self):
        self.assertEqual(
            normalize_sources([self.source / "note.txt", self.source]),
            [self.source.resolve()],
        )

    def test_scan_cancelled(self):
        with self.assertRaises(TaskCancelledError):
            scan_sources(self.source, cancelled=lambda: True)

    def test_settings_and_history_persist(self):
        store = StateStore(self.root / "state")
        store.save_settings({"backup_dir": str(self.root)})
        store.record(
            kind="backup",
            destination=self.backup,
            status="success",
            files=1,
            byte_count=10,
        )
        reopened = StateStore(self.root / "state")
        self.assertEqual(reopened.setting("backup_dir"), str(self.root))
        self.assertEqual(len(reopened.history()), 1)

    def test_normalize_user_path_maps_windows_drive_on_wsl(self):
        with (
            patch("yao.sources._is_wsl", return_value=True),
            patch("yao.sources.Path.is_dir", return_value=True),
        ):
            self.assertEqual(
                normalize_user_path(r"D:\Docs\note.txt"), "/mnt/d/Docs/note.txt"
            )
            self.assertEqual(normalize_user_path("E:/"), "/mnt/e")

    def test_scan_skips_unreadable_subdirectory(self):
        if os.name != "posix" or os.geteuid() == 0:
            self.skipTest("Requires non-root POSIX permissions")
        locked_dir = self.source / "System Volume Information"
        locked_dir.mkdir()
        locked_dir.chmod(0)
        self.addCleanup(lambda: locked_dir.chmod(0o700))
        result = scan_sources([self.source])
        self.assertEqual(result.files, 1)
        self.assertGreaterEqual(result.skipped, 1)
