# AGENTS.md — Quy tắc phát triển bắt buộc cho dự án Yao

Tài liệu này áp dụng bắt buộc cho mọi tác nhân (Agent) và lập trình viên tham gia chỉnh sửa mã nguồn trong repository `Yao`.

## 1. Ranh giới kiến trúc bất biến

1. **Lõi xử lý (`yao/`) tuyệt đối độc lập với `PySide6`:** Không được import `PySide6` hoặc bất kỳ module nào trong `ui/` vào `yao/`.
2. **Dùng chung một nguồn nghiệp vụ & mật mã:** Giao diện Desktop (`ui/`) và CLI (`yao/cli.py`) phải gọi chung các API lõi trong `yao/`, không nhân bản logic mật mã, giải nén hay kiểm soát đường dẫn.
3. **Độc lập chương trình tham chiếu:** Chương trình đọc đối chứng trong `docs/` không được import `yao/` hoặc `ui/`, để bảo đảm kiểm chứng chéo thực chất theo [docs/YAF_FORMAT_SPEC.md](docs/YAF_FORMAT_SPEC.md).

## 2. Nguyên tắc mật mã, định dạng & tương thích

1. **Không tự phát minh thuật toán mật mã:** Chỉ sử dụng primitive chuẩn hóa (`Argon2id`, `HKDF-SHA256`, `AES-256-GCM`, `SHA-256`) từ các thư viện tin cậy (`cryptography`, `argon2-cffi`).
2. **Nguyên tắc Kerckhoffs:** Độ an toàn phụ thuộc mật khẩu và nguồn ngẫu nhiên CSPRNG (`salt`, `archive_id`), không coi việc giấu đặc tả là cơ chế bảo mật.
3. **Quản lý phiên bản định dạng có chủ đích:** Định dạng mặc định là **Yao Archive Format (YAF)** (`.yaf`, phiên bản `2`, magic bytes `b"YAO2"`). Bảo toàn khả năng đọc `YAO1`, `.yao` và thư mục `{data.enc, metadata.json}` theo chính sách B2; không tự động xóa hay sửa dữ liệu cũ của người dùng.
4. **Xác thực toàn bộ trước khi commit đích:** Không ghi hoặc thay thế tệp đích khi chưa giải mã, xác thực toàn vẹn cấu trúc, kiểm tra Trailer `'T'`, `stream_sha256` và tiền kiểm an toàn đường dẫn trên Staging.

## 3. Tiêu chuẩn mã nguồn & kỷ luật thay đổi

1. Tuân thủ nhất quán [docs/CODING_STANDARDS.md](docs/CODING_STANDARDS.md), [docs/GLOSSARY.md](docs/GLOSSARY.md) và cấu hình trong [pyproject.toml](pyproject.toml).
2. **Tách riêng refactoring thuần túy khỏi bản vá bảo mật hoặc thay đổi tính năng:** Không thay đổi hành vi mật mã, hợp đồng API hay ngữ nghĩa kiểm thử trong một đợt refactoring cấu trúc.
3. **Không xóa kiểm thử, assertion hoặc tính năng tương thích** để đơn giản hóa mã nguồn hay làm đạt kết quả kiểm tra.
4. **Không bịa đặt hoặc suy đoán bằng chứng:** Mọi nhận định về lỗi, kiểm thử, hiệu năng phải dựa trên lệnh chạy thực tế sau lần chỉnh sửa cuối cùng.
5. **Bảo vệ dữ liệu & báo cáo học thuật:** Không chạy `git reset --hard`, `git clean` làm mất thay đổi chưa commit; không tự ý sửa các tệp báo cáo `.docx` khi chưa có yêu cầu trực tiếp.

## 4. Lệnh kiểm chứng tiêu chuẩn sau mỗi thay đổi

```bash
.venv/bin/python -m unittest discover -s tests -v
tools/hexstrike-ai/.venv/bin/ruff check .
tools/hexstrike-ai/.venv/bin/bandit -c pyproject.toml -r yao ui app.py benchmark.py -q
.venv/bin/python -c 'import sys, yao.archive, yao.cli, yao.folder_backup; assert "PySide6" not in sys.modules'
```
