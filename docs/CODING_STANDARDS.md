# Tiêu chuẩn Mã nguồn & Kỹ thuật Phần mềm — Yao (`CODING_STANDARDS.md`)

## 1. Quy ước đặt tên (Naming Convention — PEP 8)

1. `module` và `function` / `method` / biến cục bộ: `snake_case`.
2. `class`: `PascalCase`.
3. Hằng số cấp module: `UPPER_SNAKE_CASE`.
4. Thành phần nội bộ chỉ dùng trong module: tiền tố `_` (tuyệt đối không import ký hiệu `_private` từ module khác).
5. Tên hàm bắt đầu bằng **động từ** thể hiện đúng nhiệm vụ theo [docs/GLOSSARY.md](GLOSSARY.md) (ví dụ: `read_archive_info`, `verify_archive`, `restore_backup`, `validate_destination_paths`).
6. Tên lớp thể hiện **thực thể hoặc trách nhiệm** cụ thể; không dùng hậu tố mơ hồ (`manager`, `handler`, `helper`, `utils`) nếu không định nghĩa được trách nhiệm đơn nhất.
7. Tên biến thể hiện ngữ nghĩa dữ liệu; tránh lặp từ vô ích hoặc quá dài.
8. **Không gắn hậu tố thời điểm hay sửa lỗi tùy tiện:** Cấm đặt tên chứa `new`, `updated`, `final`, `improved`, `fixed`, `enhanced`, `temporary`, `batch1b`, `v2_fix`.
9. **Quản lý phiên bản định dạng có chủ đích:** Không nhúng số phiên bản (`yao2`, `v1`, `v2`) vào mọi tên lớp/hàm/tệp khi nghiệp vụ thực chất dùng chung cho YAF (chỉ dùng hậu tố phiên bản khi thực sự phân biệt hành vi giữa hai định dạng nhị phân khác nhau, như `_decode_yao1_to_staging` cho định dạng di sản `YAO1`).
10. Không dùng nhiều từ đồng nghĩa cho cùng một khái niệm trong mã nguồn.

## 2. Nguyên tắc thiết kế & kiến trúc

1. **Kiểm tra trước khi thêm mới:** Trước khi tạo module, lớp hoặc hàm mới, rà soát xem thành phần tương đương đã tồn tại trong `yao/` hay `ui/` chưa để tránh trùng lặp.
2. **Đơn giản, không overengineering:** Không tạo lớp trừu tượng/wrapper chỉ để tăng số tầng hay giảm cơ học số dòng của một tệp.
3. **Phân tách theo trách nhiệm thực sự:** Chỉ tách module khi một tệp đang ôm nhiều nhóm trách nhiệm độc lập gây khó đọc và khó kiểm thử đơn vị (ví dụ: tách kiểm soát an toàn đường dẫn khỏi luồng mã hóa archive).
4. **Một nguồn sự thật (Single Source of Truth):** Tham số chính sách (độ dài mật khẩu tối thiểu, giới hạn KDF, tập hệ thống tệp ảo, phát hiện môi trường WSL) chỉ được định nghĩa tại một vị trí chuẩn và tái sử dụng qua import công khai.

## 3. Chất lượng mã nguồn chi tiết

1. **Type hints:** Sử dụng `from __future__ import annotations` và chú thích kiểu đầy đủ cho hàm công khai, dataclass và giá trị trả về.
2. **Hằng số rõ nghĩa:** Hạn chế magic numbers và magic strings lặp lại; gom thành hằng số có tên giải thích đơn vị/giới hạn (ví dụ `HEADER_LIMIT`, `TRAILER_LIMIT`, `MIN_BACKUP_PASSWORD_LEN`).
3. **Xử lý lỗi có chủ đích:** Sử dụng hệ thống phân cấp ngoại lệ từ `YaoError` ([yao/errors.py](file:///home/cyberbount/PY_APP/yao/errors.py)). Không nuốt ngoại lệ âm thầm (`except Exception: pass`); mọi khối `except Exception` bắt buộc ở ranh giới UI/thread phải ghi rõ `# noqa: BLE001 -- <lý do>`.
4. **Thời gian có múi giờ:** Sử dụng `datetime.now(UTC)` hoặc thời gian gắn múi giờ rõ ràng cho dữ liệu log/metadata thay cho timestamp naive khi không phục vụ hiển thị thuần đồng hồ cục bộ.
5. **Docstring & Comment:**
   - API công khai, thuật toán mật mã và các bất biến an toàn (invariant) phải có docstring ngắn gọn, chính xác.
   - Comment chỉ giải thích **lý do / điều kiện không hiển nhiên** (*tại sao*), không lặp lại mô tả từng dòng lệnh.
   - Cấm emoji, văn phong hội thoại hoặc lời quảng bá trong mã nguồn sản phẩm (chỉ giữ ký hiệu UI cần thiết theo thiết kế giao diện khi nằm trong chuỗi hiển thị PySide6).

## 4. Quy chuẩn kiểm soát mọi thay đổi Refactoring

Mọi đề xuất hoặc đợt refactoring bắt buộc xác định rõ 7 điểm:
1. Vấn đề hiện tại (kèm đường dẫn & dòng mã).
2. Thành phần bị ảnh hưởng.
3. Tên hoặc cấu trúc đề xuất.
4. Lý do kỹ thuật.
5. Tác động đến hợp đồng API công khai.
6. Tác động đến CLI, UI, kiểm thử, tài liệu và khả năng tương thích `YAF`/`YAO1`/thư mục cũ.
7. Phương án kiểm chứng độc lập sau thay đổi (tách riêng với bản vá bảo mật).
