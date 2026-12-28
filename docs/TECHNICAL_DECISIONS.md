# Yao — Technical Decisions Log

Ghi lại các quyết định kiến trúc, mật mã và kỹ thuật cốt lõi được áp dụng từ Đợt 1A–1C đến giai đoạn hoàn thiện. Mọi quyết định đều tách bạch rõ giữa **yêu cầu tiêu chuẩn** và **quyết định thiết kế của Yao**.

---

## TD-001 — Định dạng lưu trữ mặc định: Yao Archive Format (YAF v2, `.yaf`)

- **Quyết định:** Chọn một tệp `.yaf` độc lập (`Yao Archive Format`, phiên bản `2`, magic bytes `b"YAO2"`) làm định dạng tạo bản sao lưu mặc định ở cả CLI và Desktop GUI.
- **Lý do & Trade-offs:** Giải quyết triệt để phân mảnh metadata ngoài (`FIND-001`, `FIND-004`), đơn giản hóa di chuyển/sao chép bản sao và tránh rò rỉ `source_names`/đường dẫn nguồn ra `metadata.json` plaintext (`FIND-003`). Nhược điểm là không xem trước danh sách tệp chi tiết trước khi nhập mật khẩu — đây là trade-off có chủ đích vì tính bí mật siêu dữ liệu.
- **Chính sách tương thích:** Giữ toàn vẹn khả năng đọc (read-only/restore/verify) cho `YAO1`, tệp `.yao` cũ, tệp đã đổi tên (nhận diện qua magic bytes trong `detect_backup_kind`), và thư mục `{data.enc, metadata.json}` theo chính sách B2 (kiểm tra chéo metadata trước commit). Không tự động xóa hoặc chuyển đổi bản sao cũ.

## TD-002 — Tham số KDF Argon2id & Phân tách khóa HKDF-SHA256

- **Quyết định KDF:** Giữ mặc định tạo mới `Argon2id` với `t = 3`, `m = 64 MiB (65536 KiB)`, `p = 2`, `salt = 16 byte CSPRNG`, `hash_length = 32 byte`.
- **Đối chiếu chuẩn (RFC 9106):** RFC 9106 §4 khuyến nghị `t=3, m=64 MiB, p=4` cho môi trường bị giới hạn bộ nhớ hoặc `m=2 GiB, p=4` cho cấu hình ưu tiên tối đa; việc Yao chọn `p=2` là quyết định kỹ thuật để giảm áp lực đa luồng trên máy cá nhân khi giữ nguyên độ cứng RAM `64 MiB`.
- **Chống DoS tài nguyên header chưa xác thực (`FIND-005`):** Giới hạn giải mã mặc định: `memory_cost_kib <= 262144` (256 MiB), `time_cost <= 10`, `parallelism <= 8`, `time_cost * memory_cost_kib <= 1048576` (1 GiB-pass). Nếu gặp archive `YAO1` hợp lệ nằm trong ngưỡng cũ (`<= 1 GiB`, `t <= 20`, `p <= 16`), ném `LegacyKdfLimitError` và chỉ giải mã khi người dùng bật tường minh `allow_legacy_high_kdf=True`. Lưu ý trung thực: ngưỡng chặt giúp giảm mạnh mức phơi nhiễm nhưng **không** loại bỏ hoàn toàn chi phí ~`1 GiB-pass` khi kẻ tấn công làm giả header trong ngưỡng hợp lệ.
- **Phân tách khóa (RFC 5869):** Từ `master_key` và `salt = SHA-256(header_bytes)` (chính xác chuỗi byte `header_bytes` đã lưu ngay sau `MAGIC || U32(header_len)`, không re-serialize JSON), dẫn xuất `enc_key` (`info = b"YAO2-RECORD-AEAD"`) và `manifest_key` (`info = b"YAO2-TRAILER-AEAD"`). Mỗi bản ghi dùng nonce tất định theo `(domain_byte, seq_idx_or_index)` bảo đảm không bao giờ trùng nonce dưới cùng một khóa trong một archive, và mỗi archive luôn sinh cặp `salt`/`archive_id` mới (`os.urandom`).

## TD-003 — Xác thực toàn bộ chuỗi bản ghi (`stream_sha256` + Trailer `'T'`)

- **Quyết định:** Trong YAF v2, mọi dữ liệu bản ghi `'R'` (bao gồm frame prefix, `aad_prefix` gắn với `header_hash`, bản mã chứa siêu dữ liệu & nội dung được mã hóa AES-256-GCM) được băm tích lũy SHA-256 theo đúng thứ tự ghi ra luồng và niêm phong bằng AES-256-GCM trong Trailer `'T'` dùng `manifest_key`.
- **Hiệu quả:** Phát hiện đầy đủ việc xóa nguyên tệp/thư mục rỗng, lặp bản ghi, đổi thứ tự bản ghi, cắt ngắn archive về `0` bản ghi, thiếu `'T'`, hoặc chèn dữ liệu dư sau `'T'` (`FIND-001`), đồng thời xác minh cấu trúc frame trước khi cấp phát RAM giải mã (`FIND-002`).
- **Giới hạn đã nhận diện:** YAO1 cũ không có trailer mật mã toàn gói; khi đọc YAO1, hệ thống bắt buộc gắn `verification_status = "legacy_unverified"` và cảnh báo trung thực thay vì tuyên bố toàn vẹn cấp gói. Thẻ AES-GCM là MAC đối xứng (xác thực người sở hữu khóa bí mật), **không phải** chữ ký số phi đối xứng hay chứng minh danh tính cá nhân.

## TD-004 — Staging cục bộ, kiểm soát đường dẫn & Best-Effort Rollback

