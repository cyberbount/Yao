# 01. Yêu cầu và phạm vi

## 1. Bài toán và mục tiêu

Dữ liệu cá nhân lưu trên máy tính, USB hoặc bộ nhớ ngoài dễ gặp rủi ro mất mát do lỗi phần cứng, thao tác nhầm hoặc bị đọc trộm/sửa đổi trái phép nếu chỉ sao chép ở dạng bản rõ. **Yao** giải quyết bài toán sao lưu và khôi phục an toàn dựa trên ba trụ cột của mô hình **CIA** kết hợp **Xác thực (Authentication)**:

- **Bí mật (Confidentiality):** Toàn bộ nội dung tệp được mã hóa bằng **AES-256-GCM** với khóa 256-bit dẫn xuất từ mật khẩu qua **Argon2id**.
- **Toàn vẹn & Xác thực (Integrity & Authenticity):** Mỗi khối dữ liệu (`1 MiB`) đi kèm **Nonce 12 byte** riêng, thẻ xác thực GCM 128-bit và **AAD** gắn chặt header, đường dẫn, kích thước, chỉ số chunk — phát hiện mọi sửa đổi dù chỉ 1 bit.
- **Sẵn sàng & Khôi phục chính xác (Availability):** Đóng gói theo luồng (`streaming`) giữ nguyên cấu trúc cây thư mục đa cấp (kể cả tệp rỗng và thư mục con rỗng) và khôi phục an toàn qua thư mục đệm staging.

Nguồn yêu cầu: **Đề tài 2** trong [bản 01–10](nguon/de_tai_01_10.docx), tương ứng **Đề tài 17** trong [bản 16–25](nguon/de_tai_16_25.docx) (`CLO4` chính, `CLO7` bổ trợ).

## 2. Tác nhân và dữ liệu

| Thành phần | Mô tả trong Yao `0.2.0` |
|---|---|
| **Tác nhân** | Người dùng cục bộ đã xác thực phiên trên thiết bị (đăng nhập cục bộ, Chrome localhost SSO hoặc Google OAuth 2.0 PKCE) và có quyền đọc/ghi hợp lệ trên hệ điều hành |
| **Đầu vào sao lưu** | Một hoặc nhiều tệp, thư mục, ổ đĩa/phân vùng (đã quét và loại trùng nguồn lồng nhau), thư mục lưu bản sao mới, mật khẩu bảo vệ (có thước đo độ mạnh 0–100) |
| **Đầu ra sao lưu** | Thư mục bản sao gồm `data.enc` (luồng nhị phân `YAO1`) và `metadata.json`; thống kê số tệp, thư mục, byte đọc, thời gian; bản ghi lịch sử SQLite |
| **Đầu vào khôi phục** | Thư mục bản sao hợp lệ (`data.enc` + `metadata.json`), thư mục đích, mật khẩu giải mã, chính sách xử lý trùng tên |
| **Đầu ra khôi phục** | Dữ liệu và cây thư mục được xác thực & khôi phục nguyên vẹn byte-for-byte qua staging; thống kê thời gian; bản ghi lịch sử SQLite |
| **Đầu vào / Đầu ra Benchmark** | Dữ liệu hỗn hợp (50% nhị phân + 50% văn bản có cấu trúc) ở 4 mức `1, 10, 50, 100 MiB` → bảng phân rã thời gian KDF, AES-GCM+I/O, Merge, thông lượng (`MiB/s`) và kiểm chứng khớp byte |

## 3. Yêu cầu chức năng (FR-01 .. FR-08)

