# Hướng Dẫn Cài Đặt, Đóng Gói Phát Hành & Khôi Phục Độc Lập — Yao v0.2.0

---

## 1. Môi trường & Thư viện phụ thuộc

Phiên bản đã kiểm chứng trong `.venv` (Linux/WSL2, Python `3.12.3`):

- `PySide6==6.12.1`
- `cryptography==51.0.1`
- `argon2-cffi==25.1.0`

Ràng buộc phiên bản nguồn mở (`requirements.txt`):
`PySide6>=6.7,<7`, `cryptography==51.0.1`, `argon2-cffi>=23.1,<26`.

Chạy ứng dụng từ mã nguồn (Linux / WSL2):

```bash
.venv/bin/python app.py
```

Chạy CLI độc lập không phụ thuộc `PySide6`:

```bash
.venv/bin/python -m yao.cli --help
# Hoặc sau khi cài package (pip install .):
yao-cli --help
```

---

## 2. Đóng gói phát hành trên Windows (Reproducible Build)

### Trạng thái thực tế ở phiên kiểm chứng hiện tại
- Windows 11 Native đã được kiểm chứng bằng môi trường riêng `.venv-win` với `Python 3.13.11`, `PySide6==6.12.1`, `cryptography==51.0.1`, `argon2-cffi==25.1.0` và `PyInstaller==6.22.3`.
- `Yao.exe` và `yao-cli.exe` đã được build lại sau khi nâng `cryptography` lên `51.0.1`; smoke test E2E đạt. Bằng chứng nằm tại [`artifacts/validation/win_build_log.txt`](../artifacts/validation/win_build_log.txt) và [`artifacts/validation/win_artifact_smoke.txt`](../artifacts/validation/win_artifact_smoke.txt).
- Cấu hình PyInstaller chuẩn hóa nằm trong [`packaging/yao.spec`](../packaging/yao.spec), [`packaging/yao_cli.spec`](../packaging/yao_cli.spec) và [`packaging/build_windows.ps1`](../packaging/build_windows.ps1).

### Các bước build thực tế trên Windows 10/11

1. Clone hoặc chép mã nguồn vào thư mục Windows native (tránh build trực tiếp trên UNC path `\\wsl.localhost\...` để PyInstaller hoạt động ổn định).
2. Mở Windows PowerShell tại thư mục gốc dự án và chạy:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\packaging\build_windows.ps1
```

3. Sau khi script tự chạy `unittest` đạt 100%, kiểm tra kết quả:
   - GUI bundle: `dist\Yao\Yao.exe` (đi kèm font `ui\assets\fonts\JetBrainsMono-*.ttf` và `docs\YAF_FORMAT_SPEC.md`).
   - CLI bundle: `dist\yao-cli\yao-cli.exe` (tách hoàn toàn khỏi `PySide6`).
   - Danh sách băm kiểm tra toàn vẹn phát hành: `dist\SHA256SUMS.txt`.
4. Kiểm tra thủ công hậu-build theo danh sách [`docs/WINDOWS_NATIVE_CHECKLIST.md`](WINDOWS_NATIVE_CHECKLIST.md).

---

## 3. Quy trình Khôi Phục Khẩn Cấp Không Cần GUI (CLI & Reference Reader)

Nếu giao diện Desktop không khởi động được hoặc người dùng cần giải mã tệp `.yaf` trên máy chủ khác:

### Cách 1: Dùng `yao.cli`
```bash
# 1. Xem Header xem trước (chưa xác thực mật mã)
python -m yao.cli info path/to/backup.yaf

# 2. Xác thực toàn vẹn toàn bộ tệp (gồm HKDF, AES-GCM và Trailer 'T')
python -m yao.cli verify path/to/backup.yaf

# 3. Khôi phục an toàn vào thư mục mới
python -m yao.cli restore path/to/backup.yaf ./restored_output
```

### Cách 2: Dùng chương trình tham chiếu độc lập (không import `yao/` hay `ui/`)
Xem đặc tả mở tại [`docs/YAF_FORMAT_SPEC.md`](YAF_FORMAT_SPEC.md) và chạy trực tiếp [`docs/reference_yaf_reader.py`](reference_yaf_reader.py):

```bash
# Chỉ xác minh toàn vẹn không giải nén:
python docs/reference_yaf_reader.py path/to/backup.yaf

# Xác minh toàn gói và giải nén an toàn qua Staging:
python docs/reference_yaf_reader.py path/to/backup.yaf --extract ./verified_restore
```

> **Lưu ý an toàn:** Không lưu mật khẩu bản sao lưu trong lịch sử shell; `yao.cli` hỗ trợ nhập mật khẩu tương tác bằng `getpass` hoặc qua stdin bảo mật (`--password-stdin`).
