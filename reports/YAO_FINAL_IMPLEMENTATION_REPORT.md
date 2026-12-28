# Báo Cáo Kỹ Thuật & Nghiệm Thu Cuối — Hệ Thống Sao Lưu & Khôi Phục Mã Hóa Yao (`v0.2.0` / `YAF v2`)

> **Tuyên bố trung thực (Final Release Validation — Feature Freeze):** Toàn bộ số liệu kiểm thử, kết quả `pip-audit`, xác minh Windows native + `.exe`, kiểm chứng tương thích ngược YAF/YAO1, và kết quả benchmark trong báo cáo này được thu thập trực tiếp từ các lệnh chạy thực tế sau lần chỉnh sửa mã nguồn cuối cùng. Các tệp báo cáo học thuật `.docx` hiện có (`reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx` và các `.docx` khác) **không bị chỉnh sửa** theo đúng quy tắc bất biến của dự án.

---

## 1. Tổng quan trạng thái Git, Diff Summary & Khung kiểm định

- **Đề tài chính thức:** Đề tài 2 — Xây dựng công cụ sao lưu và khôi phục dữ liệu có mã hóa (**CLO4 chính**, **CLO7 bổ trợ**).
- **Phiên bản ứng dụng:** `0.2.0` ([`yao/__init__.py`](../yao/__init__.py)).
- **Định dạng lưu trữ mặc định mới:** **Yao Archive Format (`YAF`)**, phiên bản `2`, phần mở rộng `.yaf`, magic bytes `b"YAO2"`.
- **Git `HEAD` gốc (Baseline Commit):** `7bb458146df905fec0b41c4fc5eac826d25c0a4f4dd040a9b3a5ededbb4f7546`.
- **Trạng thái Working Tree cuối cùng (`artifacts/validation/final_release_git_summary.txt`):**
  - Toàn bộ thay đổi mã nguồn lõi, giao diện, kiểm thử, đặc tả kỹ thuật, script đóng gói Windows và báo cáo tổng hợp đang nằm sạch trong working tree trên nền `HEAD 7bb4581`.
  - **Không sửa bất kỳ tệp `.docx` nào** (`git status --short -- "*.docx"` chỉ ghi nhận các tệp `.docx` untracked có từ trước, `0` tệp `.docx` được sửa hoặc ghi đè).
  - **Git Diff Summary vs `HEAD` (tính cả xóa các thư mục `document/minh_chung/local-validation-20261222..23*` dư thừa):**
    - `117 files changed, 4,343 insertions(+), 79,243 deletions(-)` trên toàn repository (trong đó phần lớn deletions đến từ việc dọn log validation cũ `hexstrike.log` ~69k dòng).
    - Phạm vi **mã nguồn + test + đóng gói** (`yao/`, `ui/`, `packaging/`, `tests/`, `benchmark.py`): `22` tệp sửa đổi + các module tách mới (`yao/cli.py`, `yao/benchmark.py`, `yao/path_safety.py`, `yao/staging.py`, `yao/auth_html.py`, `ui/theme.py`, `packaging/*`, `tests/test_yaf_format.py`, `test_restore_rollback.py`, `test_security_controls.py`, `test_gui_yaf.py`).
- **Môi trường kiểm chứng kép (Linux WSL2 + Windows 11 Native):**
  - **Linux WSL2:** Ubuntu, kernel WSL2, `ext4`, Intel Core i7-10850H (12 CPU threads), RAM `7.6 GiB`, Swap `2.0 GiB`, Python `3.12.3`, `PySide6==6.12.1`, `cryptography==51.0.1` (đã ghim cố định), `argon2-cffi==25.1.0`, `ruff 0.17.8`, `bandit 1.9.4`, `pip-audit 2.10.1`.
  - **Windows 11 Native (`C:\...\yao-win-build`):** Windows 11 (`Windows-11-10.0.28000-SP0`), `NTFS`, `Python 3.13.11` (GIL-enabled standard CPython), `.venv-win` (`PySide6==6.12.1`, `cryptography==51.0.1`, `argon2-cffi==25.1.0`, `pyinstaller==6.22.3`).

---

## 2. Danh sách thay đổi Refactoring & Tách biệt kiến trúc

1. **Tái cấu trúc P0–P1 trước Đợt 1C (tách trách nhiệm, giữ nguyên hợp đồng API):**
   - Tách logic đường dẫn & filesystem đa nền tảng ra [`yao/path_safety.py`](../yao/path_safety.py).
   - Tách vùng đệm staging & best-effort rollback ra [`yao/staging.py`](../yao/staging.py).
   - Tách bảng màu & helper QSS giao diện ra [`ui/theme.py`](../ui/theme.py).
   - Tách HTML callback OAuth khỏi [`yao/auth.py`](../yao/auth.py) sang [`yao/auth_html.py`](../yao/auth_html.py).
   - Tách lõi benchmark đa lượt ra [`yao/benchmark.py`](../yao/benchmark.py), giữ [`benchmark.py`](../benchmark.py) làm runner CLI mỏng.
   - Bổ sung CLI độc lập không `PySide6` tại [`yao/cli.py`](../yao/cli.py) và [`packaging/cli_entry.py`](../packaging/cli_entry.py).
