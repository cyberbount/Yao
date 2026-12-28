# YAO — Independent Final Acceptance Review

## 1. Phạm vi và phương pháp

Đây là kiểm chứng độc lập đối với baseline hiện tại, không phải xác nhận lại nguyên văn báo cáo của Agent trước. Tôi đã đọc `AGENTS.md`, mã nguồn `yao/`, `ui/`, `packaging/`, `docs/`, bộ test, artifact validation/benchmark, `reports/YAO_FINAL_ACCEPTANCE_REPORT.md` và DOCX v2.

Phân loại sử dụng trong báo cáo:

- `PASS`: kiểm chứng được bằng mã nguồn và/hoặc minh chứng hiện có.
- `FAIL`: có hành vi sai, mâu thuẫn hoặc minh chứng không đại diện cho baseline hiện tại.
- `NOT VERIFIED`: có tuyên bố/minh chứng lịch sử nhưng không thể xác nhận độc lập từ workspace hiện tại.
- `NOT APPLICABLE`: không thuộc phạm vi đánh giá.

Không sửa mã nguồn, DOCX, artifact, không commit, không xóa tệp và không build lại Windows.

## 2. Kết luận độc lập

**Kết luận: FAIL — chưa đủ điều kiện nghiệm thu học thuật cuối cùng ở baseline hiện tại.**

Phần lõi mật mã và luồng YAF v2 đạt mức tốt: các test vector Argon2id/HKDF/AES-GCM, framing, Trailer, verify-before-commit, rollback, tương thích legacy và cài đặt Python hiện tại đều có bằng chứng đạt. Tuy nhiên, có một lỗi thực tế ảnh hưởng đến Security Invariant `Path Containment & Cross-Platform Safety`: restore vẫn ghi qua symlink ở **thư mục cha của đích**. Lỗi này có thể ghi hoặc ghi đè dữ liệu ngoài vị trí người dùng tưởng đã chọn.

Ngoài lỗi runtime trên, hồ sơ bàn giao chưa nhất quán: `YAO_FINAL_REVIEW_EVIDENCE.zip` không chứa đúng một số tệp hiện tại; DOCX v2 còn ba chi tiết lệch với source; Windows executable không còn hiện diện trong workspace để kiểm chứng lại hash độc lập. Vì vậy, tuyên bố “0 P1” và trạng thái sẵn sàng trong báo cáo nghiệm thu trước là quá mạnh.

## 3. Kiểm chứng đã thực hiện

| Hạng mục | Trạng thái | Kết quả thực tế | Minh chứng |
|---|---|---|---|
| Bộ test hiện tại | `PASS` | `Ran 64 tests in 12.681s — OK` | `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v` |
| Test trọng yếu YAF/restore/security | `PASS` | 42 test liên quan đạt | `tests.test_yaf_format`, `test_archive`, `test_restore_rollback`, `test_security_controls` |
| Ruff | `PASS` | `All checks passed!` | `tools/hexstrike-ai/.venv/bin/ruff check .` |
| Bandit | `PASS` | 0 Medium/High; còn 3 Low B105 | `tools/hexstrike-ai/.venv/bin/bandit ...` |
| Core decoupling | `PASS` | `PySide6` không được nạp khi import core; local version `cryptography 51.0.1` | `yao.archive`, `yao.cli`, `yao.folder_backup` |
| Dependency metadata | `PASS` | `requirements.txt` và `pyproject.toml` cùng pin `cryptography==51.0.1`; wheel có 33 tệp, 4 font, 2 console scripts | `requirements.txt`, `pyproject.toml`, wheel độc lập dựng ngày audit |
| Cài đặt ngoài repository | `PASS` | Fresh venv cài từ repository, `pip check` sạch; import thực tế từ `site-packages`; `yao-cli version` chạy | `/tmp/yao-independent-install-sMwn2h/venv` |
| Dependency audit | `PASS` theo artifact | `No known vulnerabilities found`, 14 dependency, 0 vulnerability | `artifacts/security/pip_audit_output.txt`, `pip_audit_report.json` |
| Artifact checksum nội bộ | `PASS` | 66/66 dòng trong `artifacts/SHA256SUMS.txt` đạt | `cd artifacts && sha256sum -c SHA256SUMS.txt` |
| Evidence ZIP CRC | `PASS` | ZIP không lỗi CRC | `unzip -t YAO_FINAL_REVIEW_EVIDENCE.zip` |
| Windows binary hiện tại | `NOT VERIFIED` | Workspace hiện tại không có `Yao.exe`/`yao-cli.exe`; chỉ còn log và manifest hash | `artifacts/validation/win_build_log.txt`, `win_artifact_smoke.txt`, `win_dist_SHA256SUMS.txt` |
| Benchmark Linux | `PASS` theo artifact | JSON có 5 dòng kích thước và 4 workload profile; mỗi dòng `repeats=3`, `bytes_match=True` | `artifacts/benchmarks/benchmark_mixed_sizes.json`, `benchmark_profiles.json` |
| Benchmark Windows | `NOT VERIFIED` | Không có phép đo throughput Windows trong artifact hiện tại | Các báo cáo cũng ghi benchmark chỉ trên WSL2/ext4 |

