# Yao — Encrypted Backup and Recovery System

Yao là công cụ desktop và CLI dùng để sao lưu, xác minh và khôi phục dữ liệu với mã hóa xác thực. Dự án thuộc Đề tài 2 — *Xây dựng công cụ sao lưu và khôi phục dữ liệu có mã hóa* của học phần Mật mã học và Chứng thực điện tử.

Mục tiêu của Yao:

- Bảo vệ bí mật dữ liệu, tên tệp và cấu trúc thư mục.
- Phát hiện archive bị sửa, cắt ngắn, đảo hoặc lặp record.
- Xác minh toàn bộ trước khi ghi dữ liệu vào thư mục đích.
- Dùng chung một lõi nghiệp vụ cho Desktop GUI, CLI và reference reader.

> **Phiên bản:** Yao 0.2.0, Yao Archive Format (YAF) v2. Hãy đọc mục [Giới hạn đã biết](#giới-hạn-đã-biết) trước khi dùng với dữ liệu quan trọng.

## Tính năng

- Sao lưu một hoặc nhiều tệp/thư mục vào một tệp .yaf.
- Giữ cấu trúc thư mục, tệp nhị phân, tệp rỗng và tên Unicode.
- Bảo vệ archive bằng mật khẩu.
- Mã hóa streaming theo chunk.
- Xác minh archive độc lập trước khi restore.
- Staging riêng, kiểm tra path safety và best-effort rollback.
- Hỗ trợ Desktop GUI, yao-cli và reference reader.
- Đọc tương thích không phá hủy YAO1 và thư mục legacy {data.enc, metadata.json}.
- Benchmark backup, verify và restore ở nhiều mức dung lượng.

## Kiến trúc

~~~text
Desktop GUI (PySide6) ─┐
                      ├── Yao Core (yao/, không phụ thuộc PySide6)
CLI (yao/cli.py) ─────┘             │
                                    ├── YAF v2 (.yaf)
                                    ├── YAO1 / legacy folder reader
                                    └── SQLite state & history

Reference Reader (docs/reference_yaf_reader.py)
    └── triển khai đối chứng độc lập theo docs/YAF_FORMAT_SPEC.md
~~~

yao/ chứa logic mật mã, archive, restore, staging, path safety, nguồn dữ liệu, trạng thái và CLI. ui/ chỉ đảm nhiệm giao diện PySide6.

## Mật mã và YAF v2

Yao sử dụng primitive chuẩn từ thư viện đã được kiểm chứng:

- **Argon2id:** t=3, memory=64 MiB, parallelism=2, hash_length=32, salt 16 byte.
- **HKDF-SHA256:** dùng SHA-256 của header bytes làm salt để tách enc_key và manifest_key.
- **AES-256-GCM:** tag 128-bit, chunk mặc định 1 MiB.
- **Nonce record:** Y2RC nối với U64(sequence).
- **Nonce trailer:** Y2TR nối với U64(record_count).
- **Authenticated Trailer T:** chứa metadata tổng hợp và stream_sha256.

YAF v2 là định dạng đóng gói, không phải thuật toán mã hóa mới. Đặc tả đầy đủ nằm tại [docs/YAF_FORMAT_SPEC.md](docs/YAF_FORMAT_SPEC.md).

## Quy trình xử lý

### Backup

~~~text
Nhận nguồn
  → chuẩn hóa và kiểm tra nguồn
  → tạo Header và ngữ cảnh khóa
  → Argon2id → HKDF
  → mã hóa record theo streaming
  → tạo Authenticated Trailer
  → fsync và xuất bản archive hoàn chỉnh
~~~

### Restore

~~~text
Nhận diện theo magic/content
  → kiểm tra Header và giới hạn parser
  → giải mã vào Staging riêng
  → kiểm tra record, Trailer, stream_sha256 và EOF
  → kiểm tra path, xung đột và metadata B2
  → commit vào thư mục đích
  → best-effort rollback nếu commit lỗi
~~~

## Cài đặt

Yêu cầu: Python 3.12 trở lên.

~~~bash
git clone <repository-url>
cd PY_APP

python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
~~~

Hoặc cài package để có console scripts và font đi kèm:

~~~bash
.venv/bin/python -m pip install .
~~~

Dependency chính:

- PySide6>=6.7,<7
- cryptography==51.0.1
- argon2-cffi>=23.1,<26

## Chạy ứng dụng

### Desktop GUI

~~~bash
.venv/bin/python app.py
~~~

### CLI

~~~bash
.venv/bin/python -m yao.cli --help
.venv/bin/python -m yao.cli version
~~~

Sau khi cài package, có thể dùng lệnh yao-cli.

### Tạo archive

~~~bash
printf '%s\n%s\n' 'MatKhauBaoVe!2026' 'MatKhauBaoVe!2026' \
  | .venv/bin/python -m yao.cli backup backup.yaf ./data --password-stdin
~~~

### Xem Header preview

~~~bash
.venv/bin/python -m yao.cli info backup.yaf
~~~

Lệnh info chỉ đọc Header preview; chưa phải xác minh mật mã toàn archive.

### Xác minh archive

~~~bash
printf '%s\n' 'MatKhauBaoVe!2026' \
  | .venv/bin/python -m yao.cli verify backup.yaf --password-stdin
~~~

### Khôi phục archive

~~~bash
printf '%s\n' 'MatKhauBaoVe!2026' \
  | .venv/bin/python -m yao.cli restore backup.yaf ./restored --password-stdin
~~~

Không lưu mật khẩu archive trong shell history khi thao tác với dữ liệu thật. Có thể bỏ password-stdin để dùng getpass tương tác.

## Reference Reader

docs/reference_yaf_reader.py không import yao/ hoặc ui/ và triển khai YAF v2 theo đặc tả mở.

Chỉ xác minh:

~~~bash
.venv/bin/python docs/reference_yaf_reader.py backup.yaf
~~~

Xác minh và extract:

~~~bash
.venv/bin/python docs/reference_yaf_reader.py \
  backup.yaf --extract ./verified_restore
~~~

## Kiểm thử

~~~bash
QT_QPA_PLATFORM=offscreen \
  .venv/bin/python -m unittest discover -s tests -v

tools/hexstrike-ai/.venv/bin/ruff check .

tools/hexstrike-ai/.venv/bin/bandit \
  -c pyproject.toml -r yao ui app.py benchmark.py -q

.venv/bin/python -m pip check

.venv/bin/python -c \
  'import sys, yao.archive, yao.cli, yao.folder_backup; assert "PySide6" not in sys.modules'
~~~

Bộ test bao phủ NIST AES-GCM, RFC 9106 Argon2id, RFC 5869 HKDF, archive tampering, parser bounds, path safety, rollback, interoperability và tương thích legacy.

Baseline hiện tại có 64 test tự động được ghi nhận đạt trên Linux; Windows có artifact validation riêng với hai điều kiện POSIX được skip.

## Benchmark

Benchmark hiện có:

- Kích thước: 1, 10, 50, 100 và 250 MiB.
- Mỗi mức: 3 lượt đo.
- Workload: mixed, single_large, many_small, deep_tree.
- Kiểm tra SHA-256 sau restore.
- Phân rã thời gian KDF, encrypt/decrypt, staging merge và Python heap.

Artifact nằm tại [artifacts/benchmarks](artifacts/benchmarks). Số liệu hiện có được đo trên Linux/WSL2 ext4, không phải benchmark Windows native.

## Đóng gói Windows

Chạy trên Windows 10/11 bằng PowerShell:

~~~powershell
Set-ExecutionPolicy -Scope Process Bypass
.\packaging\build_windows.ps1
~~~

Script sẽ tạo .venv-win, cài dependency từ requirements.txt, chạy test native, build Yao.exe/yao-cli.exe bằng PyInstaller và tạo dist\SHA256SUMS.txt.

Xem thêm [docs/BUILD_AND_RECOVERY.md](docs/BUILD_AND_RECOVERY.md) và [docs/WINDOWS_NATIVE_CHECKLIST.md](docs/WINDOWS_NATIVE_CHECKLIST.md).

## Cấu trúc repository

~~~text
yao/                    Core nghiệp vụ, mật mã, archive, restore, CLI
ui/                     Desktop GUI PySide6 và font
docs/YAF_FORMAT_SPEC.md Đặc tả YAF v2
docs/reference_yaf_reader.py
                        Trình đọc đối chứng độc lập
tests/                  Unit, integration và security tests
packaging/              PyInstaller specs và Windows build script
artifacts/              Validation logs, benchmark, screenshot, diagram
reports/                Báo cáo kỹ thuật, audit và DOCX học thuật
document/               Tài liệu hướng dẫn và minh chứng học phần
~~~

## Giới hạn đã biết

- Rollback là best-effort; không bảo đảm atomic tuyệt đối khi mất điện hoặc lỗi phần cứng.
- Xóa tham chiếu key trong CPython không phải cơ chế xóa vật lý RAM tuyệt đối.
- Quyền 0o700/0o600 chủ yếu có ý nghĩa trên POSIX; Windows dựa vào ACL.
- Google OAuth/OIDC mới được kiểm thử mock; live flow cần OAuth client credentials thật.
- Windows executable hiện được chứng minh chủ yếu qua log/hash artifact; binary phát hành cần được bàn giao riêng.
- Independent audit đã tái hiện restore đi qua symlink ở thư mục cha của destination. Đây là vấn đề path-containment cần xử lý trước khi coi hệ thống là production-ready.

Chi tiết xem [YAO_INDEPENDENT_ACCEPTANCE_REVIEW.md](reports/YAO_INDEPENDENT_ACCEPTANCE_REVIEW.md).

## Tài liệu liên quan

- [YAF Format Specification](docs/YAF_FORMAT_SPEC.md)
- [Build and Recovery Guide](docs/BUILD_AND_RECOVERY.md)
- [Coding Standards](docs/CODING_STANDARDS.md)
- [Glossary](docs/GLOSSARY.md)
- [Implementation Progress](docs/IMPLEMENTATION_PROGRESS.md)

## Giấy phép

Repository hiện chưa khai báo tệp LICENSE. Hãy bổ sung giấy phép phù hợp trước khi phân phối công khai nếu dự án yêu cầu.
