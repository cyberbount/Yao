"""Comprehensive tests for YAF (.yaf), B2 metadata, rollback, path safety, CLI & Ref Reader staging."""

from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from docs.reference_yaf_reader import (
    ReferenceAuthError,
    ReferenceFormatError,
    verify_and_extract_yaf,
)
from tests.test_yaf_format import _build_minimal_yao1_archive, _split_yaf_frames
from yao import archive as yao_archive
from yao.archive import (
    ARCHIVE_EXTENSION,
    ARCHIVE_FORMAT_SHORT,
    FRAME_PREFIX,
    INNER_RECORD,
    MAGIC_YAO2,
    TASK_PARTIAL_SUCCESS,
    TASK_SUCCESS,
    U32,
    U64,
    VERIFY_LEGACY_UNVERIFIED,
    VERIFY_VERIFIED,
    _build_trailer_bytes,
    create_backup,
    detect_backup_kind,
    read_archive_info,
    restore_backup,
    verify_archive,
)
from yao.crypto import KdfParams, b64encode, derive_archive_keys, derive_key
from yao.errors import (
    InvalidArchiveError,
    LegacyKdfLimitError,
    MetadataMismatchError,
    RestoreCommitError,
    RollbackFailedError,
    TaskCancelledError,
    UnsafePathError,
)
from yao.folder_backup import (
    METADATA_NAME,
    PAYLOAD_NAME,
    create_folder_backup,
    read_folder_metadata,
    restore_folder_backup,
    verify_folder_backup,
)

STRONG_PW = "YafBatch1B!Strong#2026"


class RestoreAndRollbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="yao-restore-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.src = self.root / "source"
        self.src.mkdir()
        (self.src / "alpha.txt").write_text("Noi dung Alpha YAF", encoding="utf-8")
        (self.src / "docs").mkdir()
        (self.src / "docs" / "beta.bin").write_bytes(b"B" * 4096)
        (self.src / "empty_sub").mkdir()

    def test_yaf_single_file_backup_verify_restore_and_no_external_metadata(self):
        yaf_file = self.root / f"mybackup{ARCHIVE_EXTENSION}"
        bstats = create_backup(self.src, yaf_file, STRONG_PW, chunk_size=64 * 1024)
        self.assertTrue(yaf_file.is_file())
        self.assertFalse((self.root / "metadata.json").exists())
        self.assertEqual(bstats.archive_format, ARCHIVE_FORMAT_SHORT)
        self.assertEqual(bstats.archive_version, 2)
        self.assertEqual(bstats.task_status, TASK_SUCCESS)
        self.assertEqual(bstats.verification_status, "not_verified")
        self.assertEqual(bstats.files, 2)
        self.assertEqual(bstats.directories, 2)

        info = read_archive_info(yaf_file)
        self.assertEqual(info["magic"], MAGIC_YAO2.decode("ascii"))
        self.assertEqual(info["version"], 2)
        self.assertFalse(info["preview_verified"])

        vstats = verify_archive(yaf_file, STRONG_PW)
        self.assertEqual(vstats.verification_status, VERIFY_VERIFIED)
        self.assertEqual(vstats.task_status, TASK_SUCCESS)
        self.assertTrue(vstats.package_integrity_verified)

        out = self.root / "restored_yaf"
        rstats = restore_backup(yaf_file, out, STRONG_PW)
        self.assertEqual(rstats.verification_status, VERIFY_VERIFIED)
        self.assertEqual(rstats.task_status, TASK_SUCCESS)
        self.assertEqual((out / "alpha.txt").read_text(encoding="utf-8"), "Noi dung Alpha YAF")
        self.assertEqual((out / "docs" / "beta.bin").read_bytes(), b"B" * 4096)
        self.assertTrue((out / "empty_sub").is_dir())

    def test_content_based_detection_ignores_extension_renames_and_rejects_spoofs(self):
        yaf_file = self.root / "valid.yaf"
        create_backup(self.src, yaf_file, STRONG_PW)

        for alias in ("renamed.yao", "renamed.bak", "no_extension_file"):
            alias_path = self.root / alias
            alias_path.write_bytes(yaf_file.read_bytes())
            self.assertEqual(detect_backup_kind(alias_path), "YAF")
            self.assertEqual(read_archive_info(alias_path)["magic"], "YAO2")
            out = self.root / f"out_{alias}"
            rstats = restore_backup(alias_path, out, STRONG_PW)
            self.assertEqual(rstats.verification_status, VERIFY_VERIFIED)
            self.assertEqual((out / "alpha.txt").read_text(encoding="utf-8"), "Noi dung Alpha YAF")

        for spoof_name, payload in (
            ("fake_zip.yaf", b"PK\x03\x04not-a-yaf-archive"),
            ("fake_json.yaf", b'{"format":"YAO"}'),
            ("fake_short.yaf", b"YO"),
        ):
            spoof = self.root / spoof_name
            spoof.write_bytes(payload)
            with self.subTest(spoof=spoof_name):
                with self.assertRaises(InvalidArchiveError):
                    detect_backup_kind(spoof)
                with self.assertRaises(InvalidArchiveError):
                    read_archive_info(spoof)
                with self.assertRaises(InvalidArchiveError):
                    restore_backup(spoof, self.root / f"out_{spoof_name}", STRONG_PW)

    def test_b2_folder_metadata_policy_privacy_and_pre_commit_mismatch_rejection(self):
        folder = self.root / "folder_b2"
        create_folder_backup(self.src, folder, STRONG_PW)
        meta_raw = (folder / METADATA_NAME).read_text(encoding="utf-8")
        meta = json.loads(meta_raw)
        self.assertEqual(meta["version"], 2)
        self.assertNotIn("source_names", meta)
        self.assertFalse(meta["preview_verified"])

        preview = read_folder_metadata(folder)
        self.assertFalse(preview["preview_verified"])
        self.assertEqual(preview["payload_version"], 2)

        vstats = verify_folder_backup(folder, STRONG_PW)
        self.assertEqual(vstats.verification_status, VERIFY_VERIFIED)

        for bad_patch in (
            {"files": 999},
            {"bytes_original": 1},
            {"created_at": "1999-01-01T00:00:00+00:00"},
            {"archive_id": "AAAAAAAAAAAAAAAAAAAAAA=="},
            {"cipher": "AES-128-GCM"},
        ):
            bad_folder = self.root / f"bad_meta_{next(iter(bad_patch))}"
            bad_folder.mkdir()
            (bad_folder / PAYLOAD_NAME).write_bytes((folder / PAYLOAD_NAME).read_bytes())
            mutated = dict(meta)
            mutated.update(bad_patch)
            (bad_folder / METADATA_NAME).write_text(json.dumps(mutated), encoding="utf-8")
            target = self.root / f"target_{next(iter(bad_patch))}"
            with self.subTest(bad_patch=bad_patch):
                with self.assertRaises(MetadataMismatchError):
                    restore_folder_backup(bad_folder, target, STRONG_PW)
                self.assertFalse(target.exists())

    def test_legacy_yao1_folder_backup_and_allow_high_kdf_propagation(self):
        y1_folder = self.root / "legacy_v1_folder"
        y1_folder.mkdir()
        payload = y1_folder / PAYLOAD_NAME
        raw = _build_minimal_yao1_archive(
            payload,
            {"old.txt": b"legacy-folder-data"},
            "oldpw",
            time_cost=11,
            memory_cost_kib=8192,
            parallelism=1,
        )
        hdr_len = int.from_bytes(raw[4:8], "big")
        y1_hdr = json.loads(raw[8 : 8 + hdr_len].decode("utf-8"))
        meta_v1 = {
            "format": "Yao backup folder",
            "version": 1,
            "payload": PAYLOAD_NAME,
            "created_at": y1_hdr["created_at"],
            "source_names": ["legacy_src"],
            "files": 1,
            "directories": 0,
            "bytes_original": len(b"legacy-folder-data"),
            "cipher": y1_hdr["cipher"],
            "kdf": y1_hdr["kdf"],
        }
        (y1_folder / METADATA_NAME).write_text(json.dumps(meta_v1), encoding="utf-8")
        self.assertEqual(detect_backup_kind(y1_folder), "FOLDER")

        with self.assertRaises(LegacyKdfLimitError):
            restore_folder_backup(y1_folder, self.root / "out_v1_blocked", "oldpw")

        out_v1 = self.root / "out_v1_ok"
        st = restore_folder_backup(
            y1_folder, out_v1, "oldpw", allow_legacy_high_kdf=True
        )
        self.assertEqual(st.verification_status, VERIFY_LEGACY_UNVERIFIED)
        self.assertEqual((out_v1 / "old.txt").read_bytes(), b"legacy-folder-data")

        res_cli = subprocess.run(
            [
                sys.executable,
                "-m",
                "yao.cli",
                "restore",
                "--password-stdin",
                "--allow-high-kdf",
                str(y1_folder),
                str(self.root / "out_v1_cli"),
            ],
            input="oldpw\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res_cli.returncode, 0, msg=res_cli.stderr)
        cli_json = json.loads(res_cli.stdout)
        self.assertEqual(cli_json["verification_status"], VERIFY_LEGACY_UNVERIFIED)

    @staticmethod
    def _create_dir_link_or_junction(link_path: Path, target_dir: Path) -> None:
        try:
            link_path.symlink_to(target_dir, target_is_directory=True)
        except OSError as exc:
            if os.name == "nt" and getattr(exc, "winerror", None) == 1314:
                subprocess.run(
                    ["cmd", "/c", "mklink", "/J", str(link_path), str(target_dir)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            else:
                raise

    @staticmethod
    def _build_case_collision_yaf(archive_path: Path, password: str) -> None:
        salt = os.urandom(16)
        params = KdfParams(time_cost=1, memory_cost_kib=8192, parallelism=1)
        hdr = json.dumps(
            {
                "format": "YAO",
                "version": 2,
                "archive_id": b64encode(os.urandom(16)),
                "chunk_size": 65536,
                "cipher": "AES-256-GCM",
                "kdf": {"name": "argon2id", "salt": b64encode(salt), "params": params.as_dict()},
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        hdr_hash = hashlib.sha256(hdr).digest()
        master_key = derive_key(password, salt, params)
        enc_key, man_key = derive_archive_keys(master_key, hdr_hash)
        enc_aead = AESGCM(enc_key)
        prefix = MAGIC_YAO2 + U32.pack(len(hdr)) + hdr
        hasher = hashlib.sha256(prefix)
        frames = bytearray()
        for seq_idx, (rel_name, body) in enumerate(
            [(b"Report.txt", b"Upper"), (b"report.txt", b"Lower")]
        ):
            inner = (
                INNER_RECORD.pack(b"F", len(rel_name), len(body), 0, len(body))
                + rel_name
                + body
            )
            f_pre = FRAME_PREFIX.pack(b"R", seq_idx, len(inner) + 16)
            ct = enc_aead.encrypt(b"Y2RC" + U64.pack(seq_idx), inner, hdr_hash + f_pre)
            frames.extend(f_pre)
            frames.extend(ct)
            hasher.update(f_pre)
            hasher.update(ct)
        trailer_plain = _build_trailer_bytes(
            created_at="2026-12-28T00:00:00+00:00",
            source_names=["ci_src"],
            record_count=2,
            files=2,
            directories=0,
            bytes_original=10,
            skipped=0,
            stream_sha256=hasher.hexdigest(),
        )
        t_pre = FRAME_PREFIX.pack(b"T", 2, len(trailer_plain) + 16)
        t_ct = AESGCM(man_key).encrypt(b"Y2TR" + U64.pack(2), trailer_plain, hdr_hash + t_pre)
        archive_path.write_bytes(prefix + bytes(frames) + t_pre + t_ct)

    def test_partial_success_status_when_sources_contain_skipped_symlink(self):
        p_src = self.root / "partial_src"
        p_src.mkdir()
        (p_src / "ok.txt").write_text("included", encoding="utf-8")
        try:
            (p_src / "skip_link.txt").symlink_to(p_src / "ok.txt")
        except OSError as exc:
            if os.name == "nt" and getattr(exc, "winerror", None) == 1314:
                outside_dir = self.root / "junction_target"
                outside_dir.mkdir()
                self._create_dir_link_or_junction(p_src / "skip_junction", outside_dir)
            else:
                raise

        arc = self.root / "partial.yaf"
        bstats = create_backup(p_src, arc, STRONG_PW)
        self.assertEqual(bstats.task_status, TASK_PARTIAL_SUCCESS)
        self.assertEqual(bstats.files, 1)
        self.assertEqual(bstats.skipped, 1)
        self.assertTrue(bstats.warnings)

        out = self.root / "partial_out"
        rstats = restore_backup(arc, out, STRONG_PW)
        self.assertEqual(rstats.verification_status, VERIFY_VERIFIED)
        self.assertEqual(rstats.skipped, 1)
        self.assertTrue(any("bỏ qua 1" in w for w in rstats.warnings))

    def test_mid_commit_failure_triggers_full_best_effort_rollback(self):
        arc = self.root / "rb.yaf"
        create_backup(self.src, arc, STRONG_PW)

        target = self.root / "dest_rollback"
        target.mkdir()
        (target / "alpha.txt").write_text("OLD_ALPHA", encoding="utf-8")
        (target / "docs").mkdir()
        (target / "docs" / "beta.bin").write_bytes(b"OLD_BETA")
        (target / "unrelated.keep").write_text("STAY", encoding="utf-8")

        real_move = yao_archive._move_or_copy_replace
        fail_state = {"saw_beta_commit": False}

        def failing_move(src: Path, dst: Path) -> None:
            if ".yao-restore-" in str(src) and src.name == "beta.bin":
                fail_state["saw_beta_commit"] = True
                raise OSError("Simulated ENOSPC mid-commit")
            real_move(src, dst)

        with mock.patch("yao.archive._move_or_copy_replace", side_effect=failing_move):
            with self.assertRaises(RestoreCommitError) as exc_info:
                restore_backup(arc, target, STRONG_PW, overwrite=True)

        self.assertTrue(fail_state["saw_beta_commit"])
        self.assertNotIsInstance(exc_info.exception, RollbackFailedError)
        self.assertTrue(exc_info.exception.rollback_succeeded)
        self.assertIsNone(exc_info.exception.rollback_dir)
        self.assertEqual((target / "alpha.txt").read_text(encoding="utf-8"), "OLD_ALPHA")
        self.assertEqual((target / "docs" / "beta.bin").read_bytes(), b"OLD_BETA")
        self.assertEqual((target / "unrelated.keep").read_text(encoding="utf-8"), "STAY")
        self.assertEqual(list(self.root.glob(".yao-rollback-*")), [])

    def test_failed_rollback_preserves_rollback_directory_and_reports_paths(self):
        arc = self.root / "rb_fail.yaf"
        create_backup(self.src, arc, STRONG_PW)

        target = self.root / "dest_rb_fail"
        target.mkdir()
        (target / "alpha.txt").write_text("ORIGINAL_ALPHA_MUST_SURVIVE", encoding="utf-8")
        (target / "docs").mkdir()
        (target / "docs" / "beta.bin").write_bytes(b"ORIGINAL_BETA_MUST_SURVIVE")

        real_move = yao_archive._move_or_copy_replace

        def double_failing_move(src: Path, dst: Path) -> None:
            if ".yao-restore-" in str(src) and dst.name == "beta.bin":
                raise OSError("Simulated disk error during commit")
            if ".yao-rollback-" in str(src) and dst.name == "alpha.txt":
                raise PermissionError("Simulated EACCES during rollback")
            real_move(src, dst)

        with mock.patch("yao.archive._move_or_copy_replace", side_effect=double_failing_move):
            with self.assertRaises(RollbackFailedError) as exc_info:
                restore_backup(arc, target, STRONG_PW, overwrite=True)

        err = exc_info.exception
        self.assertFalse(err.rollback_succeeded)
        self.assertIsNotNone(err.rollback_dir)
        rb_dir = err.rollback_dir
        assert rb_dir is not None
        self.assertTrue(rb_dir.is_dir())
        preserved_alpha = rb_dir / "alpha.txt"
        self.assertTrue(preserved_alpha.is_file())
        self.assertEqual(
            preserved_alpha.read_text(encoding="utf-8"),
            "ORIGINAL_ALPHA_MUST_SURVIVE",
        )
        self.assertIn(str(preserved_alpha), err.preserved_paths)
        self.assertEqual((target / "docs" / "beta.bin").read_bytes(), b"ORIGINAL_BETA_MUST_SURVIVE")

    def test_cancel_during_restore_decrypt_and_mid_commit(self):
        big_src = self.root / "cancel_src"
        big_src.mkdir()
        (big_src / "f1.bin").write_bytes(b"1" * (80 * 1024))
        (big_src / "f2.bin").write_bytes(b"2" * (80 * 1024))
        arc = self.root / "cancel.yaf"
        create_backup(big_src, arc, STRONG_PW, chunk_size=64 * 1024)

        out_dec = self.root / "out_cancel_decrypt"
        out_dec.mkdir()
        (out_dec / "keep.txt").write_text("KEEP", encoding="utf-8")
        ev = threading.Event()
        with self.assertRaises(TaskCancelledError):
            restore_backup(
                arc, out_dec, STRONG_PW, overwrite=True, cancelled=ev.is_set, progress=lambda _b, _p: ev.set()
            )
        self.assertFalse((out_dec / "f1.bin").exists())
        self.assertEqual((out_dec / "keep.txt").read_text(encoding="utf-8"), "KEEP")
        self.assertEqual(list(self.root.glob(".yao-restore-*")), [])

        out_merge = self.root / "out_cancel_merge"
        out_merge.mkdir()
        (out_merge / "f1.bin").write_bytes(b"ORIG_F1")
        (out_merge / "f2.bin").write_bytes(b"ORIG_F2")
        calls = {"n": 0}

        def cancel_on_second_file() -> bool:
            return calls["n"] >= 1

        real_move = yao_archive._move_or_copy_replace

        def count_commit_moves(src: Path, dst: Path) -> None:
            if ".yao-restore-" in str(src) and dst.name == "f1.bin":
                calls["n"] += 1
            real_move(src, dst)

        with mock.patch("yao.archive._move_or_copy_replace", side_effect=count_commit_moves):
            with self.assertRaises(TaskCancelledError):
                restore_backup(arc, out_merge, STRONG_PW, overwrite=True, cancelled=cancel_on_second_file)
        self.assertEqual((out_merge / "f1.bin").read_bytes(), b"ORIG_F1")
        self.assertEqual((out_merge / "f2.bin").read_bytes(), b"ORIG_F2")
        self.assertEqual(list(self.root.glob(".yao-rollback-*")), [])

    def test_symlink_reparse_point_windows_rules_and_case_collision_protections(self):
        arc = self.root / "safe.yaf"
        create_backup(self.src, arc, STRONG_PW)

        real_dir = self.root / "real_target"
        real_dir.mkdir()
        sym_dest = self.root / "sym_dest"
        self._create_dir_link_or_junction(sym_dest, real_dir)
        with self.assertRaises(UnsafePathError):
            restore_backup(arc, sym_dest, STRONG_PW)

        target_broken = self.root / "broken_leaf_target"
        target_broken.mkdir()
        try:
            (target_broken / "alpha.txt").symlink_to(self.root / "nonexistent_target")
        except OSError as exc:
            if os.name == "nt" and getattr(exc, "winerror", None) == 1314:
                self._create_dir_link_or_junction(target_broken / "docs", real_dir)
            else:
                raise
        with self.assertRaises(UnsafePathError):
            restore_backup(arc, target_broken, STRONG_PW, overwrite=True)
        if os.name == "posix":
            self.assertFalse((target_broken / "docs").exists())

        fake_stat = mock.MagicMock()
        fake_stat.st_reparse_tag = 0
        fake_stat.st_file_attributes = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
        with mock.patch("yao.archive.os.lstat", return_value=fake_stat):
            with self.assertRaises(UnsafePathError):
                restore_backup(arc, real_dir, STRONG_PW)

        for bad_rel in ("CON.txt", "sub/NUL", "file:ads_stream", "bad*char.txt", "trailing."):
            with self.subTest(bad_rel=bad_rel):
                with self.assertRaises(UnsafePathError):
                    yao_archive.validate_destination_paths(
                        [bad_rel], real_dir, enforce_windows_rules=True, case_insensitive=False
                    )

        ci_arc = self.root / "ci.yaf"
        self._build_case_collision_yaf(ci_arc, STRONG_PW)
        with self.assertRaises(UnsafePathError):
            restore_backup(ci_arc, self.root / "ci_dest", STRONG_PW, case_insensitive=True)

        ci_dest_existing = self.root / "ci_existing"
        ci_dest_existing.mkdir()
        (ci_dest_existing / "ALPHA.TXT").write_text("EXISTING", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            restore_backup(arc, ci_dest_existing, STRONG_PW, overwrite=False, case_insensitive=True)
        self.assertFalse((ci_dest_existing / "docs").exists())

        ci_dir_merge = self.root / "ci_dir_merge"
        ci_dir_merge.mkdir()
        (ci_dir_merge / "DOCS").mkdir()
        st_ci = restore_backup(arc, ci_dir_merge, STRONG_PW, overwrite=False, case_insensitive=True)
        self.assertEqual(st_ci.verification_status, VERIFY_VERIFIED)
        self.assertTrue((ci_dir_merge / "alpha.txt").is_file())

    def test_parent_and_ancestor_symlink_or_junction_restore_rejected(self):
        """Regression test for F-IND-001 covering direct parent, higher ancestor, nonexistent
        target, overwrite=False/True, folder backup, reference reader, artifact cleanliness,
        normal restore, and Windows junction/reparse points."""
        arc = self.root / "f_ind_001.yaf"
        create_backup(self.src, arc, STRONG_PW)
        fld = self.root / "f_ind_001_folder"
        create_folder_backup(self.src, fld, STRONG_PW)

        # 1 & 3 & 4 & 6 & 7: Direct parent symlink/junction, target nonexistent, overwrite=False
        outside_direct = self.root / "outside_direct"
        outside_direct.mkdir()
        link_parent = self.root / "link_parent"
        self._create_dir_link_or_junction(link_parent, outside_direct)

        with self.assertRaises(UnsafePathError):
            restore_backup(arc, link_parent / "new_out", STRONG_PW, overwrite=False)
        self.assertEqual(list(outside_direct.iterdir()), [])
        self.assertEqual(list(self.root.glob(".yao-restore-*")), [])
        self.assertEqual(list(self.root.glob(".yao-rollback-*")), [])

        # 5 & 6 & 7: Direct parent symlink/junction, existing target file, overwrite=True
        existing_sub = outside_direct / "existing_out"
        existing_sub.mkdir()
        sentinel = existing_sub / "alpha.txt"
        sentinel.write_text("MUST_NOT_BE_OVERWRITTEN", encoding="utf-8")

        with self.assertRaises(UnsafePathError):
            restore_backup(arc, link_parent / "existing_out", STRONG_PW, overwrite=True)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "MUST_NOT_BE_OVERWRITTEN")
        self.assertFalse((existing_sub / "docs").exists())
        self.assertEqual(list(outside_direct.glob(".yao-restore-*")), [])
        self.assertEqual(list(outside_direct.glob(".yao-rollback-*")), [])

        # 2 & 3 & 6 & 7: Higher ancestor (grandparent) symlink/junction, intermediate dir nonexistent
        outside_grand = self.root / "outside_grand"
        outside_grand.mkdir()
        link_grand = self.root / "link_grand"
        self._create_dir_link_or_junction(link_grand, outside_grand)

        with self.assertRaises(UnsafePathError):
            restore_backup(arc, link_grand / "nonexistent_mid" / "leaf_out", STRONG_PW, overwrite=False)
        with self.assertRaises(UnsafePathError):
            restore_backup(arc, link_grand / "nonexistent_mid" / "leaf_out", STRONG_PW, overwrite=True)
        self.assertEqual(list(outside_grand.iterdir()), [])

        # Folder backup (must NOT silently erase symlinks via .resolve() before checking)
        outside_folder = self.root / "outside_folder"
        outside_folder.mkdir()
        link_folder_direct = self.root / "link_folder_direct"
        self._create_dir_link_or_junction(link_folder_direct, outside_folder)
        with self.assertRaises(UnsafePathError):
            restore_folder_backup(fld, link_folder_direct, STRONG_PW, overwrite=False)
        with self.assertRaises(UnsafePathError):
            restore_folder_backup(fld, link_folder_direct / "sub_out", STRONG_PW, overwrite=True)
        self.assertEqual(list(outside_folder.iterdir()), [])

        # Independent Reference Reader must enforce the same parent-symlink rejection
        outside_ref = self.root / "outside_ref"
        outside_ref.mkdir()
        link_ref_parent = self.root / "link_ref_parent"
        self._create_dir_link_or_junction(link_ref_parent, outside_ref)
        with self.assertRaises(ReferenceFormatError):
            verify_and_extract_yaf(arc, STRONG_PW, link_ref_parent / "ref_out")
        self.assertEqual(list(outside_ref.iterdir()), [])

        # 8: Normal restore to clean nested non-symlink path still succeeds completely
        normal_dest = self.root / "clean_parent" / "clean_out"
        rstats = restore_backup(arc, normal_dest, STRONG_PW, overwrite=False)
        self.assertEqual(rstats.task_status, TASK_SUCCESS)
        self.assertEqual(rstats.verification_status, VERIFY_VERIFIED)
        self.assertEqual((normal_dest / "alpha.txt").read_text(encoding="utf-8"), "Noi dung Alpha YAF")
        self.assertEqual((normal_dest / "docs" / "beta.bin").read_bytes(), b"B" * 4096)
        self.assertTrue((normal_dest / "empty_sub").is_dir())
        self.assertEqual(list(normal_dest.parent.glob(".yao-restore-*")), [])
        self.assertEqual(list(normal_dest.parent.glob(".yao-rollback-*")), [])

    def test_staging_directory_permissions_and_reference_reader_never_commits_unverified(self):
        arc = self.root / "stage_check.yaf"
        create_backup(self.src, arc, STRONG_PW, chunk_size=64 * 1024)

        if os.name == "posix":
            observed_modes: list[int] = []

            def inspect_staging_mode(_bytes_written: int, _rel: str) -> None:
                for st_dir in self.root.glob(".yao-restore-*"):
                    observed_modes.append(stat.S_IMODE(st_dir.stat().st_mode))

            restore_backup(
                arc, self.root / "out_perm", STRONG_PW, progress=inspect_staging_mode
            )
            self.assertTrue(observed_modes)
            self.assertTrue(all(m == 0o700 for m in observed_modes))

        prefix, frames = _split_yaf_frames(arc.read_bytes())
        t_type, t_pref, t_seq, t_ct = frames[-1]
        self.assertEqual(t_type, b"T")
        bad_t_ct = bytearray(t_ct)
        bad_t_ct[-1] ^= 0x55
        corrupt_trailer_arc = self.root / "bad_trailer.yaf"
        with corrupt_trailer_arc.open("wb") as fh:
            fh.write(prefix)
            for _ft, pref, _sq, ct in frames[:-1]:
                fh.write(pref + ct)
            fh.write(t_pref + bytes(bad_t_ct))

        ref_dest = self.root / "ref_dest_must_stay_clean"
        with self.assertRaises(ReferenceAuthError):
            verify_and_extract_yaf(corrupt_trailer_arc, STRONG_PW, ref_dest)
        self.assertFalse((ref_dest / "alpha.txt").exists())
        self.assertEqual(list(self.root.glob(".yao-ref-staging-*")), [])

        trunc_arc = self.root / "no_trailer.yaf"
        with trunc_arc.open("wb") as fh:
            fh.write(prefix)
            for _ft, pref, _sq, ct in frames[:-1]:
                fh.write(pref + ct)
        with self.assertRaises(ReferenceFormatError):
            verify_and_extract_yaf(trunc_arc, STRONG_PW, ref_dest)
        self.assertFalse((ref_dest / "alpha.txt").exists())

    def test_cli_yaf_workflow_roundtrip_and_error_classification(self):
        cli_yaf = self.root / "cli_made.yaf"
        b_res = subprocess.run(
            [sys.executable, "-m", "yao.cli", "backup", "--password-stdin", str(cli_yaf), str(self.src)],
            input=f"{STRONG_PW}\n{STRONG_PW}\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(b_res.returncode, 0, msg=b_res.stderr)
        b_json = json.loads(b_res.stdout)
        self.assertEqual(b_json["format"], "YAF")
        self.assertEqual(b_json["extension"], ".yaf")
        self.assertEqual(b_json["task_status"], "success")
        self.assertEqual(b_json["verification_status"], "not_verified")

        core_out = self.root / "core_from_yaf"
        r_stats = restore_backup(cli_yaf, core_out, STRONG_PW)
        self.assertEqual(r_stats.verification_status, VERIFY_VERIFIED)
        self.assertEqual((core_out / "alpha.txt").read_text(encoding="utf-8"), "Noi dung Alpha YAF")
        ref_res = verify_and_extract_yaf(cli_yaf, STRONG_PW, self.root / "ref_from_yaf")
        self.assertEqual(ref_res["files"], 2)

        ver = subprocess.run(
            [sys.executable, "-m", "yao.cli", "version"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ver.returncode, 0)
        ver_json = json.loads(ver.stdout)
        self.assertEqual(ver_json["default_extension"], ".yaf")
        self.assertEqual(ver_json["format_short"], "YAF")

        wrong_pw = subprocess.run(
            [sys.executable, "-m", "yao.cli", "verify", "--password-stdin", str(cli_yaf)],
            input="WrongPassword123!\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(wrong_pw.returncode, 2)
        err_json = json.loads(wrong_pw.stderr)
        self.assertEqual(err_json["task_status"], "failed")
        self.assertEqual(err_json["verification_status"], "verification_failed")
        self.assertEqual(err_json["error_category"], "cryptographic")


if __name__ == "__main__":
    unittest.main()