Lưu ý: `pip-audit` executable không có trong `.venv` hiện tại, nên kết quả audit dependency được phân loại theo artifact đã lưu, không tuyên bố là lần chạy mới trong audit này.

## 4. Phát hiện cần xử lý

### F-IND-001 — FAIL / P1: Restore ghi qua symlink ở thư mục cha của đích

**Vị trí:** `yao/archive.py:1101-1108`, `yao/staging.py:45-74`, đặc biệt vòng lặp ở `yao/staging.py:68-70` dừng trước khi kiểm tra `target.parent`.

**Bằng chứng đặc tả:** `docs/YAF_FORMAT_SPEC.md:152-155` yêu cầu từ chối symlink, junction và reparse point tại thư mục đích **và mọi nhánh cha bị ghi qua**.

**Kết quả tái hiện độc lập:**

1. Tạo archive YAF hợp lệ.
2. Tạo `real-parent/` và symlink `link-parent -> real-parent`.
3. Gọi `restore_backup(archive, link-parent/out, password)`.
4. Core trả `success / verified` và tạo tệp tại `real-parent/out`.
5. Với `overwrite=True`, tệp có sẵn tại `real-parent/out/secret.txt` bị ghi đè.

Kết quả thực tế:

```text
RESTORE_ACCEPTED success verified
REAL_TARGET_CONTENT restored-through-parent-symlink
accepted= success verified
overwritten_outside_requested_parent= ARCHIVE_CONTENT
```

**Tác động:** Vi phạm trực tiếp Security Invariant 7 và mâu thuẫn với tuyên bố `path containment` trong `YAO_FINAL_ACCEPTANCE_REPORT.md`. Người dùng có thể chọn một đường dẫn tưởng là đích A nhưng hệ thống thực tế ghi qua parent symlink vào cây B; với `overwrite=True`, dữ liệu B có thể bị thay thế.

**Đề xuất:** Trước khi tạo staging/rollback và trước `_merge_staging`, phải kiểm tra toàn bộ các component từ đích đến root, bao gồm `target.parent`; không được dừng vòng kiểm tra trước component này. Bổ sung regression test cho parent symlink/reparse point, cả `overwrite=False` và `overwrite=True`, rồi chạy lại toàn bộ nhóm restore/security. Chưa thực hiện sửa trong audit này.

### F-IND-002 — FAIL / P2: Evidence ZIP không đại diện cho source baseline hiện tại

**Vị trí/minh chứng:** `YAO_FINAL_REVIEW_EVIDENCE.zip`, các tệp source hiện tại và `artifacts/SHA256SUMS.txt`.

Đối chiếu SHA-256 độc lập cho thấy:

