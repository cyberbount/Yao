# Yao — Implementation Progress Log

Cập nhật tiến độ thực tế sau từng chặng triển khai. Không ghi kết quả kiểm thử chưa chạy thực tế sau lần sửa cuối cùng.

---

## Baseline (Pre-1C / Stage 1 Complete — 2026-12-28)

- **Git Baseline:** `7bb458146df905fec0b41c4fc5eac826d25c0a4f` (kèm thay đổi Đợt 1A, 1B và 5 nhóm refactoring cấu trúc trước 1C; checkpoint lưu tại `scratch/checkpoint_pre_batch1c.tar`).
- **Sự cố khôi phục baseline phát hiện & xử lý ở Giai đoạn 1:** Phát hiện 9 tệp sau refactoring chưa đồng bộ/bị 0 byte trên working tree so với `checkpoint_pre_batch1c.tar`; đã khôi phục chuẩn 100% từ checkpoint và kiểm chứng lại toàn bộ baseline.
- **Kết quả kiểm chứng Stage 1 Baseline (`artifacts/validation/baseline_*`):**
  - `.venv/bin/python -m unittest discover -s tests -v`: **`Ran 50 tests in 10.787s — OK`** (`exit 0`)
  - `tools/hexstrike-ai/.venv/bin/ruff check .`: **`All checks passed!`** (`exit 0`)
  - `tools/hexstrike-ai/.venv/bin/bandit -c pyproject.toml -r yao ui app.py benchmark.py -ll -f txt`: **`No issues identified.`** (`7574 LOC`, `0 Medium/High`)
  - Core decoupling (`yao.archive`, `yao.cli`, `yao.folder_backup`, `yao.state`, `yao.auth`): **`CORE_DECOUPLED_OK`** (`"PySide6" not in sys.modules`)
  - `.venv/bin/python -m pip check`: **`No broken requirements found.`**

## Các giai đoạn triển khai & Final Release Validation

- [x] **Giai đoạn 2A:** Cứng hóa SQLite (`StateStore`: migration `history` + `users`, POSIX `0o700`/`0o600`).
- [x] **Giai đoạn 2B:** Cứng hóa Local Auth (`>=8` ký tự không hồi tố, unified rate-limit `"local"`) & Google OIDC (PKCE, single-use TTL `state` lock, loopback redirect check, `cryptography` JWS RS256/ES256 JWKS verification, `(oauth_issuer, oauth_sub)` binding).
- [x] **Giai đoạn 2C:** Tích hợp `.yaf` mặc định Desktop UI, đồng bộ `task_status`/`verification_status`, bỏ `"Toàn vẹn GCM 100%"`, `allow_legacy_high_kdf` UI + GUI/Interop tests (`tests/test_gui_yaf.py`) + **Feature Freeze**.
- [x] **Giai đoạn 3:** Code Quality Review & P2 polish sau Feature Freeze (`ui/picker.py`, `yao/state.py`, `yao/auth.py`).
- [x] **Giai đoạn 4:** Kiểm toán bảo mật tổng thể & cập nhật [`reports/YAO_FINDINGS_MATRIX.csv`](../reports/YAO_FINDINGS_MATRIX.csv).
- [x] **Giai đoạn 5–6:** Benchmark đa lượt YAF `.yaf` (`repeats=3`, `1/10/50/100/250 MiB` + 4 profiles), ảnh chụp GUI sống trên **WSLg Wayland** (`artifacts/screenshots/ui_01..ui_06`).
- [x] **Final Release Validation (Mục 1–5 dưới Feature Freeze):**
  - **OAuth/OIDC Review:** Bổ sung chặn `"crit"`/`"b64=False"`, JWK `alg`/`key_ops`, `r>0 and s>0` (`ES256`) và cổng tường minh `confirm_legacy_migration` cho `google:<email>` (`Mock-tested`; Google Live = `Blocked`).
  - **YAF Compatibility:** Đồng bộ `header_bytes` verbatim trong `docs/TECHNICAL_DECISIONS.md` + test không canonicalize; kiểm chứng ngược thực tế với `YAO1`/Folder tạo từ `git archive HEAD` (`7bb4581`) và `YAO2` tạo từ `checkpoint_pre_refactor_files.tar` + `docs/reference_yaf_reader.py`.
  - **Dependency Audit:** Chạy thật `pip-audit 2.10.1` (`artifacts/security/pip_audit_report.json`), phát hiện 13 bản ghi / 7 lỗ hổng duy nhất ở `cryptography==45.0.7` (ghim `<46`), đề xuất nâng `>=50.0.1`.
  - **Windows 11 Native & Đóng gói `.exe`:** Sửa 5 lỗi thực tế phát hiện trên Windows (`build_windows.ps1`, `_MEIPASS` fonts trong `ui/branding.py`, 8.3 short paths `yao/permissions.py`, reparse points `yao/sources.py`, NTFS staging case-collision `yao/archive.py`, entrypoint `packaging/cli_entry.py` + `packaging/yao_cli.spec`). Chạy thành công `63` tests trên Windows (`2` skip POSIX `chmod(0)`), build `Yao.exe` + `yao-cli.exe`, và xác thực E2E thật `ALL WINDOWS E2E CHECKS PASSED` (`artifacts/validation/win_artifact_smoke.txt`).
- [x] **Final System Freeze (`cryptography==51.0.1` + RFC 5869 KAT + Academic Report v2):**
  - **Dependency Pinning & Audit (`REL-DEP-001` Closed):** Ghim riêng `cryptography==51.0.1` trong `requirements.txt` (giữ nguyên các thư viện khác), nâng cấp đồng bộ Linux `.venv` và Windows `.venv-win`; `pip-audit 2.10.1` đạt **`No known vulnerabilities found`** (`0` CVE trên `14/14` gói); `pip check` sạch.
  - **RFC 5869 HKDF KAT:** Bổ sung `test_rfc5869_hkdf_sha256_appendix_a_vectors_and_yao_key_separation` (Appendix A.1–A.3 + đối chiếu `hmac` thuần trên `derive_archive_keys`) vào `tests/test_yaf_format.py`.
  - **Re-verification Linux & Windows 11 Native (`cryptography==51.0.1`):**
    - Linux `.venv` `unittest`: **`Ran 64 tests in 17.807s — OK`** (`exit 0`)
    - Windows 11 `.venv-win` `unittest`: **`Ran 64 tests in 22.094s — OK (skipped=2)`** (`exit 0`)
    - Windows PyInstaller rebuild & E2E smoke: `ALL WINDOWS E2E CHECKS PASSED` (`WIN_CRYPTOGRAPHY_VERSION=51.0.1`, `Yao.exe` `110df14f...`, `yao-cli.exe` `27f516b7...`).
    - Backward compat `HEAD 7bb4581` `YAO1`/Folder + pre-refactor `YAO2` + `reference_yaf_reader.py`: `sha256_match=True`.
    - Clean idle multi-repeat benchmark (`repeats=3`, `1–250 MiB` + 4 profiles) & biểu đồ PNG mới tái tạo sạch.
    - `ruff check .`: **`All checks passed!`** · `bandit` (`9,248 LOC`): **Med/High `0`**, `3 Low` FP, `3 #nosec` · `CORE_DECOUPLED_OK`.
    - Tệp báo cáo `.docx` gốc `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx` được bảo toàn 100%; bản cập nhật học thuật đồng bộ xuất tách riêng tại `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`.
