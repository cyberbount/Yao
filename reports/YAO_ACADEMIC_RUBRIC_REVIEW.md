# Đánh Giá Nghiệm Thu 30 Tiêu Chí Học Phần — Hệ Thống Yao (`v0.2.0` / `YAF v2`)

## 1. Quy ước phương pháp luận & Lưu ý minh bạch

1. **Nguồn bộ tiêu chí:** Trích xuất trực tiếp từ Bảng 1–4 trong [`document/nguon/de_tai_01_10.docx`](../document/nguon/de_tai_01_10.docx) và [`document/nguon/de_tai_16_25.docx`](../document/nguon/de_tai_16_25.docx) (Đề tài 2 / Đề tài 17: *Xây dựng công cụ sao lưu và khôi phục dữ liệu có mã hóa*), mỗi lần kiểm tra gồm `10` tiêu chí × `1` điểm = `10` điểm.
2. **Thang chấm chuẩn theo yêu cầu:**
   - `1,00`: Đáp ứng đầy đủ, chạy đúng, có minh chứng rõ ràng.
   - `0,75`: Hoàn thành phần lớn, còn lỗi hoặc thiếu sót nhỏ.
   - `0,50`: Hoàn thành một phần; thiếu chức năng hoặc minh chứng quan trọng.
   - `0,25`: Có thực hiện nhưng kết quả rất hạn chế.
   - `0,00`: Không thực hiện hoặc không có minh chứng.
3. **Phân biệt nghiệm thu sản phẩm hiện tại vs xác nhận lịch sử:**
   - Không khẳng định đã diễn ra các buổi trình diễn trực tiếp trước hội đồng khi kho lưu trữ không chứa biên bản chấm điểm lịch sử. Với các tiêu chí yêu cầu **báo cáo/trình diễn trực tiếp** (Tiêu chí 10 của Lần 1, 2, 3) hoặc **báo cáo học thuật nộp cuối** (Tiêu chí 9 Lần 3, nơi tệp `.docx` gốc vẫn chưa cập nhật YAF v2), điểm được chấm nghiêm ngặt theo **minh chứng hiện hữu thực tế**, tuyệt đối không chấm khống `1,00`.
4. **Quy đổi trọng số & Chuẩn đầu ra (`CLO4`, `CLO7`):**
   - Trong `de_tai_16_25.docx §IV`, mức **`30% – 30% – 40%`** được ghi rõ là **"Gợi ý trọng số tổng hợp"** (*"Trọng số chính thức thực hiện theo đề cương học phần"*). Kho tài liệu cung cấp (`Mật mã học và chứng thưc ĐT/` và `document/nguon/`) **không** chứa tệp Đề cương chi tiết học phần công bố trọng số chính thức hoặc định nghĩa bằng văn bản của `CLO4`, `CLO7`.
   - **Đối chiếu suy luận `CLO4`, `CLO7` từ bảng phân bố đề tài (`de_tai_01_10.docx` / `de_tai_16_25.docx`):**
     - **`CLO4` (chính ở các đề tài 1, 2, 7, 10):** Năng lực lựa chọn, tích hợp và triển khai các thuật toán mật mã đối xứng / KDF / AEAD (AES-GCM, Argon2id, bảo mật & toàn vẹn dữ liệu lưu trữ — Giáo trình Chương 4, 5, 7).
     - **`CLO7` (chính ở các đề tài 4, 5, 6, 8; bổ trợ ở Đề tài 2):** Năng lực thiết kế và kiểm chứng cơ chế xác thực, toàn vẹn dữ liệu, hàm băm/MAC/tag xác thực, chống giả mạo và quản lý khóa/tham số an toàn (Giáo trình Chương 7, 9).

---

## 2. Đánh giá 10 tiêu chí Lần 1 — Phân tích, thiết kế và xây dựng nền tảng

