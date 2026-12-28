# YAO — FINAL BASELINE CLOSURE REPORT (`v0.2.0` / `YAF v2`)

- **Dự án:** Yao — Encrypted Backup and Recovery System (`v0.2.0`, định dạng mặc định `Yao Archive Format (YAF v2, .yaf, magic b"YAO2")`)
- **Đề tài chính thức:** Đề tài 2 — *Xây dựng công cụ sao lưu và khôi phục dữ liệu có mã hóa* (`CLO4` chính, `CLO7` bổ trợ)
- **Tài liệu nguồn kích hoạt đợt đóng băng:** [`reports/YAO_INDEPENDENT_ACCEPTANCE_REVIEW.md`](YAO_INDEPENDENT_ACCEPTANCE_REVIEW.md)
- **Git HEAD tham chiếu (không commit/reset/clean):** `7bb4581` (working tree có đầy đủ các thay đổi chưa commit của baseline đã chốt)
- **Checkpoint an toàn trước đợt sửa:** `/home/cyberbount/.gemini/antigravity/brain/9f57648c-8f72-48af-baf5-ee09a2acc1aa/scratch/checkpoint_pre_closure.tar.gz`
- **Ngày hoàn tất kiểm chứng & đóng băng:** `2026-12-28`
- **Kết luận phát hành cuối cùng:** **`READY WITH DOCUMENTED LIMITATIONS`**

---

## 1. Trạng thái trước và sau đợt xử lý

| Hạng mục | Trước đợt xử lý (Baseline theo `YAO_INDEPENDENT_ACCEPTANCE_REVIEW.md`) | Sau đợt xử lý (Final Frozen Baseline) | Trạng thái |
|---|---|---|---|
| **F-IND-001** — Path Containment (`parent symlink / ancestor symlink / junction`) | **`FAIL` (P1):** `restore_backup()`, `restore_folder_backup()` và `docs/reference_yaf_reader.py` đều cho phép ghi và ghi đè dữ liệu qua symlink ở thư mục cha/ông của đích. | **`PASS`:** Toàn bộ chuỗi thành phần đích và thư mục cha/tổ tiên được kiểm tra trước khi tạo Staging và trước `_merge_staging()` không gọi `.resolve()` trước kiểm tra; 9 kịch bản hồi quy + NTFS `mklink /J` bị chặn với `UnsafePathError` (`rc=2`). | **`PASS`** |
| **F-IND-004** — Windows Artifact Verification | **`NOT VERIFIED` (P2):** Không còn `Yao.exe`/`yao-cli.exe` trong workspace để đối chiếu byte/SHA-256 độc lập; mã nguồn lại có sửa runtime cho `F-IND-001`. | **`PASS`:** Build mới trên Windows 11 Native (`Python 3.13.11`, `PySide6 6.12.1`, `cryptography 51.0.1`, `argon2-cffi 25.1.0`, `PyInstaller 6.22.3`), lưu cố định tại `dist/`, kiểm thử 65 test Windows + E2E + NTFS junction + `97/97` PE checksum `OK`. | **`PASS`** |
| **F-IND-003** — 3 sai lệch DOCX v2 & đồng bộ chỉ số | **`FAIL` (P2):** Bảng 13 ghi `verification_status='verified'` sau backup; Bảng 22 ghi CLI exit `3/4`; Bảng 24 thiếu `--extract`; số test/LOC/hash `.exe` còn theo mốc cũ. | **`PASS`:** Chỉnh sửa phẫu thuật đúng các vị trí trong `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`, bảo toàn 100% file gốc (`8bd9d380...`), làm mới 3 trường TOC/LOT/LOF bằng Microsoft Word 16.0 COM (`62` trang, `0` trang trắng, `0` mục cũ sót lại). | **`PASS`** |
| **F-IND-002** — Evidence Bundle Consistency | **`FAIL` (P2):** `YAO_FINAL_REVIEW_EVIDENCE.zip` chứa phiên bản cũ của `pyproject.toml`, `docs/BUILD_AND_RECOVERY.md`, `document/03_cai_dat_va_chay.md`, `YAO_FINAL_IMPLEMENTATION_REPORT.md` và thiếu các tệp hiện hành; không tách rõ phạm vi checksum. | **`PASS`:** Đóng gói lại `YAO_FINAL_REVIEW_EVIDENCE.zip` từ đúng baseline sau khi chốt code, test, artifact, Windows provenance và DOCX v2; phân nhóm 6 danh mục rõ ràng, gắn cờ báo cáo lịch sử, kèm `BUNDLE_SHA256SUMS.txt` khớp `100%` byte-for-byte với đĩa và `YAO_FINAL_REVIEW_EVIDENCE.zip.sha256`. | **`PASS`** |
| **Lõi mật mã & Đặc tả YAF v2** | `PASS` (Argon2id, HKDF-SHA256, AES-256-GCM, nonce tất định, AAD 45B, `stream_sha256`, Trailer `'T'`). | **Giữ nguyên 100%, không thay đổi primitive hay định dạng nhị phân YAF v2**; kiểm chứng lại 65/65 Linux + 65 Windows (63 đạt, 2 skip POSIX) + tương thích YAO1 lịch sử từ `HEAD 7bb4581`. | **`PASS`** |
| **Quyết định tổng thể** | **`FAIL`** | **`READY WITH DOCUMENTED LIMITATIONS`** | **Đóng băng** |

---

## 2. Kết quả xử lý `F-IND-001` đến `F-IND-004`

