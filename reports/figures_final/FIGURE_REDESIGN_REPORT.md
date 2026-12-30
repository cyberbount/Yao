# Báo Cáo Thiết Kế Lại Bộ Hình Ảnh Kỹ Thuật — Yao v0.2.0 (`YAF v2`)

- **Thư mục bàn giao:** `reports/figures_final/` (tách biệt hoàn toàn; **không** thay thế `artifacts/diagrams/`, `artifacts/screenshots/`, `artifacts/benchmarks/` và **không** chỉnh sửa báo cáo `.docx` hay mã nguồn ứng dụng).
- **Vùng in mục tiêu của báo cáo Word A4:** `21,00 × 29,70 cm`, lề Trái `3,00 cm` / Phải `2,20 cm` / Trên `2,40 cm` / Dưới `2,40 cm` → **bề rộng vùng nội dung = `15,80 cm` (`6,22 in`, `448 pt`)**.
- **Quy chuẩn thẩm mỹ & khả năng đọc:**
  - Phong cách **Technical Academic Diagram**, nền ngoài trắng thuần (`#FFFFFF`), bảng màu nhất quán (Burgundy `#672B3D`, Trắng kem `#F5EDE4`, Nền sáng `#FAF8F5`, Xám đậm `#3C424B`, Xanh rừng `#23533A`, Hổ phách `#7C4D1E`, Xám xanh `#334E68`).
  - Phân biệt công khai / bí mật / hàm băm / AEAD / nhánh từ chối bằng **cả kiểu nét (liền, đứt, viền kép) lẫn nhãn văn bản**, đọc rõ khi in đen trắng.
  - Phông chữ tiếng Việt đầy đủ (`DejaVu Sans` cho nhãn + `JetBrains Mono` cho định danh kỹ thuật/nhị phân); bỏ tiêu đề trang trí bên trong ảnh để dùng đúng chú thích `Hình X.` của Word.
  - Toàn bộ 7 sơ đồ kỹ thuật và 2 biểu đồ được kiểm chứng **0 tràn chữ** bằng `QFontMetricsF`, xuất đồng thời **SVG vector** và **PNG `3078–3120 px` bề rộng (`495–502 DPI` tại `15,80 cm`)**; 5 ảnh chụp ứng dụng được chụp thật ở độ phân giải **HiDPI `2.25×` (`2790 px`, `449 DPI`, PNG lossless)**.

---

## 1. Danh mục 14 hình đã tạo, công cụ, file nguồn và kích thước chèn Word khuyến nghị

> **Khuyến nghị chèn vào Microsoft Word:** Chèn trực tiếp file **`.png`** (hoặc **`.svg`** với Word 2019/365 trở lên) vào đúng vị trí `Hình 1`..`Hình 14`, căn giữa, thiết lập **Width** theo cột khuyến nghị bên dưới (khóa tỷ lệ *Lock aspect ratio*).

