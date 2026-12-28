# Đánh Giá Kiến Trúc Mật Mã & Khả Năng Kiểm Chứng — Hệ Thống Yao (`v0.2.0` / `YAF v2`)

- **Phạm vi:** Đề tài 2 — *Xây dựng công cụ sao lưu và khôi phục dữ liệu có mã hóa* (`CLO4` chính, `CLO7` bổ trợ), học phần *Mật mã học và Chứng thực điện tử*.
- **Cơ sở đối chiếu:** Mã nguồn trực tiếp ([`yao/crypto.py`](../yao/crypto.py), [`yao/archive.py`](../yao/archive.py), [`yao/folder_backup.py`](../yao/folder_backup.py), [`yao/staging.py`](../yao/staging.py), [`yao/path_safety.py`](../yao/path_safety.py), [`yao/sources.py`](../yao/sources.py), [`yao/errors.py`](../yao/errors.py)), đặc tả mở [`docs/YAF_FORMAT_SPEC.md`](../docs/YAF_FORMAT_SPEC.md), bộ đọc độc lập [`docs/reference_yaf_reader.py`](../docs/reference_yaf_reader.py), giáo trình học phần (`Bài 1–9`) và các chuẩn `FIPS 197`, `NIST SP 800-38D`, `RFC 9106`, `RFC 5869`, `FIPS 180-4`.

---

## 1. Phân tích Kiến trúc Mật mã hiện hành

### 1.1. Dẫn xuất khóa từ mật khẩu — Argon2id (`yao/crypto.py::derive_key`)

- **Vai trò:** Chuyển đổi mật khẩu dạng chuỗi người dùng nhớ được (entropy thấp hơn nhiều so với khóa nhị phân ngẫu nhiên) thành `master_key` dài `32` byte (`256` bit) có chi phí tính toán lẫn bộ nhớ cao để làm chậm tấn công dò mật khẩu ngoại tuyến khi tệp `.yaf` rơi vào tay kẻ tấn công (Giáo trình Chương 7 §7.7).
- **Cấu hình mặc định tạo bản sao lưu mới (`KdfParams`):**
  - Thuật toán: `Type.ID` (`Argon2id` lai giữa Argon2i chống kênh kề truy cập bộ nhớ và Argon2d chống GPU/ASIC) qua `argon2-cffi` (`hash_secret_raw`).
  - `time_cost (t) = 3` vòng lặp, `memory_cost_kib (m) = 65536 KiB` (`64 MiB`), `parallelism (p) = 2` làn, `hash_length = 32` byte.
  - `salt = os.urandom(16)` (`16` byte CSPRNG mới cho mỗi bản sao, lưu dưới dạng Base64 trong `header_bytes`).
  - Chính sách mật khẩu sao lưu mới (`validate_new_backup_password`): tối thiểu **`12` ký tự** (chỉ áp dụng khi *tạo mới*, không áp hồi tố lên bản sao cũ để tránh làm người dùng mất quyền khôi phục dữ liệu lịch sử).
- **Căn cứ & khác biệt so với RFC 9106:**
  - RFC 9106 §4 đề xuất `t=1, m=2 GiB, p=4` cho cấu hình ưu tiên thứ nhất và `t=3, m=64 MiB, p=4` cho cấu hình hạn chế bộ nhớ đồng nhất. Yao giữ mức RAM `m=64 MiB` và `t=3` theo phương án hạn chế bộ nhớ, nhưng chọn **`p=2` làn thay vì `p=4`** nhằm cân bằng tải CPU trên máy trạm cá nhân mà vẫn duy trì độ cứng bộ nhớ `64 MiB`. Sự khác biệt này được ghi chú tường minh ngay trong docstring [`yao/crypto.py`](../yao/crypto.py) và [`docs/YAF_FORMAT_SPEC.md`](../docs/YAF_FORMAT_SPEC.md).
