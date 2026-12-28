# Hướng Dẫn Bảo Vệ Đồ Án & Trả Lời Phản Biện — Hệ Thống Yao (`v0.2.0` / `YAF v2`)

> Tài liệu chuẩn bị trực tiếp cho phần hỏi đáp chuyên môn **Đề tài 2 (`CLO4` chính, `CLO7` bổ trợ)**. Mọi câu trả lời dưới đây đều đối chiếu đúng với mã nguồn ([`yao/crypto.py`](../yao/crypto.py), [`yao/archive.py`](../yao/archive.py), [`yao/staging.py`](../yao/staging.py)), [`docs/YAF_FORMAT_SPEC.md`](../docs/YAF_FORMAT_SPEC.md) và giáo trình học phần.

---

## 1. Giải đáp 11 câu hỏi phản biện mật mã cốt lõi

### Câu 1: Tại sao sử dụng `Argon2id` (thay vì `SHA-256` hoặc `PBKDF2`)?
- **Căn cứ lý thuyết (Giáo trình Chương 7 §7.7 & RFC 9106):** Mật khẩu người dùng thường có entropy thấp, không thể dùng trực tiếp làm khóa AES-256. Hàm băm đa dụng như `SHA-256` chạy quá nhanh (hàng tỷ phép băm/giây trên GPU) nên rất dễ bị vét cạn từ điển; `PBKDF2-HMAC-SHA256` tăng vòng lặp CPU nhưng chỉ cần vài kilobyte bộ nhớ nên vẫn bị phần cứng song song (GPU/ASIC/FPGA) tăng tốc mạnh.
- **Triển khai trong Yao (`yao/crypto.py`):** Yao dùng **Argon2id** (`Type.ID`, kết hợp Argon2i chống kênh kề truy cập bộ nhớ và Argon2d chống GPU/ASIC) qua `argon2-cffi` với `salt = os.urandom(16)` mới cho mỗi bản sao, `t=3`, `m=65536 KiB` (`64 MiB`), `p=2`, đầu ra `hash_length = 32` byte. Mỗi lần thử mật khẩu buộc kẻ tấn công chiếm dụng `64 MiB` RAM tốc độ cao. *(Yao chọn `p=2` thay vì `p=4` của RFC 9106 §4 nhằm giữ mượt CPU máy trạm cá nhân mà vẫn giữ nguyên chi phí bộ nhớ `64 MiB`.)*

### Câu 2: Tại sao đã có `Argon2id` lại bổ sung `HKDF-SHA256`?
- **Nguyên tắc Phân tách khóa (*Key Separation*, RFC 5869):** Từ một khóa gốc `master_key` (32 byte do Argon2id sinh ra — thao tác tốn ~`0,09s` và `64 MiB` RAM), YAF v2 cần ít nhất **hai ngữ cảnh mật mã độc lập**: một khóa để mã hóa/xác thực từng khung bản ghi dữ liệu `'R'` (`enc_key`), và một khóa riêng để niêm phong Trailer tổng kết `'T'` (`manifest_key`).
- **Triển khai (`yao/crypto.py::derive_archive_keys`):** Thay vì gọi Argon2id 2 lần (gây chậm gấp đôi) hoặc dùng chung 1 khóa (tăng nguy cơ nhầm lẫn ngữ cảnh / chồng nonce), Yao dùng `HKDF-SHA256` chỉ tốn vài micro-giây:
  - `salt = header_hash = SHA-256(header_bytes)` — gắn chặt cả hai khóa con vào toàn bộ header công khai của tệp `.yaf`.
  - Nhãn tách miền (*domain separation*): `info = b"YAO2-RECORD-AEAD"` cho `enc_key` và `info = b"YAO2-TRAILER-AEAD"` cho `manifest_key`. Ngay sau đó `master_key` bị xóa tham chiếu (`del master_key`).

