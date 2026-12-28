# 06. Báo cáo kiểm thử & Đánh giá hiệu năng

## 1. Tổng hợp kết quả kiểm thử tự động & phân tích tĩnh

| Hạng mục kiểm tra | Công cụ / Lệnh | Kết quả thực đo | Trạng thái |
|---|---|---|---|
| **Bộ kiểm thử tự động (`unittest`)** | `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v` | **76/76 ca đạt** (`0` failures, `0` errors) | **Đạt 100%** |
| **Kiểm tra chuẩn mật mã quốc tế** | `ArchiveTests` (`NIST SP 800-38D TC15/TC16`, `RFC 9106 §5.3`) | Khớp từng byte và đối chiếu chéo `cryptography` vs `argon2-cffi` | **Đạt** |
| **Kiểm tra chất lượng mã (`ruff`)** | `ruff check --select E4,E7,E9,F,I,UP,BLE --target-version py312` | `0` cảnh báo trên toàn bộ `yao/`, `ui/`, `app.py`, `benchmark.py` | **Đạt** |
| **Kiểm tra an toàn tĩnh (`bandit`)** | `bandit -r yao ui app.py benchmark.py` (lượt `local-validation-20261223T232154Z` & kiểm tra tiếp theo) | `0` lỗ hổng bảo mật (`SEVERITY.HIGH/MEDIUM/LOW = 0`) | **Đạt** |

## 2. Kết quả Benchmark hiệu năng theo 4 mức dung lượng (`1, 10, 50, 100 MiB`)

Thử nghiệm trên môi trường **Linux WSL2 (`x86_64`, Python 3.12.3, 12 CPU logic)** với tập dữ liệu hỗn hợp (50% nhị phân + 50% văn bản có cấu trúc `records.csv`), sử dụng **Argon2id** (`t=3, m=65536 KiB, p=2`) và **AES-256-GCM** (`chunk=1 MiB`). Nguồn dữ liệu thô lưu tại `reports/benchmark_results.json`.

### Bảng 6.1. Tổng hợp thời gian và thông lượng

| Mức dung lượng | Tổng Sao lưu (s) | Tổng Khôi phục (s) | Thông lượng Sao lưu (MiB/s) | Thông lượng Khôi phục (MiB/s) | Kiểm chứng SHA/Byte |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **1 MiB** | `0,1125` | `0,1008` | `8,89` | `9,92` | `100% Khớp` |
| **10 MiB** | `0,1199` | `0,1140` | `83,43` | `87,75` | `100% Khớp` |
| **50 MiB** | `0,1929` | `0,1886` | `259,25` | `265,09` | `100% Khớp` |
| **100 MiB** | `0,3002` | `0,3150` | `333,08` | `317,42` | `100% Khớp` |

### Bảng 6.2. Phân rã thời gian từng công đoạn (đơn vị: giây)

| Mức dung lượng | KDF Lưu (Argon2id) | AES-GCM + Ghi tệp (Lưu) | KDF Hồi (Argon2id) | Giải mã + Staging | Merge ra đích |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **1 MiB** | `0,1032` | `0,0066` | `0,0974` | `0,0016` | `0,0009` |
| **10 MiB** | `0,0947` | `0,0225` | `0,0910` | `0,0144` | `0,0071` |
| **50 MiB** | `0,0944` | `0,0963` | `0,0962` | `0,0550` | `0,0351` |
| **100 MiB** | `0,1073` | `0,1905` | `0,0980` | `0,1264` | `0,0861` |

![Biểu đồ hiệu năng sao lưu và khôi phục 4 mức dung lượng](minh_chung/benchmark_chart.png)

## 3. Phân tích & Nhận xét kỹ thuật

1. **Chi phí KDF Argon2id ổn định (~0,091–0,107 giây):** Không phụ thuộc dung lượng tệp, đủ nhanh để không gây khó chịu cho người dùng hợp lệ nhưng tiêu tốn 64 MiB RAM mỗi lần thử, cản trở mạnh tấn công dò mật khẩu bằng GPU/ASIC.
2. **Thông lượng AES-256-GCM đạt > 315 MiB/s ở mức 100 MiB:** Ở mức 1 MiB, thời gian bị chi phối chủ yếu bởi bước Argon2id (~92% tổng thời gian); từ 50–100 MiB, tốc độ mã hóa tăng vọt lên **333,08 MiB/s (sao lưu)** và **317,42 MiB/s (khôi phục)** nhờ xử lý streaming và tập lệnh phần cứng AES-NI.
3. **Chi phí Staging an toàn rất nhỏ:** Ở mức 100 MiB, bước `_merge_staging` kiểm tra xung đột/symlink và chuyển tệp chỉ tốn `0,0861` giây nhưng loại bỏ hoàn toàn rủi ro hỏng dữ liệu đích khi có lỗi.
