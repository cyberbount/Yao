# 04. Hướng dẫn sử dụng Yao (`v0.2.0`)

## 1. Khởi động & Xác thực truy cập thiết bị

1. Chạy ứng dụng bằng `.venv/bin/python app.py`.
2. Màn hình **Splash (`SplashScreen`)** hiển thị logo Yao cùng trạng thái khởi động lõi `Argon2id · AES-256-GCM`.
3. Cửa sổ **Xác thực (`AuthDialog`)** hỗ trợ 2 hình thức:
   - **Qua trình duyệt Chrome (`LocalAuthServer`):** Mở trang xác thực cục bộ `127.0.0.1` có chống CSRF (`state`) và mã một lần (`code`), hoặc đăng nhập bằng **Google OAuth 2.0 PKCE** (nếu cấu hình Client ID).
   - **Trực tiếp tại ứng dụng:** Chuyển sang form đăng nhập / tạo tài khoản cục bộ chạy Argon2id trên luồng nền.
   - *Lưu ý an toàn:* Nếu nhập sai mật khẩu tài khoản quá 5 lần trong 300 giây, hệ thống tạm khóa đăng nhập cục bộ để chống dò mật khẩu.

## 2. Trang Tổng quan

Hiển thị trung tâm điều khiển với:
- Thông tin thiết bị thực (`hostname`, hệ điều hành, kiến trúc CPU, mã phần cứng băm SHA-256) và số vùng lưu trữ đã cấp quyền.
- 4 thẻ chỉ số: *Bản sao hoàn tất*, *Dữ liệu đã sao lưu*, *Khôi phục thành công*, *Toàn vẹn GCM*.
- Biểu đồ cột hoạt động 7 ngày gần nhất, trạng thái các phân vùng ổ đĩa, 3 sự kiện bảo mật gần nhất.
- Hai nút công cụ nhanh:
  - **`◈ Quét thiết bị · Ổ đĩa`:** Mở `DeviceInspectorDialog` dò USB, NVMe SSD, SATA SSD, HDD; cấp/thu hồi quyền đọc & ghi theo ổ đĩa.
  - **`◈ Thống kê hiệu năng`:** Mở `BenchmarkDialog` xem bảng phân rã hiệu năng hoặc chạy đo trực tiếp 4 mức `1, 10, 50, 100 MiB`.

## 3. Trang Sao lưu

1. **Chọn nguồn dữ liệu (`01 / Nguồn dữ liệu`):**
   - Dùng **Thêm tệp**, **Thêm thư mục**, tích chọn nhanh ổ đĩa, hoặc nhập đường dẫn trực tiếp (trên WSL hỗ trợ tự ánh xạ đường dẫn ổ Windows như `D:\Docs`).
   - Có thể chọn nhiều nguồn cùng lúc; hệ thống tự loại trùng nguồn lồng nhau.
2. **Quét phạm vi:** Bấm **Quét nguồn đã chọn** để kiểm tra tổng số tệp, thư mục, dung lượng và xem trước tối đa 250 tệp (liên kết tượng trưng/tệp đặc biệt bị bỏ qua).
3. **Nơi lưu & Mật khẩu (`02 / Nơi lưu và mật khẩu`):**
   - Chọn thư mục bản sao mới (nằm ngoài tất cả thư mục nguồn).
   - Nhập mật khẩu và quan sát **thanh đo độ mạnh mật khẩu (0–100)** (`Yếu` / `Trung bình` / `Mạnh` / `Rất mạnh`), sau đó nhập lại xác nhận mật khẩu.
   - Bấm **Tạo bản sao**. Khi bật chế độ yêu cầu phê duyệt thiết bị, hộp thoại `PermissionDialog` yêu cầu xác nhận quyền đọc/ghi cho các đường dẫn mới.
   - Có thể bấm **Hủy tác vụ** bất kỳ lúc nào; nếu hủy giữa chừng, thư mục tạm bị xóa sạch.

## 4. Trang Khôi phục

1. **Chọn bản sao (`01 / Bản sao cần khôi phục`):** Chọn thư mục chứa `data.enc` và `metadata.json`. Bấm **Đọc thông tin bản sao** để kiểm tra ngày tạo, số tệp và dung lượng gốc.
2. **Nhập mật khẩu giải mã** (có nút mắt hiện/ẩn).
3. **Chọn vị trí khôi phục (`02 / Vị trí khôi phục`):** Chọn thư mục đích tách biệt với thư mục bản sao và chọn chính sách trùng tên (*Dừng nếu có tệp trùng tên* hoặc *Ghi đè tệp trùng tên có xác nhận*).
4. Bấm **Khôi phục dữ liệu**. Dữ liệu được giải mã và kiểm chứng toàn bộ trong thư mục đệm staging trước khi đưa vào đích.

## 5. Trang Lịch sử & Xuất CSV chi tiết

- Xem toàn bộ lịch sử tác vụ thành công, thất bại hoặc đã hủy (không lưu mật khẩu hay khóa).
- Chọn một dòng để **Mở vị trí** hoặc **Dùng bản sao này** chuyển nhanh sang trang *Khôi phục*.
- Bấm **Xuất CSV** để lưu báo cáo định dạng `UTF-8 BOM` gồm:
  - Khối thông tin phiên xuất (phiên bản ứng dụng, tên phiên xuất, ngày giờ cụ thể kèm múi giờ UTC, thiết bị xuất, tài khoản xuất, đường dẫn tệp CSV đích, tổng số bản ghi).
  - Bảng 19 cột chi tiết từng tác vụ, đã tích hợp lọc **chống CSV Formula Injection** (`'`).

## 6. Trang Cài đặt

- Thiết lập thư mục sao lưu/khôi phục mặc định, tùy chọn tự xóa ô mật khẩu sau mỗi tác vụ, và Google OAuth Client ID (tùy chọn).
- Đổi mật khẩu tài khoản cục bộ (`ChangePasswordDialog`) hoặc thu hồi toàn bộ quyền đọc/ghi đã ghi nhớ trên thiết bị hiện tại.
- Chuyển đổi **Chế độ Ngày / Đêm** ở thanh bên trái (`sidebar`).