### Câu 3: Tại sao chọn `AES-GCM` (AES-256-GCM) mà không chọn `AES-ECB` hay `AES-CBC`?
- **Căn cứ lý thuyết (Giáo trình Chương 4 §4.6 & §4.7, NIST SP 800-38D):**
  - `AES-ECB`: giữ nguyên các khối bản rõ giống nhau thành bản mã giống nhau -> lộ cấu trúc dữ liệu.
  - `AES-CBC`: chỉ bảo vệ tính bí mật, cần padding PKCS#7 (có thể dính Padding Oracle nếu lỗi xử lý giải mã) và không có tính toàn vẹn; nếu tự ghép thêm HMAC dễ mắc lỗi thứ tự (*MAC-then-Encrypt* vs *Encrypt-then-MAC*).
- **Lý do chọn `AES-256-GCM`:** Là chế độ **AEAD** chuẩn hóa (`NIST SP 800-38D`), thực hiện đồng thời mã hóa đối xứng tốc độ cao theo chế độ CTR (tận dụng tập lệnh phần cứng AES-NI/CLMUL) và xác thực toàn vẹn dữ liệu + AAD qua hàm băm đại số $\text{GHASH}$ sinh thẻ tag `128-bit` (16 byte) trong một chuẩn duy nhất, không cần padding.

### Câu 4: `Nonce` khác `Salt` như thế nào?
| Tiêu chí | `Salt` (trong Argon2id) | `Nonce` (trong AES-256-GCM) |
|---|---|---|
| **Vị trí sử dụng** | Đầu vào hàm dẫn xuất khóa `Argon2id(password, salt, ...)` | Đầu vào hàm mã hóa xác thực `AESGCM(key).encrypt(nonce, pt, aad)` |
| **Kích thước trong Yao** | `16 byte` (`128 bit`, `os.urandom(16)`) cho mỗi archive | `12 byte` (`96 bit`): YAF v2 dùng $\texttt{b"Y2RC"}/\texttt{b"Y2TR"} \parallel \text{U64}(\text{seq\_idx})$; YAO1 cũ dùng `os.urandom(12)` |
| **Mục tiêu bảo mật** | Chống bảng cầu vồng (rainbow table) và khiến cùng một mật khẩu ở 2 bản sao lưu khác nhau tạo ra 2 `master_key` hoàn toàn khác nhau | Đảm bảo **duy nhất trên từng cặp `(key, nonce)`** để không lặp dòng khóa CTR ($E_K(\text{Nonce} \parallel \text{ctr})$) và giữ an toàn thẻ GHASH |
| **Hậu quả nếu trùng** | 2 archive cùng mật khẩu sẽ sinh cùng `master_key` (giảm chống tiền tính toán) | **Thảm họa mật mã trong AES-GCM:** lộ XOR hai bản rõ ($C_1 \oplus C_2 = P_1 \oplus P_2$) và rò khóa xác thực nội bộ $H$, cho phép giả mạo thẻ GCM |

### Câu 5: `AAD` có được mã hóa không?
- **Trả lời thẳng: KHÔNG.** Trong AEAD (`AES-GCM`), **AAD (*Additional Authenticated Data*)** chỉ được **xác thực tính toàn vẹn** (đưa vào nhánh tính toán $\text{GHASH}$ để đóng dấu thẻ tag 16 byte), **không** được mã hóa bảo mật (kẻ tấn công vẫn đọc được nếu AAD chứa thông tin rõ).
- **Bài học sửa lỗi giữa `YAO1` và `YAF v2`:** Ở `YAO1` cũ, đường dẫn tệp và kích thước đặt ở bản rõ trong khung record và đưa vào `AAD` -> vẫn kiểm phát hiện sửa đổi nhưng **bị lộ tên tệp nhạy cảm** (`FIND-003`). Sang `YAF v2`, toàn bộ tên tệp, đường dẫn, kích thước được đưa vào **bên trong plaintext được mã hóa** (`INNER_RECORD || path_utf8 || data_bytes`), còn phần `AAD` (`45` byte = `header_hash || frame_prefix`) chỉ chứa mã băm Header và tiền tố khung (`'R'`/`'T'`, `seq_idx`, `ct_len`) — vừa giữ bảo mật tên tệp, vừa buộc bất kỳ thay đổi nào ở Header hoặc chỉ số khung cũng làm `AESGCM.decrypt` thất bại ngay.