| Mã phát hiện | Mức cũ | Kết quả xử lý | Minh chứng xác nhận trực tiếp |
|---|---|---|---|
| **F-IND-001** | `FAIL` / P1 | **`PASS`** — Đã tái hiện lỗi ở baseline trước sửa (5 vector bypass), thêm kiểm tra toàn chuỗi tổ tiên `validate_destination_root_no_symlinks()` không gọi `.resolve()` vào Core (`archive.py`, `staging.py`, `folder_backup.py`) và độc lập vào `docs/reference_yaf_reader.py`; bổ sung regression test 9 kịch bản (fail trước sửa, pass sau sửa trên cả Linux ext4 và Windows 11 NTFS `mklink /J`). Ghi rõ giới hạn TOCTOU ở user-space. | `tests/test_restore_rollback.py`, `artifacts/validation/final_closure_unittest.txt`, `artifacts/validation/win_build_log.txt`, `artifacts/validation/win_artifact_smoke.txt`, `artifacts/validation/final_closure_clean_install.txt` |
| **F-IND-002** | `FAIL` / P2 | **`PASS`** — Đồng bộ lại `document/03_cai_dat_va_chay.md` (`65` ca test), xây dựng lại `artifacts/SHA256SUMS.txt` (`77/77 OK`, phạm vi chỉ thư mục `artifacts/`), giữ `dist/SHA256SUMS.txt` (`97/97 OK`, phạm vi chỉ `dist/`), và đóng gói lại `YAO_FINAL_REVIEW_EVIDENCE.zip` với 6 danh mục tách biệt + `BUNDLE_MANIFEST.md` + `BUNDLE_SHA256SUMS.txt` khớp `100%` đĩa + kiểm tra `zipfile.testzip() is None` và `0` tệp bí mật/virtualenv/DOCX v1 cũ. | `YAO_FINAL_REVIEW_EVIDENCE.zip`, `YAO_FINAL_REVIEW_EVIDENCE.zip.sha256`, `artifacts/SHA256SUMS.txt`, `dist/SHA256SUMS.txt` |
| **F-IND-003** | `FAIL` / P2 | **`PASS`** — Sửa đúng Bảng 13 (`verification_status='not_verified'`), Bảng 22 (`CLI exit 2` + `error_category`), Bảng 24 (`--extract <out_dir>`), đồng bộ số test (`65`, Linux `15,657s`), Bandit LOC (`9.321`), SHA-256 mới của `Yao.exe`/`yao-cli.exe`, mô tả `validate_destination_root_no_symlinks()`, giới hạn TOCTOU, nguồn gốc benchmark trước bản vá `F-IND-001` tại Mục 4.8, cách diễn đạt "mã hóa và xác thực các siêu dữ liệu nhạy cảm" và cách diễn đạt chính xác kết quả `pip-audit` trong `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`; giữ nguyên 100% bản gốc `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx`; cập nhật lại 3 bảng TOC/LOT/LOF bằng Microsoft Word 16.0 COM và kiểm tra trực quan trang PDF xuất ra (`62` trang, `0` trang trắng). | `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` (`SHA-256: 29e5cdb6...73ba`), bản gốc không đổi (`8bd9d380...4652`) |
| **F-IND-004** | `NOT VERIFIED` / P2 | **`PASS`** — Chạy lại `packaging/build_windows.ps1` trên Windows 11 Native sau khi sửa `F-IND-001`, kiểm chứng `65` test Windows (`63` đạt, `2` skip POSIX `chmod`), kiểm chứng khởi chạy lạnh/ấm `Yao.exe` + SQLite + `qwindows` + phông JetBrains Mono + `yao-cli.exe` (0 Qt DLL, sai mật khẩu `rc=2`, chặn parent NTFS junction `rc=2`, backup/verify/restore khớp SHA-256), lưu binary cố định vào `dist/` và tạo `dist/SHA256SUMS.txt` + `artifacts/validation/win_release_provenance.json`. | `dist/Yao/Yao.exe`, `dist/yao-cli/yao-cli.exe`, `dist/SHA256SUMS.txt`, `artifacts/validation/win_release_provenance.json`, `artifacts/validation/win_build_log.txt`, `artifacts/validation/win_artifact_smoke.txt` |

---

## 3. Mã nguồn thay đổi và nguyên nhân

Chỉ chỉnh sửa tối thiểu đúng các tệp liên quan đến `F-IND-001` và đồng bộ tài liệu/kiểm thử; **không đổi tên module/class/API tùy tiện**, **không thay đổi Argon2id, HKDF-SHA256, AES-256-GCM, nonce, framing, Trailer `'T'` hay đặc tả YAF v2**.

