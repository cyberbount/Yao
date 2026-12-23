# 04. Hướng dẫn sử dụng Yao 0.1.0

## 1. Chuẩn bị

Chạy ứng dụng theo [hướng dẫn cài đặt](03_cai_dat_va_chay.md). Lần đầu nên sử dụng một thư mục dữ liệu thử và một thư mục khôi phục mới/rỗng. Chọn nơi lưu bản sao nằm ngoài thư mục nguồn. Ghi nhớ mật khẩu: ứng dụng hiện không có chức năng lấy lại mật khẩu.

Giao diện có hai khối chức năng trên trang Tổng quan: “Tạo bản sao lưu” và “Khôi phục dữ liệu”. Có thể cần cuộn xuống để nhìn đầy đủ khối khôi phục. Các nút sidebar hiện là khung bố cục, chưa chuyển trang.

## 2. Tạo bản sao lưu

1. Bấm “Chọn nguồn”. Chọn tệp nếu cần sao lưu một tệp.
2. Nếu muốn chọn thư mục, hủy hộp chọn tệp đầu tiên; ứng dụng hiện mở tiếp hộp chọn thư mục. Đây là thao tác tạm của bản 0.1.0, cần cải thiện.
3. Bấm “Lưu bản sao”, chọn tên gói `.yao` nằm ngoài nguồn. Nên dùng tên mới cho mỗi lần thử để tránh ghi đè bản cũ.
4. Nhập mật khẩu vào ô mã hóa. Không để trống.
5. Bấm “Sao lưu ngay”. Hai nút chạy tác vụ bị vô hiệu hóa trong lúc xử lý; thanh tiến độ hiện trạng thái đang chạy và nhãn cập nhật tên tệp.
6. Chờ thông báo hoàn tất. Kiểm tra gói `.yao` được tạo tại nơi đã chọn.

Thanh tiến độ hiện chưa biểu diễn phần trăm thực. Mật khẩu chưa có ô xác nhận lần hai và chưa tự xóa sau tác vụ. Không đóng cửa sổ khi đang xử lý trong bản này vì lỗi UI-05 còn mở.

## 3. Khôi phục dữ liệu

1. Trong khối Khôi phục, bấm “Chọn bản sao” và mở gói `.yao`.
2. Bấm “Chọn thư mục”, chọn một thư mục thử mới/rỗng.
3. Nhập đúng mật khẩu của gói và bấm “Khôi phục”.
4. Chờ thông báo kết quả; mở đích và đối chiếu nội dung/cây thư mục.

Sao lưu một tệp thì đích chứa tệp mang tên gốc. Sao lưu thư mục thì các mục bên trong nguồn được đưa trực tiếp vào đích. Ứng dụng không tự tạo thêm một thư mục bao mang tên nguồn.

Nếu có tệp trùng tên, giao diện hiện chưa cho chọn ghi đè/bỏ qua/đổi tên; lõi mặc định báo lỗi. Một số tệp trước chỗ xung đột có thể đã được chép ra. Đừng hiểu thông báo thất bại là đích hoàn toàn chưa thay đổi.

## 4. Thông báo thường gặp

| Thông báo/tình huống | Ý nghĩa và xử lý |
|---|---|
| Thiếu thông tin | Điền đủ nguồn/gói, đích và mật khẩu |
| Mật khẩu sai hoặc bản sao lưu đã bị thay đổi | Thử lại mật khẩu đã lưu; nếu vẫn lỗi, kiểm tra đúng gói và sử dụng bản sao khác đã xác nhận tốt |
| Source/Archive does not exist | Kiểm tra đường dẫn hoặc thiết bị lưu trữ còn kết nối |
| Archive cannot be stored inside source | Chọn nơi lưu ngoài thư mục nguồn |
| Destination already exists | Đích có tệp trùng tên; chuyển sang thư mục thử mới |
| Not a Yao archive / Archive ended unexpectedly | Tệp không có định dạng phù hợp hoặc đọc không đủ dữ liệu; không coi là khôi phục thành công |

Một số lỗi lõi hiện còn tiếng Anh. Sau lỗi, kiểm tra cả thông báo lẫn thư mục đích. Chưa có lịch sử tác vụ được lưu để xem lại khi mở ứng dụng lần sau.

## 5. Chức năng chưa có

Lịch sử, cài đặt, hẹn lịch, sao lưu tăng dần, chọn nhiều nguồn rời nhau, hủy tác vụ, xuất báo cáo từ UI và bản `.exe` chưa được hoàn thiện. Không dùng sidebar hoặc lời giới thiệu giao diện làm minh chứng các chức năng này đã chạy.

## 6. Demo nhanh

Tạo thư mục `demo-source` chứa văn bản, CSV và một thư mục con. Sao lưu thành tên mới, khôi phục vào `demo-restored` mới, mở lại tệp và đối chiếu. Chạy bộ test để xem các tình huống sai mật khẩu, dữ liệu bị sửa, đường dẫn không hợp lệ và các lỗi đã biết. Kịch bản chi tiết nằm ở [tài liệu 05](05_kich_ban_kiem_thu.md).
