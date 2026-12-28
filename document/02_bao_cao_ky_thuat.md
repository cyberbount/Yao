# 02. Báo cáo kỹ thuật Yao (`v0.2.0`)

## 1. Tóm tắt kiến trúc

**Yao 0.2.0** được tổ chức theo kiến trúc phân tầng tách biệt rõ ràng giữa **Tầng Giao diện Desktop (`ui/`)**, **Tầng Nghiệp vụ & Lõi Mật mã (`yao/`)** và **Tầng Lưu trữ & Kiểm chứng (`state.sqlite3`, hệ thống tệp, `tests/`, `benchmark.py`)**. Cách tách lớp này cho phép kiểm thử toàn bộ lõi mật mã và nghiệp vụ độc lập với giao diện PySide6.

```text
+-------------------------------------------------------------------------+
| Tầng 1: Giao diện Desktop PySide6 (app.py -> ui/)                       |
|  - SplashScreen (ui/splash.py), Branding + JetBrains Mono (branding.py) |
|  - MainWindow (ui/main_window.py) & 5 trang (ui/pages.py)               |
|  - AuthDialog, PermissionDialog, DeviceInspector, BenchmarkDialog       |
|  - PathPickerDialog & SafeComboBox (ui/picker.py), TaskWorker (QThread) |
+------------------------------------+------------------------------------+
                                     | Gọi nghiệp vụ & nhận tín hiệu tiến độ
                                     v
+-------------------------------------------------------------------------+
| Tầng 2: Lõi Mật mã & Nghiệp vụ (yao/)                                   |
|  - yao/crypto.py       : Argon2id KDF, AES-256-GCM, evaluate_password   |
|  - yao/archive.py      : Streaming YAO1, AAD, Staging & _merge_staging  |
|  - yao/folder_backup.py: Đóng gói thư mục bản sao (data.enc + metadata) |
|  - yao/sources.py      : Chuẩn hóa nguồn đa nền tảng, lọc symlink       |
|  - yao/auth.py         : Tài khoản Argon2id, LocalAuthServer, PKCE      |
|  - yao/permissions.py  : Định danh thiết bị SHA-256, preflight R/W      |
|  - yao/devices.py      : Dò phân vùng, USB, NVMe SSD, SATA SSD, HDD     |
|  - yao/state.py        : StateStore SQLite (tham số hóa 100% với ?)     |
+------------------------------------+------------------------------------+
                                     | Đọc/ghi tệp & SQLite
                                     v
+-------------------------------------------------------------------------+
| Tầng 3: Lưu trữ & Kiểm chứng (OS File System + SQLite + Tests)          |
|  - Thư mục bản sao (.yao-backup-* -> rename nguyên tử):                 |
|      data.enc (Magic YAO1 + Header + Record D/F + E) + metadata.json    |
|  - CSDL cục bộ: state.sqlite3 (5 bảng dữ liệu)                          |
|  - Kiểm thử tự động (76 tests), Ruff, Bandit, Benchmark 4 mức           |
+-------------------------------------------------------------------------+
```

## 2. Ánh xạ trực tiếp với Giáo trình Mật mã học