| Hình | Tên chuẩn | Công cụ & Nguồn chỉnh sửa (`source/`) | File xuất (`diagrams/`, `screenshots/`, `charts/`) | Kích thước PNG (DPI tại 15,8 cm) | Kích thước chèn Word khuyến nghị (Rộng × Cao) |
|---:|---|---|---|---|---|
| **Hình 1** | `fig_01_security_layers` | Draw.io XML (`.drawio`), Graphviz (`.dot`), `generate_diagrams_01_07.py` + `QSvgRenderer` | `diagrams/fig_01_security_layers.{svg,png}` | `3120 × 3885 px` (`502 DPI`) | **`15,2 cm` × `18,9 cm`** (hoặc `15,8 × 19,7 cm`) |
| **Hình 2** | `fig_02_yaf_crypto_pipeline` | Draw.io XML (`.drawio`), Graphviz (`.dot`), `generate_diagrams_01_07.py` + `QSvgRenderer` | `diagrams/fig_02_yaf_crypto_pipeline.{svg,png}` | `3120 × 4365 px` (`502 DPI`) | **`15,0 cm` × `21,0 cm`** (1 trang đứng A4) |
| **Hình 3** | `fig_03_use_case` | PlantUML (`.puml`), Draw.io XML (`.drawio`), `generate_diagrams_01_07.py` + `QSvgRenderer` | `diagrams/fig_03_use_case.{svg,png}` | `3078 × 2793 px` (`495 DPI`) | **`15,5 cm` × `14,1 cm`** |
| **Hình 4** | `fig_04_security_gates` | Mermaid (`.mmd`), Draw.io XML (`.drawio`), `generate_diagrams_01_07.py` + `QSvgRenderer` | `diagrams/fig_04_security_gates.{svg,png}` | `3120 × 4140 px` (`502 DPI`) | **`15,2 cm` × `20,2 cm`** (1 trang đứng A4) |
| **Hình 5** | `fig_05_restore_sequence` | PlantUML (`.puml`), Draw.io XML (`.drawio`), `generate_diagrams_01_07.py` + `QSvgRenderer` | `diagrams/fig_05_restore_sequence.{svg,png}` | `3120 × 4230 px` (`502 DPI`) | **`15,2 cm` × `20,6 cm`** (1 trang đứng A4) |
| **Hình 6** | `fig_06_system_architecture` | Graphviz (`.dot`), Draw.io XML (`.drawio`), `generate_diagrams_01_07.py` + `QSvgRenderer` | `diagrams/fig_06_system_architecture.{svg,png}` | `3120 × 3690 px` (`502 DPI`) | **`15,5 cm` × `18,3 cm`** |
| **Hình 7** | `fig_07_database_erd` | PlantUML (`.puml`), Draw.io XML (`.drawio`), `generate_diagrams_01_07.py` + `QSvgRenderer` | `diagrams/fig_07_database_erd.{svg,png}` | `3120 × 3645 px` (`502 DPI`) | **`15,5 cm` × `18,1 cm`** |
| **Hình 8** | `fig_08_dashboard` | Chụp thật PySide6 `MainWindow` (`QT_SCALE_FACTOR=2.25`, `capture_screenshots_08_12.py`) | `screenshots/fig_08_dashboard.png` | `2790 × 2070 px` (`449 DPI`) | **`15,8 cm` × `11,7 cm`** |
| **Hình 9** | `fig_09_backup` | Chụp thật PySide6 `MainWindow` (`QT_SCALE_FACTOR=2.25`, `capture_screenshots_08_12.py`) | `screenshots/fig_09_backup.png` | `2790 × 2160 px` (`449 DPI`) | **`15,8 cm` × `12,2 cm`** |
| **Hình 10** | `fig_10_restore` | Chụp thật PySide6 `MainWindow` (`QT_SCALE_FACTOR=2.25`, `capture_screenshots_08_12.py`) | `screenshots/fig_10_restore.png` | `2790 × 2025 px` (`449 DPI`) | **`15,8 cm` × `11,5 cm`** |
| **Hình 11** | `fig_11_history` | Chụp thật PySide6 `MainWindow` (`QT_SCALE_FACTOR=2.25`, `capture_screenshots_08_12.py`) | `screenshots/fig_11_history.png` | `2790 × 1935 px` (`449 DPI`) | **`15,8 cm` × `11,0 cm`** |
| **Hình 12** | `fig_12_settings` | Chụp thật PySide6 `MainWindow` (`QT_SCALE_FACTOR=2.25`, `capture_screenshots_08_12.py`) | `screenshots/fig_12_settings.png` | `2790 × 2205 px` (`449 DPI`) | **`15,8 cm` × `12,5 cm`** |
| **Hình 13** | `fig_13_size_benchmark` | Vector SVG + `QSvgRenderer` từ JSON gốc (`generate_charts_13_14.py`) | `charts/fig_13_size_benchmark.{svg,png}` | `3120 × 3630 px` (`502 DPI`) | **`15,5 cm` × `18,0 cm`** |
| **Hình 14** | `fig_14_workload_benchmark` | Vector SVG + `QSvgRenderer` từ JSON gốc (`generate_charts_13_14.py`) | `charts/fig_14_workload_benchmark.{svg,png}` | `3120 × 3540 px` (`502 DPI`) | **`15,5 cm` × `17,6 cm`** |

---

## 2. Nguồn mã nguồn và dữ liệu dùng để đối chiếu

