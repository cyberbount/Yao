# Nhật Ký Thay Đổi Báo Cáo Học Thuật — Yao (`v0.2.0` / `YAF v2`)

- **Tệp nguồn bảo toàn nguyên bản (không chỉnh sửa):** [`reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx`](dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx)
- **Tệp phiên bản cập nhật đồng bộ:** [`reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`](dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx)
- **Mốc hệ thống chốt cuối (Final System Freeze):** `Yao v0.2.0`, định dạng `YAF v2` (`.yaf`, magic `b"YAO2"`), `cryptography==51.0.1` (`0` CVE trên `pip-audit 2.10.1`), `argon2-cffi==25.1.0`, `PySide6==6.12.1`, **`64` ca kiểm thử tự động** trên Linux WSL2 và Windows 11 Native.

---

## 1. Hạng mục Đã Chốt Kỹ Thuật Trước Khi Xuất Bản DOCX v2 (Pre-DOCX Gates)

| Hạng mục | Thay đổi thực tế | Bằng chứng kiểm chứng |
|---|---|---|
| **Kiểm toán & Nâng ghim `cryptography`** | Đối chiếu `7` lỗ hổng duy nhất (`13` bản ghi trong `pip_audit_report.json`) trên `cryptography==45.0.7`; ghim đích danh `cryptography==51.0.1` trong `requirements.txt` (giữ nguyên các gói khác), nâng cấp chọn lọc Linux `.venv` và Windows `.venv-win`. | `pip check`: sạch; `pip-audit 2.10.1`: **`No known vulnerabilities found`** (`14/14` gói sạch); `artifacts/security/pip_audit_output.txt`. |
| **Bổ sung Known Answer Test `RFC 5869` cho HKDF** | Thêm `test_rfc5869_hkdf_sha256_appendix_a_vectors_and_yao_key_separation` vào `tests/test_yaf_format.py` kiểm chứng tách bạch (1) chuẩn `RFC 5869` Phụ lục `A.1`, `A.2`, `A.3` và (2) hàm `derive_archive_keys` đối chiếu chéo `hmac` thuần Python (`enc_key`, `manifest_key`, 5 khóa con theo `header_hash`). | Linux: **`Ran 64 tests in 17.807s — OK`**; Windows 11: **`Ran 64 tests in 22.094s — OK (skipped=2)`**. |
| **Kiểm chứng tương thích ngược & Đóng gói Windows** | Chạy lại tương thích ngược với `YAO1`/Folder tạo từ `git archive HEAD 7bb4581` và `YAO2` trước refactoring; rebuild + smoke E2E `Yao.exe` & `yao-cli.exe` trên `cryptography==51.0.1`. | `artifacts/validation/yaf_backward_compat.txt` (`sha256_match=True`); `win_artifact_smoke.txt` (`WIN_CRYPTOGRAPHY_VERSION=51.0.1`, `ALL WINDOWS E2E CHECKS PASSED`); `win_dist_SHA256SUMS.txt`. |
| **Đo lại Benchmark đa lượt trên hệ thống rảnh** | Chạy lại `benchmark.py` (`repeats=3`, `ext4`, không tranh chấp CPU) trên `5` mức `1–250 MiB` + `4` workload profiles (`mixed`, `single_large`, `many_small`, `deep_tree`) và tái tạo 2 biểu đồ PNG. | `artifacts/benchmarks/benchmark_mixed_sizes.csv`, `benchmark_profiles.csv`, `yaf_latency_and_breakdown.png`, `yaf_workload_profiles.png` (`bytes_match=True` 100%). |

---

## 2. Nội dung Được Giữ Nguyên (`KEEP`) từ Bản Gốc

