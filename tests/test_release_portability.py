"""Regression tests for Windows portability, magic-based file open, neutral branding, and UI coverage."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from yao import auth_html, devices
from yao.archive import create_backup
from yao.permissions import PermissionCheck


class ReleasePortabilityTests(unittest.TestCase):
    def test_windows_volume_probe_uses_create_no_window_utf8_and_shell_false(self):
        fake_completed = subprocess.CompletedProcess(
            args=["powershell.exe"],
            returncode=0,
            stdout='{"Letter":"D","Label":"Dữ liệu Ổ đĩa","DriveType":"Removable","Total":1024,"Free":512,"Bus":"USB","Media":"Unspecified","Model":"USB Drive"}',
            stderr="",
        )
        with (
            mock.patch.object(devices.os, "name", "nt"),
            mock.patch.object(
                devices,
                "_find_powershell",
                return_value=r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
            ),
            mock.patch.object(
                devices.subprocess, "run", return_value=fake_completed
            ) as mock_run,
        ):
            vols = devices.query_windows_volumes(timeout_sec=2.0)

        self.assertEqual(len(vols), 1)
        self.assertEqual(vols[0]["letter"], "D")
        self.assertEqual(vols[0]["label"], "Dữ liệu Ổ đĩa")
        self.assertEqual(vols[0]["kind"], "USB")
        args, kwargs = mock_run.call_args
        self.assertIsInstance(args[0], list)
        self.assertIs(kwargs.get("shell"), False)
        self.assertEqual(kwargs.get("encoding"), "utf-8")
        self.assertEqual(kwargs.get("errors"), "replace")
        self.assertEqual(
            kwargs.get("creationflags"),
            getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        )
        self.assertIn("[Console]::OutputEncoding", devices._HOST_VOLUME_SCRIPT)

    def test_auth_html_uses_neutral_username_placeholder(self):
        page = auth_html.render_auth_form_page(
            device_label="Test-PC",
            state="test-state",
            has_users=False,
            active_tab="register",
        ).decode("utf-8")
        self.assertNotIn("cyberbount", page.lower())
        self.assertNotIn("nguyenvana", page.lower())
        self.assertIn("ten_nguoi_dung", page)

    def test_gui_open_archive_by_magic_and_fail_closed_on_fake_yaf(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from ui.main_window import MainWindow, _extract_initial_archive_arg

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            src_file = Path(tmp) / "note.txt"
            src_file.write_text("hello yao release", encoding="utf-8")
            valid_yaf = Path(tmp) / "sample.yaf"
            create_backup(src_file, valid_yaf, "StrongReleasePass123!")

            # Renamed valid YAF archive (.bin) must still be recognized by magic bytes, not extension
            renamed_bin = Path(tmp) / "renamed_archive.bin"
            renamed_bin.write_bytes(valid_yaf.read_bytes())

            # Fake .yaf with invalid magic must be surfaced for fail-closed preview error (never auto-restored)
            fake_yaf = Path(tmp) / "fake.yaf"
            fake_yaf.write_bytes(b"NOT_A_VALID_YAF_ARCHIVE")

            self.assertEqual(
                _extract_initial_archive_arg(["Yao.exe", str(valid_yaf)]), valid_yaf
            )
            self.assertEqual(
                _extract_initial_archive_arg(["Yao.exe", str(renamed_bin)]), renamed_bin
            )
            self.assertEqual(
                _extract_initial_archive_arg(["Yao.exe", str(fake_yaf)]), fake_yaf
            )
            self.assertIsNone(
                _extract_initial_archive_arg(["Yao.exe", "--flag", str(src_file)])
            )

            old_data_dir = os.environ.get("YAO_DATA_DIR")
            os.environ["YAO_DATA_DIR"] = str(Path(tmp) / "state")
            try:
                win = MainWindow(require_auth=False, require_permission_prompt=False)
                try:
                    # Renamed valid archive opens Restore preview without starting any restore thread
                    win.open_archive_for_restore(renamed_bin)
                    app.processEvents()
                    self.assertEqual(win.pages.currentIndex(), 2)
                    self.assertIsNone(win._thread)
                    self.assertEqual(win.restore_archive_edit.text(), str(renamed_bin))
                    self.assertIn("Yao Archive Format", win.metadata_label.text())

                    # Fake .yaf fails closed clearly in metadata preview without starting restore
                    win.open_archive_for_restore(fake_yaf)
                    app.processEvents()
                    self.assertEqual(win.pages.currentIndex(), 2)
                    self.assertIsNone(win._thread)
                    self.assertIn("Không đọc được thông tin sơ bộ", win.metadata_label.text())
                finally:
                    win.close()
                    win.deleteLater()
                    app.processEvents()
            finally:
                if old_data_dir is None:
                    os.environ.pop("YAO_DATA_DIR", None)
                else:
                    os.environ["YAO_DATA_DIR"] = old_data_dir

    def test_gui_all_pages_dialogs_and_theme_instantiate_cleanly(self):
        """Exercise all MainWindow pages, themes, and modal dialogs under trimmed PySide6."""
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from ui.dialogs import (
            AuthDialog,
            BenchmarkDialog,
            ChangePasswordDialog,
            DeviceInspectorDialog,
            PermissionDialog,
        )
        from ui.main_window import MainWindow
        from ui.picker import PathPickerDialog
        from ui.splash import SplashScreen

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "state"
            old_data_dir = os.environ.get("YAO_DATA_DIR")
            os.environ["YAO_DATA_DIR"] = str(state_dir)
            try:
                win = MainWindow(require_auth=False, require_permission_prompt=False)
                try:
                    for idx in range(win.pages.count()):
                        win.navigate(idx)
                        app.processEvents()
                        self.assertEqual(win.pages.currentIndex(), idx)
                    win._apply_theme(True)
                    win._apply_theme(False)
                    app.processEvents()

                    dialogs = [
                        AuthDialog(win.store, win),
                        ChangePasswordDialog(win.store, "ten_nguoi_dung", win),
                        PermissionDialog(
                            username="ten_nguoi_dung",
                            device_id="TEST-DEV",
                            action_label="Sao lưu thử",
                            checks=[
                                PermissionCheck("read", tmp, True, "Đọc hợp lệ."),
                                PermissionCheck("write", tmp, True, "Ghi hợp lệ."),
                            ],
                            parent=win,
                        ),
                        DeviceInspectorDialog(
                            store=win.store,
                            username="ten_nguoi_dung",
                            initial_devices=[],
                            parent=win,
                        ),
                        BenchmarkDialog(
                            report_path=win.store.directory / "benchmark_results.json",
                            parent=win,
                        ),
                        PathPickerDialog(
                            title="Chọn thư mục thử",
                            start_dir=tmp,
                            mode="dir",
                            parent=win,
                        ),
                        SplashScreen(duration_ms=50, parent=win),
                    ]
                    try:
                        bench_dlg = dialogs[4]
                        self.assertEqual(
                            bench_dlg.report_path,
                            win.store.directory / "benchmark_results.json",
                        )
                        app.processEvents()
                    finally:
                        for dlg in dialogs:
                            dlg.close()
                            dlg.deleteLater()
                        app.processEvents()
                finally:
                    win.close()
                    win.deleteLater()
                    app.processEvents()
            finally:
                if old_data_dir is None:
                    os.environ.pop("YAO_DATA_DIR", None)
                else:
                    os.environ["YAO_DATA_DIR"] = old_data_dir


if __name__ == "__main__":
    unittest.main()