2. **Tinh chỉnh P2 sau Đợt 1C (Giai đoạn 3):**
   - Hợp nhất hai nhánh chọn `file` / `files` trong [`ui/picker.py`](../ui/picker.py).
   - Trích xuất helper `_hydrate_user_row` loại bỏ lặp dựng bản ghi người dùng trong [`yao/state.py`](../yao/state.py).
   - Gom `import time` lên cấp module trong [`yao/auth.py`](../yao/auth.py).
3. **Sửa lỗi thực tế trong Final Release Validation (Feature Freeze — chỉ sửa bug có bằng chứng):**
   - [`yao/auth.py`](../yao/auth.py): Từ chối `"crit"` / `"b64": False`, kiểm tra `alg`/`key_ops` JWK và `r > 0 and s > 0` (`ES256`), khóa cổng `confirm_legacy_migration: bool = False` trong `ensure_google_local_user()` để không tự chuyển tiếp tài khoản `google:<email>` chỉ dựa vào `email_verified=True`.
   - [`docs/TECHNICAL_DECISIONS.md`](../docs/TECHNICAL_DECISIONS.md): Sửa wording `canonical_header` thành exact stored `header_bytes` khớp [`docs/YAF_FORMAT_SPEC.md`](../docs/YAF_FORMAT_SPEC.md), [`yao/archive.py`](../yao/archive.py) và [`docs/reference_yaf_reader.py`](../docs/reference_yaf_reader.py).
   - [`yao/archive.py`](../yao/archive.py): Thêm `_StagedRecordWriter._check_case_collision()` phát hiện va chạm tên khác hoa thường ngay trong giai đoạn staging (chặn ghi đè âm thầm trên NTFS khi `case_insensitive=True`).
   - [`yao/permissions.py`](../yao/permissions.py): Resolve Windows 8.3 short paths (`probe_base.resolve()`) trong `check_write_access()` và `_is_path_covered()`.
   - [`yao/sources.py`](../yao/sources.py): Bổ sung `_is_skipped_reparse_or_link()` kiểm tra `is_junction()` và `FILE_ATTRIBUTE_REPARSE_POINT` khi quét nguồn Windows.
   - [`ui/branding.py`](../ui/branding.py): Thêm fallback `sys._MEIPASS` nạp font `JetBrainsMono-*.ttf` khi đóng gói PyInstaller.
   - [`packaging/build_windows.ps1`](../packaging/build_windows.ps1), [`packaging/cli_entry.py`](../packaging/cli_entry.py), [`packaging/yao_cli.spec`](../packaging/yao_cli.spec): Khắc phục chọn nhầm Python `3.13t`, xử lý `stderr` của PowerShell 5.1, và trỏ PyInstaller entrypoint CLI sang `packaging/cli_entry.py` để tránh lỗi relative import `yao/cli.py`.

---

## 3. Sơ đồ kiến trúc cuối cùng

```text
+-----------------------------------------------------------------------------+
|                        TANG GIAO DIEN & CONG CU GOI                         |
|  Desktop GUI (PySide6): app.py -> ui/ (main_window, pages, dialogs,         |
|                         picker, splash, widgets, branding, theme)           |
|  Headless CLI (No PySide6): packaging/cli_entry.py -> yao/cli.py            |
+--------------------------------------+--------------------------------------+
                                       | Goi chung Core APIs (khong nhan ban)
                                       v
+-----------------------------------------------------------------------------+
|                 YAO CORE LIBRARY (yao/ — Doc lap 100% PySide6)              |
|                                                                             |
|  [archive.py] <---> [crypto.py] (Argon2id t=3,m=64MiB,p=2 | HKDF-SHA256 |   |
|       |                          AES-256-GCM | Nonce tat dinh | Pw policy)  |
|       +-----------> [path_safety.py] & [staging.py] (Traversal, Win32,      |
|       |                          ADS, Reparse, Case-collision, Rollback)    |
|       +-----------> [sources.py] & [folder_backup.py] (B2 legacy metadata)  |
|  [auth.py] (+ auth_html.py) <---> [state.py] (SQLite WAL/SHM, migration,    |
|       (Local PBKDF2/rate-limit,     POSIX 0o700/0o600, history 2 trang thai)|
|        OIDC PKCE + JWKS RS256/ES256)                                        |
|  [permissions.py] & [devices.py]    [benchmark.py]    [errors.py]           |
+--------------------------------------+--------------------------------------+
                                       |
          +----------------------------+----------------------------+
          v                            v                            v
+-------------------+      +-----------------------+     +--------------------+
| YAF Archive (.yaf)|      | Legacy Formats (Read) |     | Independent Ref    |
| Header R + R*'R'  |      | YAO1 (.yao), Folder   |     | docs/              |
| + stream_sha256   |      | {data.enc,            |     | reference_yaf_     |
| + AEAD Trailer'T' |      |  metadata.json} (B2)  |     | reader.py          |
+-------------------+      +-----------------------+     +--------------------+
```

