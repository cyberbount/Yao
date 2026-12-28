# YAO — BÁO CÁO NGHIỆM THU CUỐI CÙNG (FINAL HARDENING, VERIFICATION & ACADEMIC ACCEPTANCE)

- **Hệ thống kiểm định:** Yao `v0.2.0` — `/home/cyberbount/PY_APP`
- **Đề tài chính thức:** Đề tài 2 — *Xây dựng công cụ sao lưu và khôi phục dữ liệu có mã hóa* (`CLO4` chính, `CLO7` bổ trợ — ghi theo tài liệu đề tài; không suy diễn định nghĩa chính thức của `CLO4`/`CLO7` hay trọng số chính thức do chưa có Đề cương chi tiết học phần)
- **Thời điểm thực hiện chu trình `Inspect → Verify → Identify → Fix → Regression Test → Acceptance Review → Report`:** `2026-12-28`
- **Kết luận nghiệm thu cuối cùng:** **`READY WITH DOCUMENTED LIMITATIONS`**

---

## 1. Executive Summary

Cuộc kiểm định độc lập cuối cùng đã rà soát trực tiếp mã nguồn lõi (`yao/`), giao diện (`ui/`), đặc tả mở (`docs/YAF_FORMAT_SPEC.md`), trình đọc độc lập (`docs/reference_yaf_reader.py`), cấu hình cài đặt/đóng gói (`pyproject.toml`, `requirements.txt`, `packaging/`), bộ kiểm thử (`tests/`), Windows artifact (`Yao.exe`, `yao-cli.exe`) và báo cáo học thuật (`reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`).

- **Lõi mật mã và an toàn dữ liệu (Giai đoạn B):** **`PASS`** — `0` lỗi `P0`, `0` lỗi `P1`. Toàn bộ 17 bất biến mật mã và an toàn dữ liệu (Argon2id + trần DoS, salt/archive_id ngẫu nhiên 16B, HKDF-SHA256 tách khóa theo `SHA-256(header_bytes)`, nonce tất định 96-bit, AES-256-GCM 128-bit tag + AAD 45B, framing liên tục, `stream_sha256` + Authenticated Trailer `'T'`, chặn cấp phát RAM trước giải mã, verify-before-commit trên Staging `0o700`, path containment đa nền tảng, best-effort rollback và tương thích ngược `YAO1`/B2) khớp giữa mã nguồn, đặc tả mở, trình đọc độc lập và test vector quốc tế (`NIST SP 800-38D`, `RFC 9106`, `RFC 5869` Phụ lục A).
- **Khả năng cài đặt & triển khai trên máy khác (Giai đoạn C–D):** Phát hiện **`4` lỗi `P2`** ở cấu hình đóng gói và tài liệu cài đặt (`F-P2-01` đến `F-P2-04`: thiếu `[build-system]`, thiếu đóng gói 4 font `JetBrainsMono-*.ttf` và thiếu `[project.scripts]` trong `pyproject.toml`; lỗi cú pháp thiếu `--extract` trong `docs/BUILD_AND_RECOVERY.md`; siêu dữ liệu `README_local.md` cũ mô tả `YAO1`; lỗi danh sách test cũ `76` ca trong `document/03_cai_dat_va_chay.md` và cờ `--profiles` sai trong `YAO_FINAL_IMPLEMENTATION_REPORT.md`). Cả 4 phát hiện đã được khắc phục gọn không chạm tới mã thực thi `yao/`/`ui/`/`packaging/`, và được xác minh thành công qua cài đặt sạch ngoài repository tại `/tmp/yao-clean-verify/venv` (`cryptography==51.0.1`, đủ 4 font, chạy `yao-cli` backup → info → sai mật khẩu → verify → restore + đối chiếu `reference_yaf_reader.py --extract` khớp SHA-256 ba chiều).
- **Báo cáo học thuật DOCX v2 (Giai đoạn G):** Phát hiện **`1` nhóm phát hiện `P2` gồm `3` điểm lệch nhỏ** (`F-P2-05`) giữa văn bản DOCX v2 và mã nguồn thực thi (`Bảng 22` ghi nhầm `CLI exit 3/4` trong khi `yao/cli.py` trả mã thoát `2`; `Bảng 24` thiếu cờ `--extract` cho `reference_yaf_reader.py`; `Bảng 13` UC03 ghi `verification_status='verified'` khi tạo backup trong khi `BackupStats` mặc định trung thực là `'not_verified'`). Theo đúng nguyên tắc không tự ý sửa `.docx`, tệp `.docx` gốc và `v2.docx` đều được giữ nguyên và lập bảng đề xuất sửa chờ phê duyệt tại Mục 12.
- **Trạng thái Windows artifact:** Không cần build lại vì không có thay đổi nào lên mã thực thi, tài nguyên hay cấu hình PyInstaller; hai tệp `Yao.exe` và `yao-cli.exe` hiện hữu khớp chính xác SHA-256 trong `artifacts/validation/win_dist_SHA256SUMS.txt` kèm log E2E `ALL WINDOWS E2E CHECKS PASSED`.

---

## 2. Baseline Trước và Sau

| Hạng mục baseline | Trước đợt kiểm định này (Giai đoạn A) | Sau đợt kiểm định & xử lý P2 (Giai đoạn E) | Trạng thái |
|---|---|---|---|
| **Git `HEAD`** | `7bb458146df905fec0b41c4fc5eac826d25c0a4f4dd040a9b3a5ededbb4f7546` | Không đổi (không commit/reset/clean/stash) | `PASS` |
| **Phiên bản phần mềm / YAF** | Yao `0.2.0` / `YAF v2` (`.yaf`, magic `b"YAO2"`) | Không đổi | `PASS` |
| **Thư viện cốt lõi (`.venv`)** | `Python 3.12.3`, `PySide6==6.12.1`, `cryptography==51.0.1`, `argon2-cffi==25.1.0` | Không đổi; xác minh cài mới ngoài repo dùng đúng `cryptography==51.0.1` | `PASS` |
| **Đóng gói wheel `pyproject.toml`** | `28` tệp, **`0` font `.ttf`**, **`0` `entry_points.txt`**, thiếu `[build-system]`, metadata nhúng `README_local.md` cũ `YAO1` | `33` tệp, **`4` font `JetBrainsMono-*.ttf`**, đủ `yao` & `yao-cli` trong `entry_points.txt`, có `[build-system]`, metadata đồng bộ `YAF v2` | `PASS` |
| **Kiểm thử tự động (`unittest`)** | `64/64 OK` (`18.627s` Linux; `64 ran / 2 skip` Windows) | `64/64 OK` (`15.260s` Linux sau sửa P2) | `PASS` |
| **Ruff / Bandit / Core Decoupling** | Ruff `0` lỗi; Bandit `0` Med/High (`3 Low` FP, `3 #nosec`); `CORE_DECOUPLED_OK` | Không đổi (`All checks passed!`, `0` Med/High, `REPO_CORE_DECOUPLED_OK`, `CLEAN_VENV_CORE_DECOUPLED_OK`) | `PASS` |
| **Dependency Audit (`pip-audit 2.10.1`)** | `No known vulnerabilities found` (`14/14` gói) | Tái xác nhận `No known vulnerabilities found` | `PASS` |
| **Windows Native Artifact** | `Yao.exe` (`110df14f...f936`), `yao-cli.exe` (`27f516b7...5151`) | Giữ nguyên, khớp 100% `sha256sum` với `win_dist_SHA256SUMS.txt` | `PASS` |
| **Báo cáo DOCX gốc & v2** | `dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx` (`4.468.969 B`) & `v2.docx` (`4.551.857 B`) | Không chỉnh sửa cả hai tệp `.docx` | `PASS` |
| **Evidence ZIP (`YAO_FINAL_REVIEW_EVIDENCE.zip`)** | `99` mục, CRC hợp lệ (`6.892.196 B`, `Dec 28 14:57`) | Giữ nguyên (không đóng gói lại toàn bộ khi chưa cần; `4` tệp docs/toml sửa ở đợt này nằm mới nhất trên repo) | `PASS` |

