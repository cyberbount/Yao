"""Application acceptance tests; all file operations use temporary fixtures."""

import base64
import shutil
import tempfile
import unittest
from pathlib import Path

from yao.archive import _safe_relative_path, create_backup, restore_backup
from yao.errors import UnsafePathError


class FunctionalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="yao-functional-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.archive = self.root / "backup.yao"
        self.target = self.root / "restored"

    def test_multiple_chunks_preserve_bytes_and_progress(self):
        payload = bytes(range(256)) * 1025
        (self.source / "payload.bin").write_bytes(payload)
        progress = []
        backup = create_backup(
            self.source,
            self.archive,
            "test-password",
            chunk_size=65536,
            progress=lambda count, path: progress.append(count),
        )
        restored = restore_backup(self.archive, self.target, "test-password")
        self.assertEqual((self.target / "payload.bin").read_bytes(), payload)
        self.assertEqual(backup.bytes_read, len(payload))
        self.assertEqual(restored.bytes_written, len(payload))
        self.assertEqual(progress, sorted(progress))
        self.assertGreater(len(progress), 1)
        self.assertEqual(progress[-1], len(payload))

    def test_unicode_names_nested_empty_directory_and_empty_file(self):
        folder = self.source / "Tài liệu" / "Thư mục trống"
        folder.mkdir(parents=True)
        (self.source / "Tài liệu" / "ghi chú.txt").write_text(
            "Xin chào", encoding="utf-8"
        )
        (self.source / "rỗng.txt").touch()
        create_backup(self.source, self.archive, "mật khẩu thử nghiệm")
        restore_backup(self.archive, self.target, "mật khẩu thử nghiệm")
        self.assertTrue((self.target / "Tài liệu" / "Thư mục trống").is_dir())
        self.assertEqual(
            (self.target / "Tài liệu" / "ghi chú.txt").read_text(encoding="utf-8"),
            "Xin chào",
        )
        self.assertEqual((self.target / "rỗng.txt").read_bytes(), b"")

    def test_missing_source_rejected_without_archive(self):
        with self.assertRaises(FileNotFoundError):
            create_backup(self.root / "missing", self.archive, "password")
        self.assertFalse(self.archive.exists())

    def test_missing_archive_rejected_without_destination(self):
        with self.assertRaises(FileNotFoundError):
            restore_backup(self.archive, self.target, "password")
        self.assertFalse(self.target.exists())

    def test_backup_inside_source_rejected(self):
        with self.assertRaises(ValueError):
            create_backup(self.source, self.source / "nested.yao", "password")
        self.assertFalse((self.source / "nested.yao").exists())

    def test_empty_password_rejected_without_archive(self):
        (self.source / "note.txt").write_text("data")
        with self.assertRaises(ValueError):
            create_backup(self.source, self.archive, "")
        self.assertFalse(self.archive.exists())

    def test_existing_file_is_preserved_on_conflict(self):
        (self.source / "note.txt").write_text("new")
        create_backup(self.source, self.archive, "password")
        self.target.mkdir()
        (self.target / "note.txt").write_text("existing")
        with self.assertRaises(FileExistsError):
            restore_backup(self.archive, self.target, "password")
        self.assertEqual((self.target / "note.txt").read_text(), "existing")

    def test_conflict_should_not_leave_partial_restore(self):
        """Acceptance requirement: discover name conflicts before copying files."""
        (self.source / "a.txt").write_text("new a")
        (self.source / "z.txt").write_text("new z")
        create_backup(self.source, self.archive, "password")
        self.target.mkdir()
        (self.target / "z.txt").write_text("existing z")
        with self.assertRaises(FileExistsError):
            restore_backup(self.archive, self.target, "password")
        self.assertEqual((self.target / "z.txt").read_text(), "existing z")
        self.assertFalse(
            (self.target / "a.txt").exists(), "Failed restore left a.txt in destination"
        )

    def test_unsafe_relative_paths_rejected(self):
        """Basic path validation unit checks, not a complete filesystem audit."""
        for path in (
            "../outside.txt",
            "/absolute.txt",
            "dir/../../outside.txt",
            "dir\\file.txt",
        ):
            with self.subTest(path=path), self.assertRaises(UnsafePathError):
                _safe_relative_path(path)

    def test_mixed_file_types_restore_byte_for_byte(self):
        (self.source / "note.txt").write_text("Xin chào Yao", encoding="utf-8")
        (self.source / "table.csv").write_text("name,value\na,1\n", encoding="utf-8")
        (self.source / "data.bin").write_bytes(bytes(range(256)) * 257)
        (self.source / "pixel.png").write_bytes(
            base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aD1sAAAAASUVORK5CYII="
            )
        )
        fixture = (
            Path(__file__).resolve().parents[1]
            / "document"
            / "nguon"
            / "de_tai_01_10.docx"
        )
        shutil.copyfile(fixture, self.source / "assignment.docx")
        backup = create_backup(
            self.source, self.archive, "test-password", chunk_size=65536
        )
        restored = restore_backup(self.archive, self.target, "test-password")
        self.assertEqual(backup.files, 5)
        self.assertEqual(restored.files, 5)
        for path in self.source.iterdir():
            with self.subTest(path=path.name):
                self.assertEqual(
                    path.read_bytes(), (self.target / path.name).read_bytes()
                )


if __name__ == "__main__":
    unittest.main()
