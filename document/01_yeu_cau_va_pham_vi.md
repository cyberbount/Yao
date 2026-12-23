# 01. Yêu cầu và phạm vi

## 1. Bài toán và mục tiêu

Người dùng cần giữ một bản sao dữ liệu cá nhân có thể khôi phục khi dữ liệu gốc mất hoặc hỏng. Bản sao được bảo vệ bằng mật khẩu để nội dung tệp không được lưu trực tiếp dưới dạng rõ trong gói sao lưu.

Yao phục vụ một người dùng trên máy cục bộ. Kết quả mong đợi là chọn được tệp hoặc thư mục, tạo gói `.yao`, mở lại bằng mật khẩu và khôi phục đúng nội dung cùng cấu trúc thư mục. Giao diện dùng tiếng Việt, Python thực hiện nghiệp vụ và PySide6 cung cấp cửa sổ desktop.

Nguồn yêu cầu: đề tài 2 trong [bản 01–10](nguon/de_tai_01_10.docx), tương ứng đề tài 17 trong [bản 16–25](nguon/de_tai_16_25.docx). Chuẩn đầu ra được ghi trong cả hai bản: CLO4 chính, CLO7 bổ trợ. Các mã này được giữ nguyên; chưa có tài liệu mô tả CLO đầy đủ của học phần để diễn giải thêm.

## 2. Tác nhân và dữ liệu

| Thành phần | Mô tả |
|---|---|
| Tác nhân | Người dùng cục bộ có quyền đọc nguồn và ghi nơi lưu/khôi phục |
| Đầu vào sao lưu | Một tệp hoặc thư mục nguồn, đường dẫn `.yao`, mật khẩu không rỗng |
| Đầu ra sao lưu | Gói `.yao`, số tệp và số byte đã đọc; thông báo hoàn tất hoặc lỗi |
| Đầu vào khôi phục | Gói `.yao`, thư mục đích, mật khẩu |
| Đầu ra khôi phục | Các tệp/thư mục, số tệp và số byte đã ghi; thông báo hoàn tất hoặc lỗi |
| Đầu vào đo hiệu năng | Dữ liệu thử ở ba mức dung lượng |
| Đầu ra đo hiệu năng | Thời gian sao lưu, thời gian khôi phục tính bằng giây |

## 3. Yêu cầu chức năng

| Mã | Yêu cầu | Điều kiện chấp nhận |
|---|---|---|
| FR-01 | Chọn nguồn và vị trí lưu | Giao diện nhận được tệp hoặc thư mục và đường dẫn đích hợp lệ |
| FR-02 | Sao lưu nhiều loại tệp | Tệp được xử lý dưới dạng byte, không phụ thuộc phần mở rộng; giữ đường dẫn tương đối |
| FR-03 | Mật khẩu bảo vệ | Có ô nhập che ký tự; từ chối giá trị rỗng |
| FR-04 | KDF và AES-GCM | Nghiệp vụ gọi thư viện Argon2id và AES-GCM để mã hóa/giải mã |
| FR-05 | Metadata | Lưu đủ tham số cần thiết để đọc lại gói bằng mật khẩu được cung cấp |
| FR-06 | Khôi phục chính xác | Nội dung byte và cây thư mục thử nghiệm sau khôi phục trùng nguồn |
| FR-07 | Xử lý lỗi | Có phản hồi khi mật khẩu sai, tệp thiếu hoặc dữ liệu không hợp lệ; không báo thành công cho ca bị từ chối |
| FR-08 | Thống kê thời gian | Có kết quả sao lưu/khôi phục với ít nhất ba mức dung lượng |

## 4. Yêu cầu chất lượng và bảo vệ dữ liệu

- Nội dung tệp đi qua AES-GCM trước khi ghi vào gói. Mật khẩu và khóa không được ghi vào header hoặc log ứng dụng.
- Salt riêng cho mỗi lần tạo gói; nonce được tạo tại mỗi lần mã hóa record. Các tham số công khai phục vụ giải mã được lưu cùng bản sao.
- Dữ liệu dài được đọc theo chunk; giao diện chạy tác vụ qua worker nền, vẫn tiếp nhận sự kiện.
- Thông báo thất bại phải rõ ràng. Chính sách ghi đè và trạng thái dữ liệu đích sau thất bại cần được xác định trước nghiệm thu.
- Các đường dẫn khôi phục phải được kiểm tra trước khi ghi dữ liệu. Có kiểm thử đơn vị cho một số dạng đường dẫn không hợp lệ.
- Người dùng cần có môi trường và hướng dẫn tái hiện. Phiên bản thư viện thực chạy được ghi trong minh chứng.

Đây là yêu cầu cần đạt; không đồng nghĩa tất cả đã được chứng minh. Trạng thái thực tế nằm ở [báo cáo kiểm thử](06_bao_cao_kiem_thu.md).

## 5. Phạm vi hiện tại

Ứng dụng xử lý một nguồn mỗi tác vụ. Nếu nguồn là thư mục, khôi phục nội dung bên trong nguồn vào thư mục đích, không tự tạo thêm thư mục bao mang tên nguồn. Tệp rỗng và thư mục con rỗng nằm trong phạm vi kiểm thử. Các liên kết tượng trưng bên trong cây nguồn bị bỏ qua khi duyệt hiện tại.

Chưa đặt yêu cầu bảo toàn ACL, chủ sở hữu, thời gian sửa đổi gốc, hard link hoặc các tệp đặc biệt của hệ điều hành. Chưa có sao lưu tăng dần, đồng bộ cloud, hẹn lịch, quản lý nhiều phiên bản hoặc phát hiện ransomware. Những tính năng này không có trong tám yêu cầu bắt buộc.

UI đã có phong cách burgundy–kem, tên chữ Yao và khai báo JetBrains Mono; nếu máy thiếu font sẽ dùng font thay thế. Bố cục nâng cao, sidebar hoạt động và nhật ký là công việc giao diện còn mở, không được mô tả là đã triển khai.

## 6. Điều kiện nghiệm thu

Tám FR cần có minh chứng phù hợp, các ca thất bại đã biết được xử lý hoặc được giảng viên chấp thuận giới hạn, có ít nhất năm kịch bản kiểm thử và ba tình huống bảo vệ dữ liệu phù hợp theo barem lần 3. Bộ hồ sơ cần có mã nguồn, hướng dẫn, phần mềm chạy được, báo cáo kỹ thuật và kịch bản kiểm thử.

Đóng gói Windows chỉ thực hiện sau khi người dùng duyệt. Bản Python chạy được không tự chứng minh bản `.exe` hoạt động trên Windows.
