# Báo cáo Hệ thống & Đánh giá Tính khả thi Thuật toán — Yao

**Ngày lập báo cáo:** 2026-12-23  
**Môi trường kiểm tra:** Linux WSL2 (`Ubuntu-E`, Python 3.12.3, PySide6, `cryptography`, `argon2-cffi`)  
**Trạng thái kiểm thử tự động:** `55/55` test đạt (`unittest`, `QT_QPA_PLATFORM=offscreen`), `ruff` đạt chuẩn (`E4,E7,E9,F,I,UP,BLE`), `bandit` không phát hiện lỗ hổng trong các module lõi/UI mới.

---

## 1. Kiến trúc tổng thể hệ thống

| Lớp | Thành phần chính | Vai trò |
| :--- | :--- | :--- |
| **Lõi mật mã** | `yao/crypto.py` | Dẫn xuất khóa Argon2id (`KdfParams`, `derive_key`) và mã hóa/xác thực từng chunk AES-256-GCM (`encrypt_chunk`, `decrypt_chunk`). |
| **Định dạng lưu trữ** | `yao/archive.py`, `yao/folder_backup.py` | Đóng gói luồng bản sao `data.enc` (magic `YAO1`, header JSON, chunk AAD, end marker `b"E"`) cùng `metadata.json`; ghi tạm và đổi tên nguyên tử; khôi phục qua thư mục staging an toàn. |
| **Quét nguồn dữ liệu** | `yao/sources.py` | Chuẩn hóa đường dẫn đa nền tảng (ánh xạ ổ Windows trên WSL), loại trùng nguồn lồng nhau, bỏ qua symlink/tệp đặc biệt và bỏ qua có ghi nhận thư mục con hệ thống lỗi quyền đọc (`PermissionError`). |
| **Tài khoản & Chrome Auth** | `yao/auth.py`, `yao/state.py` | Tài khoản cục bộ lưu muối + hash Argon2id trong SQLite (`users`), xác thực constant-time (`hmac.compare_digest`), server callback cục bộ `127.0.0.1` (`LocalAuthServer`) có CSRF `state` và `code` dùng một lần. |
| **Phê duyệt quyền thiết bị** | `yao/permissions.py` | Kiểm tra thực tế quyền đọc/ghi của hệ điều hành (`preflight_permissions`) và lưu danh sách quyền đã phê duyệt theo tài khoản + thiết bị (`device_permissions`). |
| **Giao diện Desktop** | `ui/main_window.py`, `ui/pages.py`, `ui/dialogs.py`, `ui/picker.py`, `ui/widgets.py` | Giao diện PySide6 chạy worker nền (`QThread`), hộp chọn tệp/thư mục nhẹ `PathPickerDialog` (`os.scandir`) và `SafeComboBox` chống treo trên WSLg Wayland. |

---

## 2. Đánh giá tính khả thi & độ đúng đắn thuật toán

### 2.1. Dẫn xuất khóa (Argon2id — `yao/crypto.py`)
- **Tham số mặc định (`KdfParams`):** `time_cost=3`, `memory_cost_kib=65536` (64 MiB), `parallelism=2`, `hash_length=32` (256-bit), salt ngẫu nhiên 16 byte (`os.urandom(16)`).
- **Ràng buộc an toàn:** `KdfParams.from_dict` giới hạn tham số đọc từ header (`1 <= time_cost <= 20`, `8 MiB <= memory <= 1 GiB`, `1 <= parallelism <= 16`, `hash_length == 32`), tránh tấn công DoS cạn RAM khi mở file `.yao` lạ.
- **Tính khả thi:** **Đạt chuẩn thực tế (OWASP Argon2id)**. Không tự động hạ cấp về thuật toán yếu hơn nếu thiếu `argon2-cffi` (báo `DependencyError`).
- **Điểm cần cải thiện:** Hiện tại ở màn hình đăng nhập/đăng ký trực tiếp (`ui/dialogs.py`), `derive_key` (64 MiB) chạy đồng bộ trên luồng UI chính nên gây khựng nhẹ (~0.13–0.15 giây/lần). Cần chuyển sang chạy trên worker thread nền kèm trạng thái đang xác thực.

