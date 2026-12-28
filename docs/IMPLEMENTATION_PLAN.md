# Yao — Master Implementation Plan (Stages 1–9)

- **Dự án:** Yao — Encrypted Backup and Recovery System (Đề tài 2: Xây dựng công cụ sao lưu và khôi phục dữ liệu có mã hóa; CLO4 chính, CLO7 bổ trợ)
- **Phiên bản phần mềm:** `0.2.0`
- **Định dạng sao lưu mặc định mới:** **Yao Archive Format (YAF)** v2, phần mở rộng `.yaf`, magic bytes `b"YAO2"`.
- **Git Baseline Commit:** `7bb458146df905fec0b41c4fc5eac826d25c0a4f`

---

## 1. Bối cảnh môi trường & công cụ đã xác minh

- **Hệ điều hành / Filesystem:** Linux WSL2 (`ext4`), 12 CPU threads (`Intel(R) Core(TM) i7-10850H @ 2.70GHz`), RAM `7.6 GiB`, Swap `2.0 GiB`.
- **Môi trường Python chính (`.venv`):** Python `3.12.3`, `PySide6==6.12.1`, `cryptography==51.0.1`, `argon2-cffi==25.1.0`, `python-docx==1.2.0`, `lxml==6.2.1`.
- **Phân tích tĩnh:** `tools/hexstrike-ai/.venv` (`ruff 0.17.8`, `bandit 1.9.4`). Lưu ý: không có `pip-audit`, `PIL`, `matplotlib` hoặc `PyInstaller` trong `.venv`.
- **Hiển thị đồ họa:** Có cả `QT_QPA_PLATFORM=offscreen` lẫn WSLg (`DISPLAY=:0`, `WAYLAND_DISPLAY=wayland-0`).
- **Windows Native:** Đã có bằng chứng build và smoke test bằng Python `3.13.11`, `PySide6==6.12.1`, `cryptography==51.0.1`, `argon2-cffi==25.1.0` và `PyInstaller==6.22.3` trong [`artifacts/validation/win_build_log.txt`](../artifacts/validation/win_build_log.txt).

---

## 2. Nguyên tắc bắt buộc

1. Tuân thủ nghiêm ngặt `AGENTS.md`, `docs/CODING_STANDARDS.md`, `docs/GLOSSARY.md`, `docs/YAF_FORMAT_SPEC.md`.
2. Không sửa hoặc ghi đè báo cáo học thuật `.docx` (`reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx` hay các file `.docx` khác).
3. Giữ lõi `yao/` độc lập tuyệt đối với `PySide6`; Desktop (`ui/`) và CLI (`yao/cli.py`) dùng chung API lõi.
4. Bảo toàn khả năng đọc định dạng cũ (`YAO1`, `.yao`, thư mục `{data.enc, metadata.json}`), không tự động xóa/sửa dữ liệu người dùng hay khóa hồi tố tài khoản cũ mật khẩu `< 8` ký tự.
5. Không tạo số liệu giả, không che giấu giới hạn (ví dụ: không gán cứng `"Toàn vẹn GCM 100%"`, tách bạch kiểm thử mock OIDC với Google live, tách bạch WSLg/offscreen với Windows native).

---

## 3. Lộ trình triển khai các giai đoạn