---

## 3. Danh Sách Nội Dung Kiểm Tra

| Giai đoạn | Hạng mục kiểm tra | Kết quả | Ghi chú ngắn |
|---|---|---|---|
| **A** | Đọc `AGENTS.md`, `git status`, cấu trúc repo, `requirements.txt`, `pyproject.toml`, `packaging/`, `docs/`, `reports/`, `YAO_FINAL_REVIEW_EVIDENCE.zip` | `PASS` | Không vi phạm ranh giới kiến trúc; phát hiện thiếu cấu hình wheel trong `pyproject.toml`. |
| **B** | Rà soát trực tiếp 17 bất biến mật mã & an toàn dữ liệu trên mã nguồn (`yao/crypto.py`, `archive.py`, `path_safety.py`, `staging.py`, `folder_backup.py`, `sources.py`, `reference_yaf_reader.py`, `YAF_FORMAT_SPEC.md`) | `PASS` | `0` lỗi `P0`/`P1`; phân biệt rõ thuật toán chuẩn hóa với thiết kế định dạng YAF v2. |
| **C** | Kiểm tra `requirements.txt` ↔ `pyproject.toml`, dựng wheel kiểm tra font & script, cài mới ngoài repo (`/tmp/yao-clean-verify/venv`), chạy `backup → info → wrong-pw → verify → restore` + `reference_yaf_reader.py --extract` + SHA-256 | `PASS` | Ban đầu phát hiện `F-P2-01..04`; sau khi sửa đã vượt qua toàn bộ kiểm chứng cài đặt độc lập. |
| **D** | Phân loại và xử lý phát hiện `P0–P2` (không triển khai `P3`, không đổi YAF/thuật toán) | `PASS` | Đã sửa `4` lỗi `P2` cấu hình/tài liệu; `F-P2-05` (DOCX v2) giữ nguyên chờ duyệt. |
| **E** | Chạy kiểm thử hồi quy: `unittest` (64 ca gồm KAT), `ruff`, `bandit`, `pip check`, `pip-audit`, `core decoupling`, CLI smoke, interop & SHA-256, kiểm tra hash Windows `.exe` | `PASS` | Đạt 100% trên mọi cổng kiểm chứng thực thi được. |
| **F** | Nghiệm thu 8 yêu cầu chính thức Đề tài 2 và 30 tiêu chí barem (3 lần kiểm tra) | `PASS` *(có giới hạn ghi rõ)* | 8/8 yêu cầu `PASS`; 27/30 tiêu chí `PASS`, 3 tiêu chí trình diễn trực tiếp (Tiêu chí 10 Lần 1–3) = `NOT VERIFIED`. |
| **G** | Đối chiếu nội dung `dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` với mã nguồn & kết quả thực tế | `FAIL` *(3 lỗi nhẹ `P2` chờ duyệt sửa)* | Lõi mật mã, benchmark, sơ đồ, 30 tiêu chí đúng; có `3` chi tiết kỹ thuật nhỏ cần hiệu đính trong `Bảng 13`, `Bảng 22`, `Bảng 24`. |

---

## 4. Danh Sách Phát Hiện

| Mã | Mức độ | Vị trí | Mô tả phát hiện & Bằng chứng thực tế | Trạng thái xử lý |
|---|---|---|---|---|
| **`F-P2-01`** | **P2** | `pyproject.toml` | Thiếu `[build-system]`, `[project.scripts]` và `[tool.setuptools.package-data]`. Bằng chứng trước sửa: dựng `yao-0.2.0-py3-none-any.whl` cho `TTF_FONTS_IN_WHEEL: []` (mất cả 4 font `JetBrainsMono-*.ttf` khi cài sang máy khác) và `ENTRY_POINTS_FILES: []` (không có lệnh `yao`/`yao-cli`). | **Đã khắc phục & Verified (`PASS`)** |
| **`F-P2-02`** | **P2** | `docs/BUILD_AND_RECOVERY.md` (L74) | Ghi lệnh `python docs/reference_yaf_reader.py path/to/backup.yaf ./verified_restore` thiếu cờ `--extract`. Bằng chứng: chạy thực tế báo lỗi `reference_yaf_reader.py: error: unrecognized arguments: /tmp/out`. | **Đã khắc phục & Verified (`PASS`)** |
| **`F-P2-03`** | **P2** | `README_local.md` (nhúng vào `PKG-INFO`/`METADATA`) | Văn bản vẫn mô tả bản đầu `.yao` (`YAO1`, chunk độc lập, lệnh `pyinstaller --windowed --name Yao app.py`), làm siêu dữ liệu wheel cài đặt bị lệch với `YAF v2`. | **Đã khắc phục & Verified (`PASS`)** |
| **`F-P2-04`** | **P2** | `document/03_cai_dat_va_chay.md`, `reports/YAO_FINAL_IMPLEMENTATION_REPORT.md` (§9.2) | `document/03_cai_dat_va_chay.md` vẫn ghi `76 ca` và liệt kê các tệp test đã xóa (`test_folder_backup.py`, `test_functional.py`, `test_ui.py`, `probe_ui_close.py`); `YAO_FINAL_IMPLEMENTATION_REPORT.md` §9.2 ghi cờ `--profiles` (số nhiều) trong khi `benchmark.py` nhận `--profile` (số ít). | **Đã khắc phục & Verified (`PASS`)** |
| **`F-P2-05`** | **P2** | `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` (`Bảng 13`, `Bảng 22`, `Bảng 24`) | 3 sai lệch chi tiết nhỏ so với mã nguồn: (1) `Bảng 22` ghi `CLI exit 3/4` trong khi `yao/cli.py:303` trả mã thoát `2` cho mọi lỗi; (2) `Bảng 24` thiếu cờ `--extract` cho `reference_yaf_reader.py`; (3) `Bảng 13` UC03 ghi `verification_status='verified'` sau backup trong khi `yao/archive.py:154` & `ui/main_window.py:1097` ghi trung thực `'not_verified'`. | **Chưa sửa DOCX — Đề xuất chờ phê duyệt (Mục 12)** |

> Ghi nhận: **Không phát hiện bất kỳ lỗi `P0` hoặc `P1` nào** trong lõi mật mã, định dạng `YAF v2`, Staging/Rollback, Path Safety, CLI hay tính tương thích ngược. Không thực hiện hạng mục `P3`.

---

## 5. Các Thay Đổi Thực Tế (Stage D)