| Tệp thay đổi | Nguyên nhân gốc & Nội dung sửa | SHA-256 cuối trên đĩa |
|---|---|---|
| `yao/path_safety.py` | Trước sửa chưa có hàm duyệt toàn bộ các tiền tố từ vựng (lexical prefixes) của đường dẫn đích mà không gọi `.resolve()`. Đã thêm `_iter_path_prefixes_no_resolve(path)` và `validate_destination_root_no_symlinks(target)` kiểm tra `_is_reparse_or_symlink()` trên từng thành phần từ gốc/anchor tới đích (kể cả đích chưa tồn tại và mọi thư mục cha/ông), kèm docstring nêu rõ giới hạn TOCTOU cấp user-space. | `631235ccd2d74e896c249dccc01bab7e41f3f43cd0870a9bfeb53cb1afb187df` |
| `yao/archive.py` | Trước sửa `restore_backup()` chỉ gọi `_is_reparse_or_symlink(target)` cho đúng nút đích cuối cùng, bỏ sót symlink ở `target.parent` và các cấp tổ tiên cao hơn; dẫn tới việc tạo staging và hợp nhất tệp ra ngoài thư mục đích dự kiến. Đã thay bằng `validate_destination_root_no_symlinks(target)` ngay trước khi tạo `staging_base` / `tempfile.mkdtemp()`. | `1cf1902f84a12304864faa830e49132f0547829dada766cb95a105798887caa5` |
| `yao/staging.py` | Trước sửa `_preflight_merge()` chỉ kiểm `_is_reparse_or_symlink(target)` và vòng lặp ancestor dừng tại `target` (không bao gồm `target.parent` và các tổ tiên phía trên `target`). Đã thay kiểm tra gốc bằng `validate_destination_root_no_symlinks(target)` ngay đầu `_preflight_merge()` để chặn cả trước commit/merge. | `cd8bb3b291e2f03d37470d5979fe83b96c9770b5b148ec54f57557f28db75f39` |
| `yao/folder_backup.py` | **Nguyên nhân phụ phát hiện thêm khi rà soát toàn luồng:** `restore_folder_backup()` trước sửa gọi `Path(destination).expanduser().resolve()` *trước khi* chuyển xuống `restore_backup()`, làm vô hiệu hóa luôn kiểm tra symlink đích trực tiếp lẫn symlink cha! Đã sửa thành kiểm tra `validate_destination_root_no_symlinks(raw_target)` trên đường dẫn chưa `.resolve()`, chỉ dùng bản đã resolve để so sánh lồng nhau với thư mục nguồn, và truyền `raw_target` chưa resolve xuống `restore_backup()`. | `41324fbd55bb851acbaedc596abfb01d1d32f37b91e87ada5a21351b4a1a1c0b` |
| `docs/reference_yaf_reader.py` | **Nguyên nhân phụ phát hiện thêm trên Reference Reader:** chương trình độc lập không kiểm tra symlink ở thư mục cha/tổ tiên trước khi tạo staging và commit. Đã bổ sung hàm độc lập `_is_reparse_or_symlink()` và `_validate_dest_ancestors_no_symlinks()` (giữ nguyên nguyên tắc `0` import từ `yao/` hoặc `ui/`) gọi trước tạo staging và trước commit. | `45b3780fdfd1fef10cd39c3f4cb431d130d8247cfafa5a3c5dddbd585182e560` |
| `tests/test_restore_rollback.py` | Bổ sung ca kiểm thử hồi quy toàn diện `test_parent_and_ancestor_symlink_or_junction_restore_rejected` phủ đủ 9 yêu cầu (parent symlink trực tiếp, grandparent symlink, đích chưa tồn tại, `overwrite=False`, `overwrite=True`, không ghi/ghi đè ngoài đích, không sót `.yao-restore-*`/`.yao-rollback-*`, `restore_folder_backup`, `reference_yaf_reader`, khôi phục bình thường và Windows NTFS junction). | `10aab8eaf74982833fc23f8e02fadfc794d47797b29b248a79a126838a5f19fe` |
| `document/03_cai_dat_va_chay.md` | Đồng bộ số lượng ca kiểm thử (`64` → `65`, `test_restore_rollback.py (11)` → `(12)`) để không còn lệch tài liệu trong Evidence Bundle. | `c304be19558329e2ab1b2311a515f6c5947989b7274aa732e48a92f70b6cc331` |

*(Ghi chú kiểm tra tương thích Windows 11: trước khi áp dụng kiểm tra toàn chuỗi tổ tiên, đã kiểm tra trực tiếp `os.lstat` trên mọi tổ tiên của đường dẫn chuẩn Windows 11 `C:\Users\...\AppData\Local\Temp\...` và xác nhận tất cả đều có `is_symlink=False`, `reparse=False`, `reparse_tag=0x0`, không gây từ chối nhầm.)*

---

## 4. Regression test trước và sau sửa (`F-IND-001`)

### 4.1. Tái hiện lỗi độc lập trên baseline TRƯỚC khi sửa

Tái lập trên dữ liệu thử nghiệm độc lập ở `/tmp`:

1. `restore_backup(arc, link_parent / "out", pw, overwrite=False)` → **LỖI TÁI HIỆN:** trả `success / verified`, tạo tệp tại `outside1/out/secret.txt`.
2. `restore_backup(arc, link_parent / "out2", pw, overwrite=True)` → **LỖI TÁI HIỆN:** trả `success`, ghi đè tệp có sẵn `outside1/out2/secret.txt` (`ORIGINAL_OUTSIDE` → `ARCHIVE_PAYLOAD`).
3. `restore_backup(arc, link_grand / "mid" / "out", pw, overwrite=False)` → **LỖI TÁI HIỆN:** tạo cây thư mục và tệp ngoài đích tại `outside3/mid/out/secret.txt`.
4. `restore_folder_backup(legacy_folder, sym_direct, pw)` → **LỖI TÁI HIỆN:** vượt qua cả kiểm tra symlink trực tiếp do `yao/folder_backup.py` gọi `.resolve()` sớm.
5. `docs/reference_yaf_reader.py::verify_and_extract_yaf(arc, pw, link_ref / "out")` → **LỖI TÁI HIỆN:** giải nén `1` tệp ra thư mục ngoài đích qua parent symlink.

### 4.2. Kết quả chạy ca kiểm thử hồi quy mới TRƯỚC và SAU khi sửa

- **TRƯỚC sửa** (chạy `tests.test_restore_rollback.RestoreRollbackTests.test_parent_and_ancestor_symlink_or_junction_restore_rejected` trên baseline cũ):
  - Kết quả: **`FAILED (failures=1)` — `AssertionError: UnsafePathError not raised`** (xác nhận test bắt được đúng lỗ hổng ở baseline trước sửa).
- **SAU sửa** (chạy cùng ca kiểm thử trên cả hai hệ điều hành):
  - Linux WSL2 (`ext4`, symlink): **`OK`** (`Ran 1 test ... OK`; toàn bộ suite `65/65 OK`).
  - Windows 11 Native (`NTFS`, `mklink /J` junction): **`OK`** trong `unittest` Windows (`65` tests: `63` đạt, `2` skip POSIX `chmod`) VÀ trong smoke test binary thật `yao-cli.exe` (`WIN_NTFS_JUNCTION_PARENT_BLOCKED_OK: overwrite=False&True rc=2`, tệp mồi `MUST_STAY_INTACT` giữ nguyên, `0` thư mục `.yao-restore-*` phát sinh).
  - Cài đặt ngoài repository (`pip install .` vào `/tmp/yao-final-clean-iLsZoK/venv`): `yao-cli restore` vào `parent_sym/out` trả `rc=2` với `"error_category": "unsafe_path"`, thư mục ngoài đích trống `100%`.