- **Hình 1:** Báo cáo DOCX v2 Mục `1.2` (`P[90]`), `yao/auth.py`, `yao/permissions.py`, `yao/path_safety.py`, `yao/crypto.py`, `yao/archive.py`, `yao/staging.py`, `yao/state.py`.
- **Hình 2:** `docs/YAF_FORMAT_SPEC.md`, `yao/crypto.py`, `yao/archive.py` (exact magic `b"YAO2"`, `HEADER_LIMIT=128 KiB`, `Argon2id t=3/m=64 MiB/p=2`, `HKDF-SHA256` với `YAO2-RECORD-AEAD` / `YAO2-TRAILER-AEAD`, `Nonce Y2RC/Y2TR`, `AAD 45B`, `INNER_RECORD 19B`, `stream_sha256`, `Trailer 'T'`, `EOF 0B`).
- **Hình 3:** Báo cáo DOCX v2 Mục `2.4–2.6` (`Bảng 12–14`), `ui/pages.py`, `yao/cli.py`.
- **Hình 4 & Hình 5:** Thứ tự thực thi thực tế sau bản vá **`F-IND-001`** trong `yao/archive.py` (`restore_backup`, `_decode_yaf_to_staging`), `yao/folder_backup.py` (`restore_folder_backup`), `yao/path_safety.py` (`validate_destination_root_no_symlinks`, `validate_destination_paths`), `yao/staging.py` (`_preflight_merge`, `_merge_staging`, `_perform_rollback`), và `reports/YAO_FINAL_BASELINE_CLOSURE.md`.
- **Hình 6:** `AGENTS.md`, toàn bộ danh sách module trong `yao/` (14 module), `ui/` (8 module), `app.py`, `packaging/cli_entry.py`, `docs/YAF_FORMAT_SPEC.md`, `docs/reference_yaf_reader.py`.
- **Hình 7:** Khai báo `CREATE TABLE` và `CREATE INDEX` thực tế tại `yao/state.py:19–78` (đúng 5 bảng, 43 cột, 0 `FOREIGN KEY` vật lý).
- **Hình 8–12:** Ứng dụng PySide6 `MainWindow` hiện hành (`ui/main_window.py`, `ui/pages.py`, `ui/theme.py`, `ui/branding.py`), chạy với dữ liệu thử nghiệm tạm hoàn toàn độc lập.
- **Hình 13–14:** Đọc trực tiếp từ `artifacts/benchmarks/benchmark_mixed_sizes.json` và `artifacts/benchmarks/benchmark_profiles.json` (không sửa hay đo lại số liệu).

---

## 3. Những điểm cải thiện quan trọng so với bộ hình cũ

1. **Chuyển từ bố cục ngang bị thu nhỏ chữ (3–4 pt trong Word) sang bố cục đứng khổ A4 (`~10–11 pt` trong Word, `495–502 DPI`):** Toàn bộ `fig_01`, `fig_02`, `fig_04`, `fig_05`, `fig_06`, `fig_07`, `fig_13`, `fig_14` chuyển sang bố cục dọc / hai vùng xếp chồng, bỏ tiêu đề trang trí lặp lại caption Word, tăng kích thước chữ thực tế lên gấp ~3 lần.
2. **Hình 1 (`fig_01_security_layers`):** Khắc phục sai lệch ở hình cũ (hình cũ xếp OAuth làm lớp 2 bắt buộc nối tiếp trước mã hóa archive); hình mới khớp đúng 6 lớp trong Mục `1.2`, tách riêng **Vùng A (Phiên & Thiết bị Desktop)** với **Google OIDC là nhánh tùy chọn nét đứt**, đặt ranh giới tách biệt khóa rõ ràng trước **Vùng B (4 lớp cốt lõi Đề tài 2 dùng chung GUI & CLI)**, bổ sung bản vá `F-IND-001` tại Lớp 3.
3. **Hình 2 (`fig_02_yaf_crypto_pipeline`):** Tách hai vùng xếp chồng (Luồng mật mã ở trên + Bố cục nhị phân `.yaf` ở dưới), phân định trực quan 4 loại thực thể (`[RÕ] Công khai`, `[BÍ MẬT] Mật khẩu/Khóa`, `[BĂM] SHA-256 (Không mã hóa)`, `[AEAD] Bản mã + Tag`), dùng đúng magic `b"YAO2"` (không ghi `YAF2`), chỉ rõ `salt`/`nonce` là công khai không phải khóa bí mật.
4. **Hình 3 (`fig_03_use_case`):** Áp dụng đúng ký pháp UML 2.5 (tách tác nhân `Người dùng Desktop` và `Người dùng CLI`, các oval nghiệp vụ ngắn gọn không nhồi chi tiết thuật toán mật mã, chỉ giữ đúng 2 quan hệ thực tế `«extend»` cho Google OIDC và `«include»` từ Khôi phục sang Kiểm tra toàn vẹn, loại bỏ hoàn toàn đường nối đè chữ).
5. **Hình 4 & Hình 5 (`fig_04_security_gates`, `fig_05_restore_sequence`):** Cập nhật đúng thứ tự thực thi sau **`F-IND-001`** (`validate_destination_root_no_symlinks(target)` kiểm tra đích và mọi thư mục cha/tổ tiên *trước* khi tạo `.yao-restore-*` và kiểm tra lại tại `_preflight_merge()`), tách nhánh lỗi Fail-Closed, dùng đúng khung kết hợp UML (`loop`, `alt`, `opt`) và bổ sung chú thích trung thực về giới hạn **TOCTOU user-space** và **best-effort rollback**.
6. **Hình 6 (`fig_06_system_architecture`):** Biểu diễn chuẩn hướng phụ thuộc (`GUI`/`CLI` → `yao/` → `FS`/`SQLite`), tách cột độc lập nét đứt cho `Reference Reader` (`0 import yao/ hoặc ui/`), ghi rõ tệp `.yaf` **không phụ thuộc `state.sqlite3`** để giải mã, loại bỏ toàn bộ mũi tên cắt ngang khối hộp.
7. **Hình 7 (`fig_07_database_erd`):** Rà soát từng cột từ `yao/state.py:19–78` (đủ 12 cột `users`, 6 cột `device_permissions`, 4 cột `login_attempts`, 19 cột `history`, 2 cột `settings`), khẳng định **0 `FOREIGN KEY` vật lý** và tách biệt rõ đường nét đứt tham chiếu logic theo `username`.
8. **Hình 8–12 (`screenshots/`):** Tăng độ phân giải từ `1260 px` lên **`2790 px` (`2.25×` HiDPI thật, `449 DPI`)**, khắc phục hai thiếu sót lớn của ảnh cũ: **`fig_09_backup.png`** nay hiển thị trọn vẹn mục `02 / Nơi lưu và mật khẩu` (`.yaf`, thanh đo độ mạnh `100/100`, ô mật khẩu ẩn chấm tròn, nút tạo `.yaf`), **`fig_12_settings.png`** hiển thị trọn vẹn cả 3 thẻ không bị cắt; toàn bộ ảnh chỉ dùng danh tính thử nghiệm (`evaluator`, `Yao-Eval-Host`, `EVAL0001DEMO`, `/tmp/yao-ui-demo-...`), không lộ tên máy/tên user cá nhân hay mật khẩu/token.
9. **Hình 13–14 (`charts/`):** Nâng cấp từ PNG 1520/1280 px sang **SVG vector + PNG `3120 px` (`502 DPI`)**: Hình 13 bổ sung **biểu đồ Thông lượng (`MiB/s`) + Peak Python Heap (`tracemalloc`)** kèm **thanh sai số ± 1 SD** trên thời gian xử lý; Hình 14 bổ sung **Panel B phân rã 3 công đoạn khôi phục (`KDF`, `Giải mã + Staging`, `Merge`)** làm nổi bật trực quan chi phí `Merge = 0,566s (61,4%)` ở `many_small`; ghi rõ chú thích phân biệt `Peak Py Heap (tracemalloc)` với tổng RSS tiến trình và môi trường đo `Linux WSL2/ext4` (`repeats=3`, trước bản vá `F-IND-001`, không đại diện Windows NTFS).