### Câu 6: Tại sao xác thực từng `record` riêng lẻ là chưa đủ?
- **Lỗ hổng thực tế của thiết kế chỉ xác thực từng record (`FIND-001` ở `YAO1`):** Khi mỗi chunk `'R'` chỉ có thẻ GCM riêng mà không có ràng buộc chuỗi toàn cục:
  1. **Xóa trọn vẹn tệp/thư mục (Truncation / Record Deletion):** Kẻ tấn công cắt bỏ toàn bộ các record của một tệp nhạy cảm ở cuối (hoặc giữa nếu không có liên kết thứ tự) và giữ phần kết thúc `b"E"` không xác thực -> mọi record còn lại vẫn giải mã hợp lệ với tag GCM đúng, khiến người khôi phục mất dữ liệu mà hệ thống vẫn báo thành công.
  2. **Đảo thứ tự hoặc nhân bản bản ghi (Reordering / Duplication):** Nếu khung không khóa chặt số thứ tự liên tục toàn cục trên toàn archive, có thể hoán đổi hoặc lặp bản ghi.
  3. **Cắt ngắn toàn bộ archive về 0 tệp:** Chỉ còn Header + marker kết thúc trần vẫn có thể qua kiểm tra nếu thiếu manifest niêm phong tổng số tệp.

### Câu 7: `Trailer` giải quyết vấn đề gì?
Trailer `'T'` ở cuối tệp `.yaf` giải quyết đồng thời 4 bài toán toàn vẹn toàn gói:
1. **Xác thực kết thúc có mật mã:** Mã hóa & xác thực bằng `AES-256-GCM` dùng khóa tách biệt **`manifest_key`** (`nonce = b"Y2TR" + U64(final_seq_idx)`). Chỉ tồn tại duy nhất một `'T'` ở cuối, và sau `'T'` bắt buộc **0 byte dư** (`handle.read(1) == b""`).
2. **Ràng buộc toàn bộ chuỗi khung theo đúng thứ tự:** Chứa `stream_sha256` được tính tích lũy trên toàn bộ `MAGIC || U32(len(header)) || header_bytes` và từng cặp `(frame_prefix_R || ct_and_tag_R)` từ `0` đến `N - 1`. Bất kỳ thao tác xóa, chèn, lặp hay đảo vị trí dù một bản ghi hợp lệ nào đều làm `stream_sha256` sai khác và bị từ chối qua `hmac.compare_digest`.
3. **Khóa bộ đếm tổng thể:** Kiểm khớp `record_count == expected_seq`, `files`, `directories`, `bytes_original`, `skipped`.
4. **Bảo mật metadata tổng hợp:** Che giấu danh sách `source_names` và `created_at` bên trong bản mã Trailer `'T'` thay vì lộ bản rõ như `metadata.json` cũ.

### Câu 8: Làm thế nào chứng minh dữ liệu phục hồi chính xác?
Yao chứng minh ở hai tầng độc lập (tầng giao thức thực thi và tầng kiểm chứng thực nghiệm):
1. **Trong vận hành (`yao/archive.py::restore_backup`):**
   - Trước hết, mọi byte plaintext của từng chunk đều đi qua xác thực thẻ GCM `128-bit` (sai 1 bit bất kỳ là ném `AuthenticationError` ngay trong thư mục Staging riêng).
   - Thứ hai, `_StagedRecordWriter` kiểm tra thứ tự `chunk_index` đơn điệu của từng tệp, không vượt `expected_sizes`, và `finalize_and_verify()` kiểm kích thước thực tế từng tệp trên Staging.
   - Thứ ba, Trailer `'T'` xác thực `stream_sha256` + tổng số tệp/thư mục/byte gốc **trước khi** hợp nhất ra đích.