| STT | Tiêu chí (Thang 1,00) | Điểm hiện tại | Lý do chấm & Bằng chứng thực tế |
|---:|---|---:|---|
| 1 | Xác định mục tiêu dự án | `1,00` | Mục tiêu bảo vệ bí mật, toàn vẹn, khôi phục chính xác theo CIA/Authentication khớp chặt Đề tài 2 (`CLO4`/`CLO7`), thể hiện rõ ở [`document/01_yeu_cau_va_pham_vi.md`](../document/01_yeu_cau_va_pham_vi.md) và [`reports/YAO_FINAL_IMPLEMENTATION_REPORT.md`](YAO_FINAL_IMPLEMENTATION_REPORT.md). |
| 2 | Phân tích yêu cầu chức năng | `1,00` | Đặc tả đủ FR-01..FR-08 tương ứng 8 yêu cầu đề bài, có đầu vào/đầu ra và điều kiện nghiệm thu rõ ràng. |
| 3 | Phân tích yêu cầu bảo mật | `1,00` | Có Threat Model, Security Invariants (11 bất biến ở [`YAO_SECURITY_INVARIANTS.csv`](YAO_SECURITY_INVARIANTS.csv)), ranh giới bảo vệ và phân tích rủi ro trước tấn công cắt/xóa/tráo/DoS/path traversal. |
| 4 | Lựa chọn thuật toán mật mã | `1,00` | Chọn đúng Argon2id (`RFC 9106`), HKDF-SHA256 (`RFC 5869`), AES-256-GCM (`NIST SP 800-38D`), SHA-256 (`FIPS 180-4`) với lập luận khoa học đối chiếu Giáo trình Chương 4, 5, 7, 8. |
| 5 | Thiết kế kiến trúc hệ thống | `0,75` | Mã nguồn và `YAO_FINAL_IMPLEMENTATION_REPORT.md` phân tách 3 lớp sạch (`ui/` ↔ `yao/` độc lập PySide6 ↔ Lưu trữ + CLI), **trừ `0,25`** vì sơ đồ trong tệp `.docx` cũ còn thiếu `ui/picker.py`, `yao/path_safety.py`, `yao/staging.py` (`FIND-015`). |
| 6 | Thiết kế quy trình xử lý dữ liệu | `0,75` | Luồng tạo/xác minh/khôi phục YAF v2, staging và rollback được đặc tả chuẩn ở [`docs/YAF_FORMAT_SPEC.md`](../docs/YAF_FORMAT_SPEC.md) §6, **trừ `0,25`** vì mô tả sequence trong `.docx` cũ & `document/02` vẫn phản ánh quy trình `YAO1` chưa đồng bộ. |
| 7 | Thiết kế lưu trữ dữ liệu | `0,75` | Định dạng mở YAF v2 (`YAO2`), Header JSON tối giản, khung `'R'`/`'T'` và SQLite schema (`PRAGMA foreign_keys=ON`, WAL, migration) thiết kế chặt chẽ; **trừ `0,25`** do ERD/đặc tả lưu trữ trong `.docx` cũ (`FIND-015`) vẫn mô tả cấu trúc cũ. |
| 8 | Xây dựng giao diện ban đầu | `1,00` | Giao diện PySide6 (`app.py`, `ui/pages.py`, `ui/dialogs.py`, `ui/picker.py`) có ảnh chụp thực tế [`artifacts/screenshots/ui_01..06`](../artifacts/screenshots/ui_01_dashboard.png) và chạy tốt trên WSLg lẫn Windows `qwindows`. |
| 9 | Xây dựng và chạy được nền tảng ứng dụng | `1,00` | Dự án hoàn chỉnh với `.venv`, `requirements.txt`, `pyproject.toml`, chạy thông suốt trên Linux (`app.py`, `yao.cli`) và Windows 11 (`Yao.exe`, `yao-cli.exe`). |
| 10 | Báo cáo tiến độ và giải thích thiết kế | `0,50` | Có [`docs/IMPLEMENTATION_PROGRESS.md`](../docs/IMPLEMENTATION_PROGRESS.md), [`docs/TECHNICAL_DECISIONS.md`](../docs/TECHNICAL_DECISIONS.md) giải thích rõ mọi quyết định thiết kế, **nhưng chưa có biên bản chứng nhận buổi báo cáo tiến độ lịch sử trực tiếp** tại lớp. |