---

## 5. Kết quả kiểm thử cuối cùng (Frozen Baseline)

Tất cả các lệnh sau được chạy trực tiếp sau lần chỉnh sửa cuối cùng:

| Hạng mục kiểm chứng | Lệnh thực thi | Kết quả thực tế | Minh chứng lưu trữ |
|---|---|---|---|
| Toàn bộ bộ kiểm thử Linux | `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v` | **`PASS`:** `Ran 65 tests in 15.657s — OK` (`0` fail, `0` error) | `artifacts/validation/final_closure_unittest.txt` |
| Nhóm trọng yếu YAF, Archive, Restore/Rollback, Security | `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest tests.test_yaf_format tests.test_archive tests.test_restore_rollback tests.test_security_controls -v` | **`PASS`:** `Ran 43 tests in 9.126s — OK` | `artifacts/validation/final_closure_targeted_yaf_restore_security.txt` |
| Toàn bộ bộ kiểm thử Windows 11 Native (NTFS) | `packaging/build_windows.ps1` (`.venv-win`, Python `3.13.11`) | **`PASS`:** `Ran 65 tests in 13.091s — OK (skipped=2)` (`63` đạt, `2` skip POSIX `chmod(0)`) | `artifacts/validation/win_build_log.txt` |
| Ruff lint | `tools/hexstrike-ai/.venv/bin/ruff check .` | **`PASS`:** `All checks passed!` (`0` lỗi) | `artifacts/validation/final_closure_ruff.txt` |
| Bandit static security | `tools/hexstrike-ai/.venv/bin/bandit -c pyproject.toml -r yao ui app.py benchmark.py docs/reference_yaf_reader.py packaging/cli_entry.py` | **`PASS`:** `0` Medium, `0` High trên `9.321` LOC (`3` Low dương tính giả có đối chiếu, `3` `#nosec` có căn cứ) | `artifacts/validation/final_closure_bandit.txt`, `final_closure_bandit_ll.txt` |
| Tách biệt lõi (Core Decoupling) | Import `yao.archive`, `yao.cli`, `yao.folder_backup`, `yao.path_safety`, `yao.staging` + kiểm `PySide6` | **`PASS`:** `CORE_DECOUPLED_OK cryptography=51.0.1` | `artifacts/validation/final_closure_core_decoupled.txt` |
| Tính nhất quán phụ thuộc (`pip check`) | `.venv/bin/python -m pip check` | **`PASS`:** `No broken requirements found.` | `artifacts/validation/final_closure_pip_check.txt` |
| Sạch khoảng trắng diff | `git diff --check` | **`PASS`:** `GIT_DIFF_CHECK_OK` (`0` cảnh báo) | Chạy trực tiếp |
| Tương thích YAO1 lịch sử (`git archive HEAD 7bb4581`) + B2 + YAF + Reference Reader | Script đối chiếu trên `HEAD 7bb4581` + `restore_folder_backup` + `verify_and_extract_yaf` | **`PASS`:** `GENUINE_YAO1_HEAD_7BB4581_B2_FOLDER_COMPAT_OK` (`legacy_unverified`, SHA-256 `2/2`), `YAF_V2_CORE_AND_REFERENCE_READER_COMPAT_OK` (`backup=not_verified`, `verify=verified`, SHA-256 `2/2`) | `artifacts/validation/final_closure_yaf_backward_compat.txt` |
| Cài đặt sạch ngoài repository (`pip install .`) | Fresh venv `/tmp/yao-final-clean-iLsZoK/venv`, `cd $CLEAN_DIR`, `yao-cli` backup/verify/restore + parent-symlink check | **`PASS`:** Import từ `site-packages/yao`, `cryptography==51.0.1`, đủ 4 phông JetBrains Mono, `pip check` sạch, round-trip khớp SHA-256, parent-symlink bị chặn `rc=2` | `artifacts/validation/final_closure_clean_install.txt` |
| Dependency audit (`pip-audit`) | Kiểm tra trên `requirements.txt` ghim `cryptography==51.0.1` | **`PASS` theo artifact lịch sử (`2026-12-28`):** `0` lỗ hổng trên `14/14` gói (`pip-audit` chưa cài sẵn trong `.venv` cục bộ để rerun trực tiếp; `requirements.txt` không đổi từ lần quét gần nhất: SHA-256 `0cfe97a7...ab8d`) | `artifacts/security/pip_audit_output.txt`, `artifacts/security/pip_audit_report.json` |
| Benchmark hiệu năng Linux (5 mức 1–250 MiB × 3 & 4 profiles × 3) | Không chạy lại do sửa đổi `F-IND-001` chỉ thêm kiểm tra `os.lstat` độ phức tạp `O(depth)` ở đầu/cuối pha khôi phục, hoàn toàn nằm ngoài vòng lặp mật mã streaming | **`PASS` theo artifact lịch sử có truy xuất nguồn gốc:** đo trên WSL2/ext4, `cryptography==51.0.1`, `repeats=3`, `100% bytes_match=True`, Peak Py Heap `<= 4,02 MiB` | `artifacts/benchmarks/benchmark_mixed_sizes.json`, `artifacts/benchmarks/benchmark_profiles.json` |

---

## 6. Các vị trí đã cập nhật trong báo cáo DOCX v2 (`F-IND-003`)