### 5.1. `F-P2-01` — Bổ sung cấu hình đóng gói chuẩn trong `pyproject.toml`
- **Nguyên nhân:** `pyproject.toml` trước đó chỉ khai báo `[project]` và `[tool.setuptools.packages.find]`, thiếu khai báo `[build-system]`, thiếu `package-data` cho font và thiếu `scripts`.
- **Vị trí:** [`pyproject.toml`](../pyproject.toml) (L1–28).
- **Bằng chứng lỗi:** `WHEEL_TTF_FONTS: []`, `ENTRY_POINTS_FILES: []` khi build wheel trước sửa.
- **Phạm vi ảnh hưởng:** Chỉ ảnh hưởng quá trình `pip install` / build wheel Python; không tác động tới logic runtime, lõi mật mã hay binary PyInstaller Windows.
- **Giải pháp:** Thêm `[build-system]` (`setuptools>=68`), `[project.scripts]` (`yao = "ui.main_window:run"`, `yao-cli = "yao.cli:main"`), và `[tool.setuptools.package-data]` (`ui = ["assets/fonts/*.ttf"]`).
- **Kiểm thử hồi quy:** Dựng lại wheel xác nhận `WHEEL_TOTAL_FILES: 33`, đủ 4 tệp `JetBrainsMono-*.ttf`, đủ `entry_points.txt`; cài đặt sạch vào `/tmp/yao-clean-verify/venv` và chạy trực tiếp lệnh `yao-cli` từ ngoài repository đạt 100%.

### 5.2. `F-P2-02` — Sửa cú pháp lệnh trình đọc độc lập trong `docs/BUILD_AND_RECOVERY.md`
- **Nguyên nhân:** Ghi thiếu tùy chọn `--extract` so với khai báo `argparse` trong `docs/reference_yaf_reader.py:408`.
- **Vị trí:** [`docs/BUILD_AND_RECOVERY.md`](../docs/BUILD_AND_RECOVERY.md) (L20–26, L73–79).
- **Bằng chứng lỗi:** `.venv/bin/python docs/reference_yaf_reader.py /tmp/nonexistent.yaf /tmp/out` trả lỗi `unrecognized arguments: /tmp/out`.
- **Phạm vi ảnh hưởng:** Tài liệu khôi phục khẩn cấp (không đổi mã nguồn).
- **Giải pháp:** Cập nhật đúng cú pháp `python docs/reference_yaf_reader.py path/to/backup.yaf --extract ./verified_restore` và bổ sung hướng dẫn chạy lệnh `yao-cli`.
- **Kiểm thử hồi quy:** Chạy trực tiếp `reference_yaf_reader.py sample.yaf --extract restored_ref --password-stdin` trong môi trường sạch ngoài repo → `verified: True`, khớp SHA-256 100%.

### 5.3. `F-P2-03` — Đồng bộ siêu dữ liệu đóng gói trong `README_local.md`
- **Nguyên nhân:** `README_local.md` còn từ bản `v0.1` (`YAO1`/`.yao`) nhưng đang được `pyproject.toml` dùng làm `readme` để nhúng vào `METADATA` của wheel.
- **Vị trí:** [`README_local.md`](../README_local.md).
- **Bằng chứng lỗi:** Kiểm tra `yao.egg-info/PKG-INFO` chứa mô tả cũ `File .yao` và lệnh `pyinstaller --windowed --name Yao app.py`.
- **Phạm vi ảnh hưởng:** Siêu dữ liệu gói phân phối và hướng dẫn khởi đầu.
- **Giải pháp:** Cập nhật ngắn gọn đúng kiến trúc `YAF v2`, `Argon2id + HKDF-SHA256 + AES-256-GCM + Trailer 'T'`, `yao-cli`, `reference_yaf_reader.py --extract`, `64` tests và `packaging\build_windows.ps1`.
- **Kiểm thử hồi quy:** Kiểm tra trực tiếp `yao-0.2.0.dist-info/METADATA` trong wheel mới chứa `cryptography==51.0.1` và `Yao Archive Format (YAF v2)` (`WHEEL_METADATA_VERIFIED_OK`).

### 5.4. `F-P2-04` — Đồng bộ lệnh kiểm thử & benchmark trong tài liệu cài đặt
- **Nguyên nhân:** `document/03_cai_dat_va_chay.md` còn thông tin ngày 27/12 (`76` tests, tên file test đã xóa) và `YAO_FINAL_IMPLEMENTATION_REPORT.md` §9.2 ghi sai tên cờ `--profiles` thay vì `--profile`.
- **Vị trí:** [`document/03_cai_dat_va_chay.md`](../document/03_cai_dat_va_chay.md) (L30–56) và [`reports/YAO_FINAL_IMPLEMENTATION_REPORT.md`](YAO_FINAL_IMPLEMENTATION_REPORT.md) (L206–210).
- **Bằng chứng lỗi:** Kiểm tra `ls tests/` chỉ có `6` tệp (`64` ca); đọc `benchmark.py:37` xác nhận chỉ có `--profile` số ít.
- **Phạm vi ảnh hưởng:** Tài liệu hướng dẫn tái lập (không đổi mã nguồn hay số liệu lịch sử).
- **Giải pháp:** Cập nhật khớp chính xác `6` tệp test (`64` ca), `ruff`/`bandit`/`core decoupling`, `reference_yaf_reader.py --extract` và `benchmark.py --profile <name>`.
- **Kiểm thử hồi quy:** Xác minh toàn bộ câu lệnh mới khớp `argparse` của `benchmark.py` và chạy đạt `64/64` tests, `ruff`, `bandit`.

---

## 6. Kiểm Chứng Kiến Trúc Mật Mã (Giai đoạn B)

### 6.1. Phân biệt Thuật toán Mật mã Chuẩn vs Cấu trúc Định dạng Tự Thiết Kế

| Tầng | Thành phần | Bản chất & Căn cứ | Đánh giá |
|---|---|---|---|
| **Thuật toán mật mã chuẩn hóa (Standard Primitives)** | `Argon2id` (`RFC 9106`), `HKDF-SHA256` (`RFC 5869`), `AES-256-GCM` (`FIPS 197`, `NIST SP 800-38D`), `SHA-256` (`FIPS 180-4`) | Thực thi 100% qua thư viện chuẩn (`argon2-cffi==25.1.0`, `cryptography==51.0.1`, `hashlib`), không tự viết thuật toán mật mã; đối chiếu KAT quốc tế. | `PASS` |
| **Cấu trúc định dạng lưu trữ tự thiết kế (YAF v2)** | Tệp đơn `.yaf` (`b"YAO2"`), Header JSON 6 khóa, `FRAME_PREFIX (>cQI)`, `INNER_RECORD (>cHQII)`, nonce tất định `Y2RC`/`Y2TR`, AAD 45B, `stream_sha256`, Trailer `'T'`, Staging `0o700` + rollback | Công bố đặc tả mở tại [`docs/YAF_FORMAT_SPEC.md`](../docs/YAF_FORMAT_SPEC.md); kiểm chứng chéo bằng [`docs/reference_yaf_reader.py`](../docs/reference_yaf_reader.py) (0 import từ `yao/`/`ui/`). YAF **không phải** thuật toán mã hóa mới. | `PASS` |

### 6.2. Kiểm chứng 17 Bất biến An toàn Cốt lõi