- **Trang bìa & Thông tin hành chính:** Giữ nguyên quốc hiệu/tên trường Đại học Thái Nguyên – Trường ĐH CNTT & Truyền thông – Khoa CNTT, logo gốc (`image1.png`), thông tin sinh viên `Vũ Ngọc Thiện` (`DTC245220047`), GVHD `TS. Trịnh Minh Đức`, lớp học phần, STT 42 – Mã đề 02 và thời điểm `Thái Nguyên, tháng 12 năm 2026`.
- **Thứ tự cấu trúc đầu mục & 4 chương:** Bảo toàn thứ tự Trang bìa → Lời giới thiệu → **Mục lục gốc (`<w:sdt>` của Word — không tạo trùng mục lục thứ hai)** → Danh sách bảng → Danh sách hình vẽ → Danh mục từ viết tắt → Mở đầu → Chương 1 → Chương 2 → Chương 3 → Chương 4 → Kết luận → Tài liệu tham khảo → Phụ lục A.
- **Phong cách trình bày & định dạng trang:** Bảo toàn khổ giấy A4, lề `L=3,0cm / R=2,2cm / T=2,4cm / B=2,4cm`, phông `Times New Roman`, các style gốc `Heading 1/2`, `Normal`, `YaoTableCaption`, `YaoFigureCaption`, cùng cấu trúc ngắt Section giữa phần đầu mục và phần nội dung chính.
- **Nền tảng lý thuyết chính xác:** Giữ phần phân tích nền tảng SPN của AES-256, so sánh ECB/CBC/CTR/Padding Oracle và lời cảm ơn giảng viên hướng dẫn.

---

## 3. Nội dung Đã Cập Nhật (`UPDATE` / `REWRITE`)

- **Trang bìa & Định dạng toàn văn (`FIND-018`, `FIND-019`):**
  - Bổ sung dòng chuẩn đầu ra **`Chuẩn đầu ra: CLO4 (chính); CLO7 (bổ trợ)`** ngay dưới tên đề tài trên trang bìa.
  - Gỡ bỏ 2 đoạn `Heading 1` rỗng thừa trong bản gốc để Mục lục Word không sinh dòng trống.
  - Cấp style `YaoTableCaption` cho **`Bảng 1`** để Danh sách bảng tự động bao gồm đủ từ `Bảng 1` đến `Bảng 31` (không sót `Bảng 1` và không trùng số `Bảng 15`).
  - Bổ sung đánh số trang bằng trường `PAGE` chuẩn Word: không đánh số trên trang bìa (`different_first_page_header_footer=True`), đánh số La Mã (`ii, iii...`) cho phần đầu mục (Section 1) và số Ả Rập (`1, 2...`) kèm đầu trang chạy gọn nhẹ từ `MỞ ĐẦU` trở đi (Section 2).
  - Cập nhật trường `MỤC LỤC`, `DANH SÁCH BẢNG` và `DANH SÁCH HÌNH VẼ` trực tiếp bằng **Microsoft Word 16.0 COM** và kiểm tra trực quan từng trang xuất PDF.
- **Chương 1 (Cơ sở lý thuyết mật mã):**
  - **Bổ sung tiểu mục `1.4. Phân tách khóa với HKDF-SHA256 và ràng buộc ngữ cảnh Header`** (RFC 5869, `salt = SHA-256(header_bytes)`, nhãn `YAO2-RECORD-AEAD` / `YAO2-TRAILER-AEAD`, `del master_key`, KAT RFC 5869 A.1–A.3).
  - Làm rõ phân biệt giữa **tính bí mật**, **xác thực thông điệp (AEAD MAC đối xứng)**, **toàn vẹn toàn gói**, **khả năng khôi phục** và **chữ ký số / tính chống chối bỏ** (khẳng định rõ Yao không cung cấp tính chống chối bỏ pháp lý).
  - Chỉnh lý `Argon2id` (trần giải mã `m <= 256 MiB`, `t <= 10`, `p <= 8`, `t*m <= 1 GiB-pass`, `LegacyKdfLimitError`, giải thích chọn `p=2` so với RFC 9106 §4, chính sách `>= 12` ký tự mới) và bỏ nhận định tuyệt đối *"Mạnh nhất hiện nay"*.
  - Viết lại hoàn toàn Mục `1.6` sang **`YAF v2` (`.yaf`, `b"YAO2"`)**, nhấn mạnh **YAF không phải thuật toán mã hóa mới** (`Bảng 6`) và đối chiếu trực diện `YAO1` vs `Thư mục B2` vs `YAF v2` (`Bảng 7`).
  - Thu gọn Mục `1.7` (xác thực cục bộ, Google OIDC PKCE `RS256`/`ES256`, `device_id`) về đúng vai trò bổ trợ, ghi rõ Google OIDC là `Mock-tested` (`Live Blocked`).
  - Cập nhật `Bảng 9` ánh xạ đầy đủ Giáo trình **Bài 1, 4, 5, 7, 8, 9** ↔ mã nguồn cuối ↔ tên ca kiểm thử thực tế.