> Kiểm chứng tách biệt kiến trúc: [`artifacts/validation/final_release_core_decoupled.txt`](../artifacts/validation/final_release_core_decoupled.txt) xác nhận `"PySide6" not in sys.modules` khi nạp `yao.archive`, `yao.cli`, `yao.folder_backup`, `yao.auth`, `yao.state`; đồng thời `dist\yao-cli` chứa `0` DLL thuộc `PySide6`/`Qt6`/`shiboken`.

---

## 4. Threat Model & Ranh giới bảo vệ

| Tài sản / Mục tiêu bảo vệ | Kẻ tấn công giả định & Kịch bản đe dọa | Cơ chế phòng vệ triển khai | Giới hạn ngoài phạm vi (Out-of-Scope) |
|---|---|---|---|
| Nội dung tệp, đường dẫn, kích thước & `source_names` | Đọc trộm tệp `.yaf` trên USB/đám mây | Mã hóa `AES-256-GCM` nội dung + record metadata + Trailer `'T'`; khóa dẫn xuất qua `Argon2id` (`t=3, m=64 MiB, p=2`) + chính sách `>=12` ký tự mới | Header vẫn giữ `archive_id`, `salt`, KDF params, `chunk_size` ở dạng rõ; độ dài bản mã gợi ý ước lượng dung lượng; mật khẩu ngắn của `YAO1` cũ hoặc mật khẩu dễ đoán do người dùng cố tình chọn |
| Toàn vẹn toàn gói `.yaf` | Cắt ngắn archive, xóa trọn vẹn 1 tệp/thư mục, hoán đổi thứ tự record, chèn/lặp record, nối dữ liệu dư sau `'T'` | `HKDF-SHA256` tách `enc_key` & `manifest_key`; nonce tất định theo `seq_idx`; băm tích lũy `stream_sha256` mọi bản ghi `'R'`; niêm phong trong Trailer `'T'` AEAD + kiểm tra EOF chặt | Bản sao `YAO1` cũ không có Trailer `'T'` (chỉ được gán nhãn trung thực `legacy_unverified` khi đọc ngược) |
| Bộ nhớ máy trạm khi mở tệp độc hại | Giả mạo Header JSON/KDF params cực lớn hoặc frame length khổng lồ để gây tràn RAM / treo CPU | Strict JSON parser; `HEADER_LIMIT=128 KiB`, `TRAILER_LIMIT=256 KiB`; trần giải mã Argon2id mặc định `m<=256 MiB, t<=10, t*m<=1 GiB-pass`; kiểm tra biên độ dài frame trước cấp phát buffer giải mã | Kẻ tấn công vẫn có thể ép bộ nhớ đọc 1 frame trong `MAX_CHUNK_SIZE` (`16 MiB`) hoặc KDF trong ngưỡng `1 GiB-pass`; CPython `del key` không bảo đảm xóa vật lý mọi bản sao RAM như `explicit_bzero` |
| Hệ thống tệp đích khi khôi phục | Path traversal `../`, symlink/junction trỏ ra ngoài đích, tên Win32 (`CON`/`NUL`), NTFS ADS `:`, va chạm hoa thường, lỗi I/O giữa commit | Kiểm tra trước commit trong `path_safety.py`, `_StagedRecordWriter`, giải mã hoàn toàn vào staging, xác minh toàn gói rồi mới merge; best-effort rollback khi I/O lỗi | Không bảo đảm tính nguyên tử tuyệt đối nếu mất điện đột ngột giữa pha OS `replace/unlink` |
| Tài khoản cục bộ, OIDC & `state.sqlite3` | Brute-force qua GUI/HTTP, replay `google_state`, `alg=none`/JWK giả/`crit`, cướp tài khoản qua email OIDC, đọc trộm DB trên POSIX | Hợp nhất rate-limit `"local"`; `state` atomic TTL; xác minh JWS `RS256`/`ES256` qua JWKS + claims + `confirm_legacy_migration`; POSIX `0o700`/`0o600` | Không bảo vệ nếu tiến trình độc hại đã có quyền `root`/Administrator trên cùng máy hoặc sửa trực tiếp `state.sqlite3`; Windows dựa vào ACL mặc định của thư mục profile người dùng |

