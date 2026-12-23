# Yao

Yao là ứng dụng desktop sao lưu và khôi phục dữ liệu có mã hóa, được xây dựng bằng Python và PySide6 cho đề tài môn Mật mã học.

## Phạm vi bản đầu tiên

- Sao lưu một tệp hoặc một thư mục, giữ cấu trúc thư mục.
- Dẫn xuất khóa bằng Argon2id.
- Mã hóa và xác thực từng chunk bằng AES-256-GCM.
- Khôi phục vào thư mục đích an toàn, có kiểm tra đường dẫn.
- Giao diện không bị treo khi đang xử lý tác vụ dài.
- Kiểm thử mật khẩu sai, bản sao bị sửa và khôi phục dữ liệu.

## Cài đặt

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Chạy giao diện:

```bash
python app.py
```

Chạy kiểm thử:

```bash
python -m unittest discover -s tests -v
```

## Định dạng bản sao

File `.yao` có header JSON chứa tham số Argon2id và kích thước chunk. Mỗi chunk được mã hóa độc lập bằng nonce riêng và AES-GCM tag. Header cùng metadata của record được đưa vào associated data, vì vậy sửa header, đường dẫn hoặc thứ tự chunk đều làm kiểm tra xác thực thất bại.

Mật khẩu không được ghi vào file, cấu hình hoặc log. Bản sao được ghi vào file tạm rồi đổi tên nguyên tử khi hoàn tất.

## Đóng gói Windows

Sau khi kiểm tra ứng dụng trên Windows:

```powershell
py -m pip install -r requirements.txt
py -m pip install pyinstaller
pyinstaller --noconfirm --clean --windowed --name Yao app.py
```

Bản build thử nằm trong `dist/Yao/`. Nên kiểm tra bản thư mục này trước khi dùng tùy chọn `--onefile`.
