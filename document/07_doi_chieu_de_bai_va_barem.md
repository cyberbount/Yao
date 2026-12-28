# 07. Đối chiếu đề bài và barem (Truy vết 1-1)

Tài liệu đối chiếu trực tiếp với **Đề tài 2** ([bản 01–10](nguon/de_tai_01_10.docx)) / **Đề tài 17** ([bản 16–25](nguon/de_tai_16_25.docx)) và **30 tiêu chí đánh giá của 3 lần kiểm tra**. Các cột cuối chỉ rõ đúng tệp mã nguồn, hàm xử lý và ca kiểm thử tương ứng để thuận tiện tra cứu khi chấm bài. Điểm chính thức do giảng viên đánh giá.

## 1. Đối chiếu 8 yêu cầu của Đề tài 2 / 17

| STT | Yêu cầu đề bài | Thành phần thực thi trong Yao | Ca kiểm thử chứng minh |
|---|---|---|---|
| 1 | Giao diện chọn tệp/thư mục nguồn và vị trí lưu | `ui/pages.py`, `ui/picker.py` (`PathPickerDialog`), `ui/main_window.py` | `test_choose_folder_directly`, `test_selected_file_populates_source`, `test_path_picker_dialog_selects_dir_files_and_save` |
| 2 | Sao lưu nhiều loại tệp, giữ cấu trúc thư mục | `yao/sources.py` (`iter_sources`), `yao/archive.py` (`create_backup`) | `test_mixed_file_types_restore_byte_for_byte`, `test_unicode_names_nested_empty_directory_and_empty_file` |
| 3 | Đặt mật khẩu bảo vệ bản sao | `ui/pages.py` (`password_edit`, thanh đo độ mạnh 0–100, `confirm_password`) | `test_empty_password_rejected_without_archive`, `test_password_confirmation_prevents_task`, `test_password_strength_meter_updates_live` |
| 4 | Dẫn xuất khóa (KDF) & mã hóa AES-GCM | `yao/crypto.py` (`derive_key` Argon2id, `encrypt_chunk`/`decrypt_chunk` AES-256-GCM) | `test_nist_sp800_38d_aes_256_gcm_test_vectors`, `test_rfc9106_argon2id_vector_and_cross_implementation` |
| 5 | Lưu bản sao cùng metadata giải mã | `yao/archive.py` (`header_obj` + AAD trong `data.enc`), `yao/folder_backup.py` (`metadata.json`) | `test_folder_roundtrip_and_metadata`, `test_missing_metadata_rejected` |
| 6 | Khôi phục đúng nội dung & cấu trúc | `yao/archive.py` (`restore_backup`, `_merge_staging`), `yao/folder_backup.py` (`restore_folder_backup`) | `test_backup_and_restore_directory`, `test_multiple_chunks_preserve_bytes_and_progress` |
| 7 | Xử lý mật khẩu sai, thiếu tệp, bản sao sửa/hỏng | `yao/errors.py`, `yao/archive.py` (kiểm tra GCM tag, `b"E"`, `expected_sizes`, `_safe_relative_path`) | `test_wrong_password_is_rejected`, `test_modified_archive_is_rejected`, `test_trailing_data_after_end_marker_rejected`, `test_conflict_should_not_leave_partial_restore` |
| 8 | Thống kê thời gian ở ≥ 3 mức dung lượng | `benchmark.py` (`1, 10, 50, 100 MiB`), `ui/dialogs.py` (`BenchmarkDialog`) | `test_benchmark_dialog_runs_and_displays_breakdown` + `reports/benchmark_results.json` |

## 2. Truy vết 10 tiêu chí Lần 1 — Phân tích, thiết kế và nền tảng

| STT | Tiêu chí | Minh chứng trong hồ sơ & mã nguồn |
|---|---|---|
| 1 | Xác định mục tiêu dự án | [01 — Yêu cầu và phạm vi](01_yeu_cau_va_pham_vi.md) §1 |
| 2 | Phân tích yêu cầu chức năng | [01 — Yêu cầu và phạm vi](01_yeu_cau_va_pham_vi.md) §2–3 (FR-01..FR-08) |
| 3 | Phân tích yêu cầu bảo mật | [02 — Báo cáo kỹ thuật](02_bao_cao_ky_thuat.md) §6 (Ma trận mối đe dọa & Ranh giới bảo vệ) |
| 4 | Lựa chọn thuật toán mật mã | [02 — Báo cáo kỹ thuật](02_bao_cao_ky_thuat.md) §2–3 (so sánh chế độ AES, lý do Argon2id + ánh xạ giáo trình) |
| 5 | Thiết kế kiến trúc hệ thống | [02 — Báo cáo kỹ thuật](02_bao_cao_ky_thuat.md) §1 (Kiến trúc 3 tầng `ui/` – `yao/` – Lưu trữ) |
| 6 | Thiết kế quy trình xử lý dữ liệu | [02 — Báo cáo kỹ thuật](02_bao_cao_ky_thuat.md) §4 (Use Case, Activity, Sequence) |
| 7 | Thiết kế lưu trữ dữ liệu | [02 — Báo cáo kỹ thuật](02_bao_cao_ky_thuat.md) §4.4 & §5 (cấu trúc `YAO1` + Từ điển dữ liệu 5 bảng SQLite) |
| 8 | Xây dựng giao diện ban đầu | `ui/main_window.py`, `ui/pages.py`, ảnh chụp trong `document/minh_chung/` |
| 9 | Xây dựng và chạy nền tảng ứng dụng | `app.py`, `requirements.txt`, hướng dẫn tại [03 — Cài đặt và chạy](03_cai_dat_va_chay.md) |
| 10 | Báo cáo tiến độ và giải thích thiết kế | [08 — Tiến độ và nghiệm thu](08_tien_do_va_nghiem_thu.md) |

