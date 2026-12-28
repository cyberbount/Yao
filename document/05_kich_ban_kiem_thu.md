# 05. Kịch bản kiểm thử

Toàn bộ bộ kiểm thử tự động gồm **76 ca kiểm thử độc lập** chia thành 5 nhóm (`test_archive.py`, `test_functional.py`, `test_folder_backup.py`, `test_auth_permissions.py`, `test_ui.py`), chạy trong thư mục tạm biệt lập và tự dọn dẹp sau khi kết thúc.

## 1. Cách tái hiện kiểm thử

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
```

## 2. Nhóm A — Mật mã chuẩn quốc tế & Định dạng `YAO1` (`tests/test_archive.py` — 8 ca)

| Mã | Tên ca kiểm thử | Điều kiện & thao tác | Kết quả mong đợi |
|---|---|---|---|
| `ARC-01` | `test_nist_sp800_38d_aes_256_gcm_test_vectors` | Mã hóa & giải mã vector chuẩn **NIST SP 800-38D Test Case 15** (AAD rỗng) và **Test Case 16** (AAD 20 byte); sửa 1 byte AAD | Bản mã & Tag 16 byte khớp từng bit theo chuẩn NIST; sửa AAD ném `InvalidTag` |
| `ARC-02` | `test_rfc9106_argon2id_vector_and_cross_implementation` | Kiểm chứng **RFC 9106 §5.3** (`0d640df5...`) và đối chiếu chéo `yao.crypto.derive_key` (`argon2-cffi`) với `Argon2id` của OpenSSL/Rust (`cryptography`) | Hai cài đặt độc lập trả cùng khóa 256-bit byte-for-byte |
| `ARC-03` | `test_backup_and_restore_directory` | Sao lưu và khôi phục thư mục có tệp văn bản Unicode + tệp nhị phân qua nhiều chunk (`chunk_size=64 KiB`) | Phục hồi đúng 100% nội dung và cấu trúc thư mục |
| `ARC-04` | `test_wrong_password_is_rejected` | Tạo bản sao bằng `"right password"`, khôi phục bằng `"wrong password"` | Ném `AuthenticationError`, không tạo tệp tại thư mục đích |
| `ARC-05` | `test_modified_archive_is_rejected` | Lật 1 bit trong bản mã (`data[-2] ^= 0x01`) rồi khôi phục bằng đúng mật khẩu | Thẻ GCM phát hiện ngay và ném `AuthenticationError` |
| `ARC-06` | `test_empty_file_is_preserved` | Sao lưu và khôi phục tệp 0 byte | Khôi phục đủ tệp rỗng 0 byte |
| `ARC-07` | `test_trailing_data_after_end_marker_rejected` | Ghép thêm `b"extra"` sau dấu kết thúc `b"E"` của gói sao lưu | Ném `InvalidArchiveError` từ chối dữ liệu thừa |
| `ARC-08` | `test_password_strength_scoring_and_timings_breakdown` | Chấm điểm mật khẩu rỗng/yếu/rất mạnh và kiểm tra dictionary `timings` khi sao lưu/khôi phục | Phân loại đúng thang 0–100 và ghi nhận đủ `kdf_seconds`, `encrypt_io_seconds`, `merge_seconds` |

## 3. Nhóm B — Chức năng & An toàn Đường dẫn (`tests/test_functional.py` — 10 ca)

| Mã | Tên ca kiểm thử | Điều kiện & thao tác | Kết quả mong đợi |
|---|---|---|---|
| `FUN-01` | `test_multiple_chunks_preserve_bytes_and_progress` | Dữ liệu nhị phân > 256 KiB, `chunk_size=64 KiB`, theo dõi callback tiến độ | Tiến độ tăng đơn điệu đến đúng tổng byte, khớp byte 100% |
| `FUN-02` | `test_unicode_names_nested_empty_directory_and_empty_file` | Tên tệp/thư mục tiếng Việt có dấu, thư mục con rỗng, tệp rỗng | Khôi phục giữ nguyên tên Unicode và thư mục rỗng |
| `FUN-03` | `test_missing_source_rejected_without_archive` | Truyền đường dẫn nguồn không tồn tại | Ném `FileNotFoundError`, không tạo gói `.yao` |
| `FUN-04` | `test_missing_archive_rejected_without_destination` | Truyền gói `.yao` không tồn tại | Ném `FileNotFoundError`, không tạo thư mục đích |
| `FUN-05` | `test_backup_inside_source_rejected` | Đặt đường dẫn gói đích nằm bên trong thư mục nguồn | Ném `ValueError` ngăn đệ quy vô hạn |
| `FUN-06` | `test_empty_password_rejected_without_archive` | Truyền mật khẩu rỗng `""` | Ném `ValueError`, không tạo gói |
| `FUN-07` | `test_existing_file_is_preserved_on_conflict` | Thư mục đích đã có tệp trùng tên và `overwrite=False` | Ném `FileExistsError`, nội dung tệp cũ được giữ nguyên |
| `FUN-08` | `test_conflict_should_not_leave_partial_restore` | Đích có sẵn `z.txt`, gói khôi phục có `a.txt` và `z.txt` | Phát hiện xung đột trước khi merge, **không để lại `a.txt`** tại đích |
| `FUN-09` | `test_unsafe_relative_paths_rejected` | Kiểm tra `_safe_relative_path` với `../outside.txt`, `/absolute.txt`, `dir/../../outside.txt`, `dir\file.txt` | Mọi đường dẫn thoát đích đều ném `UnsafePathError` |
| `FUN-10` | `test_mixed_file_types_restore_byte_for_byte` | Sao lưu hỗn hợp `.txt`, `.csv`, `.bin`, `.png`, `.docx` (`de_tai_01_10.docx`) | Toàn bộ 5 tệp khôi phục khớp byte-for-byte |

## 4. Nhóm C — Thư mục Bản sao, Quét nguồn & Lưu trữ SQLite (`tests/test_folder_backup.py` — 13 ca)

- `FLD-01..06`: `test_folder_roundtrip_and_metadata`, `test_multiple_sources_same_basename`, `test_existing_backup_folder_not_overwritten`, `test_cancel_during_backup_removes_only_temporary_output`, `test_missing_metadata_rejected`, `test_restore_cannot_target_backup_folder`.
- `FLD-07..10`: `test_scan_counts_every_file_but_limits_preview_only`, `test_overlapping_sources_not_duplicated`, `test_scan_cancelled`, `test_scan_skips_unreadable_subdirectory`.
- `FLD-11..13`: `test_settings_and_history_persist`, `test_legacy_history_schema_migrates_cleanly`, `test_normalize_user_path_maps_windows_drive_on_wsl`.

## 5. Nhóm D — Tài khoản, Chống Brute-force, OAuth PKCE & Quyền thiết bị (`tests/test_auth_permissions.py` — 10 ca)

- `AUTH-01`: `test_register_authenticate_and_change_password` — băm Argon2id, xác minh hằng số, đổi mật khẩu làm mất hiệu lực mật khẩu cũ.
- `AUTH-02`: `test_login_rate_limiting_and_reset_on_success` — nhập sai 5 lần liên tiếp bị khóa tạm theo `source_key`, đặt lại sau khi hết hạn hoặc đăng nhập thành công.
- `AUTH-03`: `test_local_auth_server_register_and_single_use_callback` — từ chối sai CSRF `state` (`HTTP 403`), mã callback dùng một lần (`replay` trả `HTTP 400`).
- `AUTH-04`: `test_google_oauth_pkce_url_and_callback_flow` — tạo URL PKCE `S256` hợp lệ và ánh xạ email xác thực sang người dùng cục bộ.
- `AUTH-05..10`: Kiểm tra phát hiện trình duyệt, định danh thiết bị SHA-256, `preflight_permissions` đọc/ghi, ghi nhớ/thu hồi quyền thiết bị và phân loại thiết bị `USB`/`NVMe SSD`/`SSD`/`HDD`.

## 6. Nhóm E — Giao diện Desktop PySide6 & Xuất CSV (`tests/test_ui.py` — 35 ca)

- Kiểm tra luồng tác vụ qua `TaskWorker` (`QThread`) giữ vòng lặp sự kiện mượt (`test_backup_restore_through_ui_keeps_event_loop_responsive`), đóng cửa sổ khi đang chạy tác vụ thoát sạch không lỗi `QThread` (`test_close_during_task_exits_cleanly`).
- Kiểm tra lịch sử & xuất CSV (`test_history_export_writes_csv`, `test_history_export_neutralizes_csv_formula_injection` chặn `=`, `+`, `-`, `@`).
- Kiểm tra thước đo độ mạnh mật khẩu (`test_password_strength_meter_updates_live`) và hộp thoại thống kê hiệu năng (`test_benchmark_dialog_runs_and_displays_breakdown`).
- Kiểm tra Splash screen, Light/Dark theme, font JetBrains Mono, `AuthDialog` chạy nền, `PermissionDialog`, `DeviceInspectorDialog`, `PathPickerDialog`, `SafeComboBox`.
