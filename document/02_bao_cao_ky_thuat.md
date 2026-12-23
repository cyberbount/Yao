# 02. Báo cáo kỹ thuật Yao

## 1. Tóm tắt

Yao 0.1.0 là bản thử nghiệm công cụ sao lưu mã hóa cục bộ. Kết quả hiện có gồm giao diện PySide6, nghiệp vụ sao lưu/khôi phục theo chunk, tích hợp Argon2id/AES-GCM, bộ kiểm thử và script đo thời gian. Hai lỗi chức năng quan trọng còn mở được ghi ở cuối báo cáo. Tài liệu mô tả trạng thái thực tế, không phải chứng nhận an toàn hay biên bản nghiệm thu.

## 2. Kiến trúc đang triển khai

```text
Người dùng
    |
    v
app.py -> MainWindow (ui/main_window.py)
              |
              v
          TaskWorker chạy trong QThread
              |
              v
          yao/archive.py
          /            \
         v              v
yao/crypto.py       Hệ thống tệp
  |       |        nguồn / .yao / staging / đích
  v       v
Argon2id AESGCM

TaskWorker -- tín hiệu tiến độ / hoàn tất / lỗi --> MainWindow
```

| Thành phần | Trách nhiệm |
|---|---|
| `app.py` | Khởi tạo ứng dụng và chạy vòng lặp Qt |
| `ui/main_window.py` | Cửa sổ, chọn đường dẫn, nhập mật khẩu, worker và hiển thị kết quả |
| `yao/archive.py` | Duyệt nguồn, đọc/ghi định dạng `.yao`, staging và khôi phục |
| `yao/crypto.py` | Định nghĩa tham số KDF và gọi thư viện mật mã |
| `yao/errors.py` | Các ngoại lệ có ý nghĩa cho ứng dụng |
| `tests/` | Kiểm thử lõi, chức năng và Qt; ca đóng cửa sổ chạy trong tiến trình con |
| `benchmark.py` | Sinh dữ liệu thử 1/10/100 MiB và đo thời gian |
| `scripts/run_local_validation.py` | Chạy tập lệnh kiểm tra cố định thông qua HexStrike, lưu bằng chứng |

Worker hiện cùng module giao diện; chưa có lớp `controller/` hoặc `services/` độc lập. Việc mô tả kiến trúc theo module giúp tránh nhầm thiết kế dự kiến với mã đã thực hiện.

## 3. Lựa chọn thư viện

Python cung cấp thao tác tệp, thư mục, JSON và kiểm thử. PySide6 cung cấp widget và QThread. `cryptography` thực hiện AES-GCM, `argon2-cffi` thực hiện Argon2id. Dự án tự tổ chức gói sao lưu và luồng xử lý, không tự triển khai thuật toán AES hay Argon2.