---

## 4. Các giới hạn ghi nhận trung thực

1. **Công cụ render cài sẵn trên môi trường:** Môi trường cục bộ không cài đặt sẵn các binary CLI `dot` (Graphviz), `plantuml`/`java`, `mmdc` hoặc thư viện Python `matplotlib`. Để tuân thủ nguyên tắc không cài thêm gói làm thay đổi môi trường, toàn bộ file nguồn chuẩn (`.drawio`, `.dot`, `.puml`, `.mmd`) được sinh đầy đủ trong `reports/figures_final/source/` song song với bộ dựng SVG 1.1 thuần (`generate_diagrams_01_07.py`, `generate_charts_13_14.py`) và raster hóa vector bằng `PySide6.QtSvg.QSvgRenderer` ở `495–502 DPI`. File `.drawio` mở chỉnh sửa kéo-thả trực tiếp trong `app.diagrams.net` / VS Code Draw.io; các file `.puml`/`.dot`/`.mmd` biên dịch được ngay trên PlantUML/Graphviz/Mermaid khi cần.
2. **Môi trường chụp ảnh UI (`Hình 8–12`):** Ảnh được chụp trên nền tảng `QT_QPA_PLATFORM=offscreen` với `QT_SCALE_FACTOR=2.25` (Linux WSL2), nên danh sách ổ đĩa hiển thị phân vùng `/`, `/mnt/c..f` đặc trưng của WSL2 và đường dẫn mẫu `/tmp/yao-ui-demo-...` thay vì ổ `C:\` của Windows native; đây là ảnh chụp ứng dụng thật 100%, không dùng AI tạo ảnh hay phóng đại giả lập.
3. **Báo cáo DOCX:** Theo đúng ràng buộc, cả bản gốc (`reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2.docx`) lẫn bản v2 (`reports/dtc245220047_Vu_Ngoc_Thien_de_tai_2_v2.docx`) đều không bị chỉnh sửa trong đợt này; người dùng sẽ tự thay thế các hình từ `reports/figures_final/` vào Word và cập nhật lại Mục lục / Danh mục hình nếu phân trang thay đổi.