| STT | Bất biến kiểm tra | Vị trí mã nguồn đối chiếu | Bằng chứng kiểm thử | Kết quả |
|---:|---|---|---|---|
| 1 | KDF Argon2id & giới hạn chống DoS | `yao/crypto.py` (`t=3, m=64 MiB, p=2`; trần giải mã `t<=10, m<=256 MiB, p<=8, t*m<=1 GiB-pass`, `_strict_int`) | `test_rfc9106_argon2id_vector_and_cross_implementation`, `test_kdf_tight_bounds_budget_and_password_policy` | `PASS` |
| 2 | Salt & `archive_id` ngẫu nhiên | `yao/crypto.py::new_salt` (`os.urandom(16)`), `yao/archive.py:530` (`os.urandom(16)`) | `test_yaf_magic_metadata_confidentiality_and_fresh_context` | `PASS` |
| 3 | Key separation (`HKDF-SHA256`) | `yao/crypto.py::derive_archive_keys` (`YAO2-RECORD-AEAD` vs `YAO2-TRAILER-AEAD`, `del master_key`) | `test_rfc5869_hkdf_sha256_appendix_a_vectors_and_yao_key_separation` (A.1–A.3 + `hmac` thuần) | `PASS` |
| 4 | Nonce uniqueness | `yao/archive.py` (`b"Y2RC"+U64(seq)`, `b"Y2TR"+U64(N)`, chặn `MAX_RECORDS=2^32`, `MAX_ARCHIVE_BYTES=2^42`, không append) | `test_yaf_magic_metadata_confidentiality_and_fresh_context`, `test_structured_yaf_reference_test_vector` | `PASS` |
| 5 | AES-GCM authentication tag | `yao/crypto.py` (`AESGCM` 128-bit tag), `yao/archive.py` (bắt `InvalidTag` → `AuthenticationError`) | `test_nist_sp800_38d_aes_256_gcm_test_vectors` (TC15–16), `test_modified_archive_is_rejected` | `PASS` |
| 6 | AAD (không chứa dữ liệu nhạy cảm) | `yao/archive.py` (`aad = header_hash || frame_prefix` 45B; path/size nằm trong bản mã `'R'`) | `test_yaf_magic_metadata_confidentiality_and_fresh_context`, `test_full_package_integrity_attacks_all_rejected` | `PASS` |
| 7 | Header binding nguyên văn (verbatim) | `yao/archive.py:552,720` (`SHA-256(header_bytes)` làm HKDF salt & tiền tố AAD) | `test_stored_header_bytes_hashed_verbatim_not_recanonicalized` | `PASS` |
| 8 | Framing & sequence validation | `yao/archive.py:745-748` (`seq_idx != expected_seq` → `InvalidArchiveError`) | `test_full_package_integrity_attacks_all_rejected` | `PASS` |
| 9 | Authenticated Trailer `'T'` | `yao/archive.py:834-894` (`manifest_key`, `stream_sha256` qua `hmac.compare_digest`, kiểm tổng số bản ghi/tệp/thư mục/byte) | `test_full_package_integrity_attacks_all_rejected`, `docs/reference_yaf_reader.py` | `PASS` |
| 10 | Phát hiện cắt cụt, sửa, thiếu/lặp/đảo record, dư byte | `yao/archive.py` (`_read_exact`, `handle.read(1) != b""`, `stream_hasher`) | `test_full_package_integrity_attacks_all_rejected` (8 vector tấn công) | `PASS` |
| 11 | Giới hạn cấp phát bộ nhớ trước giải mã | `yao/archive.py` (`HEADER_LIMIT=128 KiB`, `TRAILER_LIMIT=256 KiB`, `36 <= ct_len <= chunk_size + 32803`) | `test_frame_and_header_input_bounds_prevent_ram_dos` (`tracemalloc < 4 MiB` với sparse 128 MiB) | `PASS` |
| 12 | Xử lý mật khẩu sai | `yao/archive.py` (`AuthenticationError`), `yao/cli.py` (exit code `2`, JSON `cryptographic`) | `test_wrong_password_is_rejected`, clean install smoke `CLEAN_WRONG_PW_REJECTED_OK: rc= 2` | `PASS` |
| 13 | Không rò rỉ mật khẩu & khóa | Không ghi mật khẩu/khóa ra Header, `metadata.json`, SQLite, CSV, log; `del master_key, enc_key, manifest_key` trong `finally` | `test_folder_metadata_and_archive_header_never_leak_secrets`, `test_csv_formula_injection_neutralized` | `PASS` *(ghi nhận giới hạn RAM CPython)* |
| 14 | Verify-before-commit | `yao/archive.py::restore_backup`, `yao/folder_backup.py::_verify_folder_metadata_against_stats` | `test_b2_folder_metadata_policy_privacy_and_pre_commit_mismatch_rejection`, `test_staging_directory_permissions_and_reference_reader_never_commits_unverified` | `PASS` |
| 15 | Staging `0o700`, rollback & path containment | `yao/staging.py` (`_preflight_merge`, `_merge_staging`, `_perform_rollback`), `yao/path_safety.py`, `_StagedRecordWriter._check_case_collision` | `test_restore_rollback.py` (11 ca), `test_unsafe_relative_paths_rejected_against_traversal` | `PASS` *(best-effort rollback)* |
| 16 | Khôi phục đúng nội dung & cấu trúc thư mục | `yao/archive.py`, `yao/sources.py` (tệp 0B, nhị phân, Unicode, thư mục rỗng) | `test_backup_and_restore_directory`, `test_empty_file_is_preserved`, `CLEAN_SHA256_3WAY_MATCH_OK` | `PASS` |
| 17 | Tương thích định dạng legacy (`YAO1`, `.yao`, B2) | `yao/archive.py::detect_backup_kind`, `_decode_yao1_to_staging`, `LegacyKdfLimitError`, `yao/folder_backup.py` | `test_yao1_legacy_restore_warning_and_high_kdf_compatibility`, `artifacts/validation/yaf_backward_compat.txt` (`HEAD 7bb4581`) | `PASS` |

---

## 7. Kiểm Chứng Tám Yêu Cầu Chính Thức Đề Tài 2 (Giai đoạn F)

*(Đánh giá tập trung trực tiếp vào 8 yêu cầu bắt buộc; OAuth, giao diện mở rộng hay đóng gói `.exe` không được dùng để thay thế bằng chứng mật mã cốt lõi.)*