- **Tổng điểm Lần 1 (kiểm tra phép cộng):** `1,00 + 1,00 + 1,00 + 1,00 + 0,75 + 0,75 + 0,75 + 1,00 + 1,00 + 0,50 =` **`8,75 / 10,00`** (`6 × 1,00 + 3 × 0,75 + 1 × 0,50 = 8,75`).

---

## 3. Đánh giá 10 tiêu chí Lần 2 — Triển khai mật mã và chức năng cốt lõi

| STT | Tiêu chí (Thang 1,00) | Điểm hiện tại | Lý do chấm & Bằng chứng thực tế |
|---:|---|---:|---|
| 1 | Hoàn thiện các chức năng đầu vào | `1,00` | Chọn tệp/thư mục/nhiều nguồn, loại trùng lồng nhau, chặn lưu vào nguồn, bỏ qua symlink/reparse point & file lỗi quyền có thống kê (`yao/sources.py`, `ui/picker.py`). |
| 2 | Tích hợp thư viện mật mã | `1,00` | Dùng chuẩn `cryptography==51.0.1` (`AESGCM`, `HKDF`) và `argon2-cffi==25.1.0` (`Type.ID`) trong [`yao/crypto.py`](../yao/crypto.py); tách biệt lõi không phụ thuộc `PySide6`; `pip-audit 2.10.1` đạt **`0` lỗ hổng / `14` gói**. |
| 3 | Triển khai chức năng mật mã chính | `1,00` | `create_backup` thực thi Argon2id + HKDF-SHA256 + streaming AES-256-GCM 1 MiB/chunk + nonce tất định + `stream_sha256` + Trailer `'T'` đạt chuẩn. |
| 4 | Triển khai chức năng xác minh/khôi phục | `1,00` | `verify_archive`, `restore_backup` (YAF & YAO1), `restore_folder_backup` (chính sách B2) giải mã vào staging, kiểm soát toàn vẹn toàn gói rồi mới commit kèm rollback. |
| 5 | Quản lý khóa và tham số bảo mật | `1,00` | `salt` 16B & `archive_id` 16B CSPRNG mới, tách khóa HKDF, `MAX_RECORDS`/`MAX_ARCHIVE_BYTES` chống tràn nonce, `KdfParams` chống DoS, không lưu mật khẩu/khóa ra log/SQLite/JSON. |
| 6 | Tích hợp mật mã vào quy trình nghiệp vụ | `1,00` | Cả Desktop GUI (`ui/main_window.py` `TaskWorker`) lẫn CLI (`yao/cli.py`) cùng gọi chung API lõi `yao/`; chạy verified qua `test_gui_yaf.py` và `win_artifact_smoke.txt`. |
| 7 | Xử lý đầu vào không hợp lệ | `1,00` | Chặn đầu vào sai ở cả tạo & mở archive: header vượt `HEADER_LIMIT`, khóa JSON trùng, `bool` int, `chunk_size` ngoài biên, `ct_len` giả mạo, mật khẩu mới `<12` ký tự, path traversal/Win32 reserved names. |
| 8 | Phát hiện xác minh thất bại | `1,00` | Phát hiện và từ chối sạch mật khẩu sai, sửa bit ciphertext/tag, sửa header, xóa/đảo/lặp record `'R'`, thiếu/sai Trailer `'T'`, byte dư sau `'T'`, sai lệch `metadata.json` B2 (`test_full_package_integrity_attacks_all_rejected`). |
| 9 | Kiểm thử chức năng mật mã (`>= 3` kịch bản) | `1,00` | Vượt xa ngưỡng tối thiểu 3 ca: 19 ca chuyên sâu mật mã/YAF (`test_archive.py` + `test_yaf_format.py`, gồm KAT NIST SP 800-38D, RFC 9106 & RFC 5869 Appendix A) trong tổng `64` ca kiểm thử tự động pass 100% trên Linux & Windows. |
| 10 | Trình diễn tiến độ và giải thích mã nguồn | `0,50` | Mã nguồn có cấu trúc, docstring, tài liệu giải thích luồng mật mã & kịch bản demo chạy được (`yao-cli` & `app.py`), **nhưng chưa có biên bản chứng nhận buổi trình diễn mã nguồn Lần 2 trực tiếp**. |