| Tệp | SHA hiện tại | SHA bên trong ZIP | Kết quả |
|---|---|---|---|
| `pyproject.toml` | `3ab422758ed599dd7d59e7fe6fe514efa9c3d680f471df9a3f9b7ab5447dc4d0` | `3dd7b99d8572ec1bc8493498f32c63e593af5e9e2001fa1da5bb5ada1b23a63d` | `FAIL` |
| `docs/BUILD_AND_RECOVERY.md` | `08589e22251c4854e76e76c2af82bd19b776e9b4b77991d14b8ae5e053cdbf70` | `f26d2d8e9dbfef7aca7b23bccc7880b450c1f3d3f26f93ad5326a44a898fcb59` | `FAIL` |
| `document/03_cai_dat_va_chay.md` | `f7271e9d355753b1777e913b7127e0840cb46ea359920dd5b97ac4bae615116d` | `185bc772c292832355397aace6387d25b2dbd2298e50057a9b22c6fa55447c8e` | `FAIL` |
| `reports/YAO_FINAL_IMPLEMENTATION_REPORT.md` | `808f1f59a933af3bfd436a56a175584327a628ed19456dbb863f4b8d64b5756a` | `697fd79327bb0fb7ab77e135f926e0086985d618d4601db1c41d715511efd927` | `FAIL` |
| `README_local.md` | hiện có | Không có trong ZIP | `FAIL` |
| `reports/YAO_FINAL_ACCEPTANCE_REPORT.md` | hiện có | Không có trong ZIP | `FAIL` |

`YAO_FINAL_REVIEW_EVIDENCE.zip` có 99 mục và CRC hợp lệ, nhưng CRC chỉ chứng minh ZIP không hỏng, không chứng minh nội dung ZIP là baseline mới. `artifacts/SHA256SUMS.txt` kiểm tra đạt nhưng chỉ bao phủ thư mục `artifacts/`, không bao phủ source/docs ở root.

**Tác động:** Gói minh chứng không thể được dùng như snapshot tái lập của source baseline hiện tại. Một người chấm hoặc người kiểm chứng lấy source từ ZIP sẽ thấy metadata đóng gói/tài liệu cũ hơn so với repository hiện tại.

**Đề xuất:** Sau khi chốt source và DOCX, đóng gói lại evidence ZIP từ đúng baseline, đưa manifest/checksum của các tệp source quan trọng vào gói và kiểm tra lại `sha256sum`/CRC. Không cần build lại Windows chỉ vì cập nhật metadata Python, nhưng gói minh chứng phải được đồng bộ.

### F-IND-003 — FAIL / P2: DOCX v2 còn ba sai lệch thực thi

**Vị trí:** `reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`, các Bảng 13, 22 và 24.

| Vị trí DOCX | Nội dung DOCX | Thực tế source | Tác động |
|---|---|---|---|
| Bảng 13, UC03 | Ghi `verification_status='verified'` ngay sau backup | `BackupStats.verification_status` mặc định là `not_verified` tại `yao/archive.py:151-154`; chỉ verify/restore sau đó mới đặt `verified` | Sai telemetry học thuật |
| Bảng 22 | Ghi CLI exit `3/4` cho các nhóm lỗi | `yao/cli.py:291-304` trả `2` cho mọi lỗi được bắt | Người đọc dùng sai mã thoát |
| Bảng 24, bước reference reader | Gọi reader không có `--extract` | Parser yêu cầu `--extract` tại `docs/reference_yaf_reader.py:404-412` | Lệnh trong báo cáo không chạy đúng |

**Tác động:** Không làm hỏng archive hoặc runtime, nhưng làm giảm tính chính xác của báo cáo nộp học thuật. Đây là các lỗi đã được báo cáo trước đó và kiểm tra độc lập vẫn tái xác nhận; DOCX chưa được sửa theo yêu cầu audit.

**Đề xuất:** Sửa đúng ba chi tiết sau khi có phê duyệt riêng cho DOCX; sau đó kiểm tra lại TOC/LOT/LOF và checksum của DOCX. Không viết lại cấu trúc báo cáo.

### F-IND-004 — NOT VERIFIED / P2: Không thể xác nhận độc lập byte của Windows artifact hiện tại

**Bằng chứng có:** `win_build_log.txt` ghi Windows 11, Python 3.13.11, PyInstaller 6.22.3 và quá trình nâng `cryptography` từ 45.0.7 lên 51.0.1; `win_artifact_smoke.txt` ghi E2E pass; `win_dist_SHA256SUMS.txt` có hash của hai executable.

**Giới hạn kiểm chứng:** Không tìm thấy `Yao.exe` hoặc `yao-cli.exe` trong workspace hiện tại; evidence ZIP chỉ chứa log/manifest, không chứa binary. Do đó audit này không thể đọc PE, kiểm hash lại từ byte thực tế, kiểm dependency DLL hoặc chạy smoke test độc lập.