2. **Trong kiểm thử & benchmark (`tests/`, `yao/benchmark.py`):** Đối chiếu **SHA-256 toàn cây thư mục** giữa từng tệp nguồn gốc và từng tệp sau khôi phục (`bytes_match == True` across `1..250 MiB`, `4` profiles, và trên cả Linux lẫn Windows `Yao.exe`/`yao-cli.exe`).

### Câu 9: Điều gì xảy ra nếu archive bị cắt ngắn (*Truncated*)?
Xảy ra 1 trong 3 tình huống tùy vị trí cắt, **tất cả đều Fail-Closed và tuyệt đối không ghi tệp vào thư mục đích**:
- **Cắt ngay phần Header hoặc thiếu byte giữa một khung `'R'` / `'T'`:** `_read_exact()` không đọc đủ `header_size`, `FRAME_PREFIX.size` hoặc `ct_len` byte -> ném `InvalidArchiveError ("Archive ended unexpectedly")`.
- **Cắt bỏ hoàn toàn một hoặc nhiều bản ghi `'R'` ở cuối kèm mất luôn Trailer `'T'`:** vòng lặp đọc đến `EOF` khi chưa thấy `'T'` -> `_read_exact` ném `InvalidArchiveError`.
- **Cắt một bản ghi `'R'` nhưng vẫn giữ Trailer `'T'` hợp lệ từ gói gốc:** khi đến `'T'`, số thứ tự `seq_idx != expected_seq` -> ném `InvalidArchiveError ("Archive records are missing, duplicated, or out of order")` trước khi giải mã `'T'` (và ngay cả nếu cố đọc `'T'`, bộ đếm `record_count` + `stream_sha256` cũng không khớp). Staging tạm `.yao-restore-*` bị xóa sạch trong `finally`.

### Câu 10: Điều gì xảy ra nếu quên mật khẩu?
- **Không thể khôi phục dữ liệu (Không có Backdoor / Cửa hậu):** Theo đúng nguyên lý mật mã ứng dụng, mật khẩu không được lưu trong Header `.yaf`, không lưu trong `state.sqlite3` và không có máy chủ khôi phục khóa trung tâm. Tài khoản đăng nhập ứng dụng (cục bộ hay Google OIDC) **không thể** dùng để mở khóa archive.
- **Hành vi khi nhập sai mật khẩu:** Argon2id dẫn xuất ra `master_key` sai → `enc_key` / `manifest_key` sai → ngay tại khung đầu tiên `AESGCM.decrypt()` báo `InvalidTag` → ném `AuthenticationError ("Mật khẩu sai hoặc bản sao lưu đã bị thay đổi")` (CLI trả mã thoát `2`), thư mục đích hoàn toàn sạch. Lưu ý trong gói `test` / sử dụng thật: người dùng bắt buộc tự lưu giữ mật khẩu bảo vệ ở nơi an toàn.