- **Quyết định:** Giải mã toàn bộ tệp vào thư mục tạm `.yao-staging-*` đặt trong chính `target_dir` (khi khôi phục từ YAF v2 phải qua toàn bộ xác minh record + trailer `'T'` + `stream_sha256` trước khi commit vào đích). Kiểm tra path traversal, symlink, junction/reparse point, tên dành riêng Win32 (`CON`, `NUL`, `COM1`...), NTFS ADS (`:`), khoảng trắng/dấu chấm cuối và xung đột phân biệt hoa thường trước khi hợp nhất (`_preflight_merge`, `validate_destination_paths`).
- **Rollback trung thực (`FIND-006`):** Dùng thư mục `.yao-rollback-*` sao lưu phần bị ghi đè trong quá trình `_merge_staging`; nếu gặp lỗi I/O giữa chừng sẽ thực hiện best-effort rollback. Nếu cả quá trình hoàn tác cũng thất bại, bảo toàn nguyên vẹn thư mục rollback (không tự xóa) và báo cáo chi tiết để người dùng cứu dữ liệu thủ công. Hệ thống **không** tuyên bố tính nguyên tử tuyệt đối hoặc loại bỏ mọi tình huống `EXDEV`.

## TD-005 — Phân tách độc lập `task_status` và `verification_status`

- **Quyết định:** Mọi tác vụ trong Core, CLI, SQLite (`history`), Desktop Dashboard/History và CSV export quản lý độc lập:
  - `task_status`: `success` | `partial_success` | `failed` | `cancelled`
  - `verification_status`: `verified` | `legacy_unverified` | `verification_failed` | `not_verified`
- **Lý do:** Khắc phục triệt để `FIND-007` (bỏ qua tệp lỗi quyền vẫn ghi `success`) và `FIND-013B` (gán cứng `"Toàn vẹn GCM": "100%"` trên Dashboard). Bản ghi lịch sử cũ trong SQLite được migration an toàn, không làm sai lệch lịch sử thành `"verified"`.

## TD-006 — Xác thực cục bộ & Cứng hóa SQLite (`StateStore`)

- **Chính sách mật khẩu tài khoản:** `MIN_ACCOUNT_PASSWORD_LEN = 8` áp dụng cho **đăng ký mới** và **đổi mật khẩu**; không áp dụng hồi tố làm khóa tài khoản cũ có mật khẩu ngắn hơn. Mật khẩu bảo vệ archive mới tối thiểu `12` ký tự (`MIN_BACKUP_PASSWORD_LEN = 12`). Tuyệt đối tách biệt: đăng nhập tài khoản không bao giờ thay thế mật khẩu giải mã archive.
- **Rate limit thống nhất (`FIND-010A`):** Desktop `AuthDialog` và `LocalAuthServer` dùng chung định danh khóa giới hạn cục bộ (`"local_device"`) cho các lần thử từ máy cục bộ, ngăn vượt giới hạn giữa hai kênh.
- **SQLite (`FIND-010B`):** Thiết lập quyền `0o700` cho thư mục `~/.yao` và `0o600` trên POSIX cho `state.sqlite3`, `-wal`, `-shm` (Windows dùng ACL của hệ điều hành, không đảm bảo qua `chmod`). Mọi truy vấn dùng parameterized SQL.

## TD-007 — Google OAuth / OIDC Hardening

- **Quyết định:** Áp dụng Authorization Code Flow với PKCE (`S256`), `state` ngẫu nhiên dùng một lần (atomic pop dưới `threading.Lock`) có TTL giới hạn (`300s`), kiểm tra `redirect_uri` khớp chặt loopback `http://127.0.0.1:<port>/oauth/google/callback`.
- **Xác minh `id_token` bằng mật mã (`FIND-009`):** Sử dụng `cryptography` kiểm tra chữ ký JWS `RS256` bằng khóa công khai RSA (`n`, `e`) khớp `kid` từ Google JWKS (`https://www.googleapis.com/oauth2/v3/certs`), sau đó xác minh `iss` (`https://accounts.google.com` hoặc `accounts.google.com`), `aud == client_id` (hoặc `azp`), `exp`, `iat`, `nonce` (nếu gửi), `sub` khác rỗng và `email_verified is True`.
- **Quản lý định danh ổn định:** Khóa định danh OAuth theo cặp `(oauth_issuer, oauth_sub)` với `UNIQUE INDEX`. Tuyệt đối không tự động hợp nhất im lặng một tài khoản OIDC vào tài khoản mật khẩu cục bộ chỉ vì trùng `email`. Với tài khoản cũ dạng `google:<email>` chưa có `oauth_sub`, chỉ liên kết chuyển tiếp một lần nếu đúng tên cũ `google:<email>` và `email_verified is True`. Không ghi access/refresh/ID token ra log. Giới hạn trung thực: khi không có OAuth credentials thực tế, phần trao đổi mạng Google live được kiểm chứng qua **Mock JWKS/RSA/HTTP test**, không khẳng định đã kiểm thử đăng nhập trực tiếp với máy chủ Google.

## TD-008 — Xuất biểu đồ hiệu năng bằng `PySide6.QtGui.QPainter`

- **Quyết định:** Vì `.venv` không cài `matplotlib` hoặc `Pillow`, các biểu đồ benchmark PNG trong `artifacts/benchmarks/` sẽ được vẽ trực tiếp từ dữ liệu JSON/CSV thực nghiệm đa lượt bằng `PySide6.QtGui.QImage` và `QPainter` (chế độ offscreen). Không dùng số liệu tĩnh hay dữ liệu mô phỏng để vẽ biểu đồ.
