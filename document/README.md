# Hồ sơ dự án Yao

Ngày cập nhật: 22/12/2026. Phiên bản ứng dụng: 0.1.0, bản thử nghiệm.

Yao là ứng dụng desktop Python/PySide6 sao lưu và khôi phục dữ liệu có mã hóa. Bộ tài liệu này mô tả mã nguồn đang có và kết quả kiểm thử đã thực hiện; các lỗi còn mở được ghi rõ, không xem bản thử nghiệm là sản phẩm đã nghiệm thu.

## Đọc tài liệu theo thứ tự

| Tài liệu | Nội dung |
|---|---|
| [01 — Yêu cầu và phạm vi](01_yeu_cau_va_pham_vi.md) | Đề tài, đầu vào/đầu ra, yêu cầu chức năng và chất lượng |
| [02 — Báo cáo kỹ thuật](02_bao_cao_ky_thuat.md) | Kiến trúc thực tế, luồng xử lý, tích hợp thư viện, định dạng lưu trữ và giới hạn |
| [03 — Cài đặt và chạy](03_cai_dat_va_chay.md) | Python, môi trường riêng, chạy ứng dụng và chạy kiểm thử |
| [04 — Hướng dẫn sử dụng](04_huong_dan_su_dung.md) | Sao lưu, khôi phục, xử lý thông báo và các thao tác chưa hỗ trợ |
| [05 — Kịch bản kiểm thử](05_kich_ban_kiem_thu.md) | Điều kiện, dữ liệu, thao tác, kết quả mong đợi và cách tái hiện |
| [06 — Báo cáo kiểm thử](06_bao_cao_kiem_thu.md) | Kết quả thực đo, benchmark, lỗi và bằng chứng HexStrike |
| [07 — Đối chiếu đề bài và barem](07_doi_chieu_de_bai_va_barem.md) | 8 yêu cầu và 30 tiêu chí của ba lần kiểm tra |
| [08 — Tiến độ và nghiệm thu](08_tien_do_va_nghiem_thu.md) | Tiến độ, vai trò, kịch bản bảo vệ và điều kiện phát hành |

## Tài liệu nguồn và khác biệt giữa hai đề bài

- [Bản đề tài 01–10](nguon/de_tai_01_10.docx): công cụ sao lưu mã hóa là **đề tài 2**.
- [Bản đề tài 16–25](nguon/de_tai_16_25.docx): cùng nội dung là **đề tài 17**, bổ sung quy định nhóm 3–5 sinh viên và barem chi tiết cho ba lần kiểm tra.

Tám yêu cầu, mục tiêu và chuẩn đầu ra CLO4/CLO7 của hai đề tài tương ứng trùng nhau. Hồ sơ giữ cách gọi **đề tài 2 / tương ứng đề tài 17 trong bản 16–25**. Số đăng ký chính thức cần điền theo phân công của giảng viên. Trọng số 30%–30%–40% trong tài liệu nguồn là gợi ý, chưa được xem là trọng số chính thức của lớp.

## Những tài liệu đã được bổ sung

Trước lượt làm này, dự án mới có README cài đặt ngắn, mã nguồn và bốn kiểm thử. Chưa có bộ phân tích yêu cầu, báo cáo kỹ thuật riêng, hướng dẫn thao tác, bảng kiểm thử có kết quả, bảng đối chiếu barem hoặc hồ sơ nghiệm thu.

Các tài liệu 01–08 bổ sung những phần đó. Thư mục `nguon/` giữ bản sao nguyên vẹn hai DOCX người dùng cung cấp. Thư mục `minh_chung/` giữ kết quả máy chạy và ảnh giao diện thật. Tài liệu Markdown là nguồn để chỉnh sửa; bản Word tổng hợp có thể tạo bằng `scripts/build_document.py`.

## Trạng thái nghiệm thu

- Kiểm thử tự động: **19 ca, 17 đạt, 2 không đạt**.
- Hai lỗi đang mở: đích khôi phục thay đổi một phần khi gặp xung đột tên; đóng ứng dụng trong lúc đang chạy tác vụ có thể làm tiến trình dừng bất thường.
- Có benchmark 1, 10 và 100 MiB; chưa kiểm thử Windows thực tế.
- Mục sidebar, lịch sử và cài đặt chưa có hành vi điều hướng hoàn chỉnh.
- Chưa đóng gói `.exe`; phải chờ người dùng duyệt trước bước này.

Thông tin hành chính chưa được cung cấp: tên trường/lớp, giảng viên, họ tên và mã sinh viên, phân công đã thống nhất, ngày bảo vệ. Tài liệu không tự tạo các thông tin này hoặc tự chấm điểm thay giảng viên.

## Minh chứng hiện hành

[Lượt kiểm thử chính thức của hồ sơ này](minh_chung/local-validation-20261222T070136Z/metadata.json), chạy lúc 07:01:36 UTC ngày 22/12/2026 (14:01:36 UTC+7). Hai lượt trước được giữ để truy vết, không cộng dồn số ca kiểm thử giữa các lượt.
