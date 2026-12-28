"""Page layouts; event handlers and application state live in MainWindow."""

from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QProgressBar,
    QVBoxLayout,
)

from yao import __version__ as YAO_VERSION

from .picker import SafeComboBox
from .widgets import ActivityChart, card


def note(layout, text):
    label = QLabel(text, objectName="muted")
    label.setWordWrap(True)
    layout.addWidget(label)
    return label


def build_pages(w):
    dashboard(w)
    backup(w)
    restore(w)
    history(w)
    settings(w)


def dashboard(w):
    layout = w.page(
        "Tổng quan",
        "Trung tâm giám sát mã hóa Argon2id · AES-256-GCM, phân vùng lưu trữ và nhật ký bảo mật.",
    )
    hero = QFrame(objectName="hero")
    hero_row = QHBoxLayout(hero)
    hero_row.setContentsMargins(26, 22, 26, 22)
    hero_row.setSpacing(24)
    hero_left = QVBoxLayout()
    hero_left.setSpacing(8)
    w.hero_badge = QLabel(
        "ARGON2ID · HKDF-SHA256 · AES-256-GCM · YAF V2", objectName="hero-pill"
    )
    hero_left.addWidget(w.hero_badge)
    hero_left.addWidget(QLabel("Trung tâm Điều khiển Yao", objectName="hero-title"))
    w.system_detail = QLabel()
    w.system_detail.setWordWrap(True)
    hero_left.addWidget(w.system_detail)
    hero_row.addLayout(hero_left, 1)

    hero_actions = QVBoxLayout()
    hero_actions.setSpacing(8)
    b1 = w.button("+ Tạo bản sao mới", lambda: w.navigate(1), busy=True)
    b2 = w.button("↺ Khôi phục dữ liệu", lambda: w.navigate(2), busy=True)
    w.device_inspector_button = w.button(
        "◈ Quét thiết bị · Ổ đĩa", w._open_device_inspector, busy=True
    )
    w.benchmark_button = w.button(
        "◈ Thống kê hiệu năng", w._open_benchmark_dialog, busy=True
    )
    for btn in (b1, b2, w.device_inspector_button, w.benchmark_button):
        btn.setMinimumWidth(220)
        hero_actions.addWidget(btn)
    hero_row.addLayout(hero_actions)
    layout.addWidget(hero)

    row = QHBoxLayout()
    row.setSpacing(12)
    w.metrics = []
    for title in (
        "Bản sao hoàn tất",
        "Dữ liệu đã sao lưu",
        "Khôi phục thành công",
        "Xác thực YAF",
    ):
        frame, inside = card(title)
        value = QLabel(
            "0" if title != "Xác thực YAF" else "Chưa có dữ liệu", objectName="metric"
        )
        w.metrics.append(value)
        inside.addWidget(value)
        row.addWidget(frame)
    layout.addLayout(row)

    telemetry_row = QHBoxLayout()
    telemetry_row.setSpacing(14)

    chart_frame, chart_inside = card("Hoạt động 7 ngày · tác vụ hoàn tất")
    w.chart = ActivityChart()
    chart_inside.addWidget(w.chart)
    chart_inside.addWidget(
        note(
            chart_inside,
            "YAF v2 · Chunk 1 MiB · Nonce tất định · SHA-256 Stream + Trailer 'T' AES-GCM",
        )
    )
    telemetry_row.addWidget(chart_frame, 7)

    disk_frame, disk_inside = card("Ổ đĩa & Quyền thiết bị")
    w.disk_layout = QVBoxLayout()
    w.disk_layout.setSpacing(8)
    disk_inside.addLayout(w.disk_layout)
    disk_inside.addStretch()
    telemetry_row.addWidget(disk_frame, 5)
    layout.addLayout(telemetry_row)

    audit_frame, audit_inside = card("Nhật ký bảo mật & Tác vụ gần nhất")
    w.recent_audit_layout = QVBoxLayout()
    w.recent_audit_layout.setSpacing(6)
    audit_inside.addLayout(w.recent_audit_layout)
    w.recent_label = note(audit_inside, "")
    w.recent_label.hide()
    layout.addWidget(audit_frame)
    layout.addStretch()