- **Chương 2 (Khảo sát, phân tích & mô hình đe dọa):**
  - Sửa lỗi gãy câu `P0077` và lỗi cụt tiêu đề `Bảng 8 R00` của bản gốc.
  - Đồng bộ 8 yêu cầu chính thức nguyên văn từ `de_tai_01_10.docx` (`Bảng 10`) và đặc tả UC03 (`.yaf`), UC04 (xác minh toàn gói + Staging + Rollback) (`Bảng 13–14`).
  - Gỡ bỏ hoàn toàn các cụm sai thuật ngữ (*"chữ ký thẻ GCM"*, *"tính nguyên tử tuyệt đối"*, *"Giải mã AAD"*).
  - Bổ sung 4 tình huống biên đa nền tảng (`Bảng 15`), nâng cấp Ma trận mối đe dọa (`Bảng 16`) và bổ sung **Ma trận 11 bất biến an toàn `INV-01..INV-11`** (`Bảng 17`).
- **Chương 3 (Thiết kế hệ thống):**
  - Cập nhật kiến trúc 3 tầng tách biệt lõi `yao/` độc lập `PySide6` dùng chung giữa Desktop và CLI cùng `docs/reference_yaf_reader.py`.
  - Cập nhật từ điển dữ liệu SQLite khớp chính xác DDL `yao/state.py` (`Bảng 18–19`: thêm `auth_provider`, `oauth_issuer`, `oauth_sub`, `email`, `email_verified`, `display_name`, `task_status`, `verification_status`, `skipped`, `failed`, `warnings`, `PRAGMA foreign_keys=ON`, POSIX `0o700`/`0o600`).
  - Viết lại hoàn toàn Mục `3.5` (`Bảng 20`) thành đặc tả nhị phân `YAF v2` + tương thích ngược `YAO1`/B2.
  - Cập nhật đầy đủ phân cấp ngoại lệ `yao/errors.py` (kể cả `DependencyError`, `MetadataMismatchError`, `LegacyKdfLimitError`, `RestoreCommitError`, `RollbackFailedError`, `PasswordPolicyError`, `OidcVerificationError` — `Bảng 22`) và xuất **CSV 23 cột** (`Mục 3.8`).
- **Chương 4, Kết luận, Tài liệu tham khảo & Phụ lục A:**
  - Cập nhật môi trường kép Linux WSL2 & Windows 11 Native, cấu trúc mã nguồn đầy đủ (`14` mô-đun `yao/`, `8` `ui/`, `packaging/`, `6` tệp test — `Bảng 23–24`).
  - Trình bày phân tầng **`64` ca kiểm thử** (`Bảng 25`) và **`10` kịch bản trọng tâm `KB-01..KB-10`** đủ Đầu vào / Kỳ vọng / Thực tế / Kết luận (`Bảng 26`), phân tách rõ kiểm chứng độc lập (KAT, Reference Reader, `HEAD 7bb4581`) với `Mock Test`.
  - Cập nhật phân tích tĩnh trung thực (`ruff` `0` lỗi, `bandit` `0` Med/High / `3 Low` FP / `3 #nosec` / `9.248` LOC) và `pip-audit 2.10.1` (`0` CVE trên `cryptography==51.0.1`).
  - Cập nhật kết quả benchmark đa lượt (`repeats=3`) trên `5` mức `1–250 MiB` (`Bảng 27`) và `4` workload profiles (`Bảng 28`) với Peak Python Heap `<= 4,01 MiB` và `100%` khớp SHA-256.
  - Đối chiếu nguyên văn **30 tiêu chí chính thức** của 3 lần kiểm tra (`Bảng 29–31`) với cột trạng thái minh chứng trung thực và ghi rõ tỷ trọng `30%–30%–40%` là trọng số gợi ý.
  - Chuẩn hóa **Tài liệu tham khảo `[1]..[14]`** (hết lỗi trùng mã `[5]`), cập nhật kịch bản demo `A.1`, thay thế `A.2` bằng **11 câu hỏi phản biện chuyên sâu** và chuẩn hóa `A.3`.

---

## 4. Nội dung Đã Loại Bỏ (`REMOVE`)

- Xóa lời nhắc nháp yêu cầu điền thông tin trang bìa và đường dẫn sai `reports/Bao_cao_Yao.docx` ở `Phụ lục A.3` (`P0292`).
- Xóa câu hỏi cũ `A.2 #7` giải thích việc xóa bộ kiểm thử giao diện.
- Xóa toàn bộ ảnh giao diện cũ có chứa nhãn gán cứng **`Toàn vẹn GCM: 100%`** (`tong-quan.png`) và giao diện thư mục `YAO1` cũ (`khoi-phuc.png`, `hieu-nang.png`, `benchmark_chart.png`).
- Xóa mọi nhận định tuyệt đối hoặc không chính xác về mật mã (`"Mạnh nhất hiện nay"`, `"YAO1 giải quyết triệt để"`, `"chữ ký thẻ GCM"`, `"tính nguyên tử tuyệt đối"`, `"Giải mã AAD"`, `"Đề tài 17"`).
- Xóa 2 đoạn `Heading 1` trống thừa trong phần đầu mục.