| STT | Yêu cầu chính thức Đề tài 2 | Thành phần lõi & giao diện | Bằng chứng kiểm chứng trực tiếp | Kết quả |
|---:|---|---|---|---|
| **1** | Giao diện chọn tệp/thư mục nguồn và vị trí lưu bản sao | `ui/pages.py`, `ui/picker.py`, `ui/main_window.py`, `yao/sources.py` | `tests/test_gui_yaf.py` (4 ca), ảnh chụp thật WSLg `artifacts/screenshots/ui_02_backup_yaf.png` & `ui_03_restore_yaf.png`, Windows `qwindows` smoke | `PASS` |
| **2** | Hỗ trợ sao lưu nhiều loại tệp thông thường và giữ cấu trúc thư mục | `yao/sources.py`, `yao/archive.py` | `test_backup_and_restore_directory`, `test_empty_file_is_preserved`, cài đặt độc lập kiểm khớp Unicode/nhị phân/0B/thư mục rỗng (`CLEAN_SHA256_3WAY_MATCH_OK`) | `PASS` |
| **3** | Cho phép người dùng thiết lập mật khẩu bảo vệ bản sao lưu | `yao/crypto.py` (`>= 12` ký tự mới, độ mạnh `0–100`), `ui/pages.py`, `yao/cli.py` | `test_kdf_tight_bounds_budget_and_password_policy`, `test_empty_password_rejected_without_archive`, `test_password_strength_scoring_and_timings_breakdown` | `PASS` |
| **4** | Dẫn xuất khóa bằng KDF phù hợp và mã hóa dữ liệu bằng `AES-GCM` | `yao/crypto.py` (`Argon2id`, `HKDF-SHA256`, `AES-256-GCM`) | KAT `NIST SP 800-38D` (TC15–16), `RFC 9106` (§5.3 + đối chiếu OpenSSL/Rust), `RFC 5869` (A.1–A.3 + đối chiếu `hmac` thuần) | `PASS` |
| **5** | Lưu bản sao lưu cùng metadata cần thiết để giải mã/khôi phục | `yao/archive.py` (Header 6 khóa + metadata mã hóa trong `'R'` & Trailer `'T'`), `docs/YAF_FORMAT_SPEC.md` | `test_yaf_magic_metadata_confidentiality_and_fresh_context`, `docs/reference_yaf_reader.py` giải mã độc lập, `test_b2_folder_metadata_policy_privacy_and_pre_commit_mismatch_rejection` | `PASS` |
| **6** | Khôi phục đúng nội dung và cấu trúc thư mục | `yao/archive.py::restore_backup`, `yao/staging.py`, `yao/path_safety.py` | 100% khớp SHA-256 trên Core, CLI, GUI, Reference Reader, tương thích ngược `HEAD 7bb4581` và Windows `Yao.exe`/`yao-cli.exe` | `PASS` |
| **7** | Xử lý mật khẩu sai, tệp không tồn tại, bản sao lưu bị sửa/hỏng | `yao/errors.py`, `yao/archive.py`, `yao/staging.py` | `test_wrong_password_is_rejected`, `test_missing_source_or_archive_rejected_without_partial_output`, `test_full_package_integrity_attacks_all_rejected`, `test_restore_rollback.py` | `PASS` |
| **8** | Thống kê thời gian sao lưu và khôi phục ở ít nhất ba mức dung lượng | `yao/benchmark.py`, `benchmark.py`, `ui/dialogs.py` | Thực nghiệm `5` mức (`1, 10, 50, 100, 250 MiB` × `3` lượt) & `4` cấu trúc tệp trong `artifacts/benchmarks/benchmark_*.csv` (vượt ngưỡng 3 mức, `bytes_match=True`) | `PASS` |

---

## 8. Ma Trận 30 Tiêu Chí Barem Chính Thức (3 Lần Kiểm Tra)

*(Nguyên văn 30 tiêu chí trích từ `document/nguon/de_tai_16_25.docx`. Không tự chấm `10/10` cho các tiêu chí phụ thuộc trình diễn trực tiếp tại lớp; tỷ trọng `30%–30%–40%` chỉ là trọng số gợi ý chưa được xác nhận bởi đề cương học phần.)*

| Đợt | STT | Tiêu chí đánh giá chính thức | Đánh giá hiện tại | Minh chứng trực tiếp & Ghi chú minh bạch |
|---|---:|---|---|---|
| **Lần 1** | 1 | Xác định mục tiêu dự án | `PASS` | `dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` (Bìa, Mở đầu, Bảng 2), `YAO_FINAL_IMPLEMENTATION_REPORT.md` |
| **Lần 1** | 2 | Phân tích yêu cầu chức năng | `PASS` | Bảng 10 (`REQ-01..08`), `YAO_REQUIREMENTS_TRACEABILITY.csv`, Hình 3 Use Case |
| **Lần 1** | 3 | Phân tích yêu cầu bảo mật | `PASS` | Bảng 3, Bảng 16 Threat Model, Bảng 17 (`INV-01..11`), `YAO_SECURITY_INVARIANTS.csv` |
| **Lần 1** | 4 | Lựa chọn thuật toán mật mã | `PASS` | Chương 1 (§1.3–1.6), `YAO_CRYPTOGRAPHIC_REVIEW.md` (Argon2id, HKDF-SHA256, AES-256-GCM, SHA-256) |
| **Lần 1** | 5 | Thiết kế kiến trúc hệ thống | `PASS` | Hình 6 mới, `AGENTS.md`, kiểm chứng `CORE_DECOUPLED_OK` (0 `PySide6` trong `yao/`) |
| **Lần 1** | 6 | Thiết kế quy trình xử lý dữ liệu | `PASS` | Hình 4 (5 Security Gates), Hình 5 (Sequence Staging + Rollback), `docs/YAF_FORMAT_SPEC.md` §6 |
| **Lần 1** | 7 | Thiết kế lưu trữ dữ liệu | `PASS` | Hình 2 & Bảng 20 (`YAF v2`), Hình 7 ERD mới & Bảng 18–19 (`state.sqlite3`) |
| **Lần 1** | 8 | Xây dựng giao diện ban đầu | `PASS` | `ui/*.py`, 5 ảnh chụp thật WSLg (`artifacts/screenshots/ui_01..05.png`), Windows `qwindows` |
| **Lần 1** | 9 | Xây dựng và chạy được nền tảng ứng dụng | `PASS` | Cài mới ngoài repo `/tmp/yao-clean-verify/venv` thành công + Windows `Yao.exe`/`yao-cli.exe` |
| **Lần 1** | 10 | Báo cáo tiến độ và giải thích thiết kế | `NOT VERIFIED` | Có `IMPLEMENTATION_PROGRESS.md` & `TECHNICAL_DECISIONS.md`, nhưng chưa có biên bản chấm trình diễn trực tiếp tại lớp |
| **Lần 2** | 1 | Hoàn thiện các chức năng đầu vào | `PASS` | `yao/sources.py`, `ui/picker.py`, chặn đích lồng nguồn, bỏ qua symlink/reparse point |
| **Lần 2** | 2 | Tích hợp thư viện mật mã | `PASS` | `cryptography==51.0.1` (`0` CVE), `argon2-cffi==25.1.0` trong `yao/crypto.py` |
| **Lần 2** | 3 | Triển khai chức năng mật mã chính | `PASS` | `yao/archive.py::create_backup` (Argon2id + HKDF + AES-256-GCM + nonce tất định + `stream_sha256` + Trailer `'T'`) |
| **Lần 2** | 4 | Triển khai chức năng xác minh/khôi phục | `PASS` | `verify_archive`, `restore_backup`, `restore_folder_backup` qua Staging & Rollback |
| **Lần 2** | 5 | Quản lý khóa và tham số bảo mật | `PASS` | Salt/archive_id 16B CSPRNG, phân tách khóa HKDF, trần KDF chống DoS, không lưu bí mật ra đĩa |
| **Lần 2** | 6 | Tích hợp mật mã vào quy trình nghiệp vụ | `PASS` | GUI (`QThread`) & CLI (`yao-cli`) dùng chung lõi `yao/`; `test_gui_yaf.py` + cài sạch ngoài repo |
| **Lần 2** | 7 | Xử lý đầu vào không hợp lệ | `PASS` | Chặn mật khẩu `<12`, header/ct_len quá ngưỡng, khóa JSON trùng, `bool`, đường dẫn độc hại/Win32/ADS |
| **Lần 2** | 8 | Phát hiện xác minh thất bại | `PASS` | Từ chối sai mật khẩu, sửa bit/header, xóa/đảo/lặp khung, mất Trailer, dư byte, lệch metadata B2 |
| **Lần 2** | 9 | Kiểm thử chức năng mật mã (`>= 3` tình huống) | `PASS` | 19 ca mật mã/YAF (`test_archive.py` + `test_yaf_format.py`) + Reference Reader độc lập |
| **Lần 2** | 10 | Trình diễn tiến độ và giải thích mã nguồn | `NOT VERIFIED` | Đã chuẩn bị kịch bản demo & giải thích (`YAO_DEFENSE_GUIDE.md`), phụ thuộc trình diễn trực tiếp |
| **Lần 3** | 1 | Hoàn thiện chức năng ứng dụng | `PASS` | Đủ 8/8 yêu cầu Đề tài 2 + tương thích ngược `YAO1`/B2 + CLI độc lập |
| **Lần 3** | 2 | Hoàn thiện giao diện và khả năng sử dụng | `PASS` | 5 trang + 4 hộp thoại PySide6, 2 cột trạng thái trung thực, CSV 23 cột, đóng gói đủ 4 font |
| **Lần 3** | 3 | Đảm bảo tính đúng đắn của thuật toán mật mã | `PASS` | KAT `NIST SP 800-38D`, `RFC 9106` (+ OpenSSL), `RFC 5869` A.1–A.3 (+ `hmac` thuần), Reference Reader độc lập, `0` CVE |
| **Lần 3** | 4 | Đảm bảo an toàn quản lý khóa và dữ liệu | `PASS` | Mật khẩu `>=12`, Staging `0o700`, rollback, SQLite `?` + `0o600` POSIX *(ghi nhận giới hạn RAM CPython & ACL Windows)* |
| **Lần 3** | 5 | Kiểm thử chức năng thông thường | `PASS` | `KB-01`, `KB-02`, `KB-10` (5 mức × 3 lượt + 4 profiles khớp 100% SHA-256), cài độc lập ngoài repo |
| **Lần 3** | 6 | Kiểm thử tình huống mất an toàn (`>= 3`) | `PASS` | `KB-03..KB-09` (>25 ca bảo mật thực tế trên Linux & Windows NTFS) |
| **Lần 3** | 7 | Phân tích kết quả và giới hạn an toàn | `PASS` | Báo cáo phân tích KDF/IO/Overhead/Peak Heap và công bố minh bạch 6 giới hạn kỹ thuật |
| **Lần 3** | 8 | Hoàn thiện mã nguồn và hướng dẫn triển khai | `PASS` | Ruff `0` lỗi, Bandit `0` Med/High, `pyproject.toml` cài độc lập đạt, `docs/BUILD_AND_RECOVERY.md` đã sửa |
| **Lần 3** | 9 | Hoàn thiện báo cáo dự án | `PASS` *(cần duyệt 3 hiệu đính nhỏ ở Mục 12)* | `dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` (`60` trang) hoàn chỉnh TOC/LOT/LOF/hình/bảng; còn `3` chi tiết nhỏ liệt kê ở `F-P2-05` |
| **Lần 3** | 10 | Trình diễn và trả lời phản biện | `NOT VERIFIED` | Đã hoàn tất 11 câu phản biện & kịch bản demo (`Phụ lục A`, `YAO_DEFENSE_GUIDE.md`); chờ buổi bảo vệ thực tế |