---

## 5. Ma trận 8 yêu cầu chính thức Đề tài 2 (`CLO4` chính, `CLO7` bổ trợ)

| STT | Yêu cầu đề tài chính thức | Thành phần thực thi (Core / GUI / CLI) | Kiểm thử & Bằng chứng đối chiếu | Trạng thái |
|---|---|---|---|---|
| **1** | Giao diện chọn tệp/thư mục nguồn và vị trí lưu bản sao | `ui/main_window.py`, `ui/picker.py`, `ui/pages.py`, `ui/dialogs.py` | `tests/test_gui_yaf.py`, `artifacts/screenshots/ui_01..06`, `artifacts/validation/win_artifact_smoke.txt` (`qwindows`) | **Verified** |
| **2** | Hỗ trợ sao lưu nhiều loại tệp thông thường và giữ cấu trúc thư mục | `yao/sources.py`, `yao/archive.py`, `yao/cli.py` | `test_archive.py`, `test_yaf_format.py`, `win_artifact_smoke.txt` (`alpha.txt` + `sub/nested/bin.dat` + empty files/dirs) | **Verified** |
| **3** | Thiết lập mật khẩu bảo vệ bản sao lưu | `yao/crypto.py` (`validate_new_backup_password` >=12, `evaluate_password_strength`), `ui/main_window.py` (`<40/100` warning), `yao/cli.py` (`--password-stdin` / `getpass`) | `test_kdf_tight_bounds_budget_and_password_policy`, `test_password_strength_scoring_and_timings_breakdown`, `test_gui_yaf.py` | **Verified** |
| **4** | Dẫn xuất khóa bằng KDF phù hợp và mã hóa dữ liệu bằng `AES-GCM` | `yao/crypto.py` (`Argon2id t=3, m=64 MiB, p=2`, `HKDF-SHA256`, `AES-256-GCM`) | NIST SP 800-38D Test Cases 15–16, RFC 9106 §5.3 + cross-check OpenSSL/Rust (`test_archive.py`), RFC 5869 Appendix A.1–A.3 HKDF KAT + Yao key separation (`test_yaf_format.py`) | **Verified** |
| **5** | Lưu bản sao lưu cùng metadata cần thiết để giải mã / khôi phục | `yao/archive.py` (`.yaf` YAF v2 header công khai tối thiểu + payload & Trailer `'T'` mã hóa; B2 cho folder cũ) | `test_yaf_magic_metadata_confidentiality_and_fresh_context`, `docs/YAF_FORMAT_SPEC.md`, `docs/reference_yaf_reader.py` | **Verified** |
| **6** | Khôi phục đúng nội dung và cấu trúc thư mục | `yao/archive.py::restore_backup`, `yao/staging.py`, `yao/folder_backup.py` | `test_backup_and_restore_directory`, `yaf_backward_compat.txt` (`HEAD` YAO1/folder + pre-refactor YAO2), `win_artifact_smoke.txt` (CLI↔GUI SHA-256 parity) | **Verified** |
| **7** | Xử lý mật khẩu sai, tệp không tồn tại, bản sao lưu bị sửa / hỏng | `yao/archive.py`, `yao/folder_backup.py`, `yao/errors.py`, `yao/staging.py`, `yao/path_safety.py` | `test_full_package_integrity_attacks_all_rejected` (9+ vector tấn công), `test_wrong_password_is_rejected`, `test_restore_rollback.py`, `test_security_controls.py` | **Verified** |
| **8** | Thống kê thời gian sao lưu và khôi phục ở ít nhất ba mức dung lượng | `yao/benchmark.py`, `benchmark.py`, `ui/dialogs.py` | `artifacts/benchmarks/benchmark_mixed_sizes.csv` (**5 mức**: `1, 10, 50, 100, 250 MiB`, `repeats=3`, phân rã KDF/Crypt/Merge + `tracemalloc`) & `benchmark_profiles.csv` | **Verified** |

---

## 6. Kết quả kiểm chứng chuyên sâu Final Release Validation