## 3. Truy vết 10 tiêu chí Lần 2 — Triển khai mật mã và chức năng cốt lõi

| STT | Tiêu chí | Minh chứng mã nguồn & kiểm thử có thể chạy lại |
|---|---|---|
| 1 | Hoàn thiện chức năng đầu vào | `yao/sources.py` (`normalize_sources`, `scan_sources`), `ui/pages.py`, `test_overlapping_sources_not_duplicated` |
| 2 | Tích hợp thư viện mật mã | `yao/crypto.py` (`argon2-cffi`, `cryptography` `AESGCM`), `requirements.txt` |
| 3 | Triển khai chức năng mật mã chính | `yao/archive.py` (`create_backup`, `_write_record`), `test_nist_sp800_38d_aes_256_gcm_test_vectors` |
| 4 | Triển khai chức năng xác minh / khôi phục | `yao/archive.py` (`restore_backup`, `_merge_staging`), `test_rfc9106_argon2id_vector_and_cross_implementation` |
| 5 | Quản lý khóa và tham số bảo mật | `new_salt()`, `os.urandom(12)`, `KdfParams.from_dict`, `finally: del key`, không ghi mật khẩu vào log/`metadata.json` |
| 6 | Tích hợp mật mã vào quy trình nghiệp vụ | `TaskWorker` trong `ui/main_window.py` gọi `create_folder_backup`/`restore_folder_backup`, `test_backup_restore_through_ui_keeps_event_loop_responsive` |
| 7 | Xử lý đầu vào không hợp lệ | `test_empty_password_rejected_without_archive`, `test_missing_source_rejected_without_archive`, `test_backup_inside_source_rejected` |
| 8 | Phát hiện xác minh thất bại | `test_wrong_password_is_rejected`, `test_modified_archive_is_rejected`, `test_trailing_data_after_end_marker_rejected`, `test_unsafe_relative_paths_rejected` |
| 9 | Kiểm thử chức năng mật mã (≥ 3 ca) | Đạt **76 ca** trên toàn bộ hệ thống (trong đó > 25 ca mật mã/an toàn chuyên sâu) |
| 10 | Trình diễn tiến độ và giải thích mã nguồn | [08 — Tiến độ và nghiệm thu](08_tien_do_va_nghiem_thu.md) Phụ lục A & B |

## 4. Truy vết 10 tiêu chí Lần 3 — Hoàn thiện, kiểm thử và bảo vệ

| STT | Tiêu chí | Minh chứng hoàn thiện |
|---|---|---|
| 1 | Hoàn thiện chức năng ứng dụng | Đầy đủ 5 trang (`Tổng quan`, `Sao lưu`, `Khôi phục`, `Lịch sử`, `Cài đặt`) + `AuthDialog` + `DeviceInspectorDialog` + `BenchmarkDialog` |
| 2 | Hoàn thiện giao diện và khả năng sử dụng | PySide6 Light/Dark, Splash screen, `JetBrains Mono`, thanh đo độ mạnh mật khẩu `0–100`, `SafeComboBox`, `PathPickerDialog`, `test_ui.py` (35 ca) |
| 3 | Đảm bảo tính đúng đắn thuật toán mật mã | `test_nist_sp800_38d_aes_256_gcm_test_vectors` + `test_rfc9106_argon2id_vector_and_cross_implementation` + khớp byte 100% ở 4 mức benchmark |
| 4 | Đảm bảo an toàn quản lý khóa và dữ liệu | `del key`, giới hạn `KdfParams`, khóa đăng nhập sai (`login_attempts`), chống CSV Formula Injection, SQLite tham số hóa `?` |
| 5 | Kiểm thử chức năng thông thường | `test_folder_roundtrip_and_metadata`, `test_mixed_file_types_restore_byte_for_byte`, `test_history_export_writes_csv` |
| 6 | Kiểm thử tình huống mất an toàn (≥ 3 ca) | Sai mật khẩu, lật bit bản mã, ghép byte thừa, Path Traversal, xung đột khôi phục không hỏng đích, brute-force `login_attempts`, CSV Formula Injection |
| 7 | Phân tích kết quả và giới hạn an toàn | [02 — Báo cáo kỹ thuật](02_bao_cao_ky_thuat.md) §6.2 & [06 — Báo cáo kiểm thử](06_bao_cao_kiem_thu.md) §3 |
| 8 | Hoàn thiện mã nguồn & hướng dẫn triển khai | Cấu trúc module rõ ràng, `ruff` 0 lỗi, `bandit` 0 cảnh báo, hướng dẫn [03 — Cài đặt và chạy](03_cai_dat_va_chay.md) |
| 9 | Hoàn thiện báo cáo dự án | Bộ tài liệu `document/01`–`08`, `reports/giai_thich_thuat_toan.md`, xuất `.docx` qua `scripts/build_document.py` |
| 10 | Trình diễn và trả lời phản biện | Kịch bản demo 4 bước và 7 câu hỏi phản biện mẫu trong [08 — Tiến độ và nghiệm thu](08_tien_do_va_nghiem_thu.md) |