- **Chốt chặn tài nguyên từ Header không đáng tin cậy (`KdfParams.from_dict`):**
  - Trước khi giải mã bất kỳ dữ liệu nào, header ngoài chưa được xác thực. Vì vậy `yao/crypto.py` áp trần cứng khi đọc YAF v2 (và mặc định với `YAO1`): `1 <= time_cost <= 10`, `8192 KiB <= memory_cost_kib <= 262144 KiB` (`8 MiB .. 256 MiB`), `1 <= parallelism <= 8`, `hash_length == 32`, và tích `time_cost * memory_cost_kib <= 1048576` (`1 GiB-pass`). Dùng `_strict_int` chặn `bool` trong Python (`isinstance(True, int)`).
  - Nếu một tệp `YAO1` lịch sử hợp lệ có tham số vượt trần mới nhưng còn nằm trong trần cũ (`t <= 20`, `m <= 1 GiB`, `p <= 16`), hệ thống ném `LegacyKdfLimitError` và chỉ chạy KDF khi người dùng bật tường minh `allow_legacy_high_kdf=True` / `--allow-high-kdf`.
  - **Giới hạn tồn tại:** Ngưỡng `1 GiB-pass` vẫn cho phép kẻ tấn công ép ứng dụng tiêu tốn tới `~256 MiB` RAM và vài trăm mili-giây CPU trước khi phát hiện mật khẩu sai ở bước giải mã `AES-GCM`; nó giới hạn mức DoS chứ không triệt tiêu hoàn toàn chi phí một lần KDF.

### 1.2. Phân tách khóa — HKDF-SHA256 (`yao/crypto.py::derive_archive_keys`, RFC 5869)

- **Mục đích:** Tuân thủ nguyên tắc tách khóa theo vai trò (*Key Separation*): tuyệt đối không dùng cùng một khóa trực tiếp cho cả hai ngữ cảnh mật mã độc lập (mã hóa luồng bản ghi dữ liệu vs niêm phong trailer tổng hợp) và ràng buộc mọi khóa con vào đúng phần header công khai của gói.
- **Công thức hiện thực:**
  - $\text{header\_hash} = \text{SHA-256}(\text{header\_bytes})$ (băm đúng chuỗi byte JSON gốc đã ghi trong archive).
  - $\text{enc\_key} = \text{HKDF-SHA256}(\text{IKM}=\text{master\_key},\ \text{salt}=\text{header\_hash},\ \text{info}=\texttt{b"YAO2-RECORD-AEAD"},\ L=32)$.
  - $\text{manifest\_key} = \text{HKDF-SHA256}(\text{IKM}=\text{master\_key},\ \text{salt}=\text{header\_hash},\ \text{info}=\texttt{b"YAO2-TRAILER-AEAD"},\ L=32)$.
- **Domain Separation & Dọn tham chiếu:** Nhãn `info` khác nhau bảo đảm `enc_key != manifest_key` dù xuất phát từ cùng `master_key`; `salt = header_hash` ràng buộc khóa con vào toàn bộ cấu hình KDF, `chunk_size` và `archive_id`. Sau khi tạo hai khóa con, `master_key` được giải phóng tham chiếu trong khối `finally` (`del master_key`).

### 1.3. Mã hóa xác thực — AES-256-GCM (`yao/crypto.py`, `yao/archive.py`)

- **Chuẩn tham chiếu:** `FIPS 197` (AES-256) và `NIST SP 800-38D` (GCM — kết hợp chế độ CTR tạo dòng khóa với hàm băm đại số $\text{GHASH}$ trên $\text{GF}(2^{128})$ sinh thẻ xác thực `128-bit`; Giáo trình Chương 4 §4.6.4).
- **Cơ chế hoạt động trong YAF v2:**
  - Chia dữ liệu từng tệp theo luồng thành các khối có kích thước tối đa `chunk_size` (`64 KiB .. 16 MiB`, mặc định `1 MiB`) để tránh nạp toàn bộ tệp lớn vào RAM.
  - Khung dữ liệu/thư mục `'R'` (`seq_idx = 0 .. N - 1`): dùng `enc_key`, nonce 96-bit **tất định** $\texttt{b"Y2RC"} \parallel \text{U64}(\text{seq\_idx})$ (`NIST SP 800-38D §8.2.1`), `AAD = header_hash || frame_prefix_R` (`32 + 13 = 45` byte), sinh `ciphertext || tag(16B)` trên `plaintext_R` (`INNER_RECORD(19B) || path_utf8 || data_bytes`).
  - Khung kết thúc Trailer `'T'` (`seq_idx = N`): dùng `manifest_key`, nonce 96-bit tất định $\texttt{b"Y2TR"} \parallel \text{U64}(N)$, `AAD = header_hash || frame_prefix_T` (`45` byte).