AES-GCM kết hợp mã hóa nội dung với xác thực dữ liệu; associated data được xác thực nhưng không được mã hóa. API `AESGCM.encrypt()` trả bản mã kèm tag, còn `decrypt()` báo `InvalidTag` khi xác thực không thành công. Tham khảo [API cryptography 45.0.7](https://cryptography.io/en/45.0.7/hazmat/primitives/aead/).

Argon2id dùng mật khẩu và salt để dẫn xuất khóa. Yao gọi `hash_secret_raw(..., type=Type.ID)` để lấy byte khóa cho AES-GCM. Các tham số hiện tại là cấu hình của dự án, không được trình bày là cấu hình mặc định của thư viện. Tham khảo [API argon2-cffi](https://argon2-cffi.readthedocs.io/en/stable/api.html).

| Tham số trong mã hiện tại | Giá trị |
|---|---|
| Độ dài salt | 16 byte |
| Argon2id `time_cost` | 3 |
| Argon2id `memory_cost` | 65.536 KiB, tương đương 64 MiB |
| Argon2id `parallelism` | 2 |
| Độ dài khóa đầu ra | 32 byte |
| Nonce mỗi record | 12 byte từ `os.urandom` |
| Tag AES-GCM do thư viện trả về | 16 byte |
| Chunk mặc định | 1 MiB |
| Khoảng chunk được API chấp nhận | 64 KiB đến 16 MiB |

## 4. Quy trình sao lưu

1. Giao diện lấy nguồn, đường dẫn `.yao` và mật khẩu; từ chối trường trống.
2. Worker gọi `create_backup()`. Lõi kiểm tra nguồn tồn tại, kích thước chunk và việc đích nằm trong nguồn.
3. Tạo salt, dẫn xuất khóa và lập header.
4. Mở một tệp tạm cùng thư mục với gói đích. Ghi header, duyệt tệp/thư mục và đọc dữ liệu theo chunk.
5. Mỗi record được mã hóa qua thư viện; metadata của record và header được chuyển vào associated data. Worker phát tín hiệu tiến độ theo số byte đã xử lý.
6. Ghi kết thúc gói, flush, `fsync` và chuyển tệp tạm sang tên đích bằng `os.replace()`.
7. Trả số tệp, thư mục, byte và thời gian; giao diện thông báo kết quả. Nếu có ngoại lệ trong khối ghi gói, chương trình cố xóa tệp tạm.

Việc chuyển tên tệp cuối quy trình giúp tránh công bố một gói đang ghi dở. Khi đích đã tồn tại, lõi hiện dùng `os.replace()`; chính sách xác nhận ghi đè cần được hoàn thiện ở luồng sử dụng.

## 5. Quy trình khôi phục

1. Lấy gói, đích và mật khẩu; kiểm tra gói tồn tại.
2. Tạo thư mục đích nếu cần và thư mục staging tạm ở cùng thư mục cha với đích.
3. Đọc header và dẫn xuất khóa từ mật khẩu cùng tham số đã lưu.
4. Đọc record, kiểm tra dạng đường dẫn, gọi giải mã/xác thực và ghi dữ liệu vào staging.
5. Đối chiếu kích thước các tệp đã dựng với metadata tương ứng.
6. Chép dữ liệu từ staging vào đích; mặc định từ chối tệp đích trùng tên. Sau đó dọn staging và trả thống kê.

Staging tách phần đọc/giải mã khỏi thao tác chép ra đích. Tuy nhiên, bước ghép hiện làm tuần tự và có thể để lại dữ liệu đã chép nếu gặp xung đột ở tệp sau; đây là lỗi FUN-01, chưa có cam kết khôi phục nguyên tử toàn bộ thư mục.

## 6. Định dạng lưu trữ hiện tại

```text
Magic YAO1 | độ dài header | header JSON | record D/F ... | dấu kết thúc
```

| Vùng | Nội dung |
|---|---|
| Magic và độ dài | Chuỗi nhận diện `YAO1`, độ dài header số nguyên 32 bit big-endian |
| Header JSON | `format`, `version`, `created_at`, `source_name`, `chunk_size`, tên cipher, tên KDF, salt Base64, tham số KDF |
| Record thư mục/tệp | Loại D/F, độ dài đường dẫn, đường dẫn UTF-8, kích thước tệp, chỉ số chunk, độ dài dữ liệu, nonce, bản mã kèm tag |
| Thông tin giải mã | Header nguyên bản và metadata record được dùng làm associated data theo hàm `_record_aad()` |

Record thư mục và tệp rỗng vẫn đi qua thao tác mã hóa/xác thực của thư viện. Metadata không đồng nghĩa với nội dung đã mã hóa: tên đường dẫn, kích thước và header được lưu dưới dạng có thể đọc. Báo cáo chỉ mô tả khả năng bảo vệ nội dung tệp đang triển khai, không tuyên bố che giấu mọi thông tin về bản sao.

Định dạng thuộc bản thử nghiệm 0.1.0; chưa công bố cam kết tương thích lâu dài giữa các phiên bản. Chưa có compression, deduplication hay sao lưu tăng dần.

## 7. Mật khẩu, khóa và dữ liệu tạm

Mật khẩu được đưa vào worker khi chạy tác vụ; không ghi vào header hoặc log ứng dụng. Khóa dẫn xuất dùng trong bộ nhớ để gọi AES-GCM. Giao diện hiện vẫn giữ nội dung ô mật khẩu sau tác vụ và chương trình chưa có cơ chế bảo đảm xóa sạch các bản sao bí mật trong bộ nhớ Python.

Staging khôi phục chứa dữ liệu đã giải mã trong thời gian xử lý. Cần chọn ổ đĩa phù hợp và đủ dung lượng cho staging lẫn thư mục đích. Thư viện được dùng để xử lý mật mã; việc kiểm thử chức năng chưa chứng minh toàn bộ thiết kế định dạng đáp ứng mọi tình huống.

## 8. Giao diện và tác vụ nền

Worker thực hiện I/O và gọi lõi; tín hiệu cập nhật giao diện và kết quả. Kiểm thử Qt xác nhận vòng lặp sự kiện vẫn chạy trong tác vụ sao lưu/khôi phục mẫu. Theo mô hình QThread, cần quản lý vòng đời worker và thread đến khi kết thúc. Tham khảo [tài liệu Qt QThread](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html).

Ca UI-05 cho thấy đóng cửa sổ trong lúc worker còn hoạt động làm tiến trình con kết thúc với mã -6 và thông báo `QThread: Destroyed while thread ... is still running`. Cần hoàn thiện hành vi chờ hoặc hủy tác vụ trước khi đóng. Hiện chưa có nút hủy.

## 9. Kết quả và giới hạn

Lượt kiểm thử hiện hành có 19 ca, 17 đạt, 2 không đạt. Các ca đạt gồm khôi phục byte, nhiều loại tệp, cây thư mục, nhập thiếu, sai mật khẩu, một ca bản sao sửa đổi, kiểm tra đường dẫn cơ bản và chạy nghiệp vụ qua UI. Benchmark hoàn thành ba mức dung lượng. Chi tiết và dữ liệu gốc ở [báo cáo kiểm thử](06_bao_cao_kiem_thu.md).

Giới hạn còn mở: FUN-01 về xung đột khôi phục; UI-05 về đóng khi đang chạy; điều hướng sidebar; thao tác chọn thư mục; quy trình ghi đè; chưa thử trên Windows và chưa đo mất điện/hết dung lượng/quyền hạn thực tế. Phần đọc tệp là theo chunk nhưng danh sách đường dẫn hiện được thu thập trong bộ nhớ, vì vậy không tuyên bố bộ nhớ hằng số cho số lượng tệp bất kỳ.

Kết luận: nền tảng đáp ứng hướng triển khai của đề tài và có minh chứng chức năng cơ bản. Cần xử lý các lỗi còn mở và hoàn tất nghiệm thu trên môi trường đích trước phát hành. Không đóng gói `.exe` trong giai đoạn tài liệu/kiểm thử này.