def backup(w):
    layout = w.page(
        "Sao lưu",
        "Chọn nhiều nguồn, quét phạm vi rồi tạo tệp bản sao Yao Archive Format (.yaf) độc lập.",
    )
    frame, inside = card("01 / Nguồn dữ liệu")
    row = QHBoxLayout()
    w.add_files_button = w.button("Thêm tệp", w._choose_source, busy=True)
    w.add_folder_button = w.button("Thêm thư mục", w._choose_folder, busy=True)
    row.addWidget(w.add_files_button)
    row.addWidget(w.add_folder_button)
    row.addWidget(w.button("Bỏ mục đã chọn", w._remove_sources, busy=True))
    w.clear_sources_button = w.button("Xóa tất cả", w._clear_sources, busy=True)
    row.addWidget(w.clear_sources_button)
    row.addStretch()
    inside.addLayout(row)
    drive_box = QFrame(objectName="soft-box")
    drive_box_layout = QVBoxLayout(drive_box)
    drive_box_layout.setContentsMargins(14, 12, 14, 12)
    drive_box_layout.setSpacing(8)
    drive_header = QHBoxLayout()
    drive_header.addWidget(
        QLabel("Chọn nhanh ổ đĩa (tích để thêm hoặc bỏ ổ khỏi danh sách quét)", objectName="muted")
    )
    drive_header.addStretch()
    drive_header.addWidget(w.button("◈ Quét thiết bị mới", w._scan_new_devices, busy=True))
    drive_header.addWidget(w.button("Làm mới ổ", w._refresh_drives, busy=True))
    drive_box_layout.addLayout(drive_header)
    w.drive_checks_layout = QVBoxLayout()
    w.drive_checks_layout.setSpacing(6)
    drive_box_layout.addLayout(w.drive_checks_layout)
    row = QHBoxLayout()
    w.drive_combo = SafeComboBox()
    w._busy_controls.append(w.drive_combo)
    row.addWidget(w.drive_combo, 1)
    w.browse_drive_button = w.button("Chọn thư mục từ ổ", w._browse_drive, busy=True)
    row.addWidget(w.browse_drive_button)
    w.browse_drive_files_button = w.button(
        "Chọn tệp từ ổ", w._browse_drive_files, busy=True
    )
    row.addWidget(w.browse_drive_files_button)
    row.addWidget(w.button("Thêm cả ổ", w._add_drive, busy=True))
    drive_box_layout.addLayout(row)
    inside.addWidget(drive_box)
    row = QHBoxLayout()
    w.source_edit = QLineEdit()
    w.source_edit.setPlaceholderText("Hoặc nhập đường dẫn thư mục / ổ đĩa…")
    w._busy_controls.append(w.source_edit)
    row.addWidget(w.source_edit, 1)
    row.addWidget(w.button("Thêm đường dẫn", w._add_typed_source, busy=True))
    inside.addLayout(row)
    w.source_list = QListWidget()
    w.source_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    w.source_list.setMinimumHeight(95)
    w.source_list.setMaximumHeight(160)
    inside.addWidget(w.source_list)
    w.scan_button = w.button(
        "Quét nguồn đã chọn", w._start_scan, primary=True, busy=True
    )
    inside.addWidget(w.scan_button)
    w.scan_summary = note(inside, "Chưa quét nguồn.")
    w.scan_table = w.table(["Tệp trong phạm vi", "Dung lượng"])
    w.scan_table.setMaximumHeight(180)
    w.scan_table.hide()
    inside.addWidget(w.scan_table)
    note(
        inside,
        "Xem trước tối đa 250 tệp; liên kết và tệp đặc biệt được bỏ qua.",
    )
    layout.addWidget(frame)
    frame, inside = card("02 / Nơi lưu và mật khẩu")
    w.archive_edit = w.path_row(
        inside, "Tệp bản sao YAF (.yaf)", "Chọn nơi lưu .yaf", w._choose_archive
    )
    w.archive_edit.setPlaceholderText(
        "Chọn nơi lưu hoặc nhập đường dẫn tệp .yaf (ví dụ: Ban-sao-2026.yaf)…"
    )
    w.password_edit = w.password("Mật khẩu bảo vệ bản sao (tối thiểu 12 ký tự)")
    w.password_edit.textChanged.connect(w._update_password_strength)
    w.confirm_password = w.password("Nhập lại mật khẩu")
    inside.addWidget(w.password_edit)
    strength_row = QHBoxLayout()
    strength_row.setContentsMargins(2, 0, 2, 0)
    strength_row.setSpacing(10)
    w.password_strength_bar = QProgressBar()
    w.password_strength_bar.setRange(0, 100)
    w.password_strength_bar.setValue(0)
    w.password_strength_bar.setTextVisible(False)
    w.password_strength_bar.setMaximumHeight(6)
    w.password_strength_label = QLabel("Độ mạnh: Chưa nhập (0/100)", objectName="muted")
    w.password_strength_label.setMinimumWidth(210)
    strength_row.addWidget(w.password_strength_bar, 1)
    strength_row.addWidget(w.password_strength_label)
    inside.addLayout(strength_row)
    inside.addWidget(w.confirm_password)
    note(
        inside,
        "Định dạng mặc định: Yao Archive Format (YAF v2, .yaf). Tạo một tệp duy nhất bảo vệ cả nội dung, tên tệp và Trailer 'T' (không cần metadata.json ngoài).",
    )
    w.backup_button = w.button("Tạo bản sao .yaf", w._start_backup, primary=True, busy=True)
    inside.addWidget(w.backup_button)
    layout.addWidget(frame)
    layout.addStretch()
    w._refresh_drives()