- **Vì sao chọn Deterministic Nonce ở YAF v2 thay vì Random Nonce như YAO1:**
  - Theo Giáo trình Chương 5 và `NIST SP 800-38D §8.2.1`, việc ghép `enc_key`/`manifest_key` duy nhất cho mỗi archive (`salt` 16B + `archive_id` 16B CSPRNG mới) cùng bộ đếm đơn điệu `seq_idx` bị chặn cứng tại `MAX_RECORDS = 2^32` và `MAX_ARCHIVE_BYTES = 2^42` (`4 TiB`) bảo đảm về mặt toán học cặp `(key, nonce)` **không bao giờ trùng lặp** trong cùng một phiên bản archive (và vượt qua giới hạn $2^{32}$ khối của sinh nonce ngẫu nhiên).
  - Việc sửa `1` bit ở ciphertext, nonce, tag hay AAD đều làm `AESGCM.decrypt()` ném `InvalidTag` -> Yao chuyển sang `AuthenticationError` và hủy bỏ ngay (không ghi bản rõ ra thư mục đích).
- **Phân biệt AEAD Tag vs Chữ ký số (Giáo trình Chương 8):** Thẻ GCM 16 byte là **MAC đối xứng**, chỉ chứng minh tính toàn vẹn và nguồn gốc đối với những ai nắm giữ cùng khóa/mật khẩu (`enc_key`/`manifest_key`), **không** phải chữ ký số khóa bất đối xứng và **không** mang lại thuộc tính chống chối bỏ pháp lý trước bên thứ ba độc lập.

### 1.4. Hàm băm SHA-256 (`yao/archive.py`, FIPS 180-4)

SHA-256 được sử dụng với **3 vai trò rành mạch** trong Yao:
1. **Ràng buộc Header (`header_hash = SHA-256(header_bytes)`):** làm muối cho HKDF-SHA256 và làm phần tiền tố của mọi AAD (`header_hash || frame_prefix`).
2. **Băm luồng khung toàn gói (`stream_sha256`):** tính tích lũy trên $\texttt{b"YAO2"} \parallel \text{U32}(\text{len}(\text{header})) \parallel \text{header\_bytes} \parallel \sum_{i=0}^{N-1}(\text{frame\_prefix}_{R,i} \parallel \text{ct\_and\_tag}_{R,i})$, rồi niêm phong bằng `manifest_key` trong Trailer `'T'` và đối chiếu bằng `hmac.compare_digest()`. Nhờ đó ngăn chặn mọi thao tác xóa trọn vẹn bản ghi cuối/đầu, chèn hoặc thay thế chuỗi bản ghi mà từng thẻ GCM đơn lẻ không nhìn thấy toàn cục. *(Lưu ý: do Trailer `'T'` đã sử dụng `AES-GCM` với `manifest_key`, tính an toàn chống giả mạo của `stream_sha256` đến từ việc giá trị digest nằm trong bản mã xác thực AEAD, không phải từ hash trần.)*
3. **Kiểm chứng đầu cuối dữ liệu khôi phục (End-to-End Parity Verification):** các bộ kiểm thử tích hợp và benchmark tính `SHA-256` trên từng tệp nguồn và từng tệp sau khôi phục để chứng minh tính toàn vẹn dữ liệu byte-for-byte.

### 1.5. Authenticated Trailer `'T'` & So sánh YAO1 vs YAF v2 vs Folder B2