### 6.1. Rà soát cuối Google OAuth/OIDC (`yao/auth.py`, `tests/test_auth_permissions.py`)
- **Đánh giá thư viện xác minh ID Token (`cryptography` vs `google-auth` / `PyJWT`):** Tiếp tục sử dụng JWS verifier viết trên `cryptography` hiện có dưới Feature Freeze vì không tăng phụ thuộc đóng gói Windows/PyInstaller (`google-auth`/`requests`/`PyJWT` chưa có trong `requirements.txt`), đồng thời đã rà soát chặt theo **RFC 7515 / RFC 7519 / OpenID Connect Core 1.0**:
  - Hỗ trợ cả **`RS256`** (`PKCS1v15`) và **`ES256`** (`ECDSA P-256` với kiểm tra `r > 0 and s > 0`, `32`-byte coordinates).
  - Từ chối ngay token mang JWS header `"crit"` (critical extensions chưa hỗ trợ theo RFC 7515 §4.1.11) hoặc `"b64": False`.
  - Xác thực khóa JWKS khớp `"kty"` (`RSA`/`EC`), `"use" == "sig"`, `"alg"` khớp header khi JWK khai báo, và `"verify"` nằm trong `"key_ops"` nếu present.
- **Bảo vệ chuyển đổi tài khoản di sản `google:<email>`:** `ensure_google_local_user(..., confirm_legacy_migration: bool = False)` **không** tự động liên kết chỉ vì `email_verified=True`; chỉ khi bản ghi cũ có `auth_provider == "google"`, trùng tên `google:<email>`, và người dùng/caller xác nhận tường minh `confirm_legacy_migration=True` mới gắn `(oauth_issuer, oauth_sub)`. Tài khoản mật khẩu cục bộ (`auth_provider == "local"`) luôn bị từ chối sáp nhập (`OIDCIdentityBindingError`).
- **Trạng thái trung thực:** `Mock-tested` (`test_oidc_id_token_jws_verification_and_claims_mock_jwks`, `test_oidc_es256_crit_and_jwk_alg_enforcement`, `test_oidc_identity_binding_prevents_email_account_hijack`, `test_oidc_state_ttl_single_use_and_concurrency`); **Live Google OAuth = `Blocked`** do không có OAuth client credentials hợp lệ.

### 6.2. Kiểm tra tính tương thích YAF (`artifacts/validation/yaf_backward_compat.txt`)
- Đã đồng bộ [`docs/TECHNICAL_DECISIONS.md`](../docs/TECHNICAL_DECISIONS.md) từ `canonical_header` thành **chính xác chuỗi `header_bytes` đã lưu** khi tính `SHA-256(header_bytes)` làm HKDF salt và AAD binding — khớp 100% với [`docs/YAF_FORMAT_SPEC.md`](../docs/YAF_FORMAT_SPEC.md), [`yao/archive.py`](../yao/archive.py), và [`docs/reference_yaf_reader.py`](../docs/reference_yaf_reader.py), đồng thời giữ nguyên magic bytes `b"YAO2"` và HKDF constants (`b"YAO2-RECORD-AEAD"`, `b"YAO2-TRAILER-AEAD"`).
- **Kiểm chứng chéo thực tế (không dùng file giả lập hiện tại):**
  - `test_stored_header_bytes_hashed_verbatim_not_recanonicalized`: archive với header JSON không chuẩn hóa khoảng trắng/thứ tự khóa đọc thông suốt trên cả Core và Reference Reader.
  - Archive `YAO1` & thư mục `{data.enc, metadata.json}` tạo trực tiếp bằng mã nguồn `git archive HEAD yao` (`7bb4581`): xác minh & khôi phục đạt `status=success`, `verification_status=legacy_unverified`, **SHA-256 khớp 100%**.
  - Archive `YAO2` tạo trực tiếp bằng mã trước refactoring từ `checkpoint_pre_refactor_files.tar`: xác minh & khôi phục qua cả Core (`verification_status=verified`) và Reference Reader độc lập với **SHA-256 khớp 100%**.

### 6.3. Dependency Security (`pip-audit` thật — `artifacts/security/pip_audit_report.json`)
- **Kiểm toán trước nâng cấp (`cryptography==45.0.7`):** `pip-audit 2.10.1` phát hiện 13 bản ghi tương ứng **7 mã lỗ hổng duy nhất** trên `cryptography==45.0.7` (`PYSEC-2026-2141`/`CVE-2026-26007` fix `46.0.5`, `PYSEC-2026-35`/`CVE-2026-34073` fix `46.0.6`, `PYSEC-2026-36`/`CVE-2026-39892` fix `46.0.7`, `GHSA-537c-gmf6-5ccf` OpenSSL wheel fix `48.0.1`, `PYSEC-2026-3554`/`CVE-2026-69248` & `PYSEC-2026-3553`/`CVE-2026-69249` fix `49.0.0`, `PYSEC-2026-3552`/`CVE-2026-69247` fix `50.0.0`).
- **Xử lý mục tiêu trong Final System Freeze (`requirements.txt`):** Ghim riêng `cryptography==51.0.1` (giữ nguyên toàn bộ các thư viện còn lại `PySide6>=6.7,<7`, `argon2-cffi>=23.1,<26`), nâng cấp chọn lọc duy nhất `cryptography` trên cả Linux `.venv` và Windows `.venv-win`.
- **Kết quả tái kiểm toán cuối (`artifacts/security/pip_audit_output.txt`, `pip_audit_report.json`):** `pip check` trả về `No broken requirements found.`; `pip-audit 2.10.1` trên toàn bộ `14` gói trong `.venv` trả về **`No known vulnerabilities found`** (`0` CVE/GHSA/PYSEC) — trạng thái `REL-DEP-001` = **`Fixed & Verified`**.

