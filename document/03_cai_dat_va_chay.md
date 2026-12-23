# 03. Cài đặt và chạy

## 1. Môi trường đã kiểm chứng

Lượt kiểm thử ngày 22/12/2026 chạy trên WSL2 Linux x86_64, Python 3.12.3; thư viện ứng dụng: PySide6 6.12.1, cryptography 45.0.7 và argon2-cffi 25.1.0. Thông tin đầy đủ trong [metadata](minh_chung/local-validation-20261222T070136Z/metadata.json).

Lệnh dưới đây chạy từ thư mục gốc `PY_APP`. Cần Python có module `venv`, quyền đọc/ghi và dung lượng cho nguồn thử, gói sao lưu, staging và đích khôi phục. Để nhìn thấy cửa sổ trên WSL cần môi trường đồ họa như WSLg hoạt động. Chế độ offscreen chỉ dùng cho kiểm thử tự động.

## 2. Linux/WSL

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Môi trường `.venv` của dự án hiện đã được tạo. Không cần cài thư viện vào Python hệ thống. Nếu Python báo thiếu `venv`, cài thành phần venv phù hợp của bản phân phối rồi tạo lại môi trường. Nếu không mở được cửa sổ, kiểm tra WSLg/display trước; không dùng offscreen làm bằng chứng đã chạy giao diện tương tác.

JetBrains Mono là font được giao diện ưu tiên; mã hiện chưa đóng gói font. Máy thiếu font có thể dùng DejaVu Sans Mono hoặc font thay thế của hệ điều hành.

## 3. Windows chạy từ mã nguồn

Các lệnh này là hướng dẫn dự kiến, **chưa được thực thi kiểm chứng trên Windows**:

```powershell
py -3.12 -m venv .venv-win
.\.venv-win\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-win\Scripts\python.exe app.py
```

Tạo môi trường Windows riêng; không dùng lại `.venv` Linux. Chưa tạo bộ cài hoặc `.exe` phát hành. Người dùng yêu cầu duyệt trước bước đóng gói.

## 4. Kiểm thử ứng dụng

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
```

Kết quả hiện tại mong đợi theo hồ sơ: 19 ca, 17 đạt, 2 thất bại do các lỗi đã ghi nhận. Mã thoát khác 0 phản ánh lỗi còn mở, không phải đã đạt toàn bộ. Ca đóng khi đang chạy sử dụng tiến trình con Linux và chặn tạo core dump; chưa dùng nguyên bộ kiểm thử này để xác nhận Windows.

Test nhiều loại tệp dùng `document/nguon/de_tai_01_10.docx` làm fixture. Giữ thư mục này khi sao chép dự án để chạy lại.

## 5. Kiểm thử thông qua HexStrike

Repo đã tải tại `tools/hexstrike-ai`, commit `d689933ff579d839c676c82b231f8e98326c5f04`. Công cụ dùng môi trường riêng với các dependency đủ để import server và chạy kiểm tra cục bộ:

```bash
python3 -m venv tools/hexstrike-ai/.venv
tools/hexstrike-ai/.venv/bin/python -m pip install -r tools/requirements-hexstrike-local.txt
tools/hexstrike-ai/.venv/bin/python scripts/run_local_validation.py
```

Nếu chuyển dự án mà chưa có repo công cụ, tải từ [HexStrike AI](https://github.com/0x4m4/hexstrike-ai) vào đúng đường dẫn trước khi tạo môi trường. Các dependency này không phải danh sách cài đầy đủ mọi khả năng của HexStrike.

Runner gọi `/api/command` qua Flask `test_client` trong cùng tiến trình, với cache tắt; không mở cổng HTTP và không đăng ký MCP lâu dài vào cấu hình ứng dụng. Các lệnh được cố định: unittest, nhóm quy tắc Bandit đã chọn, Ruff, `pip check` và benchmark. Mỗi lần chạy tạo thư mục mới tại `document/minh_chung/local-validation-<UTC>/`. Có lỗi test/lint thì runner trả mã 1 nhưng vẫn lưu kết quả các bước khác.

## 6. Benchmark

Ưu tiên chạy bằng runner ở trên: nó tạo thư mục tạm riêng cho dữ liệu benchmark và dọn dữ liệu do chính nó sinh sau khi kết thúc. `benchmark.py` hiện có thao tác xóa/tạo lại các thư mục dataset và gói theo tên cố định bên dưới đường dẫn được truyền vào; không trỏ nó vào dữ liệu cá nhân hay thư mục đang sử dụng.

Số liệu đầu ra gồm ba dòng cho 1, 10, 100 MiB. Header đang dùng tên `size_mb` nhưng dữ liệu được sinh theo bội số 1.048.576 byte, vì vậy báo cáo dùng đơn vị MiB.

## 7. Xử lý lỗi cài đặt

| Triệu chứng | Cách kiểm tra |
|---|---|
| Không tìm thấy `argon2` hoặc `PySide6` | Dùng đúng Python trong `.venv` và cài `requirements.txt` |
| `externally-managed-environment` | Tạo virtual environment, không ép ghi đè Python hệ thống |
| Qt không kết nối display | Kiểm tra môi trường đồ họa; dùng offscreen cho unittest |
| Test nhiều loại tệp thiếu fixture | Kiểm tra `document/nguon/de_tai_01_10.docx` |
| `FileExistsError` lúc khôi phục | Dùng thư mục thử mới/rỗng; xem lỗi FUN-01 trước khi thử với dữ liệu quan trọng |
| `QThread ... still running` | Lỗi UI-05 đã biết; chờ tác vụ hoàn tất trước khi đóng trong bản thử nghiệm |

## 8. Sinh bản Word tài liệu

```bash
tools/hexstrike-ai/.venv/bin/python -m pip install -r document/requirements-docs.txt
tools/hexstrike-ai/.venv/bin/python scripts/build_document.py
```

Lệnh tạo bản Word tổng hợp từ các tệp Markdown trong `document/`. Đây là xuất tài liệu, không phải đóng gói ứng dụng.