| Thuộc tính bảo vệ | `YAO1` (Di sản, v1) | Thư mục B2 cũ (`data.enc + metadata.json`) | `YAF v2` (`.yaf`, magic `b"YAO2"`) |
|---|---|---|---|
| **Xác thực từng chunk AES-GCM** | Có (`nonce` ngẫu nhiên 12B/record) | Tùy payload (`YAO1` hoặc `YAO2`) | Có (`nonce` tất định theo `seq_idx`) |
| **Che giấu tên tệp, kích thước, `source_names`** | **Không** — nằm ở AAD plaintext trong `data.enc` | `metadata.json` v2 loại bỏ `source_names`, gán `preview_verified=False` | **Có** — toàn bộ đường dẫn/kích thước/nguồn nằm trong ciphertext `'R'` và `'T'` |
| **Phát hiện xóa trọn vẹn tệp/thư mục hoặc cắt ngắn về 0 bản ghi** | **Không** (`b"E"` 1 byte trần không xác thực) | Nếu payload là `YAO2` thì Có; nếu `YAO1` thì Không | **Có** — `stream_sha256`, `record_count`, `files`, `directories`, `bytes_original` trong Trailer `'T'` |
| **Phát hiện hoán đổi thứ tự hoặc nhân bản bản ghi `'R'`** | **Không** kiểm chặt thứ tự toàn cục giữa các tệp | Tùy payload | **Có** — `seq_idx` tăng đơn điệu `0..N-1` + `stream_sha256` |
| **Phát hiện dữ liệu dư sau dấu kết thúc** | Có (`handle.read(1) != b""`) | Có | Có (sau Trailer `'T'`) |
| **Chặn RAM DoS trước `AESGCM.decrypt`** | Đã vá `plaintext_length <= chunk_size` | Kế thừa lớp giải mã payload | Kiểm biên `ct_len <= chunk_size + 32803` + `TRAILER_LIMIT` trước đọc vào RAM |
| **Trạng thái xác thực báo ra ngoài** | `legacy_unverified` (cảnh báo tường minh) | `verified` nếu payload YAF v2 & khớp B2; `legacy_unverified` nếu YAO1 | `verified` (`package_integrity_verified = True`) |

### 1.6. Phân biệt Thuật toán chuẩn vs Thiết kế Giao thức/Định dạng của Yao

| Lớp | Thành phần | Bản chất | Ghi chú đánh giá chuyên môn |
|---|---|---|---|
| **Thuật toán mật mã chuẩn hóa (Standard Primitives)** | `AES-256-GCM` (`FIPS 197`, `NIST SP 800-38D`), `Argon2id` (`RFC 9106`), `HKDF-SHA256` (`RFC 5869`), `SHA-256` (`FIPS 180-4`) | Thực hiện 100% qua thư viện chuẩn (`cryptography==51.0.1`, `argon2-cffi==25.1.0`), không tự viết mã hóa khối/hàm băm/KDF | Đúng quy tắc không tự chế thuật toán; `pip-audit 2.10.1` xác nhận `0` lỗ hổng trên `14/14` gói sau khi ghim `cryptography==51.0.1`. |
| **Định dạng & Giao thức do Yao thiết kế (Custom Format / Protocol)** | Định dạng nhị phân `YAF v2` (Header JSON 6 khóa, `INNER_RECORD >cHQII`, khung `'R'`/`'T'`, nonce prefix `Y2RC`/`Y2TR`, `stream_sha256`, staging `0o700` + best-effort rollback, kiểm chéo B2) | Cấu trúc tầng ứng dụng tự thiết kế để ghép nối các primitive vào bài toán sao lưu tệp theo luồng | **Dùng thuật toán chuẩn KHÔNG đồng nghĩa hệ thống tự động an toàn:** chính `YAO1` trước đây đã dùng `Argon2id` và `AES-256-GCM` chuẩn nhưng vẫn mắc lỗ hổng xóa tệp không bị phát hiện (`FIND-001`), lộ tên tệp plaintext (`FIND-003`) và nguy cơ RAM DoS trước giải mã (`FIND-002`). Thiết kế YAF v2 khắc phục các lỗ hổng tầng định dạng này. |

---

## 2. Kiểm chứng Tính đúng đắn & Đánh giá Tính độc lập của Kiểm thử

### 2.1. Đối chiếu Test Vector, Đặc tả và Mã nguồn