---

## 5. Thay Đổi Danh Sách Bảng & Hình Vẽ

- **Tổng số bảng:** Tăng từ `28` bảng nội dung (bị thiếu `Bảng 1` trong LOT) lên **`31` bảng được đánh số liên tục `Bảng 1` – `Bảng 31`** (0 trùng số, 0 nhảy cóc, mọi hàng bật `cantSplit` và hàng tiêu đề bật `tblHeader`). Bổ sung 4 bảng giá trị cao: `Bảng 6` (Standard Primitives vs Custom YAF Format), `Bảng 7` (YAO1 vs Folder B2 vs YAF v2), `Bảng 17` (11 Security Invariants), `Bảng 28` (4 Workload Profiles) và hợp nhất gọn 3 bảng liệt kê tên 30 ca test cũ thành 2 bảng phân tầng (`Bảng 25`) + 10 kịch bản chuẩn (`Bảng 26`).
- **Tổng số hình vẽ (`Hình 1` – `Hình 14` — giữ nguyên 14 hình, mỗi hình một mục đích rõ ràng):**
  - **`Hình 1–7` (7 sơ đồ kỹ thuật vẽ mới chuẩn mã nguồn cuối):** `artifacts/diagrams/fig_1_security_layers.png` .. `fig_7_erd.png` (sửa toàn bộ lỗi `YAO1`, lỗi `"Giải mã AAD"`, lỗi thứ tự Security Gates, thiếu 8 mô-đun ở `Hình 6` và mũi tên FK sai ở `Hình 7`).
  - **`Hình 8–12` (5 ảnh chụp giao diện thật trên WSLg Wayland, không chỉnh sửa):** `artifacts/screenshots/ui_01_dashboard.png` .. `ui_05_settings.png`.
  - **`Hình 13–14` (2 biểu đồ benchmark mới `repeats=3`, `cryptography==51.0.1`):** `artifacts/benchmarks/yaf_latency_and_breakdown.png` & `yaf_workload_profiles.png`.

---

## 6. Nguồn Kiểm Chứng & Giới Hạn Còn Tồn Tại

- **Nguồn sự thật đối chiếu:** Mã nguồn `yao/`, `ui/`, `packaging/`, `tests/`, `docs/YAF_FORMAT_SPEC.md`, `docs/reference_yaf_reader.py`, `artifacts/validation/final_release_*.txt`, `artifacts/validation/yaf_backward_compat.txt`, `artifacts/validation/win_*.txt`, `artifacts/security/pip_audit_report.json`, `artifacts/benchmarks/benchmark_*.{csv,json}`, `document/nguon/de_tai_01_10.docx` và `de_tai_16_25.docx`.
- **Các giới hạn còn tồn tại được ghi nhận trung thực trong báo cáo:**
  1. **Google OAuth/OIDC trực tiếp (`accounts.google.com`):** Trạng thái `Blocked` do thiếu OAuth client credentials thật (toàn bộ logic PKCE, state TTL/Lock, JWS `RS256`/`ES256` JWKS và anti-hijack đã `Mock-tested`).
  2. **Các tiêu chí phụ thuộc buổi trình diễn trực tiếp (Tiêu chí 10 của Lần 1, 2, 3):** Không tự chấm `10/10` hay giả lập biên bản chấm điểm lịch sử.
  3. **Hiệu năng Benchmark:** Đo đa lượt trên Linux WSL2 `ext4` (chịu ảnh hưởng page-cache OS), chưa chạy chuỗi `benchmark.py` đa lượt trên Windows NTFS nên không suy diễn thông lượng Windows.
  4. **Các giới hạn kỹ thuật cố hữu:** Ranh giới `root`/Administrator & keylogger, vòng đời bộ nhớ đối tượng bất biến `bytes` trong CPython (`del key`), bản chất *best-effort* của rollback khi mất điện đột ngột, ACL kế thừa trên Windows và tính chất MAC đối xứng (không chống chối bỏ) của AES-GCM.
