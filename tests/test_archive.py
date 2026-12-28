import tempfile
import unittest
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from yao.archive import create_backup, restore_backup
from yao.crypto import (
    KdfParams,
    decrypt_chunk,
    derive_key,
    encrypt_chunk,
    evaluate_password_strength,
)
from yao.errors import AuthenticationError, InvalidArchiveError


class ArchiveTests(unittest.TestCase):
    def test_nist_sp800_38d_aes_256_gcm_test_vectors(self):
        """Verify AES-256-GCM primitives against NIST SP 800-38D Test Cases 15 & 16."""
        key = bytes.fromhex(
            "feffe9928665731c6d6a8f9467308308feffe9928665731c6d6a8f9467308308"
        )
        iv = bytes.fromhex("cafebabefacedbaddecaf888")

        # Test Case 15: 64-byte plaintext, empty AAD
        pt15 = bytes.fromhex(
            "d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a72"
            "1c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b391aafd255"
        )
        ct15 = bytes.fromhex(
            "522dc1f099567d07f47f37a32a84427d643a8cdcbfe5c0c97598a2bd2555d1aa"
            "8cb08e48590dbb3da7b08b1056828838c5f61e6393ba7a0abcc9f662898015ad"
        )
        tag15 = bytes.fromhex("b094dac5d93471bdec1a502270e3cc6c")
        out15 = encrypt_chunk(key, pt15, iv, b"")
        self.assertEqual(out15, ct15 + tag15)
        self.assertEqual(decrypt_chunk(key, out15, iv, b""), pt15)

        # Test Case 16: 60-byte plaintext, 20-byte AAD
        pt16 = pt15[:60]
        aad16 = bytes.fromhex("feedfacedeadbeeffeedfacedeadbeefabaddad2")
        ct16 = ct15[:60]
        tag16 = bytes.fromhex("76fc6ece0f4e1768cddf8853bb2d551b")
        out16 = encrypt_chunk(key, pt16, iv, aad16)
        self.assertEqual(out16, ct16 + tag16)
        self.assertEqual(decrypt_chunk(key, out16, iv, aad16), pt16)
        with self.assertRaises(InvalidTag):
            decrypt_chunk(key, out16, iv, aad16 + b"\x00")

    def test_rfc9106_argon2id_vector_and_cross_implementation(self):
        """Verify Argon2id against RFC 9106 §5.3 and cross-check derive_key against OpenSSL/Rust."""
        rfc_ref = Argon2id(
            salt=b"\x02" * 16,
            length=32,
            iterations=3,
            lanes=4,
            memory_cost=32,
            ad=b"\x04" * 12,
            secret=b"\x03" * 8,
        )
        self.assertEqual(
            rfc_ref.derive(b"\x01" * 32),
            bytes.fromhex(
                "0d640df58d78766c08c037a34a8b53c9d01ef0452d75b65eb52520e96b01e659"
            ),
        )

        salt = bytes.fromhex("00112233445566778899aabbccddeeff")
        params = KdfParams(time_cost=3, memory_cost_kib=65536, parallelism=2)
        yao_key = derive_key("yao-argon2id-check", salt, params)
        independent_key = Argon2id(
            salt=salt,
            length=params.hash_length,
            iterations=params.time_cost,
            lanes=params.parallelism,
            memory_cost=params.memory_cost_kib,
        ).derive(b"yao-argon2id-check")
        self.assertEqual(yao_key, independent_key)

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
            create_backup(source, archive, "Yao!TestPass2026")
            data = bytearray(archive.read_bytes())
            data[-2] ^= 0x01
            archive.write_bytes(data)

            with self.assertRaises(AuthenticationError):
                restore_backup(archive, root / "restored", "Yao!TestPass2026")

    def test_empty_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "empty.txt"
            source.touch()
            archive = root / "empty.yao"
            destination = root / "restored"
            create_backup(source, archive, "Yao!TestPass2026")
            stats = restore_backup(archive, destination, "Yao!TestPass2026")
            self.assertEqual(stats.files, 1)
            self.assertEqual((destination / "empty.txt").read_bytes(), b"")

    def test_trailing_data_after_end_marker_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "note.txt"
            source.write_text("hello", encoding="utf-8")
            archive = root / "backup.yao"
            create_backup(source, archive, "Yao!TestPass2026")
            archive.write_bytes(archive.read_bytes() + b"extra")
            with self.assertRaises(InvalidArchiveError):
                restore_backup(archive, root / "restored", "Yao!TestPass2026")

    def test_password_strength_scoring_and_timings_breakdown(self):
        self.assertEqual(evaluate_password_strength(""), (0, "Chưa nhập"))
        weak_score, weak_label = evaluate_password_strength("123456")
        self.assertLess(weak_score, 40)
        self.assertEqual(weak_label, "Yếu")
        strong_score, strong_label = evaluate_password_strength("Yao!Crypto#2026Safe")
        self.assertGreaterEqual(strong_score, 85)
        self.assertEqual(strong_label, "Rất mạnh")

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "note.txt"
            source.write_bytes(b"abc" * 4096)
            archive = root / "timed.yao"
            backup_timings = {}
            restore_timings = {}
            create_backup(source, archive, "Yao!Crypto#2026Safe", timings=backup_timings)
            restore_backup(archive, root / "out", "Yao!Crypto#2026Safe", timings=restore_timings)
            for key in ("kdf_seconds", "encrypt_io_seconds", "total_seconds"):
                self.assertGreater(backup_timings[key], 0.0)
            for key in ("kdf_seconds", "decrypt_staging_seconds", "merge_seconds", "total_seconds"):
                self.assertGreaterEqual(restore_timings[key], 0.0)


if __name__ == "__main__":
    unittest.main()
