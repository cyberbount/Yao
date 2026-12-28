# Yao (v0.2.0)

Yao là hệ thống sao lưu và khôi phục dữ liệu có mã hóa (Đề tài 2 — *Mật mã học và Chứng thực điện tử*, `CLO4` chính, `CLO7` bổ trợ), xây dựng trên Python và PySide6 với lõi mật mã độc lập giao diện.

## Kiến trúc & Định dạng Yao Archive Format (YAF v2)

- **Định dạng mặc định:** Tệp đơn `.yaf` (magic `b"YAO2"`, đặc tả mở tại `docs/YAF_FORMAT_SPEC.md`).
- **Primitive mật mã chuẩn hóa:** `Argon2id` (`t=3`, `m=64 MiB`, `p=2`, `salt` 16B), `HKDF-SHA256` tách khóa `enc_key` / `manifest_key` theo `SHA-256(header_bytes)`, `AES-256-GCM` luồng 1 MiB/chunk với nonce tất định (`Y2RC`/`Y2TR`) và AAD 45 byte, cùng `stream_sha256` niêm phong trong Authenticated Trailer `'T'`.
- **An toàn khôi phục:** Giải mã và xác minh toàn gói trên thư mục đệm Staging biệt lập (`0o700` POSIX) trước khi hợp nhất, chặn Path Traversal / symlink / NTFS junction / tên Win32 / ADS / va chạm hoa thường, hỗ trợ *best-effort rollback*.
- **Tương thích ngược không phá hủy:** Đọc và xác minh bản sao `YAO1` (nhãn `legacy_unverified`) và thư mục cũ `{data.enc, metadata.json}` (đối chiếu chéo B2).

## Cài đặt & Vận hành

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
# Hoặc cài package (đi kèm font JetBrains Mono và lệnh yao / yao-cli):
.venv/bin/python -m pip install .
```

Chạy giao diện Desktop hoặc CLI độc lập (không cần `PySide6` cho lõi `yao/`):

```bash
.venv/bin/python app.py
.venv/bin/python -m yao.cli --help
```

Khôi phục độc lập bằng trình đọc tham chiếu (không import `yao/` hoặc `ui/`):

```bash
.venv/bin/python docs/reference_yaf_reader.py backup.yaf --extract ./restored
```

Chạy bộ kiểm thử tự động (`64` ca trên 6 mô-đun):

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
```

## Đóng gói Windows 11 Native

Chạy trên Windows PowerShell từ thư mục gốc dự án (xem chi tiết tại `docs/BUILD_AND_RECOVERY.md`):

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\packaging\build_windows.ps1
```
