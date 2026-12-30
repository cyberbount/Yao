# Checklist Kiểm Thử Thủ Công Trên Windows Native

Tài liệu này liệt kê các kịch bản **chưa thể xác minh đầy đủ trong môi trường Linux/WSL2** và bắt buộc phải kiểm tra lại trên máy Windows bản địa trước khi tuyên bố tương thích Windows Native hoàn chỉnh.

> **Ghi chú hiện trạng môi trường kiểm chứng:** Bản Release Candidate v0.2.0 đã được build từ nguồn chuẩn `/home/cyberbount/PY_APP` và kiểm thử tự động + E2E cài đặt/gỡ cài đặt trên máy Windows 11 x64 bản địa (Python `3.13.11`, `PySide6==6.12.1`, `cryptography==51.0.1`, `argon2-cffi==25.1.0`, `PyInstaller==6.22.3`, Inno Setup `6.7.3`). Các hạng mục tương tác hệ điều hành trên **một máy Windows sạch độc lập / Windows Sandbox** (DPI 125–150%, nhấp đúp `.yaf` trong Explorer, cài All Users vào `Program Files`, gỡ trên tài khoản Windows khác) hiện ở trạng thái **NOT VERIFIED** và phải kiểm tra trước khi phát hành rộng rãi.

---

## 1. Hệ thống tệp & Đường dẫn Windows (NTFS)

- [ ] **Đường dẫn dài (> 260 ký tự / `\\?\` prefix):** Tạo cây thư mục sâu vượt `MAX_PATH` trên NTFS (khi chưa bật LongPathsEnabled và khi đã bật), sao lưu `.yaf` và khôi phục lại.
- [ ] **Tên thiết bị dành riêng Win32:** Thử khôi phục archive chứa tên `CON.txt`, `PRN`, `AUX`, `NUL`, `COM1`..`COM9`, `LPT1`..`LPT9` (kể cả khi tạo trên Linux để đánh bẫy Windows) và xác nhận `validate_destination_paths` chặn trước `_merge_staging`.
- [ ] **NTFS Alternate Data Streams (`:`):** Kiểm tra archive chứa `file.txt:hidden` bị từ chối trên đích Windows.
- [ ] **Khoảng trắng & dấu chấm cuối tên tệp (`foo. `, `bar.`):** Xác minh đích NTFS từ chối tạo tên tệp biến dạng thầm lặng.
- [ ] **Va chạm phân biệt hoa/thường (`Readme.md` vs `README.md`):** Xác nhận khôi phục archive tạo từ Linux (case-sensitive) xuống ổ NTFS Windows (case-insensitive) bị phát hiện trước commit, không ghi đè thầm lặng.
- [ ] **NTFS Junction & Directory Symlink (`mklink /J`, `mklink /D`):** Đặt junction trong thư mục đích và xác nhận `_is_reparse_or_symlink()` phát hiện và chặn ghi đè xuyên junction.
- [ ] **Unicode NFC/NFD & tên tiếng Việt có dấu / emoji:** Xác nhận hiển thị UTF-8, mở file bằng Explorer từ nút "Mở vị trí", xuất & mở file CSV bằng Microsoft Excel (UTF-8 BOM + chống Formula Injection).

## 2. Quyền truy cập, Khóa tệp & Ổ đĩa

- [ ] **Windows ACL trên `.yao/state.sqlite3`:** Kiểm tra quyền NTFS của thư mục hồ sơ (`%LOCALAPPDATA%\Yao`), lưu ý `os.chmod(0o600)` chỉ bảo vệ POSIX; xác minh user Windows khác không truy cập trái phép.
- [ ] **Tệp đang bị khóa bởi tiến trình khác (Excel/Word đang mở):** Thực hiện sao lưu có 1 tệp bị lock đọc và xác nhận trạng thái `partial_success` / cảnh báo rõ ràng (không làm hỏng toàn bộ `.yaf`).
- [ ] **Thao tác ổ USB / Removable (`FAT32` / `exFAT`):** Sao lưu tệp `.yaf` sang USB thật, rút USB giữa chừng khi đang ghi để kiểm tra tệp `.tmp` không biến thành bản sao hợp lệ.
- [ ] **Đổi tên tệp `.yaf` & Mở bằng `QFileDialog` Windows native:** Đổi `.yaf` sang `.bin`, chọn từ hộp thoại "Tất cả tệp" để xác nhận nhận diện theo magic `YAO2`.

## 3. Giao diện PySide6, Phông chữ, Chủ đề & Trình duyệt OAuth

- [ ] **Hiển thị DPI cao (125% / 150% scaling) & Dark/Light Mode:** Kiểm tra chữ JetBrains Mono không bị cắt trên màn hình Laptop/4K Windows 10/11.
- [ ] **Google OAuth Loopback trên Windows Firewall / Edge / Chrome:** Nhấn "Đăng nhập bằng tài khoản Google" (với Desktop OAuth Client ID thật), xác minh trình duyệt mặc định mở đúng `http://127.0.0.1:<port>/oauth/google/callback`, kiểm tra không bị Windows Defender Firewall chặn loopback bất thường và kiểm tra toàn bộ flow tới khi tạo user `(oauth_issuer, oauth_sub)`.
- [ ] **Đóng gói `.exe` bằng PyInstaller trên Windows:** Chạy `packaging/build_windows.ps1`, chạy file `dist\Yao\Yao.exe` trên máy sạch không cài Python để kiểm tra không thiếu DLL Qt6/VC++ Runtime hoặc font `branding`.
