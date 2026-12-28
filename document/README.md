# Hồ sơ dự án Yao

Ngày cập nhật: 27/12/2026. Phiên bản ứng dụng: **0.2.0**.

**Yao** là ứng dụng desktop Python/PySide6 sao lưu và khôi phục dữ liệu có mã hóa, xây dựng theo yêu cầu **Đề tài 2** (tương ứng **Đề tài 17** trong bộ đề tài 16–25) của học phần **Mật mã học** (`CLO4` chính, `CLO7` bổ trợ). Toàn bộ bộ tài liệu `01`–`08` phản ánh đúng mã nguồn hiện hành, kết quả kiểm thử tự động và số liệu benchmark thực đo trên máy.

## Đọc tài liệu theo thứ tự

| Tài liệu | Nội dung |
|---|---|
| [01 — Yêu cầu và phạm vi](01_yeu_cau_va_pham_vi.md) | Bài toán, tác nhân, 8 yêu cầu chức năng (FR-01..FR-08), phi chức năng và phạm vi thực tế |
| [02 — Báo cáo kỹ thuật](02_bao_cao_ky_thuat.md) | Kiến trúc phân tầng, sơ đồ UML, ánh xạ giáo trình, định dạng `YAO1`, từ điển SQLite và ranh giới bảo vệ |
| [03 — Cài đặt và chạy](03_cai_dat_va_chay.md) | Thiết lập môi trường Python, chạy ứng dụng, chạy kiểm thử, benchmark và xuất tài liệu Word |
| [04 — Hướng dẫn sử dụng](04_huong_dan_su_dung.md) | Quy trình từ đăng nhập, quét thiết bị, sao lưu, khôi phục, xuất lịch sử CSV đến xem hiệu năng |
| [05 — Kịch bản kiểm thử](05_kich_ban_kiem_thu.md) | Kịch bản kiểm thử chức năng, Test Vector NIST/RFC, tấn công bảo mật và giao diện (76 ca) |
| [06 — Báo cáo kiểm thử](06_bao_cao_kiem_thu.md) | Kết quả chạy `unittest` (76/76), `ruff`, `bandit`, và phân rã hiệu năng 4 mức 1–100 MiB |
| [07 — Đối chiếu đề bài và barem](07_doi_chieu_de_bai_va_barem.md) | Truy vết 1-1 toàn bộ 8 yêu cầu và 30 tiêu chí của 3 lần kiểm tra tới code và test |
| [08 — Tiến độ và nghiệm thu](08_tien_do_va_nghiem_thu.md) | Tổng kết bàn giao, kịch bản trình diễn (Demo) và bộ câu hỏi phản biện khi bảo vệ |

## Tài liệu nguồn và đối chiếu đề bài

- [Bản đề tài 01–10](nguon/de_tai_01_10.docx): công cụ sao lưu mã hóa là **Đề tài 2**.
- [Bản đề tài 16–25](nguon/de_tai_16_25.docx): cùng nội dung là **Đề tài 17**, bổ sung quy định nhóm 3–5 sinh viên và bộ 30 tiêu chí chấm điểm qua 3 lần kiểm tra.
- Giáo trình đối chiếu trực tiếp: `Mật mã học và chứng thưc ĐT/Bài 1.pdf` đến `Bài 9.pdf` (trọng tâm Chương 1, 4, 7, 9).

## Trạng thái hoàn thiện hiện tại (`v0.2.0`)

- **Kiểm thử tự động:** Toàn bộ **76/76 ca kiểm thử đạt** (`unittest`, `QT_QPA_PLATFORM=offscreen`), bao gồm kiểm thử Test Vector chuẩn **NIST SP 800-38D** (AES-256-GCM) và **RFC 9106 §5.3** (Argon2id).
- **Kiểm tra tĩnh & an toàn mã nguồn:** `ruff` đạt chuẩn (`0` lỗi), `bandit` không phát hiện lỗ hổng bảo mật (`0` cảnh báo).
- **Các hạng mục đã hoàn thiện nâng cao:**
  - Streaming chunked AES-256-GCM (`1 MiB`/chunk) với AAD bảo vệ toàn bộ header và metadata từng bản ghi.
  - Khôi phục qua thư mục đệm staging an toàn, phát hiện xung đột và symlink trước khi ghi đích (`FUN-01` đã xử lý triệt để).
  - Hủy tác vụ hợp tác và đóng cửa sổ an toàn khi đang xử lý (`UI-05` đã xử lý triệt để).
  - Thanh đo độ mạnh mật khẩu (0–100), hộp thoại thống kê phân rã hiệu năng 4 mức (`1, 10, 50, 100 MiB`), giới hạn số lần đăng nhập sai (`login_attempts`), xóa tham chiếu khóa tường minh (`del key`), và chống CSV Formula Injection khi xuất lịch sử.
- **Lưu ý hành chính:** Thông tin trường/lớp/giảng viên/thành viên nhóm và việc đóng gói `.exe` Windows thực hiện theo xác nhận trực tiếp của người nộp bài; tài liệu không tự điền thông tin chưa cung cấp và không tự quy đổi điểm thay giảng viên.
