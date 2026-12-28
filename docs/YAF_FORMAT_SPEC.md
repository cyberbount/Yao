# Đặc tả Kỹ thuật Mở — Yao Archive Format (`YAF` / `.yaf`)

- **Tên định dạng chính thức:** Yao Archive Format
- **Tên viết tắt:** **YAF**
- **Phần mở rộng chuẩn (tệp đơn mặc định):** `.yaf`
- **Phiên bản định dạng hiện tại:** `2` (`format = "YAO"`, `version = 2`)
- **Magic bytes nhị phân:** `b"YAO2"` (`0x59 41 4F 32`) — giữ nguyên magic bytes `YAO2` để bảo toàn tương thích nhị phân 100% với các tệp `.yao` đã tạo ở giai đoạn chuyển tiếp Đợt 1A; hệ thống nhận diện định dạng **dựa trên magic bytes và cấu trúc nội dung**, không phụ thuộc phần mở rộng tệp.
- **Trạng thái phiên bản phần mềm vs định dạng:** Độc lập. Phiên bản phần mềm (ví dụ `0.2.0`) và phiên bản định dạng YAF (`2` với `YAO2`, `1` với `YAO1`) được quản lý tách biệt.
- **Nguyên tắc Kerckhoffs:** Độ an toàn chỉ dựa trên mật khẩu bảo vệ và nguồn sinh ngẫu nhiên mật mã (`salt`, `archive_id`), không dựa trên việc che giấu đặc tả này.

---

## 1. Quy ước kiểu dữ liệu và Thứ tự Byte (Endianness)

Mọi trường số nguyên không dấu nhị phân trong YAF v2 sử dụng **Big-Endian (Network Byte Order)**:

| Ký hiệu | Cấu trúc Python `struct` | Kích thước | Phạm vi / Ghi chú |
|---|---|---|---|
| `U16` | `>H` | 2 byte | `0 .. 65.535` |
| `U32` | `>I` | 4 byte | `0 .. 4.294.967.295` |
| `U64` | `>Q` | 8 byte | `0 .. 2^64 - 1` |
| `BYTES[n]` | `n` byte thô | `n` byte | Chuỗi byte theo thứ tự luồng |
| `UTF8[n]` | UTF-8 strict | `n` byte | Giải mã với `errors="strict"`; từ chối surrogate hoặc byte không hợp lệ |

Mọi cấu trúc JSON trong YAF v2 dùng UTF-8 chuẩn (không BOM), từ chối khóa trùng lặp khi phân tích (`object_pairs_hook`), kiểm tra kiểu dữ liệu chặt chẽ (phân biệt `bool` với `int` trong Python).

---

## 2. Cơ chế đóng gói, Lưu trữ & Nhận diện định dạng

1. **Mặc định mới:** Một tệp `.yaf` độc lập tự chứa đủ Header, các khung bản ghi mã hóa `'R'` và Trailer xác thực `'T'`. Không bắt buộc tạo `metadata.json` bên ngoài cho bản sao lưu YAF mới.
2. **Nhận diện theo nội dung (Content-based Detection):**
   - Tệp đơn: đọc 4 byte đầu tiên (`b"YAO2"` -> YAF/YAO2 v2; `b"YAO1"` -> YAO1 v1 cũ). Hoạt động bình thường ngay cả khi người dùng đổi tên tệp hoặc đổi phần mở rộng (ví dụ `.yaf`, `.yao`, `.bak` hoặc không có phần mở rộng). Mọi tệp giả mạo phần mở rộng `.yaf` có nội dung không đúng chuẩn đều bị từ chối bằng `InvalidArchiveError`.
   - Thư mục bản sao cũ / tương thích B2: thư mục chứa đủ `data.enc` và `metadata.json`, trong đó `data.enc` có magic `b"YAO2"` hoặc `b"YAO1"`.
3. **Chính sách bảo toàn dữ liệu cũ:** Không tự động chuyển đổi, ghi đè hay xóa các bản sao lưu cũ (`YAO1`, `.yao`, thư mục `{data.enc, metadata.json}`).

```text
+-------------------+-------------------+------------------------+
| MAGIC (4 bytes)   | header_len (U32)  | header_bytes (UTF-8)   |
| 0x59 41 4F 32     | 2 .. 131.072 B    | JSON đặc tả KDF/cipher |
+-------------------+-------------------+------------------------+
| Record_0 ('R')    | Record_1 ('R')    | ...                    |
+-------------------+-------------------+------------------------+
| Record_{N-1} ('R')| Trailer ('T')     | <EOF — 0 byte dư>      |
+-------------------+-------------------+------------------------+
```

