"""Run in a child process: closing during a simulated long operation."""

import resource
import time
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow
from yao.archive import BackupStats


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    app = QApplication([])
    window = MainWindow()
    window.show()

    def slow_backup(*args, **kwargs):
        time.sleep(0.5)
        return BackupStats()

    with (
        patch("ui.main_window.create_backup", side_effect=slow_backup),
        patch("ui.main_window.QMessageBox.information"),
        patch("ui.main_window.QMessageBox.critical"),
    ):
        window._run_task(
            "backup", "simulated-source", "simulated-destination", "test-password"
        )
        QTimer.singleShot(50, window.close)
        QTimer.singleShot(3000, app.quit)
        app.exec()
        # Models destruction of the window when run() returns at app shutdown.
        del window


if __name__ == "__main__":
    main()