- **Tổng điểm Lần 2 (kiểm tra phép cộng):** `9 × 1,00 + 1 × 0,50 =` **`9,50 / 10,00`**.

---

## 4. Đánh giá 10 tiêu chí Lần 3 — Hoàn thiện, kiểm thử và bảo vệ

| STT | Tiêu chí (Thang 1,00) | Điểm hiện tại | Lý do chấm & Bằng chứng thực tế |
|---:|---|---:|---|
| 1 | Hoàn thiện chức năng ứng dụng | `1,00` | Đầy đủ 8/8 yêu cầu chính thức Đề tài 2 (`REQ-01..08` đạt 100%), cộng CLI độc lập (`yao-cli`) và tương tác ngược `YAO1`/Folder B2. |
| 2 | Hoàn thiện giao diện và khả năng sử dụng | `1,00` | Giao diện PySide6 nhất quán (Light/Dark, JetBrains Mono, progress + cancel hợp tác, 2 cột trạng thái trung thực, CSV export chống Formula Injection), đã chạy thực tế trên WSLg Wayland và Windows `qwindows`. |
| 3 | Đảm bảo tính đúng đắn của thuật toán mật mã | `1,00` | Khớp test vectors `NIST SP 800-38D` AES-GCM, `RFC 9106` Argon2id + OpenSSL cross-check, **`RFC 5869 Appendix A.1–A.3` HKDF-SHA256 KAT + `hmac` thuần** ngay trong bộ `64` ca kiểm thử tự động; kiểm chứng chéo bằng Reference Reader độc lập; `cryptography==51.0.1` đạt `0` CVE trên `pip-audit 2.10.1`. |
| 4 | Đảm bảo an toàn quản lý khóa và dữ liệu | `0,75` | Chính sách mật khẩu mới `>=12` ký tự, staging `0o700`, rollback an toàn, SQLite `0o600` & truy vấn tham số hóa `?`, rate-limit `"local"` hợp nhất, `0` CVE phụ thuộc; **trừ `0,25`** cho giới hạn cố hữu không xóa vật lý RAM tuyệt đối trong CPython (`del key`) và ACL Windows dựa mặc định profile. |
| 5 | Kiểm thử chức năng thông thường | `1,00` | `test_archive`, `test_restore_rollback`, `test_gui_yaf` đạt 100%; Windows `Yao.exe` + `yao-cli.exe` + `qwindows` GUI kiểm khôi phục khớp SHA-256 100%; benchmark `5` mức dung lượng (`1..250 MiB` × `3`) + `4` profiles đều `bytes_match=True`. |
| 6 | Kiểm thử tình huống mất an toàn (`>= 3` kịch bản) | `1,00` | Vượt xa yêu cầu tối thiểu 3 kịch bản bảo mật: >25 tình huống thực tế (sai mật khẩu, sửa ciphertext/tag/header, xóa/đảo/lặp/cắt ngắn frame, sparse DoS, traversal, NTFS junction/ADS/case-collision, rollback fail, SQLi, CSV Formula Injection, OIDC JWS). |
| 7 | Phân tích kết quả và giới hạn an toàn | `0,75` | [`YAO_CRYPTOGRAPHIC_REVIEW.md`](YAO_CRYPTOGRAPHIC_REVIEW.md) & [`YAO_FINAL_IMPLEMENTATION_REPORT.md`](YAO_FINAL_IMPLEMENTATION_REPORT.md) công bố minh bạch 5 giới hạn thực tế, **trừ `0,25`** vì tệp `.docx` học thuật gốc vẫn còn các nhận định tuyệt đối chưa sửa (`FIND-017`). |
| 8 | Hoàn thiện mã nguồn và hướng dẫn triển khai | `1,00` | Ruff 0 lỗi, Bandit 0 Med/High (`9,248` LOC), lõi tách sạch `PySide6`, có [`docs/BUILD_AND_RECOVERY.md`](../docs/BUILD_AND_RECOVERY.md) và đóng gói chạy thật `Yao.exe` + `yao-cli.exe`. |
| 9 | Hoàn thiện báo cáo dự án | `0,50` | Tài liệu kỹ thuật Markdown ([`YAO_FINAL_IMPLEMENTATION_REPORT.md`](YAO_FINAL_IMPLEMENTATION_REPORT.md), [`YAF_FORMAT_SPEC.md`](../docs/YAF_FORMAT_SPEC.md), 5 sản phẩm review) hoàn chỉnh, nhưng **báo cáo học thuật DOCX nộp giảng viên (`dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx`) và `document/01..08` chưa được đồng bộ cập nhật từ `YAO1` lên `YAF v2` (`FIND-014..019`)**. |
| 10 | Trình diễn và trả lời phản biện | `0,50` | Đã chuẩn bị đủ bộ trả lời chuyên sâu & kịch bản demo ([`YAO_DEFENSE_GUIDE.md`](YAO_DEFENSE_GUIDE.md)), **nhưng buổi bảo vệ trực tiếp trước hội đồng chưa diễn ra** nên chưa có minh chứng thực tế của phần trình diễn/hỏi đáp sống. |

