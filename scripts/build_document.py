"""Generate the Word handoff from the local Markdown documentation."""

import re
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1] / "document"


def text(line):
    return re.sub(r"[`*]", "", re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", line))


def add_markdown(doc, path):
    lines = path.read_text(encoding="utf-8").splitlines()
    index = 0
    code = False
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if line.startswith("```"):
            code = not code
        elif code:
            paragraph = doc.add_paragraph()
            run = paragraph.add_run(line)
            run.font.name = "Consolas"
            run.font.size = Pt(8.5)
        elif stripped == "---":
            index += 1
            continue
        elif image_match := re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", stripped):
            caption, rel_path = image_match.groups()
            img_path = (path.parent / rel_path).resolve()
            if img_path.is_file():
                doc.add_picture(str(img_path), width=Inches(6.2))
                if caption:
                    cap_p = doc.add_paragraph(caption)
                    if cap_p.runs:
                        cap_p.runs[0].italic = True
        elif line.startswith("|"):
            rows = []
            while index < len(lines) and lines[index].startswith("|"):
                cells = [text(c.strip()) for c in lines[index].strip("|").split("|")]
                if not all(re.fullmatch(r"[:\- ]+", c) for c in cells):
                    rows.append(cells)
                index += 1
            if rows:
                table = doc.add_table(rows=0, cols=max(map(len, rows)))
                table.style = "Light Shading Accent 1"
                for row in rows:
                    cells = table.add_row().cells
                    for cell, value in zip(cells, row):
                        cell.text = value
                doc.add_paragraph()
            continue
        elif line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            doc.add_heading(text(line[level:].strip()), level=min(level, 3))
        elif re.match(r"^\s*[-*] ", line):
            content = re.sub(r"^\s*[-*] ", "", line)
            doc.add_paragraph(text(content), style="List Bullet")
        elif re.match(r"^\s*\d+\. ", line):
            content = re.sub(r"^\s*\d+\. ", "", line)
            doc.add_paragraph(text(content), style="List Number")
        elif stripped:
            doc.add_paragraph(text(stripped))
        index += 1


def main():
    doc = Document()
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Inches(0.7)
    section.left_margin = section.right_margin = Inches(0.75)
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10)
    for name in ("Title", "Heading 1", "Heading 2", "Heading 3"):
        doc.styles[name].font.color.rgb = RGBColor.from_string("70263D")
    doc.add_heading("YAO", 0)
    doc.add_paragraph(
        "HỒ SƠ DỰ ÁN SAO LƯU VÀ KHÔI PHỤC DỮ LIỆU CÓ MÃ HÓA", style="Subtitle"
    )
    doc.add_paragraph("Phiên bản 0.2.0 · 27/12/2026")
    doc.add_paragraph(
        "Đề tài 2; tương ứng đề tài 17 trong bản đề tài 16–25. CLO4 (chính), CLO7 (bổ trợ)."
    )
    doc.add_paragraph(
        "Thông tin nhóm/lớp/giảng viên: chưa được cung cấp. Điền thông tin đăng ký thực tế trước khi nộp."
    )
    doc.add_paragraph("Chưa đóng gói .exe; bước này chờ người dùng duyệt.")
    doc.add_heading("Mục lục tài liệu", 1)
    sources = sorted(ROOT.glob("[0-9][0-9]_*.md"))
    for source in sources:
        doc.add_paragraph(source.read_text(encoding="utf-8").splitlines()[0].lstrip("# "))
    for source in sources:
        doc.add_page_break()
        add_markdown(doc, source)
    doc.add_page_break()
    doc.add_heading("Phụ lục — Ảnh giao diện thực tế", 1)
    doc.add_paragraph(
        "Ảnh chụp ứng dụng Yao v0.2.0 từ phiên chạy thử nghiệm kiểm chứng trên môi trường Linux WSL2."
    )
    for name, title in (
        ("tong-quan", "Trang Tổng quan"),
        ("sao-luu", "Trang Sao lưu (kèm thước đo độ mạnh mật khẩu)"),
        ("khoi-phuc", "Trang Khôi phục"),
        ("lich-su", "Trang Lịch sử & Xuất CSV"),
        ("cai-dat", "Trang Cài đặt"),
        ("hieu-nang", "Hộp thoại Thống kê hiệu năng (1–100 MiB)"),
    ):
        path = ROOT / "minh_chung" / f"{name}.png"
        if path.exists():
            doc.add_heading(title, 2)
            doc.add_picture(str(path), width=Inches(6.4))
    output = ROOT / "Yao_Ho_so_du_an.docx"
    doc.save(output)
    print(output)


if __name__ == "__main__":
    main()
