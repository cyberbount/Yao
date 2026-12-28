 # Giải thích toàn bộ Thuật toán trong Dự án Yao (Dành cho người mới)

**Phiên bản ứng dụng:** Yao `0.2.0`  
**Ngày lập báo cáo:** 24/12/2026  
**Mục tiêu:** Giải thích dễ hiểu toàn bộ các thuật toán mật mã, xác thực và xử lý dữ liệu an toàn đang được áp dụng trong mã nguồn dự án Yao.

## Tổng quan luồng hoạt động

Khi bạn sao lưu một thư mục bằng Yao, dữ liệu đi qua 4 lớp bảo vệ chính:

1. **Mật khẩu người dùng** + **Salt 16 byte** đi qua thuật toán **Argon2id** để tạo thành **Khóa bí mật 256-bit**.
2. **Tệp / Thư mục nguồn** được loại trùng, chia nhỏ thành từng khối (**Chunk 1 MiB**).
3. Từng khối dữ liệu được khóa bằng **AES-256-GCM** (với **Nonce 12 byte** riêng và dữ liệu xác thực **AAD**) để tạo ra bản mã + **Tag xác thực 16 byte**.
4. Dữ liệu được ghi vào tệp/thư mục tạm, ép lưu xuống đĩa (`fsync`) rồi mới đổi tên nguyên tử thành thư mục bản sao hoàn chỉnh (`data.enc` và `metadata.json`).

## 1. Argon2id — Thuật toán biến mật khẩu thành chìa khóa

**Vị trí trong mã nguồn:** `yao/crypto.py` (`KdfParams`, `derive_key`) và `yao/auth.py`.

### Vấn đề cần giải quyết
Mật khẩu con người đặt (ví dụ `"matkhau123"`) thường ngắn, dễ đoán và không đủ độ dài chuẩn 256-bit cho thuật toán mã hóa AES. Nếu dùng trực tiếp hoặc chỉ băm nhanh bằng SHA-256, kẻ xấu có thể dùng GPU thử hàng tỷ mật khẩu mỗi giây (Brute-force).

### Cách Argon2id hoạt động (Hiểu đơn giản)
Argon2id là thuật toán **KDF (Key Derivation Function)** — tiêu chuẩn hiện đại được OWASP khuyến nghị hàng đầu. Nó cố tình làm cho việc tính toán trở nên **tốn RAM và tốn thời gian vừa đủ** để chặn máy tính siêu mạnh thử mật khẩu hàng loạt:

- **Salt (Muối ngẫu nhiên — 16 byte):** Mỗi lần tạo bản sao hoặc tạo tài khoản mới, Yao sinh một chuỗi ngẫu nhiên 16 byte (`os.urandom(16)`). Nhờ có Salt, hai người đặt cùng một mật khẩu vẫn cho ra hai khóa hoàn toàn khác nhau, chống được tấn công bảng tra sẵn (Rainbow Table).
- **Tham số mặc định trong Yao (`KdfParams`):**
  - `memory_cost_kib = 65536` (**64 MiB RAM** mỗi lần tính).
  - `time_cost = 3` (lặp 3 vòng trên vùng nhớ đó).
  - `parallelism = 2` (2 luồng xử lý).
  - `hash_length = 32` (xuất ra đúng **32 byte = 256 bit**).
- **Chống tấn công cạn RAM (DoS):** Khi mở một tệp bản sao lạ, hàm `KdfParams.from_dict` chỉ chấp nhận `time_cost` từ 1–20, RAM từ 8 MiB – 1 GiB, `parallelism` từ 1–16 và `hash_length == 32`. Nếu tệp bị sửa để đòi 100 GiB RAM, Yao sẽ từ chối ngay thay vì làm treo máy.

### Ứng dụng trong Yao
1. **Tạo khóa mã hóa bản sao:** Biến mật khẩu người dùng + Salt thành khóa 256-bit để đưa vào AES-256-GCM.
2. **Lưu mật khẩu tài khoản cục bộ (`users` trong SQLite):** Chỉ lưu `password_salt` và `password_hash`, tuyệt đối không lưu mật khẩu thô.

## 2. AES-256-GCM — Thuật toán Khóa két sắt & Niêm phong chống tráo hàng

**Vị trí trong mã nguồn:** `yao/crypto.py` (`encrypt_chunk`, `decrypt_chunk`) và `yao/archive.py`.

### Vấn đề cần giải quyết
Khi mã hóa tệp lớn (vài trăm MB hoặc nhiều GB):
1. Không thể nạp toàn bộ tệp vào RAM một lúc.
2. Không chỉ cần **giấu nội dung** (Confidentiality), mà còn phải **phát hiện ngay nếu kẻ xấu sửa dù chỉ 1 bit** trong bản sao (Integrity & Authenticity).

### Cách AES-256-GCM hoạt động (Hiểu đơn giản)
AES-256-GCM là thuật toán **AEAD (Authenticated Encryption with Associated Data)** — vừa mã hóa dữ liệu bằng khóa 256-bit, vừa tạo một "dấu niêm phong" (Tag 16 byte).