### 6.4. Windows 11 Native, Đóng gói PyInstaller & Smoke Artifact (`artifacts/validation/win_*`)
- **Bộ kiểm thử Windows 11 Native (`Python 3.13.11`, NTFS, `cryptography==51.0.1`):**
  - `Ran 64 tests in 22.094s — OK (skipped=2)` (2 ca skip có điều kiện OS test POSIX `chmod(0)` trên Linux).
- **Artifact PyInstaller (`packaging/build_windows.ps1` → `artifacts/validation/win_dist_SHA256SUMS.txt`, `97` tệp):**
  - `dist\Yao\Yao.exe`: SHA-256 `110df14f9332bfc138544d98bf108d62c5d8816887c88f37947a50f4f32af936`
  - `dist\yao-cli\yao-cli.exe`: SHA-256 `27f516b7a8d9b822f80ed269e6d27b27256b2d35e40e7af3388802975f3e5151`
- **Kiểm chứng E2E trên artifact thật (`artifacts/validation/win_artifact_smoke.txt`):**
  - `WIN_CRYPTOGRAPHY_VERSION=51.0.1`; gói `Yao\_internal` chứa đủ `JetBrainsMono-{Bold,Medium,Regular,SemiBold}.ttf`, `docs/YAF_FORMAT_SPEC.md`, và Qt plugins (`qwindows.dll`, `qdirect2d.dll`, `qminimal.dll`, `qoffscreen.dll`).
  - Gói `yao-cli` chứa `0` tệp DLL của `PySide6`/`Qt6`/`shiboken`.
  - `yao-cli.exe`: chạy thành công `version`, `backup`, `info` (nhãn `preview_verified: false`), `verify`, từ chối sai mật khẩu (`rc=2`), và `restore` khớp SHA-256 100%.
  - `Yao.exe`: Launch #1 (cold start) sống ổn định và khởi tạo `state.sqlite3` (`45,056` bytes), đóng sạch; thực thi workflow thật trên `QT_QPA_PLATFORM=windows` (`qwindows`) với font `JetBrains Mono` tạo/xác minh/khôi phục `.yaf` + tương tác chéo CLI↔GUI + đóng/mở lại `MainWindow` đọc SQLite (`4` bản ghi); Launch #2 (warm start) `Yao.exe` mở lại cùng `state.sqlite3` (`history_rows=4`) không lỗi và tắt sạch.

---

## 7. Tổng hợp cổng kiểm chứng cuối cùng (Sau lần sửa mã nguồn cuối)

| Cổng kiểm chứng | Môi trường | Kết quả đo thực tế | Tệp bằng chứng |
|---|---|---|---|
| **Unit + Security + GUI Offscreen Suite** | Linux WSL2 (`cryptography==51.0.1`) | **`Ran 64 tests in 17.807s — OK`** (0 fail, 0 skip; gồm RFC 5869 A.1–A.3 KAT) | [`artifacts/validation/final_release_unittest.txt`](../artifacts/validation/final_release_unittest.txt) |
| **Windows Native Test Suite** | Windows 11 NTFS (`cryptography==51.0.1`) | **`Ran 64 tests in 22.094s — OK (skipped=2)`** | [`artifacts/validation/win_build_log.txt`](../artifacts/validation/win_build_log.txt) |
| **Windows `.exe` & `qwindows` E2E Smoke** | Windows 11 Native | **`ALL WINDOWS E2E CHECKS PASSED`** (`rc=0`) | [`artifacts/validation/win_artifact_smoke.txt`](../artifacts/validation/win_artifact_smoke.txt) |
| **YAF/YAO1/Folder Backward Compat** | Linux WSL2 (`HEAD 7bb4581` + pre-refactor) | **`sha256_match=True`** (`CRYPTOGRAPHY_VERSION=51.0.1`) cho YAO1, Folder B2 & pre-refactor YAO2 + Ref Reader | [`artifacts/validation/yaf_backward_compat.txt`](../artifacts/validation/yaf_backward_compat.txt) |
| **Ruff Linter** | Linux WSL2 | **`All checks passed!`** (`0` lỗi) | [`artifacts/validation/final_release_ruff.txt`](../artifacts/validation/final_release_ruff.txt) |
| **Bandit SAST** | Linux WSL2 (`9,248 LOC`) | **Med/High: `0`** · All: `3 Low` false-positive (`password=""`, Google URL); `3 #nosec` | [`artifacts/validation/final_release_bandit.txt`](../artifacts/validation/final_release_bandit.txt) |
| **Core Decoupling & Dependency Audit** | Linux WSL2 | `CORE_DECOUPLED_OK` · `No broken requirements found.` · **`pip-audit 2.10.1`: `No known vulnerabilities found`** (`14/14` gói sạch) | [`artifacts/validation/final_release_core_decoupled.txt`](../artifacts/validation/final_release_core_decoupled.txt), [`artifacts/security/pip_audit_report.json`](../artifacts/security/pip_audit_report.json) |
| **WSLg Interactive Visual Verification** | WSLg Wayland | Ảnh chụp 5 trang & hộp thoại `ui_01..ui_06` đạt | [`artifacts/screenshots/ui_01_dashboard.png`](../artifacts/screenshots/ui_01_dashboard.png) |