- **Báo cáo gốc (BẢO TOÀN 100%, KHÔNG CHỈNH SỬA):**
  - `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx` (`4.468.969 B`, SHA-256: `8bd9d3807e9feee63bbdd5a96ec9298fdabd700af63a479a3550fdd61e114652` — khớp tuyệt đối trước và sau chỉnh sửa).
- **Báo cáo v2 cập nhật phẫu thuật:**
  - `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` (`4.552.206 B`, SHA-256: `29e5cdb617209468b119c46844944bd08211cc11f1bd92a026204a30931a73ba`).
  - Bảo toàn nguyên vẹn cấu trúc 4 chương, tiêu đề, kiểu trình bày, phông chữ, bố cục, toàn bộ 7 sơ đồ, 5 ảnh chụp giao diện và 2 biểu đồ benchmark.
  - **Cập nhật trường động thực tế:** Đã mở bằng **Microsoft Word 16.0 COM** (`TOC_COUNT=3`), cập nhật toàn bộ Mục lục (TOC), Danh mục bảng (LOT), Danh mục hình (LOF) và xuất PDF kiểm tra trực quan (`62` trang, `0` trang trắng, `0` mục cũ sót lại).

| Vị trí trong DOCX v2 | Nội dung trước sửa | Nội dung sau sửa |
|---|---|---|
| **Bảng 13** (UC03, Bước 9) | `và verification_status='verified'.` | `và verification_status='not_verified' (chỉ chuyển sang 'verified' khi chạy lệnh verify hoặc restore đối chiếu độc lập).` |
| **Bảng 22** (`AuthenticationError`, `InvalidArchiveError`, `MetadataMismatchError`, `UnsafePathError`) | CLI exit `2`, `3`, `3`, `4` | Thống nhất đúng `yao/cli.py:303`: `CLI exit 2` kèm `error_category` chính xác (`'cryptographic'`, `'archive_format'`, `'metadata_mismatch'`, `'unsafe_path'`) và ghi nhận kiểm tra `validate_destination_root_no_symlinks()` trước Staging và tại `_preflight_merge()`. |
| **Bảng 24** (Bước 4, Bước 2, Bước 7) | `.venv/bin/python docs/reference_yaf_reader.py <file.yaf> <out_dir>`; `64` ca / `17,807s` / `64` test Windows | Bổ sung cờ bắt buộc `--extract`: `.venv/bin/python docs/reference_yaf_reader.py <file.yaf> --extract <out_dir>`; đồng bộ `65` ca Linux (`15,657s`) và `65` test Windows (`63` đạt, `2` skip, `13,091s`, `dist/`, NTFS junction). |
| **Bảng 14, 15, 16, 17 (`INV-07`), Mục 4.12 (`P[259]`), Phụ lục A.2 Câu 11 (`P[309]`)** | Chưa nêu tên `validate_destination_root_no_symlinks()`, chưa ghi tên test mới và chỉ nêu sơ lược giới hạn race condition | Cập nhật đúng cơ chế kiểm tra chuỗi thành phần đích và thư mục cha/tổ tiên trước Staging & trước merge (không `.resolve()` trước kiểm tra), bổ sung tên test hồi quy và ghi rõ giới hạn **TOCTOU ở user-space**. |
| **Mục 4.5 (`P[221]`)** | Hash cũ `27f516b7...5151` (`yao-cli.exe`), `110df14f...f936` (`Yao.exe`) | Cập nhật đúng SHA-256 binary vừa build và lưu tại `dist/`: `yao-cli.exe` (`f49ec2f9...f039`, bổ sung kiểm tra chặn parent NTFS junction `rc=2`) và `Yao.exe` (`380ea807...b887`). |
| **Lời giới thiệu, Bảng 2, Bảng 11, Mục 4.1, Bảng 23, Mục 4.6, Bảng 25, Bảng 26 (`KB-08`), Bảng 30, Bảng 31, Kết luận, Phụ lục A.1 & A.3** | `64` ca test (`test_restore_rollback.py`: `11`), Windows `62` đạt, Bandit `9.248` LOC | Đồng bộ nhất quán **`65` ca test** (`test_restore_rollback.py`: `12`), Windows `63` đạt / `2` skip POSIX, Bandit `9.321` LOC. |

---

## 7. Windows Release Artifact, Nguồn gốc và Checksum (`F-IND-004`)

- **Pipeline sử dụng:** `packaging/build_windows.ps1` (không thay đổi chiến lược đóng gói PyInstaller `onedir`).
- **Môi trường build:** Windows 11 Native (`NTFS`), Python `3.13.11`, `PySide6==6.12.1`, `cryptography==51.0.1`, `argon2-cffi==25.1.0`, `PyInstaller==6.22.3`.
- **Thời điểm build (UTC):** `2026-12-28T09:21:22+00:00`.
- **Vị trí phát hành cố định trong workspace:** `/home/cyberbount/PY_APP/dist/` (`dist/Yao/`: `134 MB`, `dist/yao-cli/`: `27 MB`; nằm trong `.gitignore` nên không làm bẩn trạng thái git).
- **Tệp manifest & provenance:**
  - `dist/SHA256SUMS.txt` (SHA-256: `042d77c6af042e1caedbb7ceb1c4386f2d80adc7ff7698797201a5017001a413`) — bao phủ **97/97** tệp PE (`.exe`, `.dll`, `.pyd`) bên trong `dist/`, đã xác minh `sha256sum -c dist/SHA256SUMS.txt` đạt `97/97 OK`.
  - `artifacts/validation/win_release_provenance.json` — ghi đầy đủ phiên bản runtime, kích thước, SHA-256 của binary và SHA-256 của 11 tệp mã nguồn/cấu hình đầu vào (`yao/archive.py`, `yao/crypto.py`, `yao/path_safety.py`, `yao/staging.py`, `yao/folder_backup.py`, `yao/cli.py`, `requirements.txt`, `pyproject.toml`, `packaging/*`).

