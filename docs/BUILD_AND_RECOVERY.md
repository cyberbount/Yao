# Hướng Dẫn Cài Đặt, Đóng Gói Phát Hành & Khôi Phục Độc Lập — Yao v0.2.0

---

## 1. Phân tách phụ thuộc & Mức độ tái lập (Reproducibility)

- **Runtime dependencies (`requirements.txt`):** `PySide6>=6.7,<7`, `cryptography==51.0.1`, `argon2-cffi>=23.1,<26`.
- **Locked build dependencies (`requirements-build.lock`):** khóa chính xác 18 gói trực tiếp và bắc cầu cho Windows x64 / Python `3.13.11` (`PySide6==6.12.1`, `shiboken6==6.12.1`, `cryptography==51.0.1`, `cffi==2.1.1`, `pycparser==3.12`, `argon2-cffi==25.1.0`, `argon2-cffi-bindings==26.2.0`, `pyinstaller==6.22.3`, `pyinstaller-hooks-contrib==2026.11`, `pefile==2024.8.26`, ...), được cài với `--no-deps` trong `packaging/build_windows.ps1`.
- **Test dependencies:** dùng thư viện chuẩn `unittest` của Python (không cần cài thêm framework test ngoài); công cụ kiểm tra tĩnh nội bộ (`ruff`, `bandit`) tách riêng trong môi trường dev.
- **Mức độ tái lập trung thực:** **Reproducible theo frozen environment** (khóa chính xác phiên bản gói + ghi nhận phiên bản Python/Inno Setup/commit/source tree SHA-256 trong `release/release_provenance.json`; chưa dùng `pip --require-hashes`).

---

## 2. Đóng gói phát hành trên Windows 10/11 x64

Từ gốc kho nguồn chuẩn `/home/cyberbount/PY_APP` (Source of Truth):

```powershell
# Cài Inno Setup 6 (1 lần)
winget install --id JRSoftware.InnoSetup -e --accept-package-agreements --accept-source-agreements

# Build trọn bộ từ PY_APP (tự staging sạch chỉ phần lõi ra NTFS)
Set-ExecutionPolicy -Scope Process Bypass
.\packaging\build_windows.ps1
```

Sản phẩm đầu ra trong `release/` và `dist/`:
1. `release\Yao-0.2.0-Setup-x64.exe` — bộ cài chuẩn Inno Setup 6 (per-user mặc định, tùy chọn All Users, tùy chọn `add_cli_path` **mặc định không chọn**, giữ nguyên `%LOCALAPPDATA%\Yao\state.sqlite3` khi gỡ).
2. `release\Yao-0.2.0-Portable-x64.zip` — gói chạy trực tiếp (`Yao.exe` + `cli\yao-cli.exe` tách riêng).
3. `dist\Yao\Yao.exe` & `dist\yao-cli\yao-cli.exe` — đã kiểm chứng đóng bảng import PE (`packaging/check_pe_closure.py`, `0` missing hard/delay imports, `0` tệp/import Qt trong CLI).
4. `release\SHA256SUMS.txt`, `release\release_provenance.json`, `release\requirements-frozen-win313.txt`.

> **Lưu ý bảo mật phát hành:** Bộ cài chưa có chữ ký số Authenticode nên Windows SmartScreen có thể cảnh báo trên máy mới; mã băm SHA-256 dùng để xác minh toàn vẹn tệp và **không** thay thế chữ ký số.

---

## 3. Quy trình Khôi Phục Khẩn Cấp Không Cần GUI (CLI & Reference Reader)

### Cách 1: Dùng `yao-cli` (độc lập PySide6)
```bash
python -m yao.cli info path/to/backup.yaf
python -m yao.cli verify path/to/backup.yaf
python -m yao.cli restore path/to/backup.yaf ./restored_output
```

### Cách 2: Dùng chương trình tham chiếu độc lập (`docs/reference_yaf_reader.py`)
Không import `yao/` hay `ui/`, chỉ dùng Python chuẩn + `cryptography` + `argon2-cffi`:
```bash
python docs/reference_yaf_reader.py path/to/backup.yaf
python docs/reference_yaf_reader.py path/to/backup.yaf --extract ./verified_restore
```