---

## 9. Kết Quả Kiểm Thử Thực Tế (Giai đoạn E)

*(Lưu ý học thuật: 64 ca kiểm thử đạt xác nhận không có hồi quy trên các kịch bản đã lập trình, không được đánh đồng với chứng minh an toàn tuyệt đối ngoài mô hình đe dọa.)*

| Cổng kiểm chứng | Môi trường | Kết quả thực tế | Trạng thái |
|---|---|---|---|
| **`unittest` (toàn bộ 6 mô-đun, gồm KAT NIST/RFC 9106/RFC 5869)** | Linux WSL2 (`.venv`, sau sửa P2) | **`Ran 64 tests in 15.260s — OK`** (`0` fail, `0` error, `0` skip) | `PASS` |
| **`unittest` (Windows Native NTFS)** | Windows 11 (`.venv-win`, `Python 3.13.11`, mã nguồn thực thi không đổi) | **`Ran 64 tests in 22.094s — OK (skipped=2)`** (2 skip điều kiện OS POSIX `chmod`) | `PASS` |
| **`ruff check .`** | Linux WSL2 (`ruff 0.17.8`) | **`All checks passed!`** (`0` lỗi) | `PASS` |
| **`bandit -c pyproject.toml ... -ll -q`** | Linux WSL2 (`bandit 1.9.4`, `9.248 LOC`) | **`0` cảnh báo Medium/High** (`3 Low` false-positive, `3 #nosec`) | `PASS` |
| **Core Decoupling (`PySide6` isolation)** | Repo `.venv` & Clean venv `/tmp/yao-clean-verify` | **`REPO_CORE_DECOUPLED_OK`** & **`CLEAN_VENV_CORE_DECOUPLED_OK`** | `PASS` |
| **Clean Out-of-Repo Install + CLI + Reference Reader + SHA-256** | `/tmp/yao-clean-verify/venv` (ngoài `/home/cyberbount/PY_APP`) | Import `yao`/`ui`/`cryptography==51.0.1` từ site-packages; đủ 4 font; `yao-cli` backup/info/sai mật khẩu (`rc=2`)/verify/restore + `reference_yaf_reader.py --extract` đạt **`CLEAN_SHA256_3WAY_MATCH_OK: entries= 5`** | `PASS` |
| **Tương thích ngược `YAO1` / Folder B2 / pre-refactor `YAO2`** | Linux WSL2 (`artifacts/validation/yaf_backward_compat.txt`, mã lõi không đổi) | `sha256_match=True` trên cả `YAO1` & Folder tạo từ `git archive HEAD 7bb4581` và `YAO2` tiền refactoring | `PASS` |
| **Benchmark đa lượt (`repeats=3`, `5` mức + `4` profiles)** | Linux WSL2 `ext4` (tận dụng kết quả đã chốt trên `cryptography==51.0.1` vì mã hiệu năng không đổi) | `1..250 MiB` (`Peak Py <= 4,01 MiB`, `250,76 MiB/s` lưu / `262,12 MiB/s` hồi ở 250 MiB, `bytes_match=True`) | `PASS` |
| **Google OAuth / OIDC Live (`accounts.google.com`)** | Không có OAuth client credentials thật | Logic PKCE, state TTL/Lock, JWS `RS256`/`ES256`, anti-hijack đã `Mock-tested`; live không thể chạy | `NOT VERIFIED` |

---

## 10. Kiểm Chứng Dependency

| Kiểm tra | Kết quả thực tế | Trạng thái |
|---|---|---|
| **Nhất quán phiên bản `cryptography==51.0.1`** | Khớp đồng nhất giữa `requirements.txt`, `pyproject.toml`, `.venv`, Windows `.venv-win` (`WIN_CRYPTOGRAPHY_VERSION=51.0.1`) và môi trường cài mới `/tmp/yao-clean-verify/venv` (`51.0.1`). | `PASS` |
| **`pip check` (repo `.venv` & clean venv)** | Cả hai môi trường trả **`No broken requirements found.`** | `PASS` |
| **`pip-audit 2.10.1` (tái chạy sau sửa P2)** | **`No known vulnerabilities found`** trên toàn bộ `14/14` gói (`0` CVE/GHSA/PYSEC). | `PASS` |
| **Package discovery & UI resources trong wheel** | `yao-0.2.0-py3-none-any.whl` (`618.826 B`, `33` tệp) chứa đủ `yao/`, `ui/`, 4 tệp `ui/assets/fonts/JetBrainsMono-*.ttf`, và `entry_points.txt` (`yao`, `yao-cli`). | `PASS` |

---

## 11. Kiểm Chứng Windows Artifact

Do đợt hoàn thiện này chỉ sửa siêu dữ liệu đóng gói Python (`pyproject.toml`) và tài liệu Markdown (không sửa `yao/*.py`, `ui/*.py`, `app.py`, tài nguyên UI hay `packaging/*`), **không thực hiện build lại Windows `.exe`** theo đúng nguyên tắc Mục 6; thay vào đó đã kiểm tra trực tiếp tính tồn tại, toàn vẹn SHA-256 và log smoke test hiện hữu:

