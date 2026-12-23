"""Qt checks run with QT_QPA_PLATFORM=offscreen in the validation runner."""

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QLabel, QLineEdit

from ui.dialogs import AuthDialog, DeviceInspectorDialog, PermissionDialog
from ui.main_window import MainWindow
from ui.picker import PathPickerDialog, SafeComboBox
from ui.splash import SplashScreen
from ui.widgets import volumes
from yao.permissions import current_device_id


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.state_temp = tempfile.TemporaryDirectory(prefix="yao-ui-state-")
        self.addCleanup(self.state_temp.cleanup)
        self.state_env = patch.dict(os.environ, {"YAO_DATA_DIR": self.state_temp.name})
        self.state_env.start()
        self.addCleanup(self.state_env.stop)
        self.window = MainWindow()

    def tearDown(self):
        if self.window._thread is not None:
            self.window._thread.quit()
            self.window._thread.wait(10000)
            self.app.processEvents()
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def wait_for_task(self):
        deadline = time.monotonic() + 10
        while self.window._thread is not None and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertIsNone(self.window._thread, "Task did not finish within 10 seconds")

    def test_missing_backup_fields_show_warning(self):
        with patch("ui.main_window.QMessageBox.warning") as warning:
            self.window._start_backup()
        warning.assert_called_once()
        self.assertIsNone(self.window._thread)

    def test_missing_restore_fields_show_warning(self):
        with patch("ui.main_window.QMessageBox.warning") as warning:
            self.window._start_restore()
        warning.assert_called_once()
        self.assertIsNone(self.window._thread)

    def test_selected_file_populates_source(self):
        with patch.object(
            self.window, "_dialog_open_files", return_value=["/fixture/note.txt"]
        ):
            self.window._choose_source()
        self.assertEqual(self.window.source_list.item(0).text(), "/fixture/note.txt")

    def test_backup_restore_through_ui_keeps_event_loop_responsive(self):
        with tempfile.TemporaryDirectory(prefix="yao-ui-") as tmp:
            root = Path(tmp)
            source = root / "note.txt"
            source.write_text("Yao UI · dữ liệu thử", encoding="utf-8")
            archive = root / "backup-folder"
            destination = root / "restored"
            ticks = []
            timer = QTimer()
            timer.timeout.connect(lambda: ticks.append(1))
            timer.start(10)
            try:
                with (
                    patch("ui.main_window.QMessageBox.information") as info,
                    patch("ui.main_window.QMessageBox.critical") as error,
                ):
                    self.window.source_edit.setText(str(source))
                    self.window.archive_edit.setText(str(archive))
                    self.window.password_edit.setText("test-password")
                    self.window.confirm_password.setText("test-password")
                    self.window._start_backup()
                    self.assertFalse(self.window.backup_button.isEnabled())
                    self.assertFalse(self.window.restore_button.isEnabled())
                    self.wait_for_task()
                    self.assertTrue((archive / "data.enc").is_file())
                    self.assertTrue((archive / "metadata.json").is_file())
                    self.window.restore_archive_edit.setText(str(archive))
                    self.window.restore_destination_edit.setText(str(destination))
                    self.window.restore_password_edit.setText("test-password")
                    self.window._start_restore()
                    self.wait_for_task()
                    error.assert_not_called()
                    self.assertEqual(info.call_count, 2)
                    self.assertEqual(
                        (destination / source.name).read_bytes(), source.read_bytes()
                    )
                    self.assertTrue(self.window.backup_button.isEnabled())
                    self.assertGreater(len(ticks), 0)
                    self.assertEqual(len(self.window.store.history()), 2)
                    self.assertEqual(self.window.metrics[0].text(), "1")
            finally:
                timer.stop()

    def test_close_during_task_exits_cleanly(self):
        result = subprocess.run(
            [sys.executable, "-m", "tests.probe_ui_close"],
            cwd=Path(__file__).resolve().parents[1],
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_navigation_buttons_select_distinct_pages(self):
        for index, button in enumerate(self.window.nav_buttons):
            button.click()
            self.assertEqual(self.window.pages.currentIndex(), index)
            self.assertTrue(button.isChecked())
        self.assertEqual(self.window.pages.count(), 5)

    def test_dashboard_contains_no_input_forms(self):
        dashboard = self.window.pages.widget(0)
        self.assertEqual(dashboard.findChildren(QLineEdit), [])
        self.assertTrue(
            self.window.pages.widget(1).isAncestorOf(self.window.backup_button)
        )
        self.assertTrue(
            self.window.pages.widget(2).isAncestorOf(self.window.restore_button)
        )

    def test_choose_folder_directly(self):
        with (
            patch.object(
                self.window, "_dialog_existing_dir", return_value="/fixture/folder"
            ),
            patch.object(self.window, "_dialog_open_files") as files,
        ):
            self.window.add_folder_button.click()
        files.assert_not_called()
        self.assertEqual(self.window.source_list.item(0).text(), "/fixture/folder")

    def test_scan_button_runs_real_inventory(self):
        with tempfile.TemporaryDirectory(prefix="yao-scan-ui-") as tmp:
            (Path(tmp) / "one.txt").write_text("123")
            self.window._add_paths([tmp])
            self.window.scan_button.click()
            self.wait_for_task()
            self.assertIn("1 tệp", self.window.scan_summary.text())
            self.assertEqual(self.window.scan_table.rowCount(), 1)

    def test_settings_save_button_persists_values(self):
        self.window.default_backup.setText(self.state_temp.name)
        self.window.save_settings_button.click()
        self.assertEqual(self.window.store.setting("backup_dir"), self.state_temp.name)

    def test_password_confirmation_prevents_task(self):
        self.window.source_edit.setText("/fixture/source")
        self.window.archive_edit.setText("/fixture/backup")
        self.window.password_edit.setText("one")
        self.window.confirm_password.setText("two")
        with patch("ui.main_window.QMessageBox.warning") as warning:
            self.window.backup_button.click()
        warning.assert_called_once()
        self.assertIsNone(self.window._thread)

    def test_history_reuses_selected_backup_on_restore_page(self):
        self.window.store.record(
            kind="backup", destination="/fixture/backup", status="success"
        )
        self.window.refresh_history()
        self.window.history_table.selectRow(0)
        self.window.history_restore.click()
        self.assertEqual(self.window.pages.currentIndex(), 2)
        self.assertEqual(self.window.restore_archive_edit.text(), "/fixture/backup")

    def test_history_export_writes_csv(self):
        self.window.store.record(
            kind="backup", destination="/fixture/backup", status="success"
        )
        self.window.refresh_history()
        output = Path(self.state_temp.name) / "history.csv"
        with patch.object(
            self.window, "_dialog_save_file", return_value=str(output)
        ):
            self.window._export_history()
        self.assertIn("/fixture/backup", output.read_text(encoding="utf-8-sig"))

    def test_drive_selection_adds_the_selected_root(self):
        self.window.drive_combo.clear()
        self.window.drive_combo.addItem("Test drive", "/fixture/drive")
        self.window._add_drive()
        self.assertEqual(self.window.source_list.item(0).text(), "/fixture/drive")

    def test_browse_drive_starts_at_selected_drive(self):
        with tempfile.TemporaryDirectory(prefix="yao-drive-") as tmp:
            sub = Path(tmp) / "sub"
            sub.mkdir()
            self.window.drive_combo.clear()
            self.window.drive_combo.addItem("Drive", tmp)
            with patch.object(
                self.window, "_dialog_existing_dir", return_value=str(sub)
            ) as picker:
                self.window.browse_drive_button.click()
            picker.assert_called_once_with("Chọn thư mục từ ổ đĩa", tmp)
            self.assertEqual(self.window.source_list.item(0).text(), str(sub))

    def test_file_dialog_exposes_all_volumes_and_avoids_cwd_lock(self):
        dialog = self.window._build_file_dialog(
            "Chọn thư mục",
            "",
            file_mode=QFileDialog.FileMode.Directory,
            accept_mode=QFileDialog.AcceptMode.AcceptOpen,
        )
        try:
            sidebar_paths = {u.toLocalFile() for u in dialog.sidebarUrls()}
            self.assertIn(str(Path.home()), sidebar_paths)
            for volume in volumes():
                self.assertIn(volume["path"], sidebar_paths)
            self.assertEqual(dialog.directory().absolutePath(), str(Path.home()))
        finally:
            dialog.close()
            QTest.qWait(50)
            dialog.deleteLater()
            self.app.processEvents()

    def test_redundant_dev_strings_removed_from_ui(self):
        texts = "\n".join(label.text() for label in self.window.findChildren(QLabel))
        self.assertNotIn("chờ bạn duyệt", texts)
        self.assertNotIn("LOCAL WORKSPACE", texts)
        self.assertNotIn("Không có giới hạn số tệp quét", texts)

    def test_ui_uses_bundled_jetbrains_mono_font(self):
        self.assertEqual(self.window.font().family(), "JetBrains Mono")

    def test_drive_checkbox_adds_and_removes_source(self):
        if not self.window._drive_checkboxes:
            self.skipTest("No mounted volumes available in environment")
        drive_path, checkbox = next(iter(self.window._drive_checkboxes.items()))
        checkbox.setChecked(True)
        items = [
            self.window.source_list.item(i).text()
            for i in range(self.window.source_list.count())
        ]
        self.assertIn(drive_path, items)
        checkbox.setChecked(False)
        items_after = [
            self.window.source_list.item(i).text()
            for i in range(self.window.source_list.count())
        ]
        self.assertNotIn(drive_path, items_after)

    def test_browse_drive_files_starts_at_selected_drive(self):
        with tempfile.TemporaryDirectory(prefix="yao-drive-files-") as tmp:
            sample = Path(tmp) / "doc.pdf"
            sample.write_text("pdf")
            self.window.drive_combo.clear()
            self.window.drive_combo.addItem("Drive", tmp)
            with patch.object(
                self.window, "_dialog_open_files", return_value=[str(sample)]
            ) as picker:
                self.window.browse_drive_files_button.click()
            picker.assert_called_once_with("Chọn tệp từ ổ đĩa", tmp)
            self.assertEqual(self.window.source_list.item(0).text(), str(sample))

    def test_permission_gate_blocks_on_reject_and_remembers_on_accept(self):
        self.window._require_permission_prompt = True
        self.window.current_user = "alice"
        with tempfile.TemporaryDirectory(prefix="yao-perm-ui-") as tmp:
            (Path(tmp) / "one.txt").write_text("123")
            self.window._add_paths([tmp])
            with patch.object(
                PermissionDialog, "exec", return_value=QDialog.DialogCode.Rejected
            ) as exec_mock:
                self.window._start_scan()
            exec_mock.assert_called_once()
            self.assertIsNone(self.window._thread)

            with patch.object(
                PermissionDialog, "exec", return_value=QDialog.DialogCode.Accepted
            ) as exec_mock:
                self.window._start_scan()
            exec_mock.assert_called_once()
            self.wait_for_task()

            with patch.object(
                PermissionDialog, "exec", return_value=QDialog.DialogCode.Accepted
            ) as exec_mock:
                self.window._start_scan()
            exec_mock.assert_not_called()
            self.wait_for_task()

    def test_auth_dialog_exposes_localhost_url_and_accepts_browser_signal(self):
        dialog = AuthDialog(self.window.store, self.window)
        try:
            self.assertTrue(dialog.auth_url_edit.text().startswith("http://127.0.0.1:"))
            QTimer.singleShot(20, lambda: dialog._browser_authenticated.emit("chrome_user"))
            result = dialog.exec()
            self.assertEqual(result, QDialog.DialogCode.Accepted)
            self.assertEqual(dialog.authenticated_user, "chrome_user")
        finally:
            dialog.close()
            dialog.deleteLater()
            self.app.processEvents()

    def test_path_picker_dialog_selects_dir_files_and_save(self):
        with tempfile.TemporaryDirectory(prefix="yao-picker-") as tmp:
            root = Path(tmp)
            sub = root / "folder_a"
            sub.mkdir()
            f1 = root / "a.txt"
            f2 = root / "b.pdf"
            f1.write_text("a")
            f2.write_text("b")

            dir_picker = PathPickerDialog(
                title="Dir", start_dir=str(root), mode="dir", parent=self.window
            )
            try:
                self.assertEqual(dir_picker.list_widget.count(), 1)
                dir_picker.list_widget.setCurrentRow(0)
                dir_picker._confirm()
                self.assertEqual(dir_picker.selected_paths, [str(sub)])
            finally:
                dir_picker.close()
                dir_picker.deleteLater()

            files_picker = PathPickerDialog(
                title="Files", start_dir=str(root), mode="files", parent=self.window
            )
            try:
                self.assertEqual(files_picker.list_widget.count(), 3)
                files_picker.filter_edit.setText("b.pdf")
                self.assertEqual(files_picker.list_widget.count(), 1)
                files_picker.list_widget.item(0).setSelected(True)
                files_picker._confirm()
                self.assertEqual(files_picker.selected_paths, [str(f2)])
            finally:
                files_picker.close()
                files_picker.deleteLater()

            save_picker = PathPickerDialog(
                title="Save",
                start_dir=str(root),
                mode="save",
                default_name="out.csv",
                parent=self.window,
            )
            try:
                save_picker._confirm()
                self.assertEqual(save_picker.selected_paths, [str(root / "out.csv")])
            finally:
                save_picker.close()
                save_picker.deleteLater()
                self.app.processEvents()

    def test_safe_combo_is_used_for_drive_and_conflict_selectors(self):
        self.assertIsInstance(self.window.drive_combo, SafeComboBox)
        self.assertIsInstance(self.window.conflict_combo, SafeComboBox)

    def test_realtime_clock_and_theme_toggle_persist(self):
        self.assertRegex(self.window.clock_time_label.text(), r"^\d{2}:\d{2}:\d{2}$")
        self.assertRegex(
            self.window.clock_date_label.text(),
            r"^(Thứ [A-Za-zÀ-ỹ]+|Chủ Nhật) · \d{2}/\d{2}/\d{4}$",
        )
        self.assertFalse(self.window._dark_mode)
        self.window.theme_button.click()
        self.assertTrue(self.window._dark_mode)
        self.assertEqual(self.window.store.setting("theme"), "dark")
        self.window.theme_button.click()
        self.assertFalse(self.window._dark_mode)
        self.assertEqual(self.window.store.setting("theme"), "light")

    def test_splash_screen_animates_and_finishes(self):
        splash = SplashScreen(duration_ms=80)
        try:
            result = splash.exec()
            self.assertEqual(result, QDialog.DialogCode.Accepted)
            self.assertEqual(splash.progress.value(), 100)
        finally:
            splash.close()
            splash.deleteLater()
            self.app.processEvents()

    def test_auth_dialog_background_worker_registers_and_accepts(self):
        dialog = AuthDialog(self.window.store, self.window)
        try:
            dialog.mode_stack.setCurrentIndex(1)
            dialog._set_local_mode("register")
            dialog.reg_user.setText("zcode_user")
            dialog.reg_pass.setText("secure123")
            dialog.reg_confirm.setText("secure123")
            QTimer.singleShot(20, dialog._submit_register)
            result = dialog.exec()
            self.assertEqual(result, QDialog.DialogCode.Accepted)
            self.assertEqual(dialog.authenticated_user, "zcode_user")
        finally:
            dialog.close()
            dialog.deleteLater()
            self.app.processEvents()

    def test_password_fields_have_eye_visibility_toggle(self):
        for field in (
            self.window.password_edit,
            self.window.confirm_password,
            self.window.restore_password_edit,
        ):
            self.assertEqual(field.echoMode(), QLineEdit.EchoMode.Password)
            actions = field.actions()
            self.assertEqual(len(actions), 1)
            actions[0].trigger()
            self.assertEqual(field.echoMode(), QLineEdit.EchoMode.Normal)
            actions[0].trigger()
            self.assertEqual(field.echoMode(), QLineEdit.EchoMode.Password)

    def test_hotplug_volume_changes_refresh_drives_and_status(self):
        initial = volumes()
        extra = initial + [{"path": "/mnt/usb-drive", "free": 1024**3, "total": 4 * 1024**3}]
        with patch("ui.main_window.volumes", return_value=extra):
            self.window._check_volume_changes()
        self.assertIn("/mnt/usb-drive", self.window._drive_checkboxes)
        self.assertIn("/mnt/usb-drive", self.window.status.text())

    def test_device_inspector_dialog_displays_drives_and_toggles_grant(self):
        dialog = DeviceInspectorDialog(
            store=self.window.store,
            username="alice",
            parent=self.window,
        )
        try:
            self.assertGreaterEqual(dialog.drives_layout.count(), 2)
            first_path = volumes()[0]["path"]
            dialog._toggle_drive_grant(first_path, False)
            grants = self.window.store.list_device_permissions("alice", current_device_id())
            self.assertTrue(any(row["path"] == first_path for row in grants))
            dialog._toggle_drive_grant(first_path, True)
            grants_after = self.window.store.list_device_permissions("alice", current_device_id())
            self.assertFalse(any(row["path"] == first_path for row in grants_after))
        finally:
            dialog.close()
            dialog.deleteLater()
            self.app.processEvents()

    def test_settings_persists_google_client_id(self):
        self.window.google_client_id_edit.setText("999.apps.googleusercontent.com")
        self.window._save_settings()
        self.assertEqual(
            self.window.store.setting("google_client_id"),
            "999.apps.googleusercontent.com",
        )

    def test_host_device_scan_detects_unmounted_usb_and_updates_ui(self):
        self.assertNotIn("🖥", self.window.device_inspector_button.text())
        self.assertNotIn("&USB", self.window.device_inspector_button.text())
        fake_usb = {
            "path": "/mnt/g",
            "host_path": "G:\\",
            "label": "WIN8 · CCCOMA_X64F",
            "volume_label": "CCCOMA_X64F",
            "model": "WIN8",
            "bus": "USB",
            "kind": "USB",
            "removable": True,
            "mounted": False,
            "needs_mount": True,
            "mount_hint": "sudo mkdir -p /mnt/g && sudo mount -t drvfs G: /mnt/g",
            "total": 64 * 1024**3,
            "free": 60 * 1024**3,
        }
        self.window._announce_next_host_scan = True
        self.window._on_host_devices_scanned([fake_usb])
        self.assertIn("G:\\", self.window.status.text())
        self.assertIn("USB", self.window.status.text())


if __name__ == "__main__":
    unittest.main()