| Binary phát hành | Kích thước (Byte) | SHA-256 tính trực tiếp từ binary trong `dist/` | Kiểm chứng thực thi trên Windows 11 Native |
|---|---:|---|---|
| `dist/Yao/Yao.exe` | `2.439.601` | `380ea807022ba6b14df0ceeb364d65d3609c56ccfda661f411351dfcb73bb887` | Khởi chạy lạnh tạo `state.sqlite3` (`45.056 B`), nạp `qwindows.dll`, đủ 4 phông `JetBrains Mono`, đóng gói `docs/YAF_FORMAT_SPEC.md`, khởi chạy ấm ổn định (`YAO_EXE_COLD_OK`, `GUI_LAUNCH_OK`, `YAO_EXE_WARM_OK`). |
| `dist/yao-cli/yao-cli.exe` | `1.976.821` | `f49ec2f9c17f8379fa9d0a79a3f0a82c7786163192fe7e864486046af56af039` | `CLI_GUI_DLL_COUNT=0` (không kéo Qt6/PySide6), `version`/`backup`/`info` (`preview_verified=False`)/`verify` (sai mật khẩu `rc=2`, đúng `verified`)/`restore` khớp SHA-256 `2/2`, **chặn parent NTFS junction (`mklink /J`) ở cả `overwrite=False` và `overwrite=True` với `rc=2` (`unsafe_path`)**. |

---

## 8. Evidence ZIP và cấu trúc Checksum Manifest (`F-IND-002`)

Gói minh chứng `YAO_FINAL_REVIEW_EVIDENCE.zip` (cùng tệp digest ngoài `YAO_FINAL_REVIEW_EVIDENCE.zip.sha256`) được đóng gói lại từ **đúng baseline cuối cùng sau khi chốt toàn bộ mã nguồn, kiểm thử, artifact, Windows provenance và DOCX v2**.

### 8.1. Phân nhóm 6 danh mục bên trong `YAO_FINAL_REVIEW_EVIDENCE.zip`

1. `01_source_snapshot/` — Toàn bộ mã nguồn sản phẩm và cấu hình hiện hành (`app.py`, `benchmark.py`, `pyproject.toml`, `requirements.txt`, `AGENTS.md`, `README_local.md`, `yao/`, `ui/` gồm 4 phông `.ttf`, `tests/`, `packaging/`, `docs/`, `document/01..08.md`; loại trừ hoàn toàn `.venv/`, `__pycache__/`, tệp tạm và bí mật).
2. `02_validation_artifacts/` — Toàn bộ nhật ký kiểm thử, phân tích tĩnh, ảnh chụp giao diện, sơ đồ kỹ thuật và `artifacts/SHA256SUMS.txt`.
3. `03_historical_benchmarks/` — Kết quả benchmark đa lượt WSL2/ext4 (`benchmark_mixed_sizes.*`, `benchmark_profiles.*`, 2 biểu đồ `.png`) kèm ghi chú provenance rõ ràng.
4. `04_audit_reports/` — Phân tách rạch ròi:
   - `current/`: `YAO_FINAL_BASELINE_CLOSURE.md`, `YAO_INDEPENDENT_ACCEPTANCE_REVIEW.md`, `YAO_CRYPTOGRAPHIC_REVIEW.md`, `YAO_DEFENSE_GUIDE.md`, `YAO_SECURITY_INVARIANTS.csv`, `YAO_REQUIREMENTS_TRACEABILITY.csv`, `YAO_FINDINGS_MATRIX.csv`, `YAO_FINAL_REPORT_CHANGELOG.md`.
   - `historical_progress/`: `YAO_FINAL_IMPLEMENTATION_REPORT.md`, `YAO_ACADEMIC_RUBRIC_REVIEW.md`, `YAO_ACADEMIC_REPORT_REVISION_PLAN.md`, `YAO_FINAL_ACCEPTANCE_REPORT.md` kèm tệp `HISTORICAL_NOTICE.md` đánh dấu rõ trạng thái báo cáo tiến độ lịch sử (không dùng thay thế cho báo cáo chốt cuối này).
5. `05_windows_release_manifests/` — `dist/SHA256SUMS.txt` (`97` PE hashes), `win_release_provenance.json`, `win_build_log.txt`, `win_artifact_smoke.txt` và `WINDOWS_RELEASE_LOCATION.md` ghi rõ đường dẫn thư mục phát hành `dist/` (`161 MB` binary được giữ ở thư mục phát hành cố định ngoài ZIP để gói minh chứng gọn nhẹ, có thể xác minh trực tiếp bằng `sha256sum -c dist/SHA256SUMS.txt`).
6. `06_academic_report/` — Chỉ chứa bản báo cáo học thuật hiện hành `dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` (không đưa bản cũ hay bản nháp vào vị trí tài liệu hiện hành).
7. Gốc gói ZIP: `BUNDLE_MANIFEST.md` và `BUNDLE_SHA256SUMS.txt`.

### 8.2. Phân định minh bạch phạm vi của ba Checksum Manifest (không đánh đồng phạm vi)

| Tệp Checksum | Phạm vi bao phủ chính xác | Cách kiểm chứng độc lập |
|---|---|---|
| `artifacts/SHA256SUMS.txt` | **77 tệp** nằm thuần túy bên trong thư mục `artifacts/` (KHÔNG bao phủ mã nguồn ở root). | `cd artifacts && sha256sum -c SHA256SUMS.txt` |
| `dist/SHA256SUMS.txt` | **97 tệp PE** (`.exe`, `.dll`, `.pyd`) nằm thuần túy bên trong thư mục phát hành `dist/`. | `sha256sum -c dist/SHA256SUMS.txt` |
| `BUNDLE_SHA256SUMS.txt` (trong `YAO_FINAL_REVIEW_EVIDENCE.zip`) | **100% các tệp đóng gói bên trong ZIP** (bao gồm `01_source_snapshot/`, `02_validation_artifacts/`, `03_historical_benchmarks/`, `04_audit_reports/`, `05_windows_release_manifests/`, `06_academic_report/`, `BUNDLE_MANIFEST.md`). | Giải nén ZIP ra thư mục tạm và chạy `sha256sum -c BUNDLE_SHA256SUMS.txt` |
| `YAO_FINAL_REVIEW_EVIDENCE.zip.sha256` | Bản thân tệp nén `YAO_FINAL_REVIEW_EVIDENCE.zip`. | `sha256sum -c YAO_FINAL_REVIEW_EVIDENCE.zip.sha256` |