def restore(w):
    layout = w.page(
        "Khôi phục",
        "Chọn tệp .yaf / .yao (hoặc thư mục bản sao cũ), xem thông tin sơ bộ, xác minh toàn vẹn và khôi phục.",
    )
    frame, inside = card("01 / Bản sao cần khôi phục")
    archive_row = QHBoxLayout()
    w.restore_archive_edit = QLineEdit()
    w.restore_archive_edit.setPlaceholderText(
        "Đường dẫn tệp .yaf / .yao hoặc thư mục bản sao cũ (data.enc + metadata.json)…"
    )
    w._busy_controls.append(w.restore_archive_edit)
    archive_row.addWidget(w.restore_archive_edit, 1)
    archive_row.addWidget(
        w.button("Chọn tệp .yaf/.yao", w._choose_restore_archive, busy=True)
    )
    archive_row.addWidget(
        w.button("Chọn thư mục cũ", w._choose_restore_folder, busy=True)
    )
    inside.addLayout(archive_row)
    w.metadata_label = note(inside, "Chưa chọn bản sao.")
    preview_actions = QHBoxLayout()
    preview_actions.addWidget(
        w.button("Đọc thông tin sơ bộ (chưa xác thực)", w._show_metadata, busy=True)
    )
    w.verify_button = w.button("Kiểm tra toàn vẹn", w._start_verify, busy=True)
    preview_actions.addWidget(w.verify_button)
    preview_actions.addStretch()
    inside.addLayout(preview_actions)
    w.restore_password_edit = w.password("Mật khẩu của bản sao")
    inside.addWidget(w.restore_password_edit)
    w.allow_legacy_high_kdf_check = QCheckBox(
        "Cho phép tham số Argon2id di sản vượt ngưỡng mới (chỉ bật với tệp YAO1 cũ đáng tin cậy)"
    )
    w._busy_controls.append(w.allow_legacy_high_kdf_check)
    inside.addWidget(w.allow_legacy_high_kdf_check)
    layout.addWidget(frame)
    frame, inside = card("02 / Vị trí khôi phục")
    w.restore_destination_edit = w.path_row(
        inside, "Thư mục đích", "Chọn thư mục", w._choose_restore_destination
    )
    w.conflict_combo = SafeComboBox()
    w.conflict_combo.addItems(
        ["Dừng nếu có tệp trùng tên", "Ghi đè tệp trùng tên (cần xác nhận)"]
    )
    w._busy_controls.append(w.conflict_combo)
    inside.addWidget(w.conflict_combo)
    note(
        inside,
        "Nhiều nguồn được đặt dưới từng thư mục gốc riêng. Với một thư mục nguồn, nội dung được khôi phục trực tiếp vào đích sau khi xác thực xong trên staging.",
    )
    w.restore_button = w.button(
        "Khôi phục dữ liệu", w._start_restore, primary=True, busy=True
    )
    inside.addWidget(w.restore_button)
    layout.addWidget(frame)
    layout.addStretch()


