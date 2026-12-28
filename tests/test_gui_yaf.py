"""GUI integration tests for standalone YAF (.yaf) workflows, status sync, and CLI interop."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from ui.main_window import MainWindow  # noqa: E402
from ui.picker import PathPickerDialog  # noqa: E402
from yao.archive import (  # noqa: E402
    MAGIC_YAO1,
    MAGIC_YAO2,
    TASK_PARTIAL_SUCCESS,
    TASK_SUCCESS,
    U32,
    VERIFY_FAILED,
    VERIFY_LEGACY_UNVERIFIED,
    VERIFY_VERIFIED,
    create_backup,
)
from yao.crypto import (  # noqa: E402
    KdfParams,
    b64encode,
    derive_key,
    encrypt_chunk,
    new_salt,
)
from yao.folder_backup import create_folder_backup  # noqa: E402

_APP = QApplication.instance() or QApplication([])
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _sha256_tree(root: Path) -> dict[str, str]:
    digests: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            digests[f"dir:{rel}"] = ""
        else:
            digests[f"file:{rel}"] = hashlib.sha256(p.read_bytes()).hexdigest()
    return digests


def _pump_until(predicate, *, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        _APP.processEvents()
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError("Timed out waiting for Qt task completion")


def _build_legacy_yao1(
    source_file: Path, archive_path: Path, password: str, kdf: KdfParams
) -> None:
    salt = new_salt()
    key = derive_key(password, salt, kdf)
    header_obj = {
        "format": "YAO",
        "version": 1,
        "cipher": "AES-256-GCM",
        "kdf": {"name": "argon2id", "salt": b64encode(salt), "params": kdf.as_dict()},
        "chunk_size": 1024 * 1024,
        "source_names": [source_file.name],
    }
    header_bytes = json.dumps(header_obj, ensure_ascii=False).encode("utf-8")
    payload = source_file.read_bytes()
    nonce = os.urandom(12)
    aad = (
        header_bytes
        + b"\n"
        + b"|".join(
            [
                b"F",
                source_file.name.encode("utf-8"),
                str(len(payload)).encode(),
                b"0",
                str(len(payload)).encode(),
            ]
        )
    )
    ct = encrypt_chunk(key, payload, nonce, aad)
    with archive_path.open("wb") as handle:
        handle.write(MAGIC_YAO1)
        handle.write(U32.pack(len(header_bytes)))
        handle.write(header_bytes)
        handle.write(b"F")
        rel_bytes = source_file.name.encode("utf-8")
        handle.write(U32.pack(len(rel_bytes)))
        handle.write(rel_bytes)
        handle.write(len(payload).to_bytes(8, "big"))
        handle.write(U32.pack(0))
        handle.write(U32.pack(len(payload)))
        handle.write(nonce)
        handle.write(ct)
        handle.write(b"E")


class GuiYafIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="yao-gui-yaf-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.old_data_dir = os.environ.get("YAO_DATA_DIR")
        os.environ["YAO_DATA_DIR"] = str(self.root / "yao-state")
        self.addCleanup(self._restore_env)

        self.src = self.root / "source_docs"
        (self.src / "nested" / "empty_dir").mkdir(parents=True)
        (self.src / "alpha.txt").write_text("Tài liệu mật YAF v2", encoding="utf-8")
        (self.src / "nested" / "data.bin").write_bytes(os.urandom(32768))

        self.win = MainWindow(require_auth=False, require_permission_prompt=False)
        self.addCleanup(self._cleanup_window)

    def _restore_env(self):
        if self.old_data_dir is None:
            os.environ.pop("YAO_DATA_DIR", None)
        else:
            os.environ["YAO_DATA_DIR"] = self.old_data_dir

    def _cleanup_window(self):
        for t in (
            self.win._refresh_timer,
            self.win._clock_timer,
            self.win._volume_timer,
            self.win._host_probe_timer,
        ):
            t.stop()
        if self.win._thread is not None:
            self.win._event.set()
            self.win._thread.wait(3000)
        self.win.close()
        self.win.deleteLater()
        _APP.processEvents()

    def _run_idle(self, action):
        with (
            patch.object(QMessageBox, "information"),
            patch.object(QMessageBox, "warning"),
            patch.object(QMessageBox, "critical"),
            patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes),
        ):
            action()
            _pump_until(lambda: self.win._thread is None)

    def test_desktop_backup_defaults_to_yaf_verify_restore_and_dashboard_telemetry(self):
        # Dashboard starts honest before any verification task (never hardcoded 100%).
        self.assertEqual(self.win.metrics[3].text(), "Chưa có dữ liệu")

        # Short (<12 char) password must be blocked before starting TaskWorker.
        archive_bare = self.root / "desktop-backup-bare"
        self.win.source_list.addItem(str(self.src))
        self.win.archive_edit.setText(str(archive_bare))
        self.win.password_edit.setText("short-11-pw")
        self.win.confirm_password.setText("short-11-pw")
        with patch.object(QMessageBox, "warning") as warn_mock:
            self.win._start_backup()
        self.assertTrue(warn_mock.called)
        self.assertIsNone(self.win._thread)

        # Valid >= 12 char password automatically appends `.yaf` and writes standalone YAF v2 file.
        pw = "YaoGuiStrongPass#2026"
        self.win.password_edit.setText(pw)
        self.win.confirm_password.setText(pw)
        self._run_idle(self.win._start_backup)

        expected_yaf = self.root / "desktop-backup-bare.yaf"
        self.assertTrue(expected_yaf.is_file())
        self.assertFalse((self.root / "metadata.json").exists())
        with expected_yaf.open("rb") as f:
            self.assertEqual(f.read(4), MAGIC_YAO2)

        # Metadata preview clearly warns that header info is unverified.
        self.win.restore_archive_edit.setText(str(expected_yaf))
        self.win._show_metadata()
        self.assertIn("CHƯA XÁC THỰC", self.win.metadata_label.text())

        # Wrong password verification fails and updates telemetry honestly.
        self.win.restore_password_edit.setText("WrongPassword!2026")
        self._run_idle(self.win._start_verify)
        self.assertIn("lỗi", self.win.metrics[3].text())

        # Correct password verification passes cleanly.
        self.win.restore_password_edit.setText(pw)
        self._run_idle(self.win._start_verify)
        self.assertIn("1 đạt", self.win.metrics[3].text())

        # Restore via Desktop UI and confirm SHA-256 + directory tree parity.
        restored = self.root / "restored_gui"
        self.win.restore_destination_edit.setText(str(restored))
        self._run_idle(self.win._start_restore)
        self.assertEqual(_sha256_tree(self.src), _sha256_tree(restored))

        # History table displays split Result + Verification columns cleanly and CSV exports them.
        self.assertEqual(self.win.history_table.columnCount(), 7)
        csv_out = self.root / "exported_history.csv"
        with patch.object(self.win, "_dialog_save_file", return_value=str(csv_out)):
            self.win._export_history()
        with csv_out.open("r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        header_row = next(r for r in rows if r and r[0] == "STT")
        self.assertIn("Trạng thái tác vụ", header_row)
        self.assertIn("Trạng thái xác thực", header_row)

    def test_renamed_yaf_fake_extension_and_legacy_support(self):
        pw = "YaoInteropPass!2026"
        yaf_file = self.root / "real.yaf"
        create_backup(self.src, yaf_file, pw)

        # Renamed archive with .bin extension is still recognized by magic bytes.
        renamed = self.root / "renamed_archive.bin"
        renamed.write_bytes(yaf_file.read_bytes())
        self.win.restore_archive_edit.setText(str(renamed))
        self.win._show_metadata()
        self.assertIn("Yao Archive Format", self.win.metadata_label.text())

        out_renamed = self.root / "restored_renamed"
        self.win.restore_password_edit.setText(pw)
        self.win.restore_destination_edit.setText(str(out_renamed))
        self._run_idle(self.win._start_restore)
        self.assertEqual(_sha256_tree(self.src), _sha256_tree(out_renamed))

        # Spoofed .yaf file rejected cleanly and recorded verification_failed.
        spoof = self.root / "spoof.yaf"
        spoof.write_text("NOT A REAL ARCHIVE", encoding="utf-8")
        self.win.restore_archive_edit.setText(str(spoof))
        self.win._show_metadata()
        self.assertIn("Không đọc được", self.win.metadata_label.text())
        self.win.restore_password_edit.setText(pw)
        self.win.restore_destination_edit.setText(str(self.root / "spoof_out"))
        self._run_idle(self.win._start_restore)
        self.assertEqual(self.win.store.history()[0]["verification_status"], VERIFY_FAILED)

        # Legacy folder {data.enc, metadata.json} restores through MainWindow B2 path.
        legacy_dir = self.root / "legacy_folder"
        create_folder_backup(self.src, legacy_dir, pw)
        self.win.restore_archive_edit.setText(str(legacy_dir))
        self.win._show_metadata()
        self.assertIn("Thư mục cũ", self.win.metadata_label.text())
        self.win.restore_password_edit.setText(pw)
        out_folder = self.root / "restored_folder"
        self.win.restore_destination_edit.setText(str(out_folder))
        self._run_idle(self.win._start_restore)
        self.assertEqual(_sha256_tree(self.src), _sha256_tree(out_folder))

        # Legacy YAO1 with high KDF requires explicit checkbox opt-in.
        single_src = self.root / "legacy_note.txt"
        single_src.write_text("Legacy YAO1 content", encoding="utf-8")
        high_yao1 = self.root / "legacy_high.yao"
        _build_legacy_yao1(
            single_src,
            high_yao1,
            "oldpw",
            KdfParams(time_cost=2, memory_cost_kib=300 * 1024, parallelism=1),
        )
        self.win.restore_archive_edit.setText(str(high_yao1))
        self.win.restore_password_edit.setText("oldpw")
        self.win.restore_destination_edit.setText(str(self.root / "yao1_fail"))
        self.win.allow_legacy_high_kdf_check.setChecked(False)
        self._run_idle(self.win._start_restore)
        self.assertEqual(self.win.store.history()[0]["task_status"], "failed")

        self.win.allow_legacy_high_kdf_check.setChecked(True)
        self.win.restore_password_edit.setText("oldpw")
        out_yao1 = self.root / "yao1_ok"
        self.win.restore_destination_edit.setText(str(out_yao1))
        self._run_idle(self.win._start_restore)
        latest = self.win.store.history()[0]
        self.assertEqual(latest["task_status"], TASK_SUCCESS)
        self.assertEqual(latest["verification_status"], VERIFY_LEGACY_UNVERIFIED)
        self.assertEqual((out_yao1 / "legacy_note.txt").read_text(encoding="utf-8"), "Legacy YAO1 content")

    def test_desktop_and_cli_round_trip_interoperability(self):
        pw = "YaoCliDesktop!2026"
        # 1) Create archive via CLI -> restore/verify via Desktop UI.
        cli_yaf = self.root / "from_cli.yaf"
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "yao.cli",
                "backup",
                str(cli_yaf),
                str(self.src),
                "--password-stdin",
            ],
            input=f"{pw}\n{pw}\n",
            text=True,
            capture_output=True,
            cwd=_PROJECT_ROOT,
            check=True,
        )
        cli_out = json.loads(proc.stdout)
        self.assertEqual(cli_out["format"], "YAF")

        desktop_restored = self.root / "desktop_from_cli"
        self.win.restore_archive_edit.setText(str(cli_yaf))
        self.win.restore_password_edit.setText(pw)
        self.win.restore_destination_edit.setText(str(desktop_restored))
        self._run_idle(self.win._start_restore)
        self.assertEqual(_sha256_tree(self.src), _sha256_tree(desktop_restored))
        self.assertEqual(self.win.store.history()[0]["verification_status"], VERIFY_VERIFIED)

        # 2) Create archive via Desktop UI -> verify & restore via CLI.
        desktop_yaf = self.root / "from_desktop.yaf"
        self.win.source_list.addItem(str(self.src))
        self.win.archive_edit.setText(str(desktop_yaf))
        self.win.password_edit.setText(pw)
        self.win.confirm_password.setText(pw)
        self._run_idle(self.win._start_backup)

        cli_restored = self.root / "cli_from_desktop"
        res_proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "yao.cli",
                "restore",
                str(desktop_yaf),
                str(cli_restored),
                "--password-stdin",
            ],
            input=f"{pw}\n",
            text=True,
            capture_output=True,
            cwd=_PROJECT_ROOT,
            check=True,
        )
        res_json = json.loads(res_proc.stdout)
        self.assertEqual(res_json["verification_status"], VERIFY_VERIFIED)
        self.assertEqual(_sha256_tree(self.src), _sha256_tree(cli_restored))

    def test_partial_success_recorded_honestly_and_path_picker_file_mode(self):
        if os.name == "posix" and os.geteuid() != 0:
            locked = self.src / "unreadable.txt"
            locked.write_text("cannot-read", encoding="utf-8")
            locked.chmod(0)
            self.addCleanup(lambda: locked.chmod(0o600))

            partial_yaf = self.root / "partial.yaf"
            pw = "YaoPartialPass#2026"
            self.win.source_list.addItem(str(self.src))
            self.win.archive_edit.setText(str(partial_yaf))
            self.win.password_edit.setText(pw)
            self.win.confirm_password.setText(pw)
            self._run_idle(self.win._start_backup)

            latest = self.win.store.history()[0]
            self.assertEqual(latest["task_status"], TASK_PARTIAL_SUCCESS)
            self.assertGreaterEqual(latest["skipped"], 1)
            self.assertIn("Hoàn tất một phần", self.win.history_table.item(0, 2).text())

        # PathPickerDialog file selection mode works cleanly for `.yaf` files.
        dummy_yaf = self.root / "pickme.yaf"
        dummy_yaf.write_bytes(b"YAO2")
        picker = PathPickerDialog(title="Pick", start_dir=str(self.root), mode="file")
        self.addCleanup(picker.deleteLater)
        items = [picker.list_widget.item(i) for i in range(picker.list_widget.count())]
        target_item = next(
            it
            for it in items
            if it.data(Qt.ItemDataRole.UserRole)[2] == "pickme.yaf"
        )
        picker.list_widget.setCurrentItem(target_item)
        picker._confirm()
        self.assertEqual(picker.selected_paths, [str(dummy_yaf)])


if __name__ == "__main__":
    unittest.main()