---

## 3. Header (`header_bytes`) & Kiểm soát Tham số KDF

### 3.1. Giới hạn kích thước Header
- `HEADER_LIMIT = 131.072` byte (`128 KiB`).
- Trước khi đọc `header_bytes`, parser phải kiểm tra `2 <= header_len <= HEADER_LIMIT`.
- Header không bao giờ được sửa đổi sau khi bắt đầu ghi các khung bản ghi mã hóa (`header_hash` ràng buộc vào HKDF salt, mọi AAD và `stream_sha256`).

### 3.2. Lược đồ JSON nghiêm ngặt của `header_bytes`

Chỉ chứa tối thiểu thông tin công khai cần thiết để nhận diện và dẫn xuất khóa (đúng 6 khóa):

```json
{
  "format": "YAO",
  "version": 2,
  "archive_id": "<Base64 của đúng 16 byte CSPRNG>",
  "chunk_size": 1048576,
  "cipher": "AES-256-GCM",
  "kdf": {
    "name": "argon2id",
    "salt": "<Base64 của đúng 16 byte CSPRNG>",
    "params": {
      "time_cost": 3,
      "memory_cost_kib": 65536,
      "parallelism": 2,
      "hash_length": 32
    }
  }
}
```

**Ràng buộc bắt buộc trước khi gọi Argon2id:**
1. Không chứa khóa dư thừa hoặc khóa trùng lặp.
2. `"format" == "YAO"`, `"version" == 2` (`int`, không phải `bool`).
3. `"archive_id"`: Base64 hợp lệ (`validate=True`) giải mã đúng `16` byte CSPRNG (`os.urandom(16)`), mới cho mỗi archive.
4. `"chunk_size"`: `int` (không phải `bool`), trong đoạn `[65.536, 16.777.216]` (`64 KiB .. 16 MiB`; mặc định `1 MiB`).
5. `"cipher" == "AES-256-GCM"`.
6. `"kdf"`: đúng 3 khóa `{"name", "salt", "params"}` với `name == "argon2id"`, `salt` đúng `16` byte, `params` có đúng 4 khóa nguyên (`int`, không phải `bool`):
   - `1 <= time_cost <= 10` (mặc định tạo mới: `3`)
   - `8.192 <= memory_cost_kib <= 262.144` (`8 MiB .. 256 MiB`; mặc định tạo mới: `65.536` = `64 MiB`)
   - `1 <= parallelism <= 8` (mặc định tạo mới: `2` — lựa chọn thiết kế của Yao thay vì `p=4` mẫu của RFC 9106 §4)
   - `hash_length == 32`
   - Ngân sách tích hợp: `time_cost * memory_cost_kib <= 1.048.576` (`1 GiB-pass`).

> Trước khi nhập mật khẩu, thông tin đọc được từ Header (hoặc `metadata.json` nếu là thư mục) chỉ được xem là **thông tin xem trước chưa xác thực (`preview_verified = False`)**; tuyệt đối không cam kết archive hợp lệ khi chỉ đọc được Header.

---

## 4. Lõi mật mã, Phân tách khóa & Nonce tất định

### 4.1. Danh mục primitive chuẩn hóa
- **KDF từ mật khẩu:** `Argon2id` (RFC 9106, `Type.ID` qua `argon2-cffi`). Tạo bản sao mới yêu cầu mật khẩu tối thiểu **12 ký tự** (không áp hồi tố khi khôi phục archive cũ).
- **Dẫn xuất & phân tách khóa con:** `HKDF-SHA256` (RFC 5869, qua `cryptography`).
- **AEAD:** `AES-256-GCM` (FIPS 197, NIST SP 800-38D, RFC 5116; khóa 256-bit, nonce 96-bit, tag 128-bit / 16 byte).
- **Băm luồng nhị phân:** `SHA-256` (FIPS 180-4).

### 4.2. Dẫn xuất khóa
1. $\text{header\_hash} = \text{SHA-256}(\text{header\_bytes})$ (32 byte)
2. $\text{master\_key} = \text{Argon2id}(\text{password}, \text{salt}, t, m, p, 32)$ (32 byte)
3. Phân tách thành hai khóa con độc lập:
   - $\text{enc\_key} = \text{HKDF-SHA256}(\text{master\_key}, \text{salt}=\text{header\_hash}, \text{info}=\texttt{b"YAO2-RECORD-AEAD"}, L=32)$
   - $\text{manifest\_key} = \text{HKDF-SHA256}(\text{master\_key}, \text{salt}=\text{header\_hash}, \text{info}=\texttt{b"YAO2-TRAILER-AEAD"}, L=32)$
