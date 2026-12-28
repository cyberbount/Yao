# 08. Tiến độ, Nghiệm thu & Kịch bản Bảo vệ

## 1. Tổng kết trạng thái hoàn thành

| Giai đoạn / Hạng mục | Trạng thái | Ghi chú thực tế |
|---|---|---|
| Lõi mật mã (`yao/crypto.py`, `yao/archive.py`, `yao/folder_backup.py`) | **Hoàn thành** | Argon2id + Streaming AES-256-GCM + AAD + Staging + `del key` |
| Tài khoản, Phiên, Quyền thiết bị & CSV an toàn (`yao/auth.py`, `permissions.py`, `state.py`) | **Hoàn thành** | Chrome SSO, Google OAuth PKCE, `login_attempts`, SQLite `?`, chống CSV Formula Injection |
| Giao diện Desktop PySide6 (`ui/`) | **Hoàn thành** | Splash, 5 trang, Light/Dark, độ mạnh mật khẩu `0–100`, `DeviceInspectorDialog`, `BenchmarkDialog` |
| Bộ kiểm thử tự động & Phân tích tĩnh | **Hoàn thành** | **76/76 tests đạt**, `ruff` 0 lỗi, `bandit` 0 lỗ hổng |
| Benchmark 4 mức & Bộ tài liệu `01`–`08` | **Hoàn thành** | `1, 10, 50, 100 MiB` (`reports/benchmark_results.json`), đầy đủ 8 tài liệu Markdown + xuất `.docx` |
| Đóng gói `.exe` Windows & Thông tin hành chính nhóm | **Chờ người dùng xác nhận** | Thực hiện khi có thông tin trường/lớp/nhóm và duyệt đóng gói Windows |

---

## Phụ lục A. Kịch bản trình diễn (Demo) đầy đủ trên một máy

1. **Bước 1 — Khởi động & Xác thực:** Chạy `.venv/bin/python app.py`. Quan sát Splash Screen khởi động lõi `Argon2id · AES-256-GCM`, đăng nhập qua trình duyệt Chrome (hoặc form cục bộ). Giải thích cơ chế muối + băm Argon2id và giới hạn `login_attempts` (5 lần sai / 300s).
2. **Bước 2 — Tổng quan, Quét thiết bị & Hiệu năng:** Giới thiệu trang *Tổng quan*, mở **`◈ Quét thiết bị · Ổ đĩa`** xem phân loại `NVMe SSD`/`USB`/`Phân vùng`, mở **`◈ Thống kê hiệu năng`** xem bảng phân rã 4 mức `1, 10, 50, 100 MiB`.
3. **Bước 3 — Sao lưu đa định dạng:** Chuyển sang trang *Sao lưu*, chọn thư mục mẫu (chứa `.txt`, `.csv`, `.png`, `.docx`, thư mục rỗng), bấm **Quét nguồn đã chọn**. Nhập mật khẩu mạnh để minh họa thanh đo `0–100`, chọn thư mục bản sao đích và bấm **Tạo bản sao**. Mở thư mục bản sao để chỉ ra `data.enc` và `metadata.json`.
4. **Bước 4 — Khôi phục, Xử lý lỗi & Xuất CSV:**
   - Sang trang *Khôi phục*, bấm **Đọc thông tin bản sao** để xem `metadata.json`.
   - Nhập **sai mật khẩu** → chứng minh hệ thống từ chối ngay (`AuthenticationError`) và thư mục đích không có tệp rác.
   - Nhập **đúng mật khẩu** → khôi phục thành công, đối chiếu nội dung khớp 100%.
   - Sang trang *Lịch sử* → bấm **Xuất CSV** để mở tệp báo cáo đầy đủ 19 cột + metadata phiên xuất.
   - Chạy `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v` chứng minh 76 ca kiểm thử (kể cả sửa 1 bit ciphertext, ghép byte thừa, NIST SP 800-38D và RFC 9106).

---

## Phụ lục B. Câu hỏi trọng tâm khi bảo vệ đồ án

1. **Vì sao dùng AES-256-GCM mà không dùng AES-ECB hay AES-CBC?**
   - *Trả lời:* `ECB` lộ mẫu lặp của dữ liệu gốc; `CBC` không tích hợp xác thực toàn vẹn và dễ dính lỗi Padding Oracle nếu tự ghép HMAC sai. `AES-256-GCM` là chuẩn AEAD (NIST SP 800-38D), vừa mã hóa tốc độ cao nhờ AES-NI, vừa sinh thẻ xác thực 128-bit và hỗ trợ `AAD` bảo vệ đồng thời cả header JSON và metadata record.
2. **Vì sao chọn Argon2id thay vì SHA-256 hay PBKDF2?**
   - *Trả lời:* SHA-256 chạy quá nhanh nên dễ bị GPU thử hàng tỷ mật khẩu/giây; PBKDF2 tốn CPU nhưng ít tốn RAM nên vẫn bị ASIC/GPU tăng tốc. Argon2id (`64 MiB` RAM, `t=3`, `p=2`) buộc kẻ tấn công tốn cả bộ nhớ lớn lẫn thời gian, là khuyến nghị số 1 của OWASP.
3. **Điểm khác biệt kiến trúc lớn nhất của Yao là gì?**
   - *Trả lời:* **Chunked Streaming AES-256-GCM** (`1 MiB`/chunk) thay vì nén toàn bộ lên RAM. Nhờ vậy Yao sao lưu/khôi phục được dữ liệu nhiều GB với mức RAM ổn định; mỗi chunk có nonce 12 byte riêng và AAD chứa `chunk_index` + `relative_path` nên không thể tráo thứ tự chunk hay sửa tên tệp.
4. **Nếu sửa 1 byte trong `metadata.json` bên ngoài thì giải mã có bị đánh lừa không?**
   - *Trả lời:* Không. `metadata.json` chỉ phục vụ đọc nhanh trên UI; khi khôi phục, toàn bộ tham số KDF, salt, đường dẫn, kích thước được lấy từ `header` và record bên trong `data.enc` vốn đã được niêm phong bằng `AAD` của AES-256-GCM.
5. **Nếu bản sao bị lỗi hoặc sai mật khẩu ở chunk thứ 5, dữ liệu đích có bị ghi dở 4 chunk đầu không?**
   - *Trả lời:* Không. Toàn bộ quá trình giải mã diễn ra trong thư mục đệm ẩn `.yao-restore-*` (Staging). Chỉ sau khi giải mã và kiểm chứng đủ kích thước toàn bộ tệp thành công, `_merge_staging` mới kiểm tra xung đột tên/symlink và ghi ra thư mục đích.
6. **Vì sao phải kiểm tra ký tự `=`, `+`, `-`, `@` khi xuất lịch sử `.csv`?**
   - *Trả lời:* Để chống lỗi **CSV Formula Injection** — nếu tên tệp hoặc thông báo lỗi bắt đầu bằng ký tự công thức, Excel có thể hiểu nhầm thành lệnh thực thi khi người dùng mở file CSV. Thêm dấu nháy đơn `'` khi xuất giúp giữ an toàn mà không làm thay đổi dữ liệu gốc trong SQLite.
7. **Yao KHÔNG bảo vệ được trong trường hợp nào?**
   - *Trả lời:* (1) Máy người dùng đã bị chiếm quyền `root`/`Administrator` hoặc cài keylogger lúc nhập mật khẩu; (2) Người dùng tự đặt mật khẩu quá yếu và quên mật khẩu (không có cửa hậu khôi phục); (3) Tệp bản sao bị mã độc trên chính máy đó xóa hoặc ghi đè vật lý.
