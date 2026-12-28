# 03. Cài đặt và chạy

## 1. Môi trường đã kiểm chứng

- **Hệ điều hành:** Linux WSL2 (`Ubuntu`, x86_64) — Python `3.12.3`.
- **Thư viện ứng dụng ([requirements.txt](../requirements.txt)):** `PySide6 6.12.1`, `cryptography 51.0.1`, `argon2-cffi 25.1.0`.
- **Công cụ kiểm tra cục bộ ([tools/requirements-hexstrike-local.txt](../tools/requirements-hexstrike-local.txt)):** `ruff 0.17.8`, `bandit 1.9.4`, `flask 3.0.3`, `python-docx`.

## 2. Chạy trên Linux / WSL2

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

- Giao diện sử dụng font `JetBrains Mono` đã đóng gói sẵn trong `ui/assets/fonts/`.
- Trên WSL2 cần bật WSLg (X11/Wayland display) để mở cửa sổ đồ họa; chế độ `QT_QPA_PLATFORM=offscreen` chỉ dùng cho kiểm thử tự động.

## 3. Chạy trên Windows từ mã nguồn

```powershell
py -3.12 -m venv .venv-win
.\.venv-win\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-win\Scripts\python.exe app.py
```

*(Lưu ý: Tạo môi trường ảo riêng trên Windows, không dùng chung `.venv` của Linux. Việc đóng gói `.exe` bằng PyInstaller chỉ thực hiện sau khi người dùng duyệt riêng.)*

## 4. Chạy bộ kiểm thử tự động (`unittest`)

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
```

- Bao gồm **65 ca kiểm thử** trong `tests/test_archive.py` (8), `tests/test_yaf_format.py` (11), `tests/test_restore_rollback.py` (12), `tests/test_security_controls.py` (12), `tests/test_auth_permissions.py` (18) và `tests/test_gui_yaf.py` (4), bao phủ các bộ test vector chuẩn quốc tế `NIST SP 800-38D`, `RFC 9106` và `RFC 5869` Phụ lục A.
- Hỗ trợ chạy CLI độc lập (không nạp `PySide6`): `.venv/bin/python -m yao.cli --help`, và kiểm chứng chéo bằng trình đọc tham chiếu độc lập: `.venv/bin/python docs/reference_yaf_reader.py <file.yaf> --extract <out_dir>`.

## 5. Chạy Benchmark đo hiệu năng (5 mức 1–250 MiB & 4 cấu trúc tệp)

```bash
.venv/bin/python benchmark.py --root /tmp/yao-bench-data --output-prefix /tmp/yao-bench-out --sizes 1 10 50 100 250 --repeats 3 --profile mixed --json-out reports/benchmark_results.json
```

- Tự động tạo tập dữ liệu thử nghiệm theo hồ sơ `--profile` (`mixed`, `single_large`, `many_small`, `deep_tree`), đo thời gian tổng, độ lệch chuẩn và phân rã từng công đoạn (`KDF`, `AES-GCM + I/O`, `Verify`, `Giải mã + Staging`, `Merge`, `Peak Py Heap`, `Overhead`), xác minh khớp 100% SHA-256 và ghi kết quả JSON/CSV.
- **Cảnh báo:** Luôn trỏ `--root` và `--output-prefix` tới thư mục thử nghiệm mới/trống, không trỏ vào thư mục chứa dữ liệu cá nhân.

## 6. Kiểm tra chất lượng mã, bảo mật tĩnh & đóng gói Windows

```bash
tools/hexstrike-ai/.venv/bin/ruff check .
tools/hexstrike-ai/.venv/bin/bandit -c pyproject.toml -r yao ui app.py benchmark.py docs/reference_yaf_reader.py packaging/cli_entry.py -ll -q
.venv/bin/python -c 'import sys, yao.archive, yao.cli, yao.folder_backup; assert "PySide6" not in sys.modules; print("CORE_DECOUPLED_OK")'
```

Để đóng gói bản chạy độc lập trên Windows 10/11 (`dist\Yao\Yao.exe` và `dist\yao-cli\yao-cli.exe`), xem hướng dẫn đầy đủ tại [docs/BUILD_AND_RECOVERY.md](../docs/BUILD_AND_RECOVERY.md) và chạy `.\packaging\build_windows.ps1`.

## 7. Xuất tài liệu Word (`.docx`)

```bash
# Xuất bộ hồ sơ đồ án tổng hợp từ document/01..08
.venv/bin/python scripts/build_document.py

# Xuất báo cáo giải thích thuật toán dành cho người mới
.venv/bin/python scripts/export_algorithm_report_docx.py
```

## 8. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân & Cách xử lý |
|---|---|
| Thiếu `argon2` hoặc `PySide6` | Chạy đúng Python trong `.venv/bin/python` sau khi cài `requirements.txt` |
| Báo khóa tài khoản tạm thời khi đăng nhập | Cơ chế `login_attempts` tạm khóa khi nhập sai quá 5 lần trong 300 giây; đợi hết thời gian chờ hoặc đăng nhập đúng sau khi hết hạn |
| Cảnh báo `FileExistsError` khi khôi phục | Thư mục đích có tệp trùng tên và đang chọn chế độ *Dừng nếu có tệp trùng tên* — đổi thư mục đích mới hoặc chọn chế độ ghi đè có xác nhận |
| Thiết bị USB hiển thị "Chưa mount WSL" | Bấm *Sao chép lệnh gắn WSL* trong hộp thoại *Quét thiết bị · Ổ đĩa* để mount ổ vào `/mnt/<ký-tự>` trên WSL2 |