---

## 8. Kết quả đo hiệu năng đa lượt YAF v2 (`repeats = 3`, thực tế sau chốt `cryptography==51.0.1`)

Nguồn số liệu thô: [`artifacts/benchmarks/benchmark_mixed_sizes.csv`](../artifacts/benchmarks/benchmark_mixed_sizes.csv), [`artifacts/benchmarks/benchmark_profiles.csv`](../artifacts/benchmarks/benchmark_profiles.csv), [`artifacts/benchmarks/yaf_latency_and_breakdown.png`](../artifacts/benchmarks/yaf_latency_and_breakdown.png).

### 8.1. Theo mức dung lượng (`profile = mixed`, 3 lượt độc lập/mức, kiểm SHA-256)

| Mức (MiB) | Backup Mean ± SD (s) | Verify Mean (s) | Restore Mean ± SD (s) | Backup (MiB/s) | Restore (MiB/s) | Peak Py Heap (MiB) | Overhead (Bytes / %) | SHA-256 Match |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **1 MiB** | `0.1139 ± 0.0123` | `0.1004` | `0.1026 ± 0.0024` | `8.85` | `9.75` | `2.24` | `+706 B` (`0.0673%`) | `True` |
| **10 MiB** | `0.1330 ± 0.0058` | `0.1209` | `0.1302 ± 0.0024` | `75.29` | `76.82` | `4.01` | `+1,181 B` (`0.0113%`) | `True` |
| **50 MiB** | `0.2744 ± 0.0115` | `0.2543` | `0.2742 ± 0.0167` | `182.41` | `182.76` | `4.01` | `+3,541 B` (`0.0068%`) | `True` |
| **100 MiB** | `0.4449 ± 0.0241` | `0.4176` | `0.4487 ± 0.0186` | `225.18` | `223.11` | `4.01` | `+6,494 B` (`0.0062%`) | `True` |
| **250 MiB** | `1.0002 ± 0.0679` | `1.0754` | `0.9559 ± 0.0541` | `250.76` | `262.12` | `4.01` | `+15,344 B` (`0.0059%`) | `True` |

### 8.2. Theo cấu trúc tệp (`repeats = 3`, `yaf_workload_profiles.png`)

| Workload Profile | Dung lượng (MiB) | Backup (MiB/s) | Restore (MiB/s) | Staging Merge Mean (s) | Archive Overhead | SHA-256 Match |
|---|---:|---:|---:|---:|---:|---|
| **`mixed`** (`payload.bin` + `records.csv`) | `10` | `68.91` | `70.95` | `0.0038` | `+1,181 B` (`0.0113%`) | `True` |
| **`single_large`** (1 tệp `100 MiB`) | `100` | `211.87` | `201.50` | `0.0026` | `+6,901 B` (`0.0066%`) | `True` |
| **`many_small`** (400 tệp nhỏ) | `4` | `12.07` | `4.37` | `0.5659` | `+29,453 B` (`0.7022%`) | `True` |
| **`deep_tree`** (lồng 12 cấp thư mục) | `10` | `52.92` | `47.25` | `0.0360` | `+3,032 B` (`0.0289%`) | `True` |

---

## 9. Rủi ro tồn tại & Hướng dẫn tái lập