### Câu 11: Hệ thống có những giới hạn an toàn nào (*Threat Model & Limitations*)?
1. **Ranh giới hệ điều hành & đầu cuối tin cậy:** Nếu máy tính đã bị nhiễm mã độc chiếm quyền `root`/`Administrator` hoặc cài keylogger ngay lúc người dùng gõ mật khẩu, Yao (chạy ở user-space) không thể ngăn đánh cắp mật khẩu hay đọc dữ liệu nguồn trước khi mã hóa.
2. **Quản lý khóa trong bộ nhớ CPython:** Do `str`/`bytes` trong Python là đối tượng bất biến (immutable) và chịu thu gom rác bởi GC, câu lệnh `del master_key, enc_key, manifest_key` giải phóng tham chiếu Python nhưng **không** bảo đảm xóa vật lý mọi bản sao trong RAM ngay tức thời như `explicit_bzero` trong C/Rust.
3. **Chất lượng mật khẩu do người dùng chọn:** Dù hệ thống bắt buộc tối thiểu `12` ký tự và cảnh báo khi điểm `< 40/100`, nếu người dùng cố tình chọn mật khẩu dễ đoán và để lọt tệp `.yaf`, kẻ tấn công ngoại tuyến vẫn có thể dò từ điển trong giới hạn tốc độ của `Argon2id (64 MiB, t=3)`.
4. **Tính nguyên tử & rollback hệ thống tệp là *Best-Effort*:** Quá trình Staging ngăn 100% lỗi xác thực/mật khẩu chạm vào đích; nhưng nếu mất điện đột ngột ngay giữa loạt lệnh `os.replace` trong pha hợp nhất (`overwrite=True`), tính nhất quán phụ thuộc vào hoàn tác best-effort (`.yao-rollback-*`) và journal của hệ thống tệp OS.
5. **Di sản `YAO1` & rò rỉ kích thước gần đúng:** Bản sao `YAO1` cũ không có Trailer `'T'` nên chỉ đọc ngược với nhãn `legacy_unverified`; ngay cả `YAF v2` vẫn giữ các tham số công khai trong Header (`salt`, `KdfParams`, `chunk_size`, `archive_id`) và tổng độ dài bản mã gợi ý gần đúng dung lượng dữ liệu gốc. *(Về phụ thuộc phần mềm, bản chốt cuối đã ghim `cryptography==51.0.1` đạt `0` lỗ hổng trên `pip-audit 2.10.1`.)*

---

## 2. Kịch bản Demo 4 phút tại buổi bảo vệ (Lệnh thực tế đã kiểm chứng)

1. **Chứng minh độc lập Core & Test Vectors (30s):**
   ```bash
   .venv/bin/python -c 'import sys, yao.archive, yao.cli; assert "PySide6" not in sys.modules; print("CORE_OK")'
   .venv/bin/python -m unittest tests.test_archive.ArchiveTests.test_nist_sp800_38d_aes_256_gcm_test_vectors tests.test_archive.ArchiveTests.test_rfc9106_argon2id_vector_and_cross_implementation tests.test_yaf_format.YafFormatAndCoreTests.test_rfc5869_hkdf_sha256_appendix_a_vectors_and_yao_key_separation -v
   ```
2. **Demo CLI độc lập + Tương tác Reference Reader (90s):**
   - Dùng `yao-cli` (hoặc `yao-cli.exe` trên Windows) chạy `backup` tạo tệp `.yaf` từ thư mục có tệp Unicode & thư mục con rỗng; chạy `info` chỉ ra nhãn `preview_verified: false`; chạy `verify` bằng mật khẩu sai (`rc=2`) rồi đúng mật khẩu (`verification_status: verified`).
   - Dùng chương trình đọc độc lập [`docs/reference_yaf_reader.py`](../docs/reference_yaf_reader.py) giải nén chính tệp `.yaf` đó để chứng minh đặc tả mở không khóa chặt mã nguồn UI.
3. **Demo Desktop GUI PySide6 + Kiểm thử tấn công toàn gói (90s):**
   - Chạy `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest tests.test_yaf_format -v` (hoặc lật 1 bit / nối byte dư trực tiếp trên tệp `.yaf` thử nghiệm và mở lại trong Tab Khôi phục của Yao Desktop để xem báo lỗi + đích không có tệp rác).
   - Mở Tab Lịch sử & Dialog Benchmark chỉ ra 2 trạng thái độc lập (`task_status` & `verification_status`) cùng kết quả đo đa lượt `1–250 MiB`.