---

## 9. Đối chiếu tám yêu cầu đề tài và tổng hợp 30 tiêu chí barem

### 9.1. Tám yêu cầu chính thức của Đề tài 2

| STT | Yêu cầu chính thức | Trạng thái | Tóm tắt minh chứng ở baseline cuối |
|---:|---|---|---|
| 1 | Giao diện chọn tệp/thư mục nguồn và vị trí lưu bản sao | **`PASS`** | PySide6 UI (`ui/picker.py`, `ui/pages.py`, `ui/main_window.py`) + `yao-cli`, chạy kiểm chứng trên Linux offscreen và Windows 11 `qwindows` (`Yao.exe`). |
| 2 | Hỗ trợ sao lưu nhiều loại tệp thông thường và giữ cấu trúc thư mục | **`PASS`** | Streaming `1 MiB/chunk`, tệp UTF-8/Unicode/nhị phân/0B/thư mục rỗng, tự bỏ qua symlink/junction kèm đếm `skipped`, khớp SHA-256 100%. |
| 3 | Cho phép người dùng thiết lập mật khẩu bảo vệ bản sao lưu | **`PASS`** | Chính sách tạo mới tối thiểu 12 ký tự (`PasswordPolicyError`), thước đo độ mạnh 0–100, không lưu mật khẩu hay khóa vào Header/SQLite/log. |
| 4 | Dẫn xuất khóa bằng KDF phù hợp và mã hóa dữ liệu bằng AES-GCM | **`PASS`** | Argon2id (`t=3, m=64 MiB, p=2`, salt 16B) + HKDF-SHA256 tách `enc_key`/`manifest_key` + AES-256-GCM; đạt đủ Test Vector NIST SP 800-38D, RFC 9106 và RFC 5869 Phụ lục A.1–A.3. |
| 5 | Lưu bản sao lưu cùng metadata cần thiết để giải mã và khôi phục | **`PASS`** | Tệp đơn `.yaf` (YAF v2) gồm Header 6 trường công khai + khung `'R'` mã hóa toàn bộ đường dẫn/kích thước + Trailer `'T'` mã hóa thống kê & `stream_sha256`; tương thích ngược không phá hủy với YAO1/`{data.enc, metadata.json}`. |
| 6 | Khôi phục đúng nội dung và cấu trúc thư mục | **`PASS`** | Verify-before-commit trên Staging `0o700`, chặn toàn chuỗi symlink/junction đích và tổ tiên (`F-IND-001` đã khắc phục), best-effort rollback, SHA-256 khớp 100% trên Linux và Windows 11. |
| 7 | Xử lý mật khẩu sai, tệp không tồn tại, bản sao lưu bị sửa hoặc hỏng | **`PASS`** | Fail-closed trên toàn bộ 8 vector tấn công YAF (sai mật khẩu, sửa bit/Header, xóa/đảo/lặp khung, cắt cụt, nối byte dư, sparse RAM DoS, sai B2) cùng kiểm chứng chéo Reference Reader độc lập. |
| 8 | Thống kê thời gian sao lưu và khôi phục ở ít nhất ba mức dung lượng | **`PASS`** | Benchmark lịch sử đa lượt (`repeats=3`) trên 5 mức `1, 10, 50, 100, 250 MiB` và 4 cấu trúc tệp trên Linux WSL2/ext4 (`100% bytes_match=True`); không tuyên bố là benchmark Windows. |

### 9.2. Tổng hợp 30 tiêu chí barem (3 lần kiểm tra)

- **27/30 tiêu chí (Lần 1: 9/10; Lần 2: 9/10; Lần 3: 9/10):** **`PASS`** — đầy đủ mã nguồn, đặc tả, kiểm thử, artifact xác minh (Linux + Windows 11 Native) và báo cáo DOCX v2 nhất quán (bao gồm **Tiêu chí 4, 7, 9 của Lần 3** đã chuyển từ `FAIL` sang `PASS` sau khi đóng `F-IND-001`, `F-IND-002`, `F-IND-003`, `F-IND-004`).
- **3/30 tiêu chí (Tiêu chí 10 của Lần 1, Lần 2, Lần 3 — trình diễn trực tiếp và trả lời phản biện tại lớp/hội đồng):** **`NOT VERIFIED`** — phụ thuộc buổi bảo vệ trực tiếp trước giảng viên; chỉ có kịch bản demo và bộ 11 câu hỏi chuẩn bị sẵn (`Phụ lục A`, `reports/YAO_DEFENSE_GUIDE.md`), không tự chấm điểm thay giảng viên.

---

## 10. Các giới hạn an toàn còn tồn tại (công bố minh bạch)