1. **AES-256-GCM (`tests/test_archive.py::test_nist_sp800_38d_aes_256_gcm_test_vectors`):** Đối chiếu chính xác **NIST SP 800-38D Test Case 15** (AAD rỗng, plaintext 64B) và **Test Case 16** (AAD 20B, plaintext 60B) với tag 16 byte kỳ vọng `b094dac5...` và `76fc6ece...`; chứng minh sửa 1 byte AAD ném `InvalidTag`.
2. **Argon2id (`tests/test_archive.py::test_rfc9106_argon2id_vector_and_cross_implementation`):** Xác minh vector **RFC 9106 §5.3** (`0d640df58d78766c...`) và đối chiếu chéo `yao.crypto.derive_key` (`argon2-cffi`) với `cryptography.hazmat.primitives.kdf.argon2.Argon2id` (OpenSSL/Rust backend) cho cùng bộ tham số mặc định của Yao (`t=3, m=65536, p=2`) — hai thư viện độc lập cho kết quả giống nhau từng byte.
3. **HKDF-SHA256 (`tests/test_yaf_format.py::test_rfc5869_hkdf_sha256_appendix_a_vectors_and_yao_key_separation`):** Kiểm chứng chính thức toàn bộ **3 Test Case của RFC 5869 Appendix A (`A.1` chuẩn, `A.2` đầu vào/đầu ra dài 80–82B, `A.3` salt/info rỗng)** trên `cryptography.HKDF(SHA256)` đồng thời đối chiếu độc lập `yao.crypto.derive_archive_keys` với cài đặt `HKDF-Extract`/`Expand` viết thuần bằng `hmac` chuẩn Python (`enc_key = 984842d6b9f55f095294f728a0f007326248fbcebc6f3b0b69162280a54abf0c`, `manifest_key = ddca9f29741d755396f53dcfea1e487386269d0762040991fc3c3a973d9e9648`, và 5 khóa con phân biệt theo `header_hash`).
4. **Tính nhất quán Đặc tả ↔ Core ↔ Reference Reader:**
   - Rà soát từng hằng số giữa [`docs/YAF_FORMAT_SPEC.md`](../docs/YAF_FORMAT_SPEC.md), [`yao/archive.py`](../yao/archive.py) và [`docs/reference_yaf_reader.py`](../docs/reference_yaf_reader.py): `MAGIC_YAO2 = b"YAO2"`, `HEADER_LIMIT = 128 KiB`, `TRAILER_LIMIT = 256 KiB`, `MIN/MAX_CHUNK_SIZE = 64 KiB .. 16 MiB`, `MAX_PATH_BYTES = 32 KiB`, `FRAME_PREFIX = ">cQI"`, `INNER_RECORD = ">cHQII"`, `Y2RC`/`Y2TR`, `stream_sha256`, `MAX_RECORDS = 2^32`, `MAX_ARCHIVE_BYTES = 2^42` đều khớp 100%.
   - Lỗi lệch wording `canonical_header` vs `header_bytes` đã được sửa ở `docs/TECHNICAL_DECISIONS.md` và xác minh bằng `test_stored_header_bytes_hashed_verbatim_not_recanonicalized` dùng header JSON thụt lề không chuẩn hóa thứ tự khóa.

### 2.2. Đánh giá trung thực: Kiểm thử hiện tại có độc lập hay cùng mắc một lỗi?

| Khía cạnh kiểm chứng | Mức độ độc lập thực tế | Nhận xét phản biện trung thực |
|---|---|---|
| **Primitive mật mã (`AES-GCM`, `Argon2id`, `HKDF`)** | **Độc lập cao** | Dùng trực tiếp Test Vector chuẩn quốc tế (`NIST SP 800-38D`, `RFC 9106`, `RFC 5869 Appendix A.1–A.3`) và hai engine độc lập (`argon2-cffi` vs OpenSSL `cryptography`; `cryptography.HKDF` vs `hmac` thuần Python) ngay trong bộ kiểm thử tự động (`64` ca). |
| **Luồng nhị phân YAF (`create_backup` vs reader)** | **Độc lập có kiểm soát** | [`docs/reference_yaf_reader.py`](../docs/reference_yaf_reader.py) **tuyệt đối không import bất kỳ module nào trong `yao/`**, tự triển khai lại theo văn bản `YAF_FORMAT_SPEC.md`. Ngoài ra, `test_structured_yaf_reference_test_vector` và `test_stored_header_bytes_hashed_verbatim_not_recanonicalized` **tự lắp ráp byte YAF bằng tay** không qua `create_backup()`, ngăn chặn việc writer & reader dùng chung một hàm sai sót. **Điểm lưu ý:** cả Core và Reference Reader đều được cùng tác giả viết từ cùng một bản `YAF_FORMAT_SPEC.md`; nếu cần xác minh độc lập tuyệt đối hơn nữa sẽ cần bên thứ 3 viết reader bằng ngôn ngữ khác (ví dụ Rust/Go) chỉ đọc `YAF_FORMAT_SPEC.md`. |
| **Tương thích ngược di sản (`YAO1`, Folder B2, YAO2 cũ)** | **Độc lập thật với mã lịch sử** | Đã tái lập tạo archive `YAO1` & Folder cũ từ đúng `git archive HEAD yao` (`7bb4581`) và `YAO2` từ `checkpoint_pre_refactor_files.tar`, sau đó đọc/khôi phục kiểm chứng SHA-256 trên phiên bản hiện hành ([`artifacts/validation/yaf_backward_compat.txt`](../artifacts/validation/yaf_backward_compat.txt)). |
| **Đường dẫn Windows/NTFS & Đóng gói `.exe`** | **Kiểm chứng thực trên Windows 11** | Đã chạy trực tiếp `unittest` (`64 ran, 2 POSIX skip`, `cryptography==51.0.1`) và chạy E2E trên `Yao.exe` / `yao-cli.exe` + `qwindows.dll` tại Windows 11 NTFS thực tế, phát hiện & sửa lỗi thật như case-collision staging và 8.3 short paths. Riêng thao tác click chuột thực qua UI `.exe` chưa tự động hóa bằng WinUI/pywinauto (GUI flow chạy bằng `.venv-win` `MainWindow` trên `qwindows`). |