| Giai đoạn | Hạng mục trọng tâm | Tệp ảnh hưởng chính | Cổng kiểm chứng & Checkpoint |
|---|---|---|---|
| **Giai đoạn 1** | Xác minh baseline sau tái cấu trúc, khôi phục tính nhất quán kiểm thử, tạo tài liệu quản lý dài hạn (`IMPLEMENTATION_*`, `TECHNICAL_DECISIONS`) | `docs/`, `artifacts/validation/baseline_*` | `unittest` + `ruff` + `bandit` + Core decoupling; lưu `artifacts/validation/baseline_*` |
| **Giai đoạn 2A** | Cứng hóa SQLite (`StateStore`): migration không phá hủy cho `history` (`task_status`, `verification_status`, `skipped`, `failed`, `warnings`) & `users` (`auth_provider`, `oauth_issuer`, `oauth_sub`, `email`, `email_verified`, `display_name`, unique index `(oauth_issuer, oauth_sub)`); quyền POSIX `0o700`/`0o600` cho dir, `.sqlite3`, `-wal`, `-shm` | `yao/state.py`, `tests/test_auth_permissions.py` | Test migration dữ liệu cũ + kiểm tra quyền POSIX + full suite |
| **Giai đoạn 2B** | Cứng hóa xác thực cục bộ & Google OIDC: chính sách `>= 8` ký tự cho đăng ký/đổi MK mới (không hồi tố đăng nhập cũ); hợp nhất rate limit (`source_key`) giữa GUI & HTTP; `OAuthState` single-use + TTL + lock; kiểm tra `redirect_uri`; xác minh chữ ký JWS RS256 `id_token` bằng `cryptography` qua JWKS + claims `iss`/`aud`/`exp`/`iat`/`sub`/`email_verified`; định danh `(issuer, sub)` & chống tự gộp email | `yao/auth.py`, `yao/auth_html.py`, `yao/errors.py`, `ui/dialogs.py`, `tests/test_auth_permissions.py` | Mock JWKS/RSA RS256 tests + state replay/TTL + unified brute-force lockout + full suite + Checkpoint 2B |
| **Giai đoạn 2C** | Tích hợp YAF `.yaf` mặc định trên Desktop GUI, phân luồng chọn/nhận diện file `.yaf`/`.yao`/thư mục B2 qua `detect_backup_kind`, hiển thị metadata sơ bộ kèm nhãn chưa xác thực, hỗ trợ `allow_legacy_high_kdf` tường minh khi gặp `LegacyKdfLimitError`, đồng bộ 2 trạng thái `task_status` & `verification_status` vào Dashboard/History/CSV Export, bỏ `"Toàn vẹn GCM 100%"` | `ui/picker.py`, `ui/pages.py`, `ui/dialogs.py`, `ui/main_window.py`, `tests/test_security_controls.py`, `tests/test_gui_yaf.py` | Desktop↔CLI interop + GUI offscreen/real flows + **Feature Freeze** + Checkpoint 2C |
| **Giai đoạn 3** | Code Quality Review & P2 Polish sau Feature Freeze (chỉ xử lý trùng lặp/rò rỉ biên/lỗi thật trong phần mới sửa Đợt 1C, không thêm tính năng) | `yao/`, `ui/`, `tests/` | Full test suite + `ruff` + `bandit` + Core decoupling + Checkpoint 3 |
| **Giai đoạn 4** | Kiểm toán bảo mật lần cuối: Threat Model, đối chiếu RFC/NIST/OWASP, ma trận kịch bản tấn công (20+ tình huống YAF/FS/Auth), `ruff`, `bandit`, `pip check`, quét bí mật | `tests/`, `artifacts/security/` | Bằng chứng pass thực tế + `reports/YAO_FINDINGS_MATRIX.csv` |
| **Giai đoạn 5** | Kim tự tháp kiểm thử & kiểm tra GUI (WSLg/offscreen, kiểm chứng SHA-256 trước-sau mọi tệp khôi phục), checklist Windows Native | `artifacts/screenshots/`, `docs/WINDOWS_NATIVE_CHECKLIST.md` | Ảnh chụp màn hình thật + phân tầng Unit / Integration / E2E / GUI / Security / Mock-only |
| **Giai đoạn 6** | Benchmark đa lượt (`3–5` lượt) theo kích thước & profile tệp, `tracemalloc`, tính Mean/Median/Min/Max/Stddev, sinh biểu đồ PNG bằng `PySide6.QtGui.QPainter` từ dữ liệu thật | `yao/benchmark.py`, `benchmark.py`, `artifacts/benchmarks/` | JSON/CSV + PNG chart thật |
| **Giai đoạn 7–9** | Tài liệu build & khôi phục (`packaging/yao.spec`, `packaging/build_windows.ps1`, `docs/BUILD_AND_RECOVERY.md`), gói minh chứng sạch `artifacts/` & `YAO_FINAL_REVIEW_EVIDENCE.zip`, hoàn chỉnh `reports/YAO_FINAL_IMPLEMENTATION_REPORT.md` & rà soát toàn diện mục X | `packaging/`, `docs/`, `reports/`, `artifacts/`, `YAO_FINAL_REVIEW_EVIDENCE.zip` | Rà soát 100% lệnh kiểm chứng, kiểm tra không lọt PII/secrets, báo cáo cuối |