1. **Giới hạn TOCTOU ở user-space (`F-IND-001` residual risk):** Hàm `validate_destination_root_no_symlinks()` kiểm tra mọi thành phần đường dẫn đích và thư mục cha/tổ tiên bằng `os.lstat` trước khi tạo Staging và trước `_merge_staging()`, giúp thu hẹp cửa sổ tấn công và chặn mọi symlink/NTFS junction tồn tại sẵn. Tuy nhiên, vì triển khai ở user-space (không dùng descriptor-pinned `openat`/`O_NOFOLLOW` ở mức từng thao tác hệ thống tệp trên mọi hệ điều hành), cơ chế này **không loại trừ tuyệt đối điều kiện tranh chấp TOCTOU** nếu một tiến trình cục bộ có quyền ghi song song hoán đổi thư mục cha thành symlink đúng vào khoảnh khắc giữa bước kiểm tra và lệnh `os.replace()`.
2. **Ranh giới tin cậy hệ điều hành:** Nếu máy trạm đã bị chiếm quyền `root`/`Administrator` hoặc bị cài keylogger trong lúc người dùng nhập mật khẩu, lớp ứng dụng không thể bảo vệ mật khẩu hay bản rõ.
3. **Vòng đời bí mật trong RAM của CPython:** Lệnh `del master_key` / `del enc_key` giải phóng tham chiếu đối tượng Python nhưng không bảo đảm xóa vật lý tức thời vùng nhớ như `explicit_bzero` trong C/Rust.
4. **Tính nguyên tử hệ thống tệp (Best-Effort Rollback):** Cơ chế Staging + `.yao-rollback-*` đảm bảo không chạm đích trước khi xác minh xong toàn gói và cố gắng hoàn tác khi lỗi I/O giữa pha hợp nhất, nhưng không đảm bảo tính nguyên tử phần cứng nếu mất điện đột ngột giữa chuỗi lệnh `os.replace()`.
5. **Bản chất đối xứng của AEAD và thông tin công khai tối thiểu:** Thẻ AES-GCM là mã xác thực thông điệp đối xứng (MAC), **không cung cấp tính chống chối bỏ** như chữ ký số bất đối xứng. Header YAF giữ 6 khóa công khai ở dạng rõ (`format`, `version`, `archive_id`, `chunk_size`, `cipher`, `kdf`) và kích thước tệp `.yaf` phản ánh gần đúng dung lượng dữ liệu gốc.
6. **Chính sách quyền hệ thống tệp Windows và mật khẩu người dùng:** Cứng hóa `chmod 0o700`/`0o600` chỉ chủ động trên POSIX; trên Windows phụ thuộc ACL mặc định của thư mục profile người dùng. Không có cơ chế khôi phục nếu người dùng quên mật khẩu gốc.
7. **Tương thích di sản YAO1:** Bản sao lưu YAO1 cũ thiếu Authenticated Trailer `'T'` nên không chống được cắt ngắn/xóa khung cuối cùng; hệ thống gắn nhãn trung thực `legacy_unverified` khi đọc ngược.

---

## 11. Các hạng mục `NOT VERIFIED`

| Hạng mục | Lý do trung thực | Tác động tới Đề tài 2 |
|---|---|---|
| **Trình diễn trực tiếp & Trả lời phản biện** (Tiêu chí 10 của Lần 1, Lần 2, Lần 3) | Chưa diễn ra buổi chấm/bảo vệ trực tiếp trước giảng viên; hiện mới có kịch bản tái lập và tài liệu chuẩn bị. | Phụ thuộc buổi chấm chính thức của giảng viên. |
| **Google OAuth 2.0 / OIDC Live End-to-End** | Không có bộ Google OAuth Client ID/Secret thật trong môi trường phát triển; mới được kiểm chứng ở mức **Mock-tested** (ký/xác minh RS256 & ES256 JWKS, state/PKCE, chống chiếm quyền email). | Tính năng phụ trợ ngoài 8 yêu cầu bắt buộc của Đề tài 2; không ảnh hưởng lõi sao lưu/khôi phục mã hóa. |
| **Benchmark thông lượng trực tiếp trên Windows 11 NTFS** | Số liệu benchmark đa lượt 5 mức & 4 profiles hiện có được đo trên Linux WSL2/ext4 (`cryptography==51.0.1`), không đo lại thông lượng đĩa trực tiếp trên Windows NTFS. | Yêu cầu 8 đòi hỏi thống kê thời gian ở >= 3 mức dung lượng (đã đáp ứng bằng 5 mức trên Linux); không tuyên bố số liệu Linux là số liệu Windows. |
| **Chạy lại trực tiếp `pip-audit` trong đợt đóng băng này** | Công cụ `pip-audit` không có sẵn trong `.venv` cục bộ tại thời điểm đóng băng; tuy nhiên `requirements.txt` (`cryptography==51.0.1`) không thay đổi kể từ lần quét `pip-audit 2.10.1` đạt `0` lỗ hổng trên `14/14` gói (`artifacts/security/pip_audit_report.json`). | Đã ghi nhận rõ là kiểm chứng theo artifact lịch sử trên cùng tệp pin không đổi. |

---

## 12. Kết luận phát hành

**KẾT LUẬN: `READY WITH DOCUMENTED LIMITATIONS`**

Toàn bộ bốn phát hiện đã xác nhận trong `reports/YAO_INDEPENDENT_ACCEPTANCE_REVIEW.md` (`F-IND-001` P1 và `F-IND-002`, `F-IND-003`, `F-IND-004` P2) đều đã được xử lý triệt để, kiểm chứng trực tiếp bằng mã thực thi và khóa đóng băng nhất quán trên mã nguồn, kiểm thử (Linux `65/65` + Windows 11 Native `63/65` với `2` skip POSIX có điều kiện), binary Windows trong `dist/`, báo cáo học thuật `dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` và gói minh chứng `YAO_FINAL_REVIEW_EVIDENCE.zip`.

Hệ thống đủ điều kiện nộp và bảo vệ **Đề tài 2 — Xây dựng công cụ sao lưu và khôi phục dữ liệu có mã hóa**, đi kèm công bố đầy đủ và trung thực các giới hạn kỹ thuật cố hữu (Mục 10) cùng các hạng mục `NOT VERIFIED` (Mục 11). Dự án chính thức **dừng ở mốc đóng băng này** — không mở thêm đợt refactor, hardening hoặc bổ sung tính năng mới.