| Mã | Yêu cầu từ đề bài | Hiện thực trong Yao `0.2.0` | Điều kiện chấp nhận |
|---|---|---|---|
| **FR-01** | Giao diện chọn tệp/thư mục nguồn và vị trí lưu | Trang *Sao lưu* chọn 1/nhiều tệp, thư mục hoặc chọn nhanh ổ đĩa (`PathPickerDialog`); trang *Khôi phục* chọn bản sao và thư mục đích | Nhận đúng nhiều nguồn, loại trùng lồng nhau, chặn lưu bản sao vào trong nguồn |
| **FR-02** | Sao lưu nhiều loại tệp & giữ cấu trúc thư mục | Xử lý nhị phân thuần túy (`.txt`, `.csv`, `.json`, `.pdf`, `.png`, `.docx`, `.bin`…); lưu bản ghi thư mục `D` và tệp `F` theo đường dẫn POSIX tương đối | Giữ nguyên cây thư mục nhiều cấp, thư mục rỗng, tệp rỗng và tên Unicode |
| **FR-03** | Thiết lập mật khẩu bảo vệ | Ô mật khẩu ẩn ký tự có nút mắt hiện/ẩn, ô xác nhận mật khẩu, thanh đo độ mạnh mật khẩu `0–100` | Từ chối mật khẩu rỗng hoặc xác nhận không khớp trước khi tạo bản sao |
| **FR-04** | Dẫn xuất khóa (KDF) & mã hóa AES-GCM | **Argon2id** (`t=3, m=65536 KiB, p=2`, salt 16 byte) sinh khóa 256-bit; **AES-256-GCM** chunk `1 MiB`, nonce 12 byte riêng, AAD bảo vệ header + metadata | Khớp chuẩn NIST SP 800-38D & RFC 9106; từ chối tham số header vượt giới hạn an toàn |
| **FR-05** | Lưu bản sao cùng metadata giải mã | `data.enc` lưu header JSON (được AAD xác thực) cùng dữ liệu mã hóa; `metadata.json` mô tả tóm tắt để xem nhanh trước khi giải mã | Nút *Đọc thông tin bản sao* hiển thị ngày tạo, số tệp, dung lượng gốc; tham số giải mã luôn lấy từ `data.enc` |
| **FR-06** | Khôi phục đúng nội dung & cấu trúc thư mục | Giải mã ra thư mục staging `.yao-restore-*`, đối chiếu kích thước từng tệp, kiểm tra xung đột tên & symlink tổ tiên rồi mới merge ra đích | Nội dung khôi phục khớp 100% byte-for-byte với nguồn gốc |
| **FR-07** | Xử lý mật khẩu sai, tệp thiếu, bản sao bị sửa/hỏng | Ngoại lệ riêng biệt (`AuthenticationError`, `InvalidArchiveError`, `UnsafePathError`, `FileNotFoundError`, `FileExistsError`); thông báo tiếng Việt rõ ràng | Không ghi tệp rác ra đích khi sai mật khẩu, sửa 1 bit, sửa metadata, cắt cụt hoặc chèn byte thừa sau `b"E"` |
| **FR-08** | Thống kê thời gian ở ít nhất 3 mức dung lượng | `benchmark.py` và `BenchmarkDialog` trong UI đo 4 mức `1, 10, 50, 100 MiB` kèm phân rã KDF / AES-GCM+I/O / Merge và thông lượng `MiB/s` | Có số liệu đo lặp lại được lưu tại `reports/benchmark_results.json` |

## 4. Yêu cầu chất lượng, bảo mật & an toàn vận hành

- **Không tự chế thuật toán mật mã:** Dùng 100% thư viện kiểm chứng (`cryptography` lõi Rust/OpenSSL và `argon2-cffi`).
- **Không lưu mật khẩu/khóa bản sao ra đĩa hoặc log:** Chỉ lưu tham số công khai (`salt`, `KdfParams`, `cipher`) trong header; thu hồi tham chiếu khóa (`del key`) trong khối `finally`.
- **Quản lý tài khoản & thiết bị bổ trợ:** Tài khoản cục bộ băm bằng Argon2id + salt 16 byte, so sánh hằng số `hmac.compare_digest`, giới hạn đăng nhập sai (`5` lần / `300` giây qua bảng `login_attempts`), phê duyệt quyền đọc/ghi theo định danh thiết bị (`device_permissions`), và xuất lịch sử `.csv` có chống CSV Formula Injection.
- **Giao diện không treo khi xử lý nặng:** Tác vụ quét, sao lưu, khôi phục, xác thực Argon2id, dò ổ đĩa và benchmark đều chạy trên `QThread` nền; hỗ trợ hủy tác vụ hợp tác và đóng cửa sổ sạch sẽ.

## 5. Phạm vi hiện tại và giới hạn đã biết

- **Phạm vi dữ liệu:** Sao lưu và khôi phục nội dung tệp thông thường và cấu trúc thư mục; bỏ qua symlink và tệp đặc biệt của hệ điều hành để tránh vòng lặp hoặc rò rỉ ra ngoài cây nguồn. Chưa bao gồm bảo toàn ACL/chủ sở hữu OS, hard link, sao lưu gia tăng (incremental), lập lịch tự động hoặc đồng bộ cloud.
- **Phạm vi môi trường:** Đã kiểm chứng toàn diện trên **Linux WSL2 (Ubuntu, Python 3.12.3, PySide6 6.12.1)**. Hướng dẫn chạy và đóng gói Windows được cung cấp sẵn; kiểm thử thực thi trực tiếp trên máy Windows thuần hoặc tạo tệp `.exe` chỉ tiến hành khi người dùng yêu cầu riêng.
- **Ranh giới bảo vệ:** Nếu máy người dùng đã bị chiếm quyền quản trị (`root`/`Administrator`) hoặc dính phần mềm ghi phím tại thời điểm nhập mật khẩu, ứng dụng lớp người dùng không thể thay thế an ninh hệ điều hành (chi tiết tại [02 — Báo cáo kỹ thuật](02_bao_cao_ky_thuat.md)).
