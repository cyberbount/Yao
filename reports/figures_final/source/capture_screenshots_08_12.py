"""Capture real, lossless, High-DPI (2.25x) PySide6 UI screenshots for Figures 8-12.

Uses the unmodified Yao v0.2.0 MainWindow with purely synthetic temporary test data
(no personal paths, no tokens, no plaintext passwords).
Run with: QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=2.25 .venv/bin/python reports/figures_final/source/capture_screenshots_08_12.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path("/home/cyberbount/PY_APP")
sys.path.insert(0, str(ROOT))
OUT_SHOTS = ROOT / "reports" / "figures_final" / "screenshots"
OUT_SHOTS.mkdir(parents=True, exist_ok=True)


def main() -> None:
    # Ensure synthetic isolated data dir and synthetic hostname/user label
    with tempfile.TemporaryDirectory(prefix="yao-ui-demo-") as td:
        tmp = Path(td)
        data_dir = tmp / "yao_state"
        os.environ["YAO_DATA_DIR"] = str(data_dir)

        from PySide6.QtCore import QCoreApplication
        from PySide6.QtGui import QImage
        from PySide6.QtWidgets import QApplication, QScrollArea

        from yao.archive import create_backup, restore_backup, verify_archive
        from yao.state import StateStore

        # Create realistic synthetic sample directory and perform genuine backup, verify, restore
        sample_dir = tmp / "tai_lieu_mau"
        (sample_dir / "bao_cao").mkdir(parents=True)
        (sample_dir / "bao_cao" / "de_tai_2.txt").write_text(
            "Dữ liệu thử nghiệm sao lưu mã hóa Yao Archive Format (YAF v2).\n" * 80,
            encoding="utf-8",
        )
        (sample_dir / "du_lieu_nhi_phan.bin").write_bytes(b"YAO-DEMO-BINARY-" * 1024)

        arc_path = tmp / "ban_sao_2026.yaf"
        restore_dir = tmp / "khoi_phuc_mau"
        demo_pw = "DemoBackupPass#2026!"

        b_stats = create_backup([sample_dir], arc_path, demo_pw)
        v_stats = verify_archive(arc_path, demo_pw)
        r_stats = restore_backup(arc_path, restore_dir, demo_pw)

        store = StateStore(data_dir)
        store.record(
            kind="backup",
            destination=str(arc_path),
            status=b_stats.task_status,
            files=b_stats.files,
            byte_count=b_stats.bytes_read,
            seconds=b_stats.elapsed_seconds,
            message="Tạo bản sao YAF v2 thành công (2 tệp, 0 bỏ qua).",
            session_name="Yao-Demo-Session",
            app_version="0.2.0",
            device_id="EVAL0001DEMO",
            username="evaluator",
            source=str(sample_dir),
            task_status=b_stats.task_status,
            verification_status=b_stats.verification_status,
            skipped=b_stats.skipped,
            failed=b_stats.failed,
            warnings=b_stats.warnings,
        )
        store.record(
            kind="verify",
            destination=str(arc_path),
            status=v_stats.task_status,
            files=v_stats.files,
            byte_count=v_stats.bytes_written,
            seconds=v_stats.elapsed_seconds,
            message="Xác thực toàn gói YAF v2 đạt (AES-GCM + stream_sha256 + Trailer 'T').",
            session_name="Yao-Demo-Session",
            app_version="0.2.0",
            device_id="EVAL0001DEMO",
            username="evaluator",
            source=str(arc_path),
            task_status=v_stats.task_status,
            verification_status=v_stats.verification_status,
            skipped=v_stats.skipped,
            failed=v_stats.failed,
            warnings=v_stats.warnings,
        )
        store.record(
            kind="restore",
            destination=str(restore_dir),
            status=r_stats.task_status,
            files=r_stats.files,
            byte_count=r_stats.bytes_written,
            seconds=r_stats.elapsed_seconds,
            message="Khôi phục qua Staging 0o700 & xác thực toàn gói thành công.",
            session_name="Yao-Demo-Session",
            app_version="0.2.0",
            device_id="EVAL0001DEMO",
            username="evaluator",
            source=str(arc_path),
            task_status=r_stats.task_status,
            verification_status=r_stats.verification_status,
            skipped=r_stats.skipped,
            failed=r_stats.failed,
            warnings=r_stats.warnings,
        )
        store.save_settings(
            {
                "backup_dir": str(tmp),
                "restore_dir": str(restore_dir),
                "clear_password": True,
                "theme": "light",
            }
        )
        store.grant_device_permissions(
            "evaluator",
            "EVAL0001DEMO",
            [("read", str(sample_dir)), ("write", str(restore_dir))],
        )

        import ui.main_window as mw_mod
        from ui.main_window import MainWindow

        # Use clean synthetic host/user identity in screenshots (no real hostname/OS user)
        mw_mod.current_device_id = lambda: "EVAL0001DEMO"
        mw_mod.device_profile = lambda: {
            "hostname": "Yao-Eval-Host",
            "os_short": "Ubuntu 24.04.5 LTS (WSL2)",
            "arch": "x86_64",
            "cpus": "12",
            "user": "evaluator",
            "fingerprint": "EVAL0001DEMO",
        }

        app = QApplication.instance() or QApplication([])
        mw = MainWindow(require_auth=False, require_permission_prompt=False)
        mw.current_user = "evaluator"
        mw.resize(1240, 920)
        mw.show()

        def flush():
            for _ in range(8):
                QCoreApplication.processEvents()

        def snap(name: str):
            flush()
            pix = mw.grab()
            img: QImage = pix.toImage()
            dpi = int(round(img.width() / (15.80 / 2.54)))
            dpm = int(round(dpi / 0.0254))
            img.setDotsPerMeterX(dpm)
            img.setDotsPerMeterY(dpm)
            out = OUT_SHOTS / f"{name}.png"
            img.save(str(out), "PNG")
            print(f"CAPTURED {name}.png: {img.width()}x{img.height()} px ({dpi} DPI at 15.8cm, {out.stat().st_size} B)")

        mw.refresh_dashboard()
        mw.refresh_history()
        mw._refresh_account_status()

        # Fig 8: Dashboard
        mw.navigate(0)
        mw.resize(1240, 920)
        snap("fig_08_dashboard")

        # Fig 9: Backup (.yaf + password strength meter + 12-char policy fully visible!)
        mw.navigate(1)
        mw.resize(1240, 960)
        mw.source_list.clear()
        mw.source_list.addItem(str(sample_dir))
        mw.scan_summary.setText("Đã quét 2 tệp (18.4 KiB) · 0 liên kết bị bỏ qua.")
        mw.archive_edit.setText(str(arc_path))
        mw.password_edit.setText(demo_pw)
        mw.confirm_password.setText(demo_pw)
        flush()
        page_w = mw.pages.currentWidget() if hasattr(mw, "pages") else None
        if isinstance(page_w, QScrollArea):
            sb = page_w.verticalScrollBar()
            sb.setValue(sb.maximum())
        snap("fig_09_backup")

        # Fig 10: Restore (unverified header preview + Verify button + legacy KDF checkbox)
        mw.navigate(2)
        mw.resize(1240, 900)
        mw.restore_archive_edit.setText(str(arc_path))
        if hasattr(mw, "restore_destination_edit"):
            mw.restore_destination_edit.setText(str(restore_dir))
        elif hasattr(mw, "restore_dest_edit"):
            mw.restore_dest_edit.setText(str(restore_dir))
        mw.restore_password_edit.clear()
        mw._show_metadata()
        snap("fig_10_restore")

        # Fig 11: History (split Task Status vs Verification Status + CSV export)
        mw.navigate(3)
        mw.resize(1240, 860)
        mw.refresh_history()
        if mw.history_table.rowCount() > 0:
            mw.history_table.selectRow(0)
        snap("fig_11_history")

        # Fig 12: Settings (all cards unclipped)
        mw.navigate(4)
        mw.resize(1240, 980)
        mw._refresh_account_status()
        snap("fig_12_settings")

        mw.close()
        flush()


if __name__ == "__main__":
    main()