- **`dist\Yao\Yao.exe`:** Tồn tại tại `C:\Users\Moderator\AppData\Local\Temp\yao-win-build\dist\Yao\Yao.exe` (`2.438.674 B`), `sha256sum` thực tế `110df14f9332bfc138544d98bf108d62c5d8816887c88f37947a50f4f32af936` khớp **100%** với [`artifacts/validation/win_dist_SHA256SUMS.txt`](../artifacts/validation/win_dist_SHA256SUMS.txt) — **`PASS`**.
- **`dist\yao-cli\yao-cli.exe`:** Tồn tại tại `C:\Users\Moderator\AppData\Local\Temp\yao-win-build\dist\yao-cli\yao-cli.exe` (`1.975.894 B`), `sha256sum` thực tế `27f516b7a8d9b822f80ed269e6d27b27256b2d35e40e7af3388802975f3e5151` khớp **100%** với `win_dist_SHA256SUMS.txt` (`0` DLL thuộc `PySide6`/`Qt6`/`shiboken`) — **`PASS`**.
- **Minh chứng E2E Windows (`artifacts/validation/win_artifact_smoke.txt`):** `WIN_CRYPTOGRAPHY_VERSION=51.0.1`, đủ 4 font `JetBrains Mono`, `YAF_FORMAT_SPEC.md`, `qwindows.dll`, `CLI_E2E_OK wrong_pw_rc=2`, `YAO_EXE_COLD_OK`, `GUI_AND_INTEROP_OK`, `YAO_EXE_WARM_OK`, `ALL WINDOWS E2E CHECKS PASSED` — **`PASS`**.
- **Lưu ý minh bạch:** Benchmark đa lượt mới chỉ đo trên Linux WSL2 `ext4` (chưa chạy trên Windows NTFS — `NOT VERIFIED` cho thông lượng NTFS), và thao tác click UI tự động bên trong tiến trình `Yao.exe` đóng băng (WinUI/pywinauto) chưa thực hiện (`NOT VERIFIED`; giao diện `qwindows` đã kiểm qua `.venv-win` và khởi chạy lạnh/ấm `Yao.exe`).

---

## 12. Đánh Giá Tính Nhất Quán Của Báo Cáo DOCX v2 (Giai đoạn G)

Đã kiểm tra trực tiếp [`reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`](dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx) (`312` đoạn văn, `32` bảng gồm bảng bìa + `Bảng 1..31`, `14` hình vẽ, `60` trang):

- **Các hạng mục ĐẠT NHẤT QUÁN HOÀN TOÀN (`PASS`):**
  - Thuật toán & tham số (`Argon2id t=3/64 MiB/p=2`, trần DoS `256 MiB / t<=10 / 1 GiB-pass`, `HKDF-SHA256` `YAO2-RECORD-AEAD`/`YAO2-TRAILER-AEAD`, `AES-256-GCM`, nonce `Y2RC`/`Y2TR`, AAD 45B, `stream_sha256`, Trailer `'T'`, `cryptography==51.0.1`).
  - Phân định rõ YAF không phải thuật toán mã hóa mới và thẻ GCM không cung cấp tính chống chối bỏ.
  - Kiến trúc (`14` mô-đun `yao/` độc lập `PySide6`, `8` mô-đun `ui/`, `packaging/`, `6` tệp test `64` ca, `CSV 23 cột`, `pip-audit 0 CVE`).
  - Số liệu benchmark `5` mức `1–250 MiB` (`0,1139s..1,0002s`, `250,76 / 262,12 MiB/s`, `Peak Py <= 4,01 MiB`) và `4` profiles khớp `100%` với `artifacts/benchmarks/benchmark_*.json`.
  - Số liệu Windows hash (`110df14f...f936`, `27f516b7...5151`), `0` chuỗi cũ `63` tests / `YAO1` sai lệch, 6 giới hạn an toàn, nguyên văn 8 yêu cầu & 30 tiêu chí, trọng số `30%–30%–40%` ghi rõ là gợi ý.

- **Danh sách `3` điểm chưa chính xác nhỏ cần người dùng phê duyệt trước khi sửa DOCX (`F-P2-05` — hiện giữ nguyên DOCX không sửa):**

| STT | Vị trí trong `dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` | Nội dung hiện tại trong DOCX v2 | Nội dung chính xác theo mã nguồn đề xuất cập nhật |
|---:|---|---|---|
| 1 | **Chương 2, Mục 2.5, `Bảng 13`** (`T13.R04`, bước 9 luồng chính UC03) | `ghi lịch sử với task_status ('success' hoặc 'partial_success' nếu skipped > 0) và verification_status='verified'` | `ghi lịch sử với task_status ('success' hoặc 'partial_success' nếu skipped > 0) và verification_status='not_verified'` *(vì `BackupStats` mặc định `not_verified` cho tới khi chạy pha `verify`/`restore` độc lập)* |
| 2 | **Chương 3, Mục 3.7, `Bảng 22`** (`T22.R02`, `T22.R03`, `T22.R05`) | Ghi `(CLI exit 3)` cho `InvalidArchiveError` / `MetadataMismatchError` và `(CLI exit 4)` cho `UnsafePathError` | Sửa thành **`(CLI exit 2; error_category='archive_format' / 'metadata_mismatch' / 'unsafe_path')`** khớp chính xác `yao/cli.py:303` |
| 3 | **Chương 4, Mục 4.2, `Bảng 24`** (`T24.R04`, Bước 4) | `.venv/bin/python docs/reference_yaf_reader.py <file.yaf> <out_dir>` | Sửa thành **`.venv/bin/python docs/reference_yaf_reader.py <file.yaf> --extract <out_dir>`** khớp `docs/reference_yaf_reader.py:408` |

*(Ghi chú bổ sung tùy chọn nếu cập nhật DOCX: thời gian chạy `64` ca test trên Linux có dao động tự nhiên giữa các lần chạy `15,260s – 18,627s` so với mốc `17,807s` ghi trong báo cáo — không phải lỗi sai lệch chức năng.)*

---

## 13. Rủi Ro Còn Tồn Tại

1. **Google OAuth/OIDC trực tiếp (`NOT VERIFIED`):** Thiếu OAuth client credentials thật nên chỉ xác minh qua Mock JWKS (`RS256`/`ES256`, PKCE, state TTL/Lock, chống chiếm tài khoản email).
2. **Vòng đời bí mật trong bộ nhớ CPython:** `del master_key, enc_key, manifest_key` giải phóng tham chiếu Python nhưng không đảm bảo xóa vật lý ngay vùng nhớ RAM như `explicit_bzero` trong C/Rust.
3. **Tính nguyên tử khi mất điện đột ngột:** Cơ chế Staging + `.yao-rollback-*` là *best-effort*; không đảm bảo nguyên tử phần cứng nếu mất điện giữa loạt lệnh `os.replace()`.
4. **Quyền tệp trên Windows & môi trường bị chiếm quyền quản trị:** `chmod 0o700`/`0o600` chỉ chủ động trên POSIX (Windows dựa vào ACL profile người dùng); mọi phần mềm user-space không bảo vệ được trước kẻ tấn công đã chiếm quyền `root`/Administrator hoặc cài keylogger.
5. **Tệp `YAO_FINAL_REVIEW_EVIDENCE.zip` chưa đóng gói lại sau 4 sửa đổi tài liệu/cấu hình P2:** Bản zip hiện tại vẫn toàn vẹn CRC (`99` tệp), nhưng phản ánh trạng thái trước khi cập nhật `pyproject.toml`, `README_local.md`, `docs/BUILD_AND_RECOVERY.md`, `document/03_cai_dat_va_chay.md` và `reports/YAO_FINAL_IMPLEMENTATION_REPORT.md` (có thể đóng gói lại sau khi người dùng duyệt sửa `F-P2-05` trong DOCX v2 để đồng bộ một lần).
6. **Không có tính chống chối bỏ pháp lý:** AES-256-GCM là MAC đối xứng, không thay thế chữ ký số bất đối xứng.