4. Giải phóng tham chiếu `master_key` ngay sau khi dẫn xuất xong `enc_key` và `manifest_key`.

### 4.3. Nonce tất định (NIST SP 800-38D §8.2.1) & Giới hạn dữ liệu
- Mỗi tệp `.yaf` mới dùng `salt` (16B) + `archive_id` (16B) mới nên sinh ngữ cảnh khóa `enc_key` và `manifest_key` mới hoàn toàn.
- Nonce 96-bit (12 byte) tất định:
  - Khung bản ghi `'R'` thứ `seq_idx` (`enc_key`): $\texttt{b"Y2RC"} \parallel \text{U64}(\text{seq\_idx})$
  - Khung kết thúc `'T'` tại `final_seq_idx = N` (`manifest_key`): $\texttt{b"Y2TR"} \parallel \text{U64}(N)$
- Chặn `MAX_RECORDS = 2^32` và `MAX_ARCHIVE_BYTES = 2^42` (4 TiB) trên một ngữ cảnh khóa để bảo đảm không tràn bộ đếm và không bao giờ tái sử dụng `(key, nonce)`.

---

## 5. Cấu trúc Khung bản ghi `'R'` và Trailer `'T'`

### 5.1. Bản ghi dữ liệu / thư mục `'R'` (`0x52`)
- **Khung ngoài (`13` byte prefix):** `b"R" || seq_idx (U64) || ct_len (U32) || ct_and_tag`
- **AAD (45 byte):** `header_hash || frame_prefix_R`
- **Nội dung bên trong bản mã AES-GCM (`plaintext_R`):** toàn bộ loại mục (`'D'`/`'F'`), đường dẫn tương đối `path_utf8`, `file_size`, `chunk_index`, `data_len` và `data_bytes` được mã hóa bí mật + xác thực:
  - `INNER_STRUCT = struct.Struct(">cHQII")` (`19` byte): `kind(1B) || path_len(U16, 1..32768) || file_size(U64) || chunk_index(U32) || data_len(U32)`
  - `path_utf8` (`path_len` byte UTF-8 strict)
  - `data_bytes` (`data_len` byte, `0 <= data_len <= chunk_size`)
- **Giới hạn `ct_len` hợp lệ trước khi đọc payload vào RAM:**
  `36 <= ct_len <= chunk_size + 32.803`.

### 5.2. Bản ghi kết thúc xác thực `'T'` (`0x54`)
- **Khung ngoài:** `b"T" || final_seq_idx (U64) || ct_len (U32) || ct_and_tag`
- **AAD (45 byte):** `header_hash || frame_prefix_T`
- **Giới hạn `ct_len`:** `TRAILER_LIMIT = 262.144` byte (`256 KiB`), `18 <= ct_len <= 262.160`.
- **Trường JSON trong Trailer `'T'` (được mã hóa & xác thực):**
  `created_at`, `source_count`, `source_names`, `source_names_truncated`, `record_count`, `files`, `directories`, `bytes_original`, `skipped`, `stream_sha256`.
- Nếu danh sách nguồn quá lớn vượt `TRAILER_LIMIT`, cắt gọn `source_names` kèm `source_names_truncated = true` trong khi giữ nguyên `source_count`.
- **`stream_sha256`:** băm `SHA-256` tính theo luồng trên toàn bộ `MAGIC || U32(header_len) || header_bytes` và lần lượt `frame_prefix_R || ct_and_tag_R` của mọi bản ghi `'R'` từ `0` đến `N - 1`.

---

## 6. Quy trình Xác thực, Staging, An toàn Đường dẫn & Rollback

Mọi thao tác khôi phục chỉ được phép ghi dữ liệu vào **thư mục đích** sau khi hoàn thành toàn bộ các cổng kiểm tra:

