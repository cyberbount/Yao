"""YAF (YAO2, .yaf/.yao) binary format, KDF, cryptographic chain, CLI, and reference reader tests."""

from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import tracemalloc
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from docs.reference_yaf_reader import (
    ReferenceAuthError,
    ReferenceFormatError,
    verify_and_extract_yaf,
)
from yao.archive import (
    FRAME_PREFIX,
    INNER_RECORD,
    MAGIC,
    TRAILER_LIMIT,
    U32,
    U64,
    _build_trailer_bytes,
    create_backup,
    read_archive_info,
    restore_backup,
    verify_archive,
)
from yao.crypto import (
    KdfParams,
    b64encode,
    derive_archive_keys,
    derive_key,
    derive_yao2_keys,
    encrypt_chunk,
)
from yao.errors import (
    AuthenticationError,
    InvalidArchiveError,
    LegacyKdfLimitError,
)

STRONG_PW = "Yao2TestPass#2026!"
ALT_PW = "AnotherStrongPass!99"


def _build_minimal_yao1_archive(
    path: Path,
    files: dict[str, bytes],
    password: str,
    *,
    time_cost: int = 1,
    memory_cost_kib: int = 8192,
    parallelism: int = 1,
    chunk_size: int = 1024 * 1024,
) -> bytes:
    """Synthesize a genuine legacy YAO1 binary archive without relying on create_backup."""
    from yao.crypto import derive_key, new_salt

    u32 = struct.Struct(">I")
    u64 = struct.Struct(">Q")
    salt = new_salt()
    params = KdfParams(
        time_cost=time_cost,
        memory_cost_kib=memory_cost_kib,
        parallelism=parallelism,
        hash_length=32,
        enforce_tight_bounds=False,
    )
    key = derive_key(password, salt, params)
    header_obj = {
        "format": "YAO",
        "version": 1,
        "created_at": "2026-01-01T00:00:00+00:00",
        "source_name": "legacy_src",
        "source_names": ["legacy_src"],
        "chunk_size": chunk_size,
        "kdf": {"name": "argon2id", "salt": b64encode(salt), "params": params.as_dict()},
        "cipher": "AES-256-GCM",
    }
    header = json.dumps(header_obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    buf = bytearray(b"YAO1" + u32.pack(len(header)) + header)
    for rel, content in files.items():
        aad = header + b"\n" + b"|".join(
            [b"F", rel.encode("utf-8"), str(len(content)).encode(), b"0", str(len(content)).encode()]
        )
        nonce = os.urandom(12)
        ct = encrypt_chunk(key, content, nonce, aad)
        rel_b = rel.encode("utf-8")
        buf.extend(b"F")
        buf.extend(u32.pack(len(rel_b)) + rel_b + u64.pack(len(content)) + u32.pack(0) + u32.pack(len(content)))
        buf.extend(nonce + ct)
    buf.extend(b"E")
    path.write_bytes(bytes(buf))
    return bytes(buf)


def _split_yaf_frames(raw: bytes) -> tuple[bytes, list[tuple[bytes, bytes, int, bytes]]]:
    """Split a YAF archive into (header_prefix, [(frame_type, prefix13, seq, ct_and_tag), ...])."""
    assert raw[:4] == b"YAO2"
    u32 = struct.Struct(">I")
    fp = struct.Struct(">cQI")
    hdr_len = u32.unpack(raw[4:8])[0]
    pos = 8 + hdr_len
    frames = []
    while pos < len(raw):
        prefix = raw[pos : pos + fp.size]
        ftype, seq_idx, ct_len = fp.unpack(prefix)
        pos += fp.size
        ct = raw[pos : pos + ct_len]
        pos += ct_len
        frames.append((ftype, prefix, seq_idx, ct))
    return raw[: 8 + hdr_len], frames


class YafFormatAndCoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="yaf-core-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.src = self.root / "source"
        (self.src / "empty_dir").mkdir(parents=True)
        (self.src / "sub").mkdir(parents=True)
        (self.src / "secret_a.txt").write_text("Bi mat A - YAF", encoding="utf-8")
        (self.src / "sub" / "secret_b.bin").write_bytes(os.urandom(150_000))
        (self.src / "zero.dat").write_bytes(b"")

    def test_yaf_magic_metadata_confidentiality_and_fresh_context(self):
        """YAF hides all paths, sizes, and source names inside ciphertext."""
        arc1 = self.root / "b1.yaf"
        arc2 = self.root / "b2.yaf"
        create_backup(self.src, arc1, STRONG_PW, chunk_size=64 * 1024)
        create_backup(self.src, arc2, STRONG_PW, chunk_size=64 * 1024)
        raw1 = arc1.read_bytes()
        raw2 = arc2.read_bytes()

        self.assertEqual(MAGIC, b"YAO2")
        self.assertEqual(raw1[:4], b"YAO2")
        self.assertNotEqual(raw1, raw2)
        for leaked_token in (b"secret_a.txt", b"secret_b.bin", b"empty_dir", b"zero.dat", b"source"):
            self.assertNotIn(leaked_token, raw1)

        info1 = read_archive_info(arc1)
        info2 = read_archive_info(arc2)
        self.assertEqual(info1["version"], 2)
        self.assertNotEqual(info1["archive_id"], info2["archive_id"])
        self.assertNotIn("source_names", info1)

    def test_hkdf_subkey_domain_separation_and_reference_vector(self):
        """Verify HKDF-SHA256 enc_key != manifest_key and deterministic context sensitivity."""
        self.assertIs(derive_yao2_keys, derive_archive_keys)
        master = bytes.fromhex("00" * 32)
        header_hash = bytes.fromhex("11" * 32)
        enc_key, manifest_key = derive_archive_keys(master, header_hash)
        self.assertEqual(len(enc_key), 32)
        self.assertEqual(len(manifest_key), 32)
        self.assertNotEqual(enc_key, manifest_key)
        enc_key2, _ = derive_archive_keys(master, bytes.fromhex("22" * 32))
        self.assertNotEqual(enc_key, enc_key2)

    def test_rfc5869_hkdf_sha256_appendix_a_vectors_and_yao_key_separation(self):
        """Verify standard HKDF-SHA256 (RFC 5869 Appendix A.1-A.3) and Yao header-bound key separation."""
        import hmac as _hmac

        from cryptography.hazmat.primitives import hashes as _hashes
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF as _HKDF

        # Part 1: Standard HKDF-SHA256 Known Answer Tests from RFC 5869 Appendix A.1, A.2, A.3
        vectors = [
            (
                "A.1",
                bytes.fromhex("0b" * 22),
                bytes.fromhex("000102030405060708090a0b0c"),
                bytes.fromhex("f0f1f2f3f4f5f6f7f8f9"),
                42,
                bytes.fromhex(
                    "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
                    "34007208d5b887185865"
                ),
            ),
            (
                "A.2",
                bytes(range(0x00, 0x50)),
                bytes(range(0x60, 0xB0)),
                bytes(range(0xB0, 0x100)),
                82,
                bytes.fromhex(
                    "b11e398dc80327a1c8e7f78c596a49344f012eda2d4efad8a050cc4c19afa97c"
                    "59045a99cac7827271cb41c65e590e09da3275600c2f09b8367793a9aca3db71"
                    "cc30c58179ec3e87c14c01d5c1f3434f1d87"
                ),
            ),
            (
                "A.3",
                bytes.fromhex("0b" * 22),
                b"",
                b"",
                42,
                bytes.fromhex(
                    "8da4e775a563c18f715f802a063c5a31b8a11f5c5ee1879ec3454e5f3c738d2d"
                    "9d201395faa4b61a96c8"
                ),
            ),
        ]
        for label, ikm, salt, info, length, expected_okm in vectors:
            with self.subTest(rfc5869_case=label):
                okm = _HKDF(
                    algorithm=_hashes.SHA256(),
                    length=length,
                    salt=salt if salt else None,
                    info=info,
                ).derive(ikm)
                self.assertEqual(okm, expected_okm)

        # Part 2: Yao key separation and header_hash binding verified against pure stdlib HMAC-SHA256
        def _independent_hkdf_sha256(ikm: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
            prk = _hmac.new(salt, ikm, hashlib.sha256).digest()
            t = b""
            out = b""
            counter = 1
            while len(out) < length:
                t = _hmac.new(prk, t + info + bytes([counter]), hashlib.sha256).digest()
                out += t
                counter += 1
            return out[:length]

        master = bytes.fromhex("00" * 32)
        header_hash_a = bytes.fromhex("11" * 32)
        header_hash_b = bytes.fromhex("22" * 32)

        enc_a, man_a = derive_archive_keys(master, header_hash_a)
        enc_b, man_b = derive_archive_keys(master, header_hash_b)

        expected_enc_a = _independent_hkdf_sha256(master, header_hash_a, b"YAO2-RECORD-AEAD", 32)
        expected_man_a = _independent_hkdf_sha256(master, header_hash_a, b"YAO2-TRAILER-AEAD", 32)
        self.assertEqual(enc_a, expected_enc_a)
        self.assertEqual(man_a, expected_man_a)
        self.assertEqual(
            enc_a.hex(),
            "984842d6b9f55f095294f728a0f007326248fbcebc6f3b0b69162280a54abf0c",
        )
        self.assertEqual(
            man_a.hex(),
            "ddca9f29741d755396f53dcfea1e487386269d0762040991fc3c3a973d9e9648",
        )
        self.assertEqual(len({master, enc_a, man_a, enc_b, man_b}), 5)

    def test_full_package_integrity_attacks_all_rejected(self):
        """Deleting whole files/dirs, reordering, duplicating, truncating, stripping must fail."""
        arc = self.root / "full.yaf"
        stats = create_backup(self.src, arc, STRONG_PW, chunk_size=64 * 1024)
        self.assertEqual(stats.files, 3)
        self.assertEqual(stats.directories, 2)
        raw = arc.read_bytes()
        prefix_hdr, frames = _split_yaf_frames(raw)
        self.assertEqual(frames[-1][0], b"T")
        self.assertGreaterEqual(len(frames), 6)

        dropped_first = prefix_hdr + b"".join(p + ct for _, p, _, ct in frames[1:])
        p1 = self.root / "drop1.yaf"
        p1.write_bytes(dropped_first)
        with self.assertRaises((InvalidArchiveError, AuthenticationError)):
            restore_backup(p1, self.root / "out_drop1", STRONG_PW)

        no_trailer = prefix_hdr + b"".join(p + ct for _, p, _, ct in frames[:-1])
        p2 = self.root / "no_trailer.yaf"
        p2.write_bytes(no_trailer)
        with self.assertRaises(InvalidArchiveError):
            restore_backup(p2, self.root / "out_notrail", STRONG_PW)

        only_trailer = prefix_hdr + frames[-1][1] + frames[-1][3]
        p3 = self.root / "only_trailer.yaf"
        p3.write_bytes(only_trailer)
        with self.assertRaises((InvalidArchiveError, AuthenticationError)):
            restore_backup(p3, self.root / "out_onlyt", STRONG_PW)

        swapped = list(frames)
        swapped[0], swapped[1] = swapped[1], swapped[0]
        p4 = self.root / "swapped.yaf"
        p4.write_bytes(prefix_hdr + b"".join(p + ct for _, p, _, ct in swapped))
        with self.assertRaises(InvalidArchiveError):
            restore_backup(p4, self.root / "out_swap", STRONG_PW)

        dup = [frames[0], frames[0]] + frames[1:]
        p5 = self.root / "dup.yaf"
        p5.write_bytes(prefix_hdr + b"".join(p + ct for _, p, _, ct in dup))
        with self.assertRaises(InvalidArchiveError):
            restore_backup(p5, self.root / "out_dup", STRONG_PW)

        hdr_mod = bytearray(raw)
        idx = hdr_mod.find(b'"archive_id":"') + len(b'"archive_id":"')
        hdr_mod[idx] = ord("A") if hdr_mod[idx] != ord("A") else ord("B")
        p6 = self.root / "bad_hdr.yaf"
        p6.write_bytes(bytes(hdr_mod))
        with self.assertRaises(AuthenticationError):
            restore_backup(p6, self.root / "out_hdr", STRONG_PW)

        p7 = self.root / "trailing.yaf"
        p7.write_bytes(raw + b"\x00")
        with self.assertRaises(InvalidArchiveError):
            restore_backup(p7, self.root / "out_trail", STRONG_PW)

        p8 = self.root / "mid_trunc.yaf"
        p8.write_bytes(raw[:-50])
        with self.assertRaises(InvalidArchiveError):
            restore_backup(p8, self.root / "out_mid", STRONG_PW)

    def test_frame_and_header_input_bounds_prevent_ram_dos(self):
        """Reject invalid chunk_size and forged frame lengths BEFORE memory allocation."""
        arc = self.root / "base.yaf"
        create_backup(self.src / "secret_a.txt", arc, STRONG_PW, chunk_size=64 * 1024)
        raw = arc.read_bytes()
        prefix_hdr, frames = _split_yaf_frames(raw)

        forged_ct_len = 128 * 1024 * 1024
        forged_prefix = struct.pack(">cQI", b"R", 0, forged_ct_len)
        sparse_yaf = self.root / "forged_yaf.yaf"
        with sparse_yaf.open("wb") as fh:
            fh.write(prefix_hdr)
            fh.write(forged_prefix)
            fh.seek(forged_ct_len - 1, os.SEEK_CUR)
            fh.write(b"\x00")

        tracemalloc.start()
        try:
            with self.assertRaises(InvalidArchiveError):
                restore_backup(sparse_yaf, self.root / "out_dos2", STRONG_PW)
            _cur, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 4 * 1024 * 1024)

        yao1_path = self.root / "legacy.yao"
        _build_minimal_yao1_archive(yao1_path, {"a.txt": b"hi"}, "oldpass6")
        y1_raw = yao1_path.read_bytes()
        hlen = struct.unpack(">I", y1_raw[4:8])[0]
        sparse_yao1 = self.root / "forged_yao1.yao"
        with sparse_yao1.open("wb") as fh:
            fh.write(y1_raw[: 8 + hlen])
            fh.write(b"F" + struct.pack(">I", 5) + b"a.txt" + struct.pack(">QII", forged_ct_len, 0, forged_ct_len))
            fh.write(b"\x00" * 12)
            fh.seek(forged_ct_len + 16 - 1, os.SEEK_CUR)
            fh.write(b"\x00E")

        tracemalloc.start()
        try:
            with self.assertRaises(InvalidArchiveError):
                restore_backup(sparse_yao1, self.root / "out_dos1", "oldpass6")
            _cur, peak1 = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertLess(peak1, 4 * 1024 * 1024)

        bad_hdr_obj = json.loads(prefix_hdr[8:].decode("utf-8"))
        bad_hdr_obj["chunk_size"] = 1024
        bad_hdr_b = json.dumps(bad_hdr_obj, separators=(",", ":")).encode("utf-8")
        bad_chunk_arc = self.root / "bad_chunk.yaf"
        bad_chunk_arc.write_bytes(b"YAO2" + struct.pack(">I", len(bad_hdr_b)) + bad_hdr_b + frames[0][1] + frames[0][3])
        with self.assertRaises(InvalidArchiveError):
            restore_backup(bad_chunk_arc, self.root / "out_badc", STRONG_PW)

    def test_kdf_tight_bounds_budget_and_password_policy(self):
        """Enforce 256 MiB / t<=10 / p<=8 / t*m<=1GiB-pass & 12-char backup password."""
        p_ok = KdfParams.from_dict({"time_cost": 4, "memory_cost_kib": 256 * 1024, "parallelism": 4, "hash_length": 32})
        self.assertEqual(p_ok.memory_cost_kib, 256 * 1024)

        for bad in (
            {"time_cost": 11, "memory_cost_kib": 8192, "parallelism": 1, "hash_length": 32},
            {"time_cost": 1, "memory_cost_kib": 512 * 1024, "parallelism": 1, "hash_length": 32},
            {"time_cost": 1, "memory_cost_kib": 8192, "parallelism": 9, "hash_length": 32},
            {"time_cost": 6, "memory_cost_kib": 256 * 1024, "parallelism": 2, "hash_length": 32},
            {"time_cost": True, "memory_cost_kib": 8192, "parallelism": 1, "hash_length": 32},
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    KdfParams.from_dict(bad)

        with self.assertRaises(ValueError):
            create_backup(self.src, self.root / "weak_pw.yaf", "short11chr")
        self.assertFalse((self.root / "weak_pw.yaf").exists())

    def test_yao1_legacy_restore_warning_and_high_kdf_compatibility(self):
        """Verify YAO1 reads with legacy_unverified status, short password allowed, and explicit high-KDF path."""
        y1_short = self.root / "legacy_short.yao"
        _build_minimal_yao1_archive(y1_short, {"note.txt": b"legacy data"}, "pw")
        out_dir = self.root / "out_y1"
        stats = restore_backup(y1_short, out_dir, "pw")
        self.assertEqual((out_dir / "note.txt").read_bytes(), b"legacy data")
        self.assertEqual(stats.archive_version, 1)
        self.assertFalse(stats.package_integrity_verified)
        self.assertEqual(stats.verification_status, "legacy_unverified")
        self.assertTrue(any("YAO1" in w for w in stats.warnings))

        y1_high = self.root / "legacy_high_kdf.yao"
        _build_minimal_yao1_archive(
            y1_high,
            {"old.txt": b"legacy high t"},
            "oldpw",
            time_cost=11,
            memory_cost_kib=8192,
            parallelism=1,
        )
        with self.assertRaises(LegacyKdfLimitError) as exc_info:
            restore_backup(y1_high, self.root / "out_y1_hi1", "oldpw")
        self.assertIn("time_cost=11", str(exc_info.exception))

        stats_hi = restore_backup(
            y1_high,
            self.root / "out_y1_hi2",
            "oldpw",
            allow_legacy_high_kdf=True,
        )
        self.assertEqual((self.root / "out_y1_hi2" / "old.txt").read_bytes(), b"legacy high t")
        self.assertEqual(stats_hi.verification_status, "legacy_unverified")

    def test_interoperability_core_cli_and_independent_reference_reader(self):
        """Verify YAF archive passes Core, CLI (`yao.cli`), and independent reference reader."""
        arc = self.root / "interop.yaf"
        create_backup(self.src, arc, STRONG_PW, chunk_size=64 * 1024)

        ref_out = self.root / "ref_extracted"
        ref_info = verify_and_extract_yaf(arc, STRONG_PW, ref_out)
        self.assertEqual(ref_info["files"], 3)
        self.assertEqual(ref_info["directories"], 2)
        self.assertTrue((ref_out / "empty_dir").is_dir())
        self.assertEqual((ref_out / "secret_a.txt").read_text(encoding="utf-8"), "Bi mat A - YAF")
        self.assertEqual((ref_out / "sub" / "secret_b.bin").read_bytes(), (self.src / "sub" / "secret_b.bin").read_bytes())

        tampered = self.root / "tampered_ref.yaf"
        raw = bytearray(arc.read_bytes())
        raw[-2] ^= 0xFF
        tampered.write_bytes(bytes(raw))
        with self.assertRaises(ReferenceAuthError):
            verify_and_extract_yaf(tampered, STRONG_PW)

        vstats = verify_archive(arc, STRONG_PW)
        self.assertEqual(vstats.verification_status, "verified")
        self.assertTrue(vstats.package_integrity_verified)

        cli_arc = self.root / "cli_created.yaf"
        res_b = subprocess.run(
            [sys.executable, "-m", "yao.cli", "backup", "--password-stdin", str(cli_arc), str(self.src)],
            input=f"{STRONG_PW}\n{STRONG_PW}\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res_b.returncode, 0, msg=res_b.stderr)
        self.assertTrue(cli_arc.is_file())

        res_i = subprocess.run(
            [sys.executable, "-m", "yao.cli", "info", str(cli_arc)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res_i.returncode, 0, msg=res_i.stderr)
        self.assertIn("YAO2", res_i.stdout)

        res_v = subprocess.run(
            [sys.executable, "-m", "yao.cli", "verify", "--password-stdin", str(cli_arc)],
            input=f"{STRONG_PW}\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res_v.returncode, 0, msg=res_v.stderr)
        self.assertIn("verified", res_v.stdout)

        cli_out = self.root / "cli_restored"
        res_r = subprocess.run(
            [sys.executable, "-m", "yao.cli", "restore", "--password-stdin", str(cli_arc), str(cli_out)],
            input=f"{STRONG_PW}\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res_r.returncode, 0, msg=res_r.stderr)
        self.assertEqual((cli_out / "secret_a.txt").read_text(encoding="utf-8"), "Bi mat A - YAF")
        self.assertTrue((cli_out / "empty_dir").is_dir())

        ref_cli = verify_and_extract_yaf(cli_arc, STRONG_PW)
        self.assertEqual(ref_cli["files"], 3)
        core_from_cli = restore_backup(cli_arc, self.root / "core_from_cli", STRONG_PW)
        self.assertEqual(core_from_cli.verification_status, "verified")

    def test_structured_yaf_reference_test_vector(self):
        """Reproducible YAF test vector verifying Argon2id->HKDF->AES-GCM->SHA-256 chain across Core & Reference."""
        salt = b"\xaa" * 16
        archive_id = b"\xbb" * 16
        params = KdfParams(time_cost=1, memory_cost_kib=8192, parallelism=1, hash_length=32)
        password = "YaoVectorPass#2026"
        header_obj = {
            "archive_id": b64encode(archive_id),
            "chunk_size": 65536,
            "cipher": "AES-256-GCM",
            "format": "YAO",
            "kdf": {
                "name": "argon2id",
                "params": params.as_dict(),
                "salt": b64encode(salt),
            },
            "version": 2,
        }
        header_bytes = json.dumps(
            header_obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        header_hash = hashlib.sha256(header_bytes).digest()

        master_key = derive_key(password, salt, params)
        enc_key, manifest_key = derive_archive_keys(master_key, header_hash)
        enc_key2, manifest_key2 = derive_archive_keys(master_key, header_hash)
        self.assertEqual(enc_key, enc_key2)
        self.assertEqual(manifest_key, manifest_key2)
        self.assertNotEqual(enc_key, manifest_key)
        self.assertNotEqual(enc_key, master_key)
        self.assertNotEqual(manifest_key, master_key)

        enc_aead = AESGCM(enc_key)
        man_aead = AESGCM(manifest_key)
        payload = b"YAF Vector Payload"
        rel_path = b"vec/hello.txt"

        prefix = b"YAO2" + U32.pack(len(header_bytes)) + header_bytes
        stream_hasher = hashlib.sha256(prefix)

        inner = INNER_RECORD.pack(b"F", len(rel_path), len(payload), 0, len(payload)) + rel_path + payload
        frame0_hdr = FRAME_PREFIX.pack(b"R", 0, len(inner) + 16)
        nonce0 = b"Y2RC" + U64.pack(0)
        ct0 = enc_aead.encrypt(nonce0, inner, header_hash + frame0_hdr)
        stream_hasher.update(frame0_hdr)
        stream_hasher.update(ct0)
        stream_digest = stream_hasher.hexdigest()

        trailer_obj = {
            "bytes_original": len(payload),
            "created_at": "2026-12-28T00:00:00+00:00",
            "directories": 0,
            "files": 1,
            "record_count": 1,
            "skipped": 0,
            "source_count": 1,
            "source_names": ["hello.txt"],
            "source_names_truncated": False,
            "stream_sha256": stream_digest,
        }
        trailer_plain = json.dumps(
            trailer_obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        frame1_hdr = FRAME_PREFIX.pack(b"T", 1, len(trailer_plain) + 16)
        nonce1 = b"Y2TR" + U64.pack(1)
        ct1 = man_aead.encrypt(nonce1, trailer_plain, header_hash + frame1_hdr)

        vector_path = self.root / "vector.yaf"
        vector_path.write_bytes(prefix + frame0_hdr + ct0 + frame1_hdr + ct1)

        out_core = self.root / "vec_core"
        st = restore_backup(vector_path, out_core, password)
        self.assertEqual(st.verification_status, "verified")
        self.assertEqual((out_core / "vec" / "hello.txt").read_bytes(), payload)

        out_ref = self.root / "vec_ref"
        ref = verify_and_extract_yaf(vector_path, password, out_ref)
        self.assertEqual(ref["trailer"]["stream_sha256"], stream_digest)
        self.assertEqual((out_ref / "vec" / "hello.txt").read_bytes(), payload)

        raw_vec = bytearray(vector_path.read_bytes())
        raw_vec[len(prefix) + FRAME_PREFIX.size + 1] ^= 0x80
        bad_vec = self.root / "vector_bad.yaf"
        bad_vec.write_bytes(bytes(raw_vec))
        with self.assertRaises(AuthenticationError):
            restore_backup(bad_vec, self.root / "vec_bad_core", password)
        with self.assertRaises(ReferenceAuthError):
            verify_and_extract_yaf(bad_vec, password)

    def test_strict_header_json_and_trailer_source_truncation(self):
        """Reject duplicate JSON keys / bool chunk_size and bound huge source_names cleanly."""
        dup_hdr = (
            b'{"archive_id":"AAAAAAAAAAAAAAAAAAAAAA==","chunk_size":65536,'
            b'"chunk_size":131072,"cipher":"AES-256-GCM","format":"YAO",'
            b'"kdf":{"name":"argon2id","params":{"hash_length":32,"memory_cost_kib":8192,'
            b'"parallelism":1,"time_cost":1},"salt":"AAAAAAAAAAAAAAAAAAAAAA=="},"version":2}'
        )
        dup_path = self.root / "dup_hdr.yaf"
        dup_path.write_bytes(b"YAO2" + U32.pack(len(dup_hdr)) + dup_hdr)
        with self.assertRaises(InvalidArchiveError):
            read_archive_info(dup_path)
        with self.assertRaises(ReferenceFormatError):
            verify_and_extract_yaf(dup_path, STRONG_PW)

        bool_hdr = (
            b'{"archive_id":"AAAAAAAAAAAAAAAAAAAAAA==","chunk_size":true,'
            b'"cipher":"AES-256-GCM","format":"YAO",'
            b'"kdf":{"name":"argon2id","params":{"hash_length":32,"memory_cost_kib":8192,'
            b'"parallelism":1,"time_cost":1},"salt":"AAAAAAAAAAAAAAAAAAAAAA=="},"version":2}'
        )
        bool_path = self.root / "bool_hdr.yaf"
        bool_path.write_bytes(b"YAO2" + U32.pack(len(bool_hdr)) + bool_hdr)
        with self.assertRaises(InvalidArchiveError):
            read_archive_info(bool_path)

        many_sources = [f"very_long_source_name_entry_{idx:05d}.dat" for idx in range(9000)]
        trailer_bytes = _build_trailer_bytes(
            created_at="2026-12-28T00:00:00+00:00",
            source_names=many_sources,
            record_count=10,
            files=10,
            directories=0,
            bytes_original=1024,
            skipped=0,
            stream_sha256="0" * 64,
        )
        self.assertLessEqual(len(trailer_bytes), TRAILER_LIMIT)
        parsed = json.loads(trailer_bytes.decode("utf-8"))
        self.assertEqual(parsed["source_count"], 9000)
        self.assertTrue(parsed["source_names_truncated"])
        self.assertLess(len(parsed["source_names"]), 9000)

    def test_stored_header_bytes_hashed_verbatim_not_recanonicalized(self):
        """Both Core and Reference Reader hash exact stored header_bytes (preserving non-canonical key order/spacing)."""
        salt = os.urandom(16)
        hdr_obj = {
            "version": 2,
            "format": "YAO",
            "kdf": {
                "params": {"time_cost": 1, "memory_cost_kib": 8192, "parallelism": 1, "hash_length": 32},
                "salt": b64encode(salt),
                "name": "argon2id",
            },
            "cipher": "AES-256-GCM",
            "chunk_size": 65536,
            "archive_id": b64encode(os.urandom(16)),
        }
        # Deliberately unsorted + indented UTF-8 JSON bytes!
        raw_hdr = json.dumps(hdr_obj, indent=2, sort_keys=False).encode("utf-8")
        hdr_hash = hashlib.sha256(raw_hdr).digest()
        params = KdfParams(time_cost=1, memory_cost_kib=8192, parallelism=1)
        master_key = derive_key(STRONG_PW, salt, params)
        enc_key, man_key = derive_archive_keys(master_key, hdr_hash)

        payload = b"verbatim-header-bytes-hash-test"
        path_b = b"verbatim.txt"
        inner_plain = INNER_RECORD.pack(b"F", len(path_b), len(payload), 0, len(payload)) + path_b + payload
        frame_r = FRAME_PREFIX.pack(b"R", 0, len(inner_plain) + 16)
        ct_r = AESGCM(enc_key).encrypt(b"Y2RC" + U64.pack(0), inner_plain, hdr_hash + frame_r)

        prefix = MAGIC + U32.pack(len(raw_hdr)) + raw_hdr
        stream_sha = hashlib.sha256(prefix + frame_r + ct_r).hexdigest()
        trailer_plain = _build_trailer_bytes(
            created_at="2026-12-28T00:00:00+00:00",
            source_names=["verbatim.txt"],
            record_count=1,
            files=1,
            directories=0,
            bytes_original=len(payload),
            skipped=0,
            stream_sha256=stream_sha,
        )
        frame_t = FRAME_PREFIX.pack(b"T", 1, len(trailer_plain) + 16)
        ct_t = AESGCM(man_key).encrypt(b"Y2TR" + U64.pack(1), trailer_plain, hdr_hash + frame_t)

        arc = self.root / "noncanonical_hdr.yaf"
        arc.write_bytes(prefix + frame_r + ct_r + frame_t + ct_t)

        st_core = verify_archive(arc, STRONG_PW)
        self.assertEqual(st_core.verification_status, "verified")
        st_ref = verify_and_extract_yaf(arc, STRONG_PW, self.root / "ref_verbatim_out")
        self.assertEqual(st_ref["files"], 1)
        self.assertEqual((self.root / "ref_verbatim_out" / "verbatim.txt").read_bytes(), payload)


if __name__ == "__main__":
    unittest.main()