**Kết luận:** Bằng chứng lịch sử hỗ trợ tuyên bố build Windows đã từng đạt, nhưng không đủ để phân loại `PASS` cho “artifact hiện tại tương ứng chính xác với baseline hiện tại”.

**Đề xuất:** Khi bàn giao cuối, lưu binary ở vị trí phát hành kiểm soát được hoặc kèm trong gói bàn giao, ghi source/dependency provenance và đối chiếu hash từ chính binary đó. Với riêng thay đổi metadata `pyproject.toml`, `packaging/build_windows.ps1` vẫn cài từ `requirements.txt`; không có căn cứ bắt buộc rebuild chỉ vì metadata này.

## 5. Đánh giá độc lập theo miền kỹ thuật

| Miền | Trạng thái | Nhận định |
|---|---|---|
| Argon2id | `PASS` | `yao/crypto.py:41-157` dùng `Type.ID`, mặc định `t=3`, `m=65536 KiB`, `p=2`, `hash_len=32`, salt 16 byte; có trần KDF và legacy opt-in. RFC 9106 test đạt. |
| HKDF-SHA256 | `PASS` | `yao/crypto.py:160-176` dùng `SHA256`, header hash làm salt và đúng hai domain `YAO2-RECORD-AEAD`/`YAO2-TRAILER-AEAD`; RFC 5869 A.1–A.3 và Yao key-separation KAT đạt. |
| AES-256-GCM và nonce | `PASS` | AESGCM chuẩn, tag 128-bit; nonce `Y2RC || U64(seq)` và `Y2TR || U64(N)`, sequence không append và context header-bound. NIST test đạt. |
| YAF v2 framing/integrity | `PASS` | Header verbatim hash, AAD, sequence, giới hạn frame, `stream_sha256`, Trailer xác thực và EOF được kiểm tra trong `yao/archive.py:747-905`; các test xóa/đảo/lặp/cắt/dư byte đạt; reference reader không import `yao/`/`ui/`. |
| Verify-before-commit | `PASS` trong đường dẫn thông thường | Decrypt vào staging riêng, kiểm Trailer/bytes/path trước merge; rollback test đạt. Bị giới hạn bởi F-IND-001 đối với symlink ở parent của target. |
| Path safety | `FAIL` | Các traversal, symlink target, Windows name/ADS và case collision đã có test; nhưng parent symlink được tái hiện thành công và có thể ghi đè dữ liệu. |
| Legacy YAO1/B2 | `PASS` theo artifact/test | Có `legacy_unverified`, opt-in KDF legacy và B2 metadata cross-check; `yaf_backward_compat.txt` ghi SHA khớp. |
| Dependency metadata | `PASS` | `requirements.txt`/`pyproject.toml` đồng nhất; wheel hiện tại có đủ package-data/font/console scripts; fresh venv ngoài repository `pip check` sạch. |
| Dependency audit | `PASS` theo artifact | `pip_audit_report.json` có 14 dependency và 0 vulnerability; chưa rerun trực tiếp vì `.venv` không có executable `pip-audit`. |
| CLI/core decoupling | `PASS` | `yao-cli` chạy từ site-packages và import core không nạp PySide6. |
| Windows artifact | `NOT VERIFIED` | Log và manifest có, binary byte-level không có trong workspace. |
| Benchmark | `PASS` cho Linux artifact; Windows `NOT VERIFIED` | 5 sizes × 3 và 4 profiles × 3, `bytes_match=True`; không được mô tả là benchmark Windows. |

## 6. Tám yêu cầu chính thức của Đề tài 2