Trong Yao, dữ liệu được xử lý theo dạng **luồng (streaming)**:
1. **Chia nhỏ thành từng Chunk:** Mặc định mỗi chunk lớn tối đa **1 MiB** (cho phép từ 64 KiB đến 16 MiB). Nhờ vậy ứng dụng tốn rất ít RAM dù sao lưu tệp rất lớn.
2. **Nonce 12 byte (96-bit) riêng cho mỗi chunk:** Mỗi chunk sinh một số dùng-một-lần `os.urandom(12)`. Nhờ có Nonce riêng, hai khối dữ liệu giống hệt nhau (ví dụ hai tệp toàn số `0`) sau khi mã hóa sẽ cho ra bản mã hoàn toàn khác nhau.
3. **AAD (Dữ liệu đi kèm được xác thực — `_record_aad`):** Ngoài nội dung tệp, Yao đưa toàn bộ `header` JSON, loại record (`D` = thư mục, `F` = tệp), đường dẫn tương đối (`relative_path`), tổng kích thước (`size`), số thứ tự chunk (`chunk_index`) và độ dài chunk (`plaintext_length`) vào phần niêm phong AAD. Nếu ai đó mở `data.enc` sửa tên tệp, đổi đường dẫn, cắt bớt một chunk hoặc tráo thứ tự hai chunk, dấu niêm phong GCM (16 byte tag) sẽ không khớp và Yao báo lỗi `AuthenticationError` ngay lập tức.
4. **Dấu kết thúc `b"E"`:** Cuối luồng dữ liệu có ký hiệu `b"E"`. Khi khôi phục, Yao kiểm tra `handle.read(1) == b""` để chắc chắn không có dữ liệu rác bị chèn thêm vào đuôi tệp.

## 3. SHA-256 & OAuth 2.0 PKCE — Nhận diện thiết bị & Đăng nhập Google an toàn

**Vị trí trong mã nguồn:** `yao/permissions.py` (`_read_machine_fingerprint`) và `yao/auth.py` (`_pkce_challenge`, `build_google_auth_url`).

- **Băm SHA-256 cho mã thiết bị:** Thay vì lưu trực tiếp mã phần cứng gốc (`/etc/machine-id` trên Linux hoặc `MachineGuid` trên Windows), Yao băm qua `SHA-256` và lấy 12 ký tự đầu để tạo mã nhận diện thiết bị an toàn.
- **PKCE (RFC 7636) cho Google OAuth 2.0:**
  - Khi đăng nhập bằng Google trên ứng dụng desktop (không có server bí mật), Yao tạo một chuỗi ngẫu nhiên `code_verifier` (48 byte) và băm nó bằng `SHA-256` + Base64URL để tạo `code_challenge` gửi lên Google.
  - Khi Google trả về mã `code`, Yao phải gửi kèm `code_verifier` gốc để chứng minh chính mình là ứng dụng đã khởi tạo phiên đăng nhập, ngăn chặn kẻ xấu đánh cắp `code` giữa đường.
  - Kèm theo tham số `state` ngẫu nhiên để chống tấn công giả mạo yêu cầu (CSRF).

## 4. So sánh thời gian hằng số (`hmac.compare_digest`)

**Vị trí trong mã nguồn:** `yao/auth.py` (`authenticate_local_user`, `LocalAuthServer`).

- **Vấn đề:** Phép so sánh chuỗi thông thường (`a == b`) dừng lại ngay ở ký tự đầu tiên bị sai. Kẻ tấn công tinh vi có thể đo thời gian phản hồi cực nhỏ để đoán dần từng byte (Timing Attack).
- **Giải pháp:** Yao dùng `hmac.compare_digest(actual, expected)` để luôn mất thời gian so sánh như nhau bất kể sai ở byte đầu hay byte cuối, áp dụng cho cả xác minh hash mật khẩu và kiểm tra `state` phiên đăng nhập.

## 5. Các thuật toán An toàn Hệ thống tệp & Database

Ngoài mật mã, để sao lưu và khôi phục **không bao giờ làm hỏng dữ liệu thật**, Yao áp dụng các kỹ thuật sau:

| Kỹ thuật | Vị trí trong mã nguồn | Tác dụng dễ hiểu |
| :--- | :--- | :--- |
| Ghi nguyên tử (Atomic Write) | yao/archive.py, yao/folder_backup.py | Ghi toàn bộ vào tệp/thư mục tạm (.yao-backup-*), gọi flush() + os.fsync() ép ghi xuống ổ cứng, xong xuôi mới đổi tên sang đích thật. Nếu mất điện hoặc bấm Hủy giữa chừng, bản sao lỗi bị xóa sạch. |
| Khôi phục qua vùng đệm (Staging) | yao/archive.py (restore_backup, _merge_staging) | Giải mã và kiểm tra toàn bộ vào thư mục tạm .yao-restore-* trước. Chỉ khi mọi chunk đều đúng mật khẩu và đủ kích thước, hệ thống mới kiểm tra xung đột tên rồi mới chép sang thư mục đích. |
| Chống Path Traversal & Symlink | yao/archive.py (_safe_relative_path, _merge_staging) | Chặn đường dẫn chứa .., /, \ hoặc liên kết tượng trưng (symlink) để một bản sao độc hại không thể ghi đè tệp hệ thống nằm ngoài thư mục đích. |
| Loại trùng nguồn lồng nhau | yao/sources.py (normalize_sources) | Nếu bạn chọn cả thư mục A và thư mục con A/B, thuật toán tự động gộp về A để không sao lưu trùng lặp dữ liệu. |
| Truy vấn tham số hóa SQLite | yao/state.py (StateStore) | Mọi lệnh đọc/ghi database đều dùng dấu giữ chỗ ? (Parameterized Query), tách biệt dữ liệu và lệnh SQL để chống SQL Injection. |

## Tóm tắt nhanh cho người mới

- **Argon2id:** Giữ mật khẩu an toàn, biến mật khẩu thành chìa khóa 256-bit đủ mạnh.
- **AES-256-GCM:** Khóa từng mảnh dữ liệu 1 MiB và dán tem niêm phong chống sửa trộm.
- **SHA-256 + PKCE + `hmac.compare_digest`:** Bảo vệ đăng nhập và mã thiết bị.
- **Staging + Atomic Write + Safe Path:** Đảm bảo sao lưu/khôi phục không làm hỏng dữ liệu dù gặp lỗi hay bị hủy giữa chừng.