### 9.1. Rủi ro tồn tại
1. **Google OAuth/OIDC trực tiếp (`Blocked`):** Chưa kiểm thử đăng nhập live với `accounts.google.com` do không có credentials trong môi trường kiểm định (toàn bộ logic crypto/claims/anti-hijack đã `Mock-tested`).
2. **Bản chất quản lý khóa RAM trong CPython:** `del key` / `self.password = ""` giải phóng tham chiếu Python nhưng không bảo đảm xóa vật lý mọi bản sao RAM như mã C/Rust dùng `explicit_bzero`.
3. **Windows file ACL cho `state.sqlite3`:** Quá trình hardening chủ động `chmod 0o700`/`0o600` chỉ áp dụng trên POSIX; Windows phụ thuộc ACL thừa kế của thư mục dữ liệu người dùng.
4. **Tính nguyên tử khi mất điện đột ngột:** Rollback là *best-effort* (`_perform_rollback`); không khẳng định tính nguyên tử tuyệt đối ở tầng phần cứng khi mất điện giữa pha `os.replace()`.
5. **Báo cáo học thuật `.docx` gốc (`dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx`):** Được bảo toàn nguyên vẹn bản gốc; phiên bản cập nhật đồng bộ toàn diện được xuất tách riêng tại `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`.

### 9.2. Hướng dẫn tái lập kiểm thử & Benchmark
```bash
# 1. Bộ kiểm thử tự động & chất lượng mã nguồn (Linux)
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
tools/hexstrike-ai/.venv/bin/ruff check .
tools/hexstrike-ai/.venv/bin/bandit -c pyproject.toml -r yao ui app.py benchmark.py docs/reference_yaf_reader.py packaging/cli_entry.py -ll -q
.venv/bin/python -c 'import sys, yao.archive, yao.cli, yao.folder_backup; assert "PySide6" not in sys.modules; print("CORE_DECOUPLED_OK")'

# 2. Chạy lại benchmark YAF đa lượt
.venv/bin/python benchmark.py --sizes 1 10 50 100 250 --repeats 3 --profile mixed --csv-out artifacts/benchmarks/benchmark_mixed_sizes.csv
# Chạy riêng từng profile (mixed / single_large / many_small / deep_tree):
.venv/bin/python benchmark.py --sizes 10 --repeats 3 --profile deep_tree --csv-out /tmp/bench_deep_tree.csv
```
```powershell
# 3. Kiểm thử & đóng gói Windows 11 Native
powershell -NoProfile -ExecutionPolicy Bypass -File packaging\build_windows.ps1
```

---

## 10. Trạng thái Phát hành Cuối cùng (Release Status)

- **Phân loại trạng thái chi tiết:**
  - **Fixed & Verified:** Lõi mật mã YAF v2 (`FIND-001..005`), Staging/Rollback/Path Safety đa nền tảng cả Linux & Windows NTFS (`FIND-006..008A`), Chính sách mật khẩu (`FIND-008B`), Rate-limit hợp nhất & SQLite hardening/migration (`FIND-010A..010C`), Dashboard telemetry trung thực (`FIND-013B`), Bộ test `64` ca (bao gồm RFC 5869 Appendix A.1–A.3 HKDF KAT) + Benchmark đa lượt (`FIND-012`, `FIND-013A`), Dependency Security `cryptography==51.0.1` với `0` CVE trên `pip-audit 2.10.1` (`REL-DEP-001`), Đóng gói & Smoke `.exe` Windows (`REL-WIN-001`), Tương thích ngược `YAO1`/Folder `HEAD` + pre-refactor `YAO2` (`REL-YAF-COMPAT-001`).
  - **Fixed & Mock-tested:** Giao thức Google OIDC JWS `RS256`/`ES256`, PKCE, `state` TTL/concurrency, cổng xác nhận `confirm_legacy_migration` (`FIND-009`).
  - **Blocked:** Đăng nhập thử nghiệm trực tiếp tới máy chủ `accounts.google.com` do thiếu OAuth client credentials (`REL-OAUTH-LIVE-001`).
  - **Documentation Sync:** Tệp báo cáo học thuật `.docx` gốc (`reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx`) được bảo toàn nguyên bản không sửa đổi; bản cập nhật đồng bộ toàn diện (`FIND-014..019`) được xuất riêng sang `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx` kèm `reports/YAO_FINAL_REPORT_CHANGELOG.md`.
- **Kết luận Phát hành (`Release Decision`):** **FROZEN RELEASE CANDIDATE (ACADEMIC SUBMISSION READY)** — Hệ thống Yao `v0.2.0` (`YAF v2`, `cryptography==51.0.1`) hoàn chỉnh chức năng, vượt qua `64/64` test trên Linux WSL2 và `64` test (`2` POSIX skip) trên Windows 11 Native, `0` lỗi `ruff`, `0` Med/High `bandit`, `0` CVE `pip-audit`, và tệp `Yao.exe`/`yao-cli.exe` xác thực E2E thành công. Giới hạn mở duy nhất ngoài phạm vi lõi Đề tài 2 là 1 phiên smoke test Google OAuth live khi có credentials thật.