1. **Xác thực toàn bộ trên Staging riêng (`0o700` trên POSIX):** Giải mã vào thư mục Staging tạm, kiểm đủ `N` khung `'R'` liên tục, giải mã và kiểm khớp `TrailerJSON`, kiểm `stream_sha256`, kiểm khớp kích thước thực tế từng tệp trên Staging, kiểm **0 byte dư** sau Trailer `'T'`.
2. **Kiểm tra chéo B2 (với thư mục sao lưu `{data.enc, metadata.json}`):** Trước khi hợp nhất Staging vào đích, đối chiếu `metadata.json` bên ngoài với `HeaderJSON` và `TrailerJSON` đã giải mã (hoặc bộ đếm giải mã với `YAO1` cũ). Sai lệch sẽ ném `InvalidArchiveError` / `MetadataMismatchError` và hủy Staging mà không sửa đích.
3. **Kiểm tra an toàn đích trước Commit:**
   - Từ chối Path Traversal (`..`, `\`, `\x00`, đường dẫn tuyệt đối, ký tự ổ đĩa).
   - Trên Windows hoặc phân vùng Windows/NTFS (bao gồm `/mnt/<drive>` trên WSL): từ chối Alternate Data Streams (`:`), ký tự cấm (`< > : " | ? *`), tên thiết bị dành riêng (`CON`, `PRN`, `AUX`, `NUL`, `COM1..9`, `LPT1..9`) và tên kết thúc bằng dấu `.` hoặc khoảng trắng.
   - Từ chối symlink, junction và NTFS reparse point tại thư mục đích và mọi nhánh cha bị ghi qua.
   - Phát hiện va chạm tên không phân biệt hoa thường (`casefold()`) khi đích nằm trên hệ thống tệp case-insensitive (hoặc trùng khác hoa-thường tại đích).
   - Tiền kiểm toàn bộ xung đột tệp/thư mục (`overwrite=False`).
4. **Hợp nhất & Best-Effort Rollback:** Khi pha hợp nhất gặp lỗi giữa chừng (hết đĩa, mất quyền ghi, lỗi I/O), thực hiện hoàn tác theo thứ tự ngược về dữ liệu trước commit. Nếu hoàn tác thành công, dọn thư mục tạm hoàn tác và báo lỗi ghi; nếu hoàn tác cũng thất bại, **tuyệt đối giữ lại thư mục hoàn tác (`.yao-rollback-*`)** và báo rõ vị trí dữ liệu gốc còn được bảo toàn. *(Không tuyên bố atomic restore hay rollback tuyệt đối trên mọi lỗi phần cứng/OS.)*

---

## 7. Chuẩn hóa Trạng thái Tác vụ & Trạng thái Xác thực

- **`task_status` (kết quả tác vụ):** `success` | `partial_success` (tạo bản sao xong nhưng `skipped > 0`) | `failed` | `cancelled`.
- **`verification_status` (trạng thái xác thực archive):** `verified` (YAF/YAO2 hợp lệ toàn gói) | `legacy_unverified` (YAO1 đọc hợp lệ từng bản ghi nhưng thiếu manifest toàn gói) | `verification_failed` (lỗi mật mã/xác thực) | `not_verified` (chưa xác thực toàn gói, ví dụ chỉ xem trước Header).

---

## 8. Tương thích `YAO1`, Thư mục B2 & Giới hạn còn tồn tại

- **`YAO1` cũ:** vẫn đọc qua `restore_backup()`, `verify_archive()`, `restore_folder_backup()` và CLI; kiểm `plaintext_length <= chunk_size`; **không** áp hồi tố mật khẩu >= 12 ký tự; nếu KDF vượt trần mới (`t>10` hoặc `m>256 MiB` hoặc `p>8` hoặc `t*m>1 GiB-pass`) nhưng còn trong trần cũ (`t<=20, m<=1 GiB, p<=16`), ném `LegacyKdfLimitError` yêu cầu xác nhận tường minh (`allow_legacy_high_kdf=True` / `--allow-high-kdf`).
- **Chính sách B2 cho thư mục sao lưu (`folder_backup.py`):** `metadata.json` v2 lưu `archive_id`, `created_at`, `files`, `directories`, `bytes_original`, `skipped`, `cipher`, `kdf`, `preview_verified=False` và **tuyệt đối không ghi `source_names`** ra plaintext.
- **Giới hạn bảo mật tự nhiên:** kích thước từng khung `ct_len` và tổng số khung `'R'` rò rỉ độ lớn xấp xỉ của dữ liệu; sức mạnh thực tế vẫn phụ thuộc độ phức tạp mật khẩu nếu tệp `.yaf` rơi vào tay kẻ tấn công ngoại tuyến; `del key` trong Python không đảm bảo xóa vật lý RAM tức thời.
