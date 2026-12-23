import tempfile
import unittest
from pathlib import Path

from yao.archive import create_backup, restore_backup
from yao.errors import AuthenticationError, InvalidArchiveError


class ArchiveTests(unittest.TestCase):
    def test_backup_and_restore_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source"
            source.mkdir()
            (source / "nested").mkdir()
            (source / "hello.txt").write_text("Xin chào Yao", encoding="utf-8")
            (source / "nested" / "data.bin").write_bytes(bytes(range(256)) * 20)
            archive = root / "backup.yao"
            destination = root / "restored"

            stats = create_backup(
                source, archive, "correct horse", chunk_size=64 * 1024
            )
            restored = restore_backup(archive, destination, "correct horse")

            self.assertEqual(stats.files, 2)
            self.assertEqual(restored.files, 2)
            self.assertEqual(
                (destination / "hello.txt").read_text(encoding="utf-8"), "Xin chào Yao"
            )
            self.assertEqual(
                (destination / "nested" / "data.bin").read_bytes(),
                bytes(range(256)) * 20,
            )

    def test_wrong_password_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "note.txt"
            source.write_text("secret", encoding="utf-8")
            archive = root / "backup.yao"
            create_backup(source, archive, "right password")

            with self.assertRaises(AuthenticationError):
                restore_backup(archive, root / "restored", "wrong password")

    def test_modified_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "note.txt"
            source.write_text("secret", encoding="utf-8")
            archive = root / "backup.yao"
            create_backup(source, archive, "password")
            data = bytearray(archive.read_bytes())
            data[-2] ^= 0x01
            archive.write_bytes(data)

            with self.assertRaises(AuthenticationError):
                restore_backup(archive, root / "restored", "password")

    def test_empty_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "empty.txt"
            source.touch()
            archive = root / "empty.yao"
            destination = root / "restored"
            create_backup(source, archive, "password")
            stats = restore_backup(archive, destination, "password")
            self.assertEqual(stats.files, 1)
            self.assertEqual((destination / "empty.txt").read_bytes(), b"")

    def test_trailing_data_after_end_marker_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "note.txt"
            source.write_text("hello", encoding="utf-8")
            archive = root / "backup.yao"
            create_backup(source, archive, "password")
            archive.write_bytes(archive.read_bytes() + b"extra")
            with self.assertRaises(InvalidArchiveError):
                restore_backup(archive, root / "restored", "password")


if __name__ == "__main__":
    unittest.main()