| Nội dung Giáo trình (`Bài 1–9.pdf`) | Cơ chế áp dụng trong Yao | Vị trí mã nguồn | Minh chứng kiểm thử |
|---|---|---|---|
| **Chương 1 (§1.1):** Mục tiêu CIA, xác thực & Nguyên lý Kerckhoffs | Thuật toán công khai chuẩn quốc tế (`Argon2id`, `AES-256-GCM`); độ an toàn nằm ở bí mật mật khẩu & salt ngẫu nhiên, không giấu mã nguồn | [yao/crypto.py](file:///home/cyberbount/PY_APP/yao/crypto.py), [yao/archive.py](file:///home/cyberbount/PY_APP/yao/archive.py) | `ArchiveTests`, `FunctionalTests` |
| **Chương 4 (§4.3–4.6):** Mật mã khối AES, SPN, so sánh chế độ `ECB/CBC/CTR/GCM`, AEAD & AAD | Dùng `AES-256-GCM` (AEAD) kèm thẻ xác thực 128-bit và `AAD` gắn header + metadata từng record (`_record_aad`) | [yao/crypto.py](file:///home/cyberbount/PY_APP/yao/crypto.py), [yao/archive.py](file:///home/cyberbount/PY_APP/yao/archive.py) | `test_nist_sp800_38d_aes_256_gcm_test_vectors`, `test_modified_archive_is_rejected` |
| **Chương 7 (§7.1–7.4):** Hàm băm SHA-256 | Băm định danh thiết bị (`/etc/machine-id` / `MachineGuid`) và tính `code_challenge` cho OAuth 2.0 PKCE | [yao/permissions.py](file:///home/cyberbount/PY_APP/yao/permissions.py), [yao/auth.py](file:///home/cyberbount/PY_APP/yao/auth.py) | `test_device_profile_includes_real_machine_metadata`, `test_google_oauth_pkce_url_and_callback_flow` |
| **Chương 7 (§7.6–7.7):** So sánh an toàn & Lưu trữ mật khẩu (Salt, Argon2id, Key Stretching) | Dùng `Argon2id` (`64 MiB` RAM, `t=3`, `p=2`, salt 16 byte `os.urandom`) để dẫn xuất khóa bản sao & băm mật khẩu người dùng; dùng `hmac.compare_digest` chống tấn công kênh kề thời gian | [yao/crypto.py](file:///home/cyberbount/PY_APP/yao/crypto.py), [yao/auth.py](file:///home/cyberbount/PY_APP/yao/auth.py) | `test_rfc9106_argon2id_vector_and_cross_implementation`, `test_register_authenticate_and_change_password` |
| **Chương 9 (§9.1, OAuth 2.0):** AEAD và luồng ủy quyền OAuth 2.0 / OIDC | Áp dụng **RFC 7636 PKCE** (`S256`) kết hợp `state` chống CSRF trên `LocalAuthServer` (`127.0.0.1:0`) | [yao/auth.py](file:///home/cyberbount/PY_APP/yao/auth.py) | `test_google_oauth_pkce_url_and_callback_flow`, `test_local_auth_server_register_and_single_use_callback` |

## 3. Lựa chọn thuật toán & Tham số mật mã

### 3.1. Vì sao chọn AES-256-GCM (AEAD) thay vì ECB, CBC hoặc CTR?

| Chế độ | Bí mật | Toàn vẹn / Xác thực | Hỗ trợ AAD | Lý do lựa chọn / loại bỏ trong Yao |
| :--- | :---: | :---: | :---: | :--- |
| `AES-ECB` | Yếu | Không | Không | **Loại bỏ:** Lộ mẫu lặp của khối dữ liệu giống nhau |
| `AES-CBC` | Tốt | Không | Không | **Loại bỏ:** Cần ghép HMAC rời theo Encrypt-then-MAC, dễ lỗi padding oracle nếu cài đặt sai |
| `AES-CTR` | Tốt | Không | Không | **Loại bỏ:** Kẻ tấn công có thể lật bit bản mã làm sai lệch bản rõ âm thầm |
| **`AES-256-GCM`** | **Rất tốt** | **Có (Tag 128-bit)** | **Có** | **Được chọn:** Chuẩn AEAD (NIST SP 800-38D), hỗ trợ AES-NI tốc độ cao và xác thực đồng thời cả header + metadata qua AAD |

### 3.2. Vì sao chọn Argon2id thay vì PBKDF2 hoặc Scrypt?

- **Argon2id** là thuật toán chiến thắng Password Hashing Competition và được OWASP khuyến nghị ưu tiên hàng đầu vì **tiêu tốn cả bộ nhớ RAM lớn (`64 MiB`) lẫn thời gian tính toán**, làm vô hiệu hóa khả năng tăng tốc brute-force bằng GPU/ASIC tốt hơn PBKDF2, đồng thời kết hợp cơ chế chống tấn công kênh kề bộ nhớ của Argon2i và Argon2d.
- **Tham số cố định & kiểm tra chống DoS:**

| Tham số trong `yao/crypto.py` | Giá trị mặc định | Giới hạn an toàn khi đọc header (`from_dict`) |
|---|---|---|
| Thuật toán KDF | `Argon2id` (`Type.ID`, `argon2-cffi`) | Bắt buộc `"argon2id"` (không hạ cấp thầm lặng) |
| Độ dài `salt` | `16` byte (`os.urandom(16)`) | Base64 hợp lệ (`validate=True`) |
| `time_cost` | `3` vòng | `1 <= time_cost <= 20` |
| `memory_cost_kib` | `65.536 KiB` (`64 MiB`) | `8 MiB <= memory <= 1 GiB` (chống DoS cạn RAM) |
| `parallelism` | `2` luồng | `1 <= parallelism <= 16` |
| `hash_length` | `32` byte (`256-bit`) | Bắt buộc `== 32` |
| Thuật toán AEAD | `AES-256-GCM` (`AESGCM`) | Bắt buộc `"AES-256-GCM"` |
| Nonce mỗi record | `12` byte (`os.urandom(12)`) | Sinh mới ngẫu nhiên cho từng chunk |
| Tag xác thực GCM | `16` byte (`128-bit`) | Tự động gắn & kiểm tra bởi `AESGCM` |
| Kích thước chunk | `1 MiB` (`1.048.576` byte) | `64 KiB <= chunk_size <= 16 MiB` |

## 4. Mô hình hóa quy trình & Sơ đồ thiết kế (UML)

### 4.1. Sơ đồ Use Case tổng quát

```text
                       +---------------------------------------------------+
                       |                HỆ THỐNG YAO v0.2.0                |
                       |                                                   |
+-------------+        |  ( Đăng nhập / Tạo tài khoản / Đổi mật khẩu )     |
|             |------->|  ( Dò thiết bị lưu trữ & Phê duyệt quyền R/W )    |
|  Người dùng |------->|  ( Quét nguồn & Tạo bản sao mã hóa Argon2id/GCM ) |
|   cục bộ    |------->|  ( Đọc metadata & Khôi phục dữ liệu qua Staging ) |
|             |------->|  ( Xem lịch sử, Xuất CSV & Chạy đo Benchmark )    |
+-------------+        |                                                   |
                       +---------------------------------------------------+
```

### 4.2. Sơ đồ Hoạt động: Sao lưu & Khôi phục xác thực

```text
[LUỒNG SAO LƯU]
Chọn nguồn -> Loại trùng (normalize_sources) -> Kiểm tra quyền R/W
  -> Tạo thư mục tạm .yao-backup-* -> Sinh Salt (16B) & Argon2id -> Key (256-bit)
  -> Ghi Magic "YAO1" + Header JSON
  -> Lặp từng mục (D/F) theo chunk 1 MiB:
       Sinh Nonce (12B) + AAD(Header|D/F|Path|Size|Index|Len) -> AES-256-GCM
  -> Ghi "E" + flush() + os.fsync() -> finally: del key
  -> Ghi metadata.json -> Đổi tên nguyên tử sang thư mục bản sao đích

[LUỒNG KHÔI PHỤC]
Chọn bản sao & đích -> Đọc metadata.json & data.enc -> Kiểm tra quyền R/W
  -> Tạo thư mục tạm .yao-restore-* (Staging)
  -> Đọc Header -> Kiểm tra giới hạn KdfParams -> Argon2id -> Key (256-bit)
  -> Lặp đọc record tới "E" (cấm dữ liệu dư sau "E"):
       Kiểm tra _safe_relative_path -> Giải mã AES-256-GCM + xác thực AAD/Tag
       (Sai mật khẩu / Sửa 1 bit -> Dừng ngay, xóa Staging, Đích nguyên vẹn)
  -> finally: del key -> Kiểm tra expected_sizes từng tệp trong Staging
  -> _merge_staging (kiểm tra symlink tổ tiên & xung đột tên trước khi ghi đích)
```

### 4.3. Sơ đồ Trình tự: Khôi phục an toàn qua Staging

```text
Người dùng        MainWindow (UI)     TaskWorker (QThread)     yao/archive.py        Hệ thống tệp
    |                    |                     |                      |                    |
    |-- Chọn gói, mật -->|                     |                      |                    |
    |   khẩu, đích       |-- Kiểm tra quyền -->|                      |                    |
    |                    |-- start() --------->|-- restore_backup() ->|-- Tạo Staging ---->|
    |                    |                     |                      |-- Argon2id KDF     |
    |                    |                     |                      |-- Đọc & AESGCM --->|
    |                    |<- progress() -------|<-- callback ---------|   (xác thực AAD)   |
    |                    |                     |                      |-- Kiểm tra xung -->|
    |                    |                     |                      |   đột & Merge đích |
    |<- Thông báo KQ ----|<- result/failed ----|<-- RestoreStats -----|-- Xóa Staging ---->|
```

### 4.4. Cấu trúc nhị phân `data.enc` (`YAO1`)

```text
+------------+---------------+--------------------+-----------------------------------+--------+
| Magic (4B) | HeaderLen(4B) | Header JSON (H B)  | Chuỗi các Record D hoặc F         | End(1B)|
|  b"YAO1"   |  uint32 BE    | UTF-8 chuẩn hóa    | Loại(1B)|PathLen(4B)|Path|Size(8B)|  b"E"  |
|            |               | (<= 128 KiB)       | |Idx(4B)|PlainLen(4B)|Nonce(12B)    |        |
|            |               |                    | |Ciphertext + GCM Auth Tag (16B)  |        |
+------------+---------------+--------------------+-----------------------------------+--------+
                              \____________________  _________________________________/
                                                   \/
                 Mọi record đều xác thực AAD = Header_JSON + "\n" + Kind|Path|Size|Idx|PlainLen
```

## 5. Từ điển dữ liệu SQLite (`state.sqlite3`)

Tất cả truy vấn trong [yao/state.py](file:///home/cyberbount/PY_APP/yao/state.py) đều sử dụng tham số hóa `?` để ngăn chặn SQL Injection.

| Bảng | Trường chính & Ràng buộc | Vai trò |
|---|---|---|
| `settings` | `key TEXT PRIMARY KEY`, `value TEXT NOT NULL` (JSON) | Lưu thư mục mặc định, chế độ giao diện (`light`/`dark`), tùy chọn xóa mật khẩu, Google Client ID |
| `history` | `id INTEGER PRIMARY KEY`, `created`, `kind`, `destination`, `status`, `files`, `bytes`, `seconds`, `message`, `session_name`, `app_version`, `device_id`, `username`, `source` | Ghi nhận kết quả các tác vụ sao lưu/khôi phục kèm thông tin phiên, thiết bị và nguồn dữ liệu phục vụ hiển thị & xuất CSV |
| `users` | `id INTEGER PRIMARY KEY`, `username TEXT UNIQUE`, `password_salt`, `password_hash`, `kdf_params`, `created_at` | Lưu tài khoản cục bộ hoặc liên kết Google OAuth với mật khẩu băm **Argon2id** + salt 16 byte |
| `device_permissions` | `id INTEGER PRIMARY KEY`, `username`, `device_id`, `scope` (`read`/`write`), `path`, `granted_at`, `UNIQUE(username, device_id, scope, path)` | Ghi nhớ phê duyệt quyền đọc/ghi của người dùng theo từng thiết bị thực |
| `login_attempts` | `id INTEGER PRIMARY KEY`, `username`, `source_key`, `attempted_at INTEGER`, Index `(username, source_key, attempted_at)` | Đếm số lần đăng nhập sai để khóa tạm thời (`5` lần sai / `300` giây), tự xóa khi đăng nhập thành công |

## 6. Ma trận Mối đe dọa & Ranh giới bảo vệ

### 6.1. Ma trận Mối đe dọa – Hậu quả – Cơ chế phòng vệ

| Mối đe dọa / Tấn công | Hậu quả nếu không phòng vệ | Cơ chế phòng vệ trong Yao `0.2.0` |
|---|---|---|
| **Dò mật khẩu bản sao / tài khoản (Brute-force / Rainbow Table)** | Kẻ xấu thử nhanh mật khẩu hoặc tra bảng băm sẵn | Salt ngẫu nhiên 16 byte + **Argon2id** (`64 MiB` RAM, `t=3`, `p=2`); tài khoản đăng nhập có thêm giới hạn **5 lần sai / 300 giây** (`login_attempts`) |
| **Chỉnh sửa bản mã (Ciphertext Tampering)** | Dữ liệu khôi phục sai lệch âm thầm hoặc bị chèn mã độc | **AES-256-GCM** gắn thẻ xác thực 128-bit từ chối ngay mọi sai lệch 1 bit (`AuthenticationError`) |
| **Giả mạo siêu dữ liệu / tráo thứ tự chunk (Metadata / Reorder Attack)** | Sửa tên tệp, đổi đường dẫn, sửa thông số KDF hoặc tráo khối dữ liệu | Đưa toàn bộ `Header JSON` + `Kind | Path | Size | Index | PlainLen` vào **AAD** của từng chunk; `KdfParams.from_dict` giới hạn ngưỡng RAM/time |
| **Tái sử dụng Nonce (Nonce Reuse)** | Lộ phép XOR hai bản rõ và phá vỡ khóa GHASH | Sinh mới cả `Salt` (16B) và `Nonce` (12B) bằng `os.urandom` cho mỗi bản sao và mỗi chunk |
| **Tấn công Path Traversal / Symlink (Zip Slip)** | Bản sao giả mạo chứa `../` hoặc symlink ghi đè tệp hệ thống ngoài đích | `_safe_relative_path` chặn `/`, `\`, `.`, `..`; `_merge_staging` kiểm tra toàn bộ tổ tiên đường dẫn đích không phải symlink |
| **Tệp bị cắt cụt hoặc chèn byte thừa (Truncation / Trailing Injection)** | Khôi phục thiếu dữ liệu hoặc chấp nhận gói ghép rác | Kiểm tra `expected_sizes` từng tệp trong staging và xác nhận `handle.read(1) == b""` sau dấu kết thúc `b"E"` |
| **Xung đột tên làm hỏng thư mục đích** | Đích bị ghi dở dang một nửa khi gặp tệp trùng tên | Giải mã toàn bộ vào thư mục staging `.yao-restore-*` và quét xung đột trước khi chạm vào đích |
| **SQL Injection & CSV Formula Injection** | Thao túng SQLite hoặc thực thi công thức Excel độc hại khi mở CSV | 100% truy vấn SQLite dùng tham số `?`; `_sanitize_csv_cell` thêm `'` trước `=`, `+`, `-`, `@`, `\t`, `\r` |
| **Tấn công kênh kề thời gian & rò khóa bộ nhớ** | Đoán từng byte hash/token qua thời gian phản hồi hoặc để sót khóa | Dùng `hmac.compare_digest` khi kiểm tra mật khẩu và CSRF `state`; xóa mật khẩu worker và `del key` trong khối `finally` |

### 6.2. Ranh giới bảo vệ (Những gì Yao KHÔNG bảo vệ)

1. **Máy người dùng đã bị chiếm quyền quản trị (`root`/`Administrator`) hoặc dính keylogger:** Nếu kẻ tấn công kiểm soát hệ điều hành lúc người dùng đang gõ mật khẩu hoặc đọc RAM tiến trình, không ứng dụng lớp người dùng nào tự bảo vệ được.
2. **Mật khẩu do người dùng tự đặt quá yếu:** Dù Argon2id làm chậm mạnh quá trình dò mật khẩu và giao diện có thước đo `0–100`, nếu người dùng cố tình dùng mật khẩu quá ngắn/dễ đoán thì mật khẩu vẫn có thể bị đoán.
3. **Mất mật khẩu đồng nghĩa mất khả năng giải mã:** Yao không lưu khóa dự phòng hay cửa hậu (backdoor) khôi phục mật khẩu bản sao.
4. **Hành vi xóa/mã hóa lại từ bên ngoài (Ransomware trên chính máy lưu bản sao):** Nếu bản sao lưu lưu trên cùng phân vùng trực tuyến bị xóa hoặc mã hóa đè bởi mã độc bên ngoài, AES-GCM sẽ phát hiện tệp hỏng chứ không tự phục hồi dữ liệu đã bị ghi đè vật lý (cần sao lưu sang thiết bị ngoài hoặc ngắt kết nối sau khi sao lưu).
5. **Tệp dữ liệu cực lớn trên ổ đĩa thiếu dung lượng trống:** Giải mã qua staging tạm thời đòi hỏi vùng chứa thư mục cha của đích đủ dung lượng chứa bản khôi phục trong lúc kiểm tra toàn vẹn trước khi merge.
