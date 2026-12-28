# Từ điển Thuật ngữ Nghiệp vụ & Kỹ thuật — Yao (`GLOSSARY.md`)

Mọi module, API, tài liệu và thông báo mới trong Yao phải sử dụng thống nhất các thuật ngữ dưới đây.

## 1. Phân biệt các cặp khái niệm cốt lõi

| Cặp khái niệm | Định nghĩa phân biệt chuẩn trong Yao |
|---|---|
| **`backup` vs `archive`** | **`backup`** là **quy trình nghiệp vụ sao lưu** hoặc gói dữ liệu ở góc độ người dùng (gồm cả chế độ tệp đơn lẫn thư mục cũ). **`archive`** là **tệp đóng gói vật lý cụ thể** (`.yaf`, `.yao` hoặc `data.enc`) tuân theo đặc tả nhị phân. |
| **`restore` vs `extract`** | **`extract`** chỉ là giải mã nội dung ra khu vực đệm/Staging để đọc hoặc kiểm chứng. **`restore`** là quy trình khôi phục hoàn chỉnh gồm: xác minh toàn vẹn toàn gói, kiểm tra an toàn đường dẫn/xung đột đích, hợp nhất (`commit`) và cơ chế `rollback` khi lỗi. |
| **`validate` vs `verify`** | **`validate`** là kiểm tra **cú pháp, kiểu dữ liệu, lược đồ JSON, biên kích thước hoặc tính hợp lệ đường dẫn** trên đầu vào chưa tin cậy (không chứng minh tính chân thực). **`verify`** là **xác minh mật mã** (kiểm tra thẻ AES-GCM, `stream_sha256`, Trailer `'T'`, chữ ký OIDC). |
| **`read` vs `parse`** | **`read`** là thao tác I/O đọc byte/khung từ tệp hoặc luồng (luôn kiểm biên độ dài trước cấp phát). **`parse`** là chuyển đổi chuỗi byte đã đọc thành cấu trúc dữ liệu có kiểu (ví dụ HeaderJSON, Frame Prefix). |
| **`authentication` vs `authorization`** | **`authentication`** trả lời *"bạn là ai / có đúng mật khẩu không"* (đăng nhập tài khoản, OIDC, mật khẩu mở khóa bản sao). **`authorization`** trả lời *"được phép làm gì ở đâu"* (cấp/thu hồi quyền đọc/ghi theo `device_id` và đường dẫn trong `device_permissions`). |
| **`authentication tag` vs `digital signature`** | **Thẻ xác thực GCM (Authentication Tag, 128-bit)** dùng khóa đối xứng chia sẻ để bảo vệ toàn vẹn và phát hiện sai mật khẩu (ai biết khóa đều tạo lại được, **không** chống chối bỏ công khai). **Chữ ký số (Digital Signature)** dùng khóa bất đối xứng do bên phát hành ký công khai (như RSA/ECDSA của Google ID Token). |
| **`định dạng dữ liệu` vs `thuật toán mật mã`** | **`YAF` (`Yao Archive Format`, `.yaf`, magic `YAO2`)** và **`YAO1`** là **định dạng đóng gói nhị phân**. **`Argon2id`**, **`HKDF-SHA256`**, **`AES-256-GCM`**, **`SHA-256`** là các **thuật toán / primitive mật mã**. |

## 2. Từ điển thuật ngữ tiêu chuẩn

| Thuật ngữ | Định nghĩa chuẩn trong hệ thống |
|---|---|
| **`archive`** | Tệp nhị phân tự chứa được bảo vệ bằng mật mã (`YAF` `.yaf`, `.yao`, `YAO1`). |
| **`backup`** | Tác vụ thu thập nguồn và tạo bản sao mã hóa; cũng dùng trong *backup folder* cho gói thư mục `{data.enc, metadata.json}`. |
| **`restore`** | Tác vụ xác minh archive, giải mã vào Staging và hợp nhất an toàn về thư mục đích. |
| **`record`** | Một đơn vị bản ghi đã mã hóa và xác thực (`'R'`) biểu diễn đúng 1 thư mục (`'D'`) hoặc 1 chunk tệp (`'F'`). |
| **`chunk`** | Đoạn dữ liệu tối đa `chunk_size` (64 KiB – 16 MiB) được cắt từ tệp lớn để mã hóa dòng. |
| **`header`** | Vùng JSON đầu archive lưu thông tin tối thiểu để nhận diện và dẫn xuất khóa (`format`, `version`, `archive_id`, `chunk_size`, `cipher`, `kdf`). Được xác thực qua AAD `header_hash`, **không** giữ bí mật. |
| **`trailer`** | Khung kết thúc `'T'` được mã hóa và xác thực bằng `manifest_key`, đánh dấu điểm kết thúc hợp lệ duy nhất của archive YAF. |
| **`manifest`** | Thông tin tổng hợp cấu trúc và `stream_sha256` của toàn gói nằm bên trong `trailer`. |
| **`metadata`** | Siêu dữ liệu mô tả bản sao: siêu dữ liệu nhạy cảm (`source_names`, đường dẫn, kích thước từng tệp) được mã hóa bên trong record/trailer; siêu dữ liệu ngoài (`metadata.json` B2) chỉ dùng xem trước chưa xác thực (`preview_verified = False`). |
| **`staging`** | Thư mục đệm riêng biệt (quyền `0o700` trên POSIX) dùng để chứa và kiểm chứng bản rõ trước khi sửa đổi thư mục đích. |
| **`rollback`** | Cơ chế hoàn tác nỗ lực tốt nhất (*best-effort*) đưa tệp gốc trở về trạng thái trước commit nếu quá trình hợp nhất gặp lỗi I/O giữa chừng; giữ nguyên `.yao-rollback-*` nếu hoàn tác thất bại. |
| **`validate`** | Kiểm tra quy tắc cấu trúc, kiểu dữ liệu, khoảng giá trị và quy tắc đường dẫn. |
| **`verify`** | Kiểm tra xác thực mật mã đầy đủ (AEAD tag, chuỗi chỉ số liên tục, `stream_sha256`, khớp B2 metadata). |
| **`derive`** | Dẫn xuất khóa mật mã từ mật khẩu/IKM (`Argon2id` -> `master_key`, `HKDF-SHA256` -> `enc_key` & `manifest_key`). |
| **`encrypt`** | Mã hóa kết hợp tạo authentication tag bằng `AES-256-GCM` gắn AAD. |
| **`decrypt`** | Kiểm chứng authentication tag + AAD và giải mã bản mã `AES-256-GCM`. |
| **`parse`** | Phân tích byte thô thành đối tượng cấu trúc chặt chẽ (từ chối khóa trùng, sai kiểu `bool`/`int`). |
| **`read`** | Đọc luồng dữ liệu nhị phân có giới hạn kích thước trước cấp phát. |
| **`write`** | Ghi dữ liệu ra tệp tạm kèm `flush()` / `os.fsync()` rồi thay thế nguyên tử theo tệp (`os.replace`). |