def history(w):
    layout = w.page(
        "Lịch sử", "Kết quả các tác vụ trên máy này. Không lưu mật khẩu hoặc khóa."
    )
    row = QHBoxLayout()
    row.addWidget(w.button("Làm mới", w.refresh_history))
    row.addWidget(w.button("Xuất CSV", w._export_history))
    row.addStretch()
    layout.addLayout(row)
    w.history_table = w.table(
        ["Thời gian", "Tác vụ", "Kết quả", "Xác thực", "Số tệp", "Dung lượng", "Giây"]
    )
    hdr = w.history_table.horizontalHeader()
    for col in (0, 2, 4, 5, 6):
        hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
    for col in (1, 3):
        hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
    w.history_table.setMinimumHeight(240)
    w.history_table.itemSelectionChanged.connect(w._history_selection)
    layout.addWidget(w.history_table)
    w.history_detail = note(layout, "Chọn một dòng để xem chi tiết.")
    row = QHBoxLayout()
    w.history_open = w.button("Mở vị trí", w._open_history)
    w.history_restore = w.button("Dùng bản sao này", w._restore_history)
    row.addWidget(w.history_open)
    row.addWidget(w.history_restore)
    row.addStretch()
    layout.addLayout(row)
    layout.addStretch()


def settings(w):
    layout = w.page("Cài đặt", "Thiết lập đường dẫn mặc định và lưu trên máy của bạn.")
    frame, inside = card("Vị trí mặc định")
    w.default_backup = w.path_row(
        inside,
        "Thư mục lưu các bản sao",
        "Chọn",
        lambda: w._pick_setting(w.default_backup),
    )
    w.default_restore = w.path_row(
        inside,
        "Thư mục khôi phục mặc định",
        "Chọn",
        lambda: w._pick_setting(w.default_restore),
    )
    w.default_backup.setText(w.store.setting("backup_dir"))
    w.default_restore.setText(w.store.setting("restore_dir"))
    w.clear_passwords = QCheckBox("Xóa ô mật khẩu sau mỗi tác vụ")
    w.clear_passwords.setChecked(w.store.setting("clear_passwords", True))
    inside.addWidget(w.clear_passwords)
    inside.addWidget(
        QLabel("Google OAuth Client ID (tùy chọn đăng nhập Google)", objectName="muted")
    )
    w.google_client_id_edit = QLineEdit()
    w.google_client_id_edit.setPlaceholderText("Dán Desktop Client ID (*.apps.googleusercontent.com)…")
    w.google_client_id_edit.setText(w.store.setting("google_client_id"))
    inside.addWidget(w.google_client_id_edit)
    w.save_settings_button = w.button("Lưu cài đặt", w._save_settings, primary=True)
    inside.addWidget(w.save_settings_button)
    w.settings_status = note(inside, "")
    layout.addWidget(frame)
    frame, inside = card("Tài khoản & Quyền thiết bị")
    w.account_summary = note(inside, "")
    row = QHBoxLayout()
    w.change_password_button = w.button(
        "Đổi mật khẩu tài khoản", w._change_account_password
    )
    row.addWidget(w.change_password_button)
    w.revoke_permissions_button = w.button(
        "Thu hồi quyền đọc/ghi đã lưu", w._revoke_device_permissions
    )
    row.addWidget(w.revoke_permissions_button)
    row.addStretch()
    inside.addLayout(row)
    layout.addWidget(frame)
    frame, inside = card("Thông tin ứng dụng")
    note(
        inside,
        f"Yao {YAO_VERSION}\nĐịnh dạng mặc định: Yao Archive Format (YAF v2, .yaf)\nHỗ trợ đọc ngược: .yao, YAO1 và thư mục bản sao cũ (data.enc + metadata.json)\nDữ liệu ứng dụng: {w.store.directory}",
    )
    layout.addWidget(frame)
    layout.addStretch()