---

## 14. Danh Sách Tệp Thay Đổi Trong Đợt Kiểm Định Này

| Tệp | Loại thay đổi | Lý do |
|---|---|---|
| [`pyproject.toml`](../pyproject.toml) | Sửa (`P2`, `F-P2-01`) | Thêm `[build-system]`, `[project.scripts]` (`yao`, `yao-cli`) và `[tool.setuptools.package-data]` (`ui = ["assets/fonts/*.ttf"]`). |
| [`docs/BUILD_AND_RECOVERY.md`](../docs/BUILD_AND_RECOVERY.md) | Sửa (`P2`, `F-P2-02`) | Sửa lệnh `reference_yaf_reader.py` bổ sung cờ `--extract` và ghi nhận lệnh `yao-cli`. |
| [`README_local.md`](../README_local.md) | Sửa (`P2`, `F-P2-03`) | Đồng bộ mô tả gói `YAF v2` để siêu dữ liệu wheel (`METADATA`) khớp sản phẩm cuối. |
| [`document/03_cai_dat_va_chay.md`](../document/03_cai_dat_va_chay.md) | Sửa (`P2`, `F-P2-04`) | Cập nhật chính xác `64` ca test (`6` tệp), lệnh `reference_yaf_reader.py --extract` và benchmark `5` mức. |
| [`reports/YAO_FINAL_IMPLEMENTATION_REPORT.md`](YAO_FINAL_IMPLEMENTATION_REPORT.md) | Sửa (`P2`, `F-P2-04`) | Sửa ví dụ lệnh `benchmark.py` từ `--profiles` sang `--profile`. |
| [`reports/YAO_FINAL_ACCEPTANCE_REPORT.md`](YAO_FINAL_ACCEPTANCE_REPORT.md) | Tạo mới | Báo cáo nghiệm thu cuối cùng (sản phẩm bàn giao duy nhất của đợt này). |

> **Xác nhận không sửa đổi:** `0` thay đổi trong `yao/`, `ui/`, `app.py`, `benchmark.py`, `packaging/`, `tests/`, `requirements.txt`, `artifacts/`, `dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx` và `dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`.

---

## 15. Các Lệnh Đã Thực Hiện

1. Kiểm kê baseline: `git rev-parse HEAD && git status --short && ls -la ...`
2. Xác minh lỗi cú pháp `reference_yaf_reader.py` trước sửa: `.venv/bin/python docs/reference_yaf_reader.py /tmp/nonexistent.yaf /tmp/out`
3. Kiểm tra nội dung wheel trước và sau sửa: `pip wheel --no-deps -w /tmp/yao-clean-verify/wheels /home/cyberbount/PY_APP` + kiểm tra ZIP (`TTF_FONTS`, `entry_points.txt`, `METADATA`)
4. Kiểm tra tồn tại & hash Windows `.exe`: `sha256sum .../dist/Yao/Yao.exe .../dist/yao-cli/yao-cli.exe` đối chiếu `artifacts/validation/win_dist_SHA256SUMS.txt`
5. Kiểm tra CRC Evidence ZIP: `.venv/bin/python -c 'import zipfile; z=zipfile.ZipFile("YAO_FINAL_REVIEW_EVIDENCE.zip"); assert z.testzip() is None'`
6. Kiểm định đối chiếu nội dung DOCX v2 với mã nguồn: script `python-docx` đối chiếu `dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` và `ui/main_window.py`
7. Cài đặt độc lập ngoài repo & chạy E2E: `python3 -m venv /tmp/yao-clean-verify/venv && pip install /home/cyberbount/PY_APP && pip check`, chạy từ `/tmp/yao-clean-verify`: kiểm đường dẫn import (`yao`, `ui`, `cryptography==51.0.1`), 4 font `JetBrains Mono`, core decoupling, `yao-cli version/backup/info/verify(wrong+right)/restore`, `docs/reference_yaf_reader.py --extract`, kiểm khớp SHA-256 3 chiều
8. Kiểm thử hồi quy trên repo sau lần sửa cuối:
   - `tools/hexstrike-ai/.venv/bin/ruff check .` → `All checks passed!`
   - `tools/hexstrike-ai/.venv/bin/bandit -c pyproject.toml -r yao ui app.py benchmark.py docs/reference_yaf_reader.py packaging/cli_entry.py -ll -q` → `0` Medium/High
   - `.venv/bin/python -c 'import sys, yao.archive, yao.cli, yao.folder_backup; assert "PySide6" not in sys.modules; print("REPO_CORE_DECOUPLED_OK")'` → `REPO_CORE_DECOUPLED_OK`
   - `.venv/bin/python -m pip check` → `No broken requirements found.`
   - `/tmp/yao-pip-audit-venv/bin/pip-audit -r /tmp/yao_freeze_stagee.txt --no-deps --disable-pip` → `No known vulnerabilities found`
   - `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v` → `Ran 64 tests in 15.260s — OK`

---

## 16. Kết Luận Về Mức Độ Sẵn Sàng Nghiệm Thu

- **Kết luận chính thức:** **`READY WITH DOCUMENTED LIMITATIONS`**
- **Cơ sở kết luận:**
  - **100% đạt (`PASS`)** về tính đúng đắn mật mã (`Argon2id`, `HKDF-SHA256`, `AES-256-GCM`, `SHA-256`, KAT quốc tế, `0` lỗi `P0`/`P1`), an toàn dữ liệu và khôi phục (`Staging`, `path_safety`, `best-effort rollback`, tương thích ngược `YAO1`/B2), đáp ứng đầy đủ **8/8 yêu cầu Đề tài 2**, **`64/64`** kiểm thử tự động, **`0` CVE** trên `cryptography==51.0.1`, tách biệt kiến trúc `PySide6`, cài đặt sạch ngoài repository kèm font & console script, và Windows `.exe` đã kiểm chứng hash + E2E.
  - Xếp mức **`READY WITH DOCUMENTED LIMITATIONS`** (không xếp `READY FOR ACADEMIC SUBMISSION` tuyệt đối) vì hai lý do trung thực cần người dùng xác nhận/hoàn tất trước khi nộp cuối: **(1)** `3` chi tiết nhỏ (`F-P2-05`) trong `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` (`Bảng 13`, `Bảng 22`, `Bảng 24`) đang chờ người dùng phê duyệt chỉnh sửa (kèm tùy chọn đóng gói lại `YAO_FINAL_REVIEW_EVIDENCE.zip` một lần cuối sau khi chốt DOCX); và **(2)** các giới hạn đã ghi rõ gồm Google OAuth live (`NOT VERIFIED`), buổi trình diễn/hỏi đáp trực tiếp (Tiêu chí 10 Lần 1–3: `NOT VERIFIED`) và các giới hạn kỹ thuật cố hữu (bộ nhớ CPython, best-effort rollback khi mất điện, ACL Windows, không chống chối bỏ).