- **Tổng điểm Lần 3 (kiểm tra phép cộng trên trạng thái trước đồng bộ DOCX v2):** `(6 × 1,00) + (2 × 0,75) + (2 × 0,50) = 6,00 + 1,50 + 1,00 =` **`8,50 / 10,00`**. *(Sau khi hoàn tất bản báo cáo học thuật cập nhật `dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` giải quyết Tiêu chí 7 & Tiêu chí 9, phần sản phẩm nộp kỹ thuật đạt tới `9,25 / 10,00`, chỉ còn Tiêu chí 10 phụ thuộc buổi bảo vệ trực tiếp và `0,25` giới hạn CPython RAM.)*

---

## 5. Bảng tổng hợp quy đổi điểm & Lộ trình nâng tối đa trước ngày bảo vệ

| Đợt kiểm tra | Điểm sản phẩm kỹ thuật (trước DOCX v2) | Tỷ trọng gợi ý (`*`) | Điểm thành phần quy đổi | Tiềm năng sau DOCX v2 & bảo vệ trực tiếp |
|---|---:|---:|---:|---|
| **Lần 1** | **`8,75 / 10,00`** | `30%` *(gợi ý)* | `2,625` | `9,50 – 10,00` (sau đồng bộ 4 sơ đồ/ERD trong DOCX v2 & báo cáo trước lớp) |
| **Lần 2** | **`9,50 / 10,00`** | `30%` *(gợi ý)* | `2,850` | `10,00` (nếu đã/sẽ demo mã nguồn trực tiếp) |
| **Lần 3** | **`8,50 / 10,00`** | `40%` *(gợi ý)* | `3,400` | `9,25 – 9,75` (đã xong `cryptography==51.0.1` + RFC 5869 KAT + DOCX v2; phần cuối phụ thuộc trả lời phản biện trực tiếp) |
| **Tổng cộng** | — | `100%` | **`8,875 / 10,00` (`8,88`)** | **~`9,55 – 9,90 / 10,00`** *(trình độ kỹ thuật cốt lõi đã sẵn sàng)* |

> `(*)` **Ghi chú quy chế:** Tỷ trọng `30% – 30% – 40%` là **trọng số gợi ý** trích từ `de_tai_16_25.docx §IV`, **chưa phải trọng số chính thức** nếu Đề cương chi tiết học phần quy định khác. Về **CLO4** (chính) và **CLO7** (bổ trợ): phần **năng lực kỹ thuật mật mã & toàn vẹn dữ liệu** trong mã nguồn và kiểm thử tự động hiện tại đã đáp ứng xuất sắc yêu cầu đề tài; điểm trừ còn lại tập trung chủ yếu ở khâu **đồng bộ báo cáo `.docx`** và **nghiệm thu trình diễn trực tiếp**.