| STT | Yêu cầu | Trạng thái | Nhận định độc lập |
|---:|---|---|---|
| 1 | Chọn tệp/thư mục nguồn và nơi lưu bản sao | `PASS` | GUI picker, Core API và test GUI/CLI có minh chứng. |
| 2 | Nhiều loại tệp, giữ cấu trúc | `PASS` | Streaming binary, Unicode, tệp rỗng, thư mục rỗng và round-trip đạt. |
| 3 | Mật khẩu bảo vệ archive | `PASS` | Chính sách tạo mới tối thiểu 12 ký tự, không lưu password/key. |
| 4 | KDF phù hợp và AES-GCM | `PASS` | Argon2id + HKDF-SHA256 + AES-256-GCM, KAT đạt. |
| 5 | Archive và metadata cần thiết | `PASS` | YAF v2 header + encrypted records/trailer; phạm vi metadata công khai được nêu trong đặc tả. |
| 6 | Khôi phục đúng nội dung/cấu trúc | `PASS` | SHA-256 parity và test restore đạt ở đích thông thường; áp dụng caveat F-IND-001 về parent symlink. |
| 7 | Sai password, nguồn không tồn tại, archive sửa/hỏng | `PASS` | Các nhánh lỗi và tấn công archive trong test đạt; path flaw là phát hiện bổ sung ngoài nhóm này. |
| 8 | Đo thời gian ở ít nhất ba mức | `PASS` | Có 5 mức Linux, mỗi mức 3 lượt; benchmark Windows không được tuyên bố. |

## 7. Ba lần kiểm tra — 30 tiêu chí barem

Đây là phân loại minh chứng hiện có, không phải điểm chính thức của giảng viên.

| Lần | STT | Tiêu chí | Trạng thái độc lập | Ghi chú |
|---|---:|---|---|---|
| 1 | 1 | Xác định mục tiêu dự án | `PASS` | Phạm vi Đề tài 2 và mục tiêu bảo mật/khôi phục được nêu rõ. |
| 1 | 2 | Phân tích yêu cầu chức năng | `PASS` | Có ánh xạ 8 yêu cầu và minh chứng source/test. |
| 1 | 3 | Phân tích yêu cầu bảo mật | `PASS` | Có threat model và security invariants; F-IND-001 là lỗ hổng bị bỏ sót trong phân tích trước. |
| 1 | 4 | Lựa chọn thuật toán mật mã | `PASS` | Argon2id, HKDF-SHA256, AES-256-GCM và SHA-256 được chọn/căn cứ đúng. |
| 1 | 5 | Thiết kế kiến trúc hệ thống | `PASS` | Core không phụ thuộc PySide6; CLI/GUI dùng chung core. |
| 1 | 6 | Thiết kế quy trình xử lý dữ liệu | `PASS` | YAF v2, staging, verify-before-commit và rollback được đặc tả. |
| 1 | 7 | Thiết kế lưu trữ dữ liệu | `PASS` | YAF v2 và SQLite có source/spec tương ứng. |
| 1 | 8 | Xây dựng giao diện ban đầu | `PASS` | Có PySide6 UI, picker và screenshot/artifact. |
| 1 | 9 | Xây dựng và chạy được nền tảng ứng dụng | `PASS` | Fresh install Python và CLI chạy được; Windows binary chỉ có bằng chứng lịch sử. |
| 1 | 10 | Báo cáo tiến độ và giải thích thiết kế | `NOT VERIFIED` | Không có biên bản trình diễn trực tiếp tại lớp. |
| 2 | 1 | Hoàn thiện chức năng đầu vào | `PASS` | `sources.py`/picker và kiểm tra nguồn chạy đạt. |
| 2 | 2 | Tích hợp thư viện mật mã | `PASS` | Dependency hiện tại pin đúng và import/chạy đạt. |
| 2 | 3 | Triển khai chức năng mật mã chính | `PASS` | KAT và test YAF đạt. |
| 2 | 4 | Triển khai xác minh/khôi phục | `PASS` | Verify, restore, staging và rollback có test đạt ở đường dẫn thông thường. |
| 2 | 5 | Quản lý khóa và tham số bảo mật | `PASS` | Salt, header binding, HKDF separation, KDF bounds được kiểm tra. |
| 2 | 6 | Tích hợp mật mã vào quy trình nghiệp vụ | `PASS` | GUI/CLI gọi cùng core API. |
| 2 | 7 | Xử lý đầu vào không hợp lệ | `PASS` | Header/frame/path/password/JSON bounds có test. |
| 2 | 8 | Phát hiện xác minh thất bại | `PASS` | Sai password, sửa/xóa/đảo/lặp/cắt frame và dư byte bị từ chối. |
| 2 | 9 | Kiểm thử chức năng mật mã, tối thiểu 3 tình huống | `PASS` | Có KAT và nhiều test tấn công. |
| 2 | 10 | Trình diễn tiến độ và giải thích mã nguồn | `NOT VERIFIED` | Chưa có minh chứng buổi trình diễn trực tiếp. |
| 3 | 1 | Hoàn thiện chức năng ứng dụng | `PASS` | 8 yêu cầu chính có implementation và test. |
| 3 | 2 | Hoàn thiện giao diện và khả năng sử dụng | `PASS` | UI, trạng thái và resource packaging hiện tại có minh chứng. |
| 3 | 3 | Đảm bảo tính đúng đắn thuật toán mật mã | `PASS` | RFC/NIST KAT và reference reader đạt. |
| 3 | 4 | Đảm bảo an toàn quản lý khóa và dữ liệu | `FAIL` | F-IND-001 vi phạm path containment khi parent là symlink. |
| 3 | 5 | Kiểm thử chức năng thông thường | `PASS` | Round-trip, Unicode, binary, empty file/dir và benchmark đạt. |
| 3 | 6 | Kiểm thử tình huống mất an toàn, tối thiểu 3 | `PASS` | Các tình huống đã lập trình vượt mức tối thiểu; chưa bao gồm parent-symlink. |
| 3 | 7 | Phân tích kết quả và giới hạn an toàn | `FAIL` | Báo cáo trước không phát hiện/ghi nhận F-IND-001. |
| 3 | 8 | Hoàn thiện mã nguồn và hướng dẫn triển khai | `PASS` | Source/docs hiện tại phù hợp; ZIP minh chứng vẫn lệch. |
| 3 | 9 | Hoàn thiện báo cáo dự án | `FAIL` | DOCX v2 còn F-IND-003. |
| 3 | 10 | Trình diễn và trả lời phản biện | `NOT VERIFIED` | Chỉ có kịch bản/mock evidence, chưa có buổi bảo vệ trực tiếp. |