---

## 3. Các kịch bản kiểm thử trọng tâm theo yêu cầu học phần (Lần 2 & Lần 3)

Bộ kịch bản dưới đây được chọn lọc từ `64` ca kiểm thử tự động đã chạy đạt trên cả Linux (`17.807s`) và Windows 11 (`22.094s`) cùng thực nghiệm benchmark đa lượt (`cryptography==51.0.1`), bảo đảm đạt **>= 3 ca mật mã cho Lần 2** (`KB-03`, `KB-04`, `KB-05`, `KB-06`, `KB-07`) và **>= 5 ca gồm >= 3 tình huống bảo mật cho Lần 3** (toàn bộ `KB-01..KB-10`).

| Mã kịch bản | Giai đoạn học phần | Mục tiêu | Dữ liệu đầu vào | Điều kiện thực hiện | Kết quả kỳ vọng | Kết quả thực tế | Minh chứng | Kết luận |
|---|---|---|---|---|---|---|---|---|
| **`KB-01`** | Lần 3 (Thông thường) | Sao lưu và khôi phục dữ liệu thông thường khớp bit | Tệp văn bản UTF-8, nhị phân `data.bin`, tệp 0 byte; mật khẩu `>= 12` ký tự | Linux WSL2 & Windows 11 NTFS; `chunk_size=64 KiB` và mặc định `1 MiB` | Tạo tệp `.yaf` đơn, không rò `source_names`, khôi phục khớp 100% SHA-256 | Tạo & khôi phục đạt `verification_status="verified"`, SHA-256 khớp 100% | `test_backup_and_restore_directory`, `test_yaf_single_file_backup_verify_restore_and_no_external_metadata`, `win_artifact_smoke.txt` | **Đạt** |
| **`KB-02`** | Lần 3 (Thông thường) | Bảo toàn cấu trúc thư mục đa cấp & tên Unicode | Cây thư mục có `nested/empty_dir/`, tên tệp tiếng Việt Unicode, tệp rỗng 0 byte | Chạy qua Core API, CLI `yao-cli` và Desktop GUI | Giữ nguyên thư mục con rỗng, cấp thư mục, tên UTF-8 và tệp 0B | Toàn bộ cấu trúc cây & tệp 0B khôi phục nguyên vẹn (kiểm đối chiếu tập `dir:` & `file:` SHA-256) | `test_empty_file_is_preserved`, `test_desktop_backup_defaults_to_yaf_verify_restore_and_dashboard_telemetry` | **Đạt** |
| **`KB-03`** | Lần 2 (Mật mã) & Lần 3 (Bảo mật) | Đối chiếu vector chuẩn quốc tế & Xử lý sai mật khẩu | NIST SP 800-38D TC 15–16; RFC 9106 §5.3; RFC 5869 Appendix A.1–A.3; mật khẩu sai khi mở `.yaf` thật | Linux `.venv` & Windows `.venv-win` + `yao-cli.exe verify` | Bản mã/tag khớp bit NIST; khóa Argon2id khớp RFC & OpenSSL; HKDF khớp RFC 5869 & `hmac` thuần; mật khẩu sai ném `AuthenticationError` / exit `2`, đích sạch | Toàn bộ vector khớp 100%; sai mật khẩu bị từ chối ngay (`AuthenticationError`, CLI `rc=2`), không tạo tệp tại đích | `test_nist_sp800_38d_aes_256_gcm_test_vectors`, `test_rfc9106_argon2id_vector_and_cross_implementation`, `test_rfc5869_hkdf_sha256_appendix_a_vectors_and_yao_key_separation`, `test_wrong_password_is_rejected`, `win_artifact_smoke.txt` | **Đạt** |
| **`KB-04`** | Lần 2 (Mật mã) & Lần 3 (Bảo mật) | Phát hiện sửa ciphertext, authentication tag hoặc Header | Lật 1 bit cuối khung dữ liệu/tag (`^= 0x01`), sửa `archive_id` trong Header `.yaf` | Khôi phục bằng đúng mật khẩu | GCM tag hoặc `header_hash` phát hiện ngay, ném `AuthenticationError`, đích sạch | Ném `AuthenticationError` ở cả Core (`restore_backup`) và Reference Reader (`ReferenceAuthError`) | `test_modified_archive_is_rejected`, `test_structured_yaf_reference_test_vector`, `test_full_package_integrity_attacks_all_rejected` (`p6`) | **Đạt** |
| **`KB-05`** | Lần 2 (Mật mã) & Lần 3 (Bảo mật) | Phát hiện xóa trọn vẹn record hoặc đảo thứ tự / nhân bản khung | Tệp `.yaf` có `>= 6` khung: cắt bỏ `frames[0]` (xóa hẳn 1 tệp/thư mục), đảo `frames[0] ↔ frames[1]`, nhân bản `frames[0]` | Chia tách khung nhị phân chuẩn `FRAME_PREFIX`, giải mã đúng mật khẩu | Phát hiện mất liên tục `seq_idx` hoặc sai `stream_sha256`/trailer counts; ném `InvalidArchiveError` / `AuthenticationError` | Mọi biến thể xóa trọn vẹn record, đảo thứ tự, nhân bản đều bị từ chối trước commit | `test_full_package_integrity_attacks_all_rejected` (`drop1`, `swapped`, `dup`) | **Đạt** |
| **`KB-06`** | Lần 2 (Mật mã) & Lần 3 (Bảo mật) | Phát hiện archive bị cắt ngắn hoặc ghép dữ liệu dư | Cắt bỏ Trailer `'T'`, xóa toàn bộ `'R'` giữ mỗi `'T'`, cắt cụt 50 byte cuối, nối thêm `\x00` sau `'T'` | Xác thực qua cả Core và Reference Reader | Từ chối hết bằng `InvalidArchiveError` / `ReferenceFormatError`; không commit file nào vào đích | Cả 4 kịch bản cắt ngắn/dư byte bị chặn 100%, thư mục đích và staging dọn sạch | `test_full_package_integrity_attacks_all_rejected` (`no_trailer`, `only_trailer`, `mid_trunc`, `trailing`), `test_staging_directory_permissions_and_reference_reader_never_commits_unverified` | **Đạt** |
| **`KB-07`** | Lần 3 (Bảo mật) | Chống giả mạo metadata ngoài (B2) & giả độ dài gây RAM DoS | Sửa `files`/`bytes_original`/`archive_id` trong `metadata.json`; tạo frame `ct_len = 128 MiB` sparse, header `chunk_size=1024`, khóa JSON trùng, `t=11`/`m=512 MiB`/`bool` | Chạy có `tracemalloc` và kiểm trước `_read_exact` | B2 ném `MetadataMismatchError`; RAM DoS bị chặn với đỉnh Python heap `< 4 MiB` bằng `InvalidArchiveError` | B2 mismatch bị chặn trước commit; `forged_yaf` & `forged_yao1` đều fail `< 4 MiB` heap | `test_b2_folder_metadata_policy_privacy_and_pre_commit_mismatch_rejection`, `test_frame_and_header_input_bounds_prevent_ram_dos`, `test_kdf_tight_bounds_budget_and_password_policy` | **Đạt** |
| **`KB-08`** | Lần 3 (Bảo mật) | Chặn đường dẫn thoát đích, symlink/junction, tên Win32 & case-collision | `../escape.txt`, `/etc/passwd`, `C:\...`, `\x00`, đích là symlink/NTFS junction, `CON.txt`, `file:ads`, `trailing.`, `Report.txt` vs `report.txt` | Kiểm nghiệm trên Linux `ext4` và Windows 11 `NTFS` (kể cả `mklink /J`) | Mọi đường dẫn nguy hiểm ném `UnsafePathError`; xung đột `overwrite=False` ném `FileExistsError` không ghi dở | 100% bị từ chối trước commit, không ghi tệp một phần vào đích | `test_unsafe_relative_paths_rejected_against_traversal`, `test_symlink_reparse_point_windows_rules_and_case_collision_protections`, `test_existing_file_and_partial_restore_conflict_protection` | **Đạt** |
| **`KB-09`** | Lần 3 (An toàn thực thi) | Xử lý lỗi I/O giữa quá trình commit & cơ chế best-effort rollback | Đích chứa dữ liệu cũ bị ghi đè (`alpha.txt`, `beta.bin`); mô phỏng lỗi `ENOSPC` giữa chừng commit, và mô phỏng lỗi kép `EACCES` khi rollback | Mock `_move_or_copy_replace` ném `OSError` / `PermissionError` khi đang hợp nhất | Rollback thành công phục hồi nguyên gốc và dọn `.yao-rollback-*`; rollback thất bại ném `RollbackFailedError` và **giữ nguyên `.yao-rollback-*`** | Cả 2 pha rollback thành công & bảo toàn dữ liệu khi rollback thất bại (cộng thêm hủy tác vụ giữaừng) đều đạt đúng kỳ vọng | `test_mid_commit_failure_triggers_full_best_effort_rollback`, `test_failed_rollback_preserves_rollback_directory_and_reports_paths`, `test_cancel_during_restore_decrypt_and_mid_commit` | **Đạt** |
| **`KB-10`** | Lần 3 (Hiệu năng đề tài) | Benchmark đa lượt ở `>= 3` mức dung lượng & kiểm SHA-256 | Dữ liệu hỗn hợp ở **5 mức** (`1, 10, 50, 100, 250 MiB`, `repeats=3`) và **4 profiles** (`mixed, single_large, many_small, deep_tree`) | Linux WSL2 `ext4` (`benchmark.py`, `cryptography==51.0.1`), đo `KDF`, `Encrypt I/O`, `Verify`, `Decrypt`, `Merge`, `Peak Py Heap`, `Overhead` | Đủ tối thiểu 3 mức dung lượng, phân rã từng công đoạn, `bytes_match = True` | Cả 5 mức (`0.1139s..1.0002s` backup; `0.1026s..0.9559s` restore; `Peak Py = 2.24–4.01 MiB`) & 4 profiles đều `bytes_match = True` | [`benchmark_mixed_sizes.csv`](../artifacts/benchmarks/benchmark_mixed_sizes.csv), [`benchmark_profiles.csv`](../artifacts/benchmarks/benchmark_profiles.csv), [`yaf_latency_and_breakdown.png`](../artifacts/benchmarks/yaf_latency_and_breakdown.png) | **Đạt** |