### 2.2. Mã hóa xác thực luồng dữ liệu (AES-256-GCM — `yao/archive.py`)
- **Cơ chế chunk & AAD:** Dữ liệu được chia từng khối mặc định `1 MiB` (cho phép `64 KiB` – `16 MiB`). Mỗi record dùng nonce 12 byte (`os.urandom(12)`), mã hóa bằng AES-256-GCM với `AAD = header + "\n" + kind | relative_path | total_size | chunk_index | plaintext_length`.
- **Tính toàn vẹn & chống tấn công:**
  - Sửa header, đổi tên/đường dẫn file, hoán đổi thứ tự chunk (`index`), cắt cụt chunk hoặc sửa 1 bit ciphertext đều làm tag GCM (16 byte) thất bại ngay (`AuthenticationError`).
  - Khi khôi phục (`restore_backup`), toàn bộ đường dẫn được kiểm tra qua `_safe_relative_path` (chặn `..`, `/`, `\`) và `_merge_staging` kiểm tra xung đột tên + symlink tổ tiên trước khi ghi ra đích.
  - Tạo bản sao dùng file tạm + `flush()` + `os.fsync()` + `os.link`/`os.replace` nên hủy giữa chừng không làm hỏng dữ liệu đích.
- **Các điểm kỹ thuật phát hiện cần tối ưu (không làm sai lệch bảo mật hiện tại nhưng nâng cao độ bền):**
  1. **Giới hạn va chạm Nonce ngẫu nhiên 96-bit:** Với `os.urandom(12)` theo chuẩn NIST SP 800-38D, xác suất va chạm an toàn trong giới hạn $\le 2^{32}$ chunk (~4 PiB với chunk 1 MiB). Để loại bỏ hoàn toàn rủi ro va chạm ở quy mô cực lớn, có thể chuyển sang nonce xác định 96-bit gồm `4 byte prefix ngẫu nhiên theo phiên + 8 byte bộ đếm chunk tăng dần`.
  2. **Kiểm tra dữ liệu thừa sau end-marker `b"E"`:** Trong `restore_backup` (`yao/archive.py:301`), vòng đọc dừng ngay khi gặp `b"E"` mà chưa kiểm tra xem phía sau `b"E"` có byte rác bị chèn thêm hay không. Nên kiểm tra `handle.read(1) == b""` sau khi gặp `b"E"`.
  3. **Mở/đóng file lặp lại mỗi chunk khi khôi phục:** Ở `yao/archive.py:355`, mỗi chunk 1 MiB mở lại `destination_path.open("ab")` một lần. Giữ descriptor mở theo file đang ghi (đóng khi chuyển sang file kế tiếp) sẽ giảm số lần syscall đáng kể với tệp lớn nhiều GiB.
  4. **Thống kê mục bỏ qua khi sao lưu:** `create_backup` gọi `iter_sources(sources, cancelled)` chưa truyền callback `skipped` nên người dùng chưa thấy số thư mục hệ thống bị bỏ qua (ví dụ `System Volume Information`) trong thống kê sau sao lưu.

### 2.3. Hiệu năng đo thực tế (`benchmark.py`)
Kết quả đo trực tiếp trên môi trường Linux WSL2 (đọc/ghi bộ dữ liệu nhị phân 1 MiB, 10 MiB, 100 MiB và xác minh khớp byte-for-byte sau khôi phục):

| Kích thước | Thời gian Sao lưu | Thời gian Khôi phục | Khớp dữ liệu |
| :--- | :--- | :--- | :--- |
| **1 MiB** | `0.1539 s` | `0.1307 s` | `true` |
| **10 MiB** | `0.1558 s` | `0.1635 s` | `true` |
| **100 MiB** | `0.3227 s` | `0.4225 s` | `true` |

*Nhận xét:* Chi phí cố định ~0.13–0.15s ở mức 1 MiB chủ yếu đến từ Argon2id KDF (64 MiB). Ở mức 100 MiB, thông lượng thực tế đạt khoảng **~310 MiB/s** khi sao lưu và **~237 MiB/s** khi khôi phục (tính cả KDF + giải mã + ghi staging + merge đích), hoàn toàn khả thi cho sao lưu dữ liệu cá nhân từ vài GB đến hàng chục GB.

### 2.4. Xác thực cục bộ, Chrome Callback & Quyền thiết bị (`yao/auth.py`, `yao/permissions.py`)
- **Bảo mật tài khoản:** Mật khẩu tài khoản được băm bằng Argon2id + salt riêng 16 byte, so sánh constant-time bằng `hmac.compare_digest`. Không lưu mật khẩu thô ở bất kỳ bảng nào trong `state.sqlite3`.
- **An toàn phiên trình duyệt:** `LocalAuthServer` chỉ bind `127.0.0.1:0`, yêu cầu mã `state` chống CSRF và mã `code` dùng một lần trên `/callback`, render HTML có `html.escape` và `Cache-Control: no-store`.
- **Nguyên nhân gây cảm giác giật/lỗi UX ở luồng đăng nhập hiện tại:**
  1. `AuthDialog` hiển thị cùng lúc cả khung mở Chrome lẫn 2 tab đăng nhập/đăng ký làm luồng thao tác dài và rối.
  2. `_httpd.shutdown()` mặc định có `poll_interval=0.5s` chạy trên luồng UI chính khi đóng hộp thoại, cộng với `derive_key` chạy trên luồng UI chính gây khựng.
  3. Cần tối giản thành 1 luồng xác thực mượt: **Màn hình Splash Logo** → **Thẻ Đăng nhập / Tạo tài khoản gọn (ưu tiên mở Chrome có trạng thái tiến trình thực hoặc chuyển tab nội bộ chạy `QThread`)**.

---

## 3. Đề xuất lộ trình nâng cấp UI/UX (Chờ phê duyệt qua Mockup)

1. **Định danh & Bộ ký hiệu thương hiệu mới:** Gợi ý 4 mẫu tên/ký hiệu (Vector SVG sắc nét) để chọn trước khi áp dụng cho Splash, Sidebar và tiêu đề cửa sổ.
2. **Màn hình Khởi động (Startup Splash Animation):** Hoạt ảnh logo hiện dần kết hợp vòng kiểm tra lõi mật mã (`Argon2id + AES-256-GCM Ready`) trước khi vào màn hình xác thực.
3. **Tinh gọn Đăng ký / Đăng nhập không giật lag:** Chạy Argon2id trên worker thread + shutdown HTTP server tức thời (`poll_interval=0.05` trên thread nền) + trạng thái phản hồi trực tiếp khi chờ Chrome.
4. **Nâng cấp Dashboard "Tổng quan" công nghệ cao:** Bổ sung thanh telemetry mật mã & thiết bị, 4 thẻ chỉ số chính (bản sao, dung lượng mã hóa, thông lượng, xác thực toàn vẹn), biểu đồ hoạt động 7 ngày, trạng thái phân vùng ổ đĩa và nhật ký sự kiện bảo mật gần nhất.