## 8. Tính nhất quán của hồ sơ báo cáo

- `reports/YAO_FINAL_ACCEPTANCE_REPORT.md` đã ghi nhận ba lỗi DOCX và việc ZIP chưa đóng gói lại, nhưng vẫn tuyên bố không có P1 và mô tả `path containment` là `PASS`. F-IND-001 làm cho hai tuyên bố này không còn đúng ở baseline hiện tại.
- `reports/YAO_ACADEMIC_RUBRIC_REVIEW.md` còn các đoạn đánh giá theo trạng thái trước DOCX v2 và tham chiếu `.docx` cũ. Tài liệu này nên được gắn rõ là đánh giá lịch sử hoặc đồng bộ lại trước khi dùng làm hồ sơ nghiệm thu cuối.
- Các con số benchmark trong JSON artifact có cấu trúc hợp lệ và khớp các tuyên bố 5 mức/4 profile; chúng không chứa source commit/hash nên không chứng minh tuyệt đối rằng kết quả thuộc đúng mọi thay đổi dirty hiện tại.
- Google OAuth/OIDC live và ba tiêu chí trình diễn trực tiếp vẫn là `NOT VERIFIED`; mock test không thay thế xác minh live hoặc buổi bảo vệ.

## 9. Quyết định phát hành độc lập

| Quyết định | Trạng thái |
|---|---|
| Đúng đắn primitive mật mã và KAT | `PASS` |
| YAF v2 integrity và compatibility theo test/artifact | `PASS` |
| Restore thông thường và rollback best-effort | `PASS` |
| Path containment theo invariant đã công bố | `FAIL` |
| Dependency metadata/cài đặt Python hiện tại | `PASS` |
| Evidence bundle đại diện cho baseline hiện tại | `FAIL` |
| Windows artifact byte-level | `NOT VERIFIED` |
| Báo cáo DOCX nhất quán hoàn toàn với source | `FAIL` |
| Đủ điều kiện nghiệm thu học thuật cuối cùng | **`FAIL`** |

Ưu tiên xử lý tối thiểu trước khi chốt: sửa và kiểm thử lại F-IND-001; đồng bộ lại evidence ZIP; sau khi được phê duyệt, sửa ba chi tiết DOCX. Không có cơ sở để mở rộng tính năng hoặc refactor toàn diện trong phạm vi audit này.