---

## 4. Tổng hợp các hạng mục đã hoàn tất ở Final System Freeze & Phạm vi đồng bộ báo cáo `.docx` v2

Các hạng mục kỹ thuật đề xuất sau kiểm toán đã được hoàn tất và kiểm chứng đầy đủ trong đợt Final System Freeze:

1. **Đã đóng `REL-DEP-001`:** Ghim cố định `cryptography==51.0.1` trong `requirements.txt`, tái kiểm toán `pip-audit 2.10.1` đạt **`No known vulnerabilities found`** (`0` lỗ hổng / `14` gói), chạy lại toàn bộ `64` ca kiểm thử trên Linux & Windows 11, tương thích ngược `YAO1`/`YAF` và rebuild + smoke test `Yao.exe`/`yao-cli.exe`.
2. **Đã tích hợp KAT `RFC 5869 Appendix A.1–A.3`:** Bổ sung `test_rfc5869_hkdf_sha256_appendix_a_vectors_and_yao_key_separation` vào `tests/test_yaf_format.py`, nâng tổng số lên **`64` ca kiểm thử tự động**.
3. **Đồng bộ báo cáo học thuật sang bản v2 tách biệt (`reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`):** Bảo toàn nguyên bản tệp `.docx` gốc `dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx`, đồng thời đồng bộ toàn bộ `YAF v2`, 7 sơ đồ mới, 5 ảnh chụp thật, benchmark đa lượt mới và đóng trọn `FIND-014..019` trên phiên bản `v2.docx` kèm `reports/YAO_FINAL_REPORT_CHANGELOG.md`.
