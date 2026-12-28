"""Export the beginner-friendly algorithm report to a Word (.docx) file.

Usage:
    python scripts/export_algorithm_report_docx.py
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt, RGBColor

from build_document import add_markdown

ROOT = Path(__file__).resolve().parents[1]
SOURCE_MD = ROOT / "reports" / "giai_thich_thuat_toan.md"
OUTPUT_DOCX = ROOT / "reports" / "Giai_thich_thuat_toan_Yao.docx"


def main() -> None:
    if not SOURCE_MD.is_file():
        raise FileNotFoundError(f"Missing source markdown: {SOURCE_MD}")
    content = SOURCE_MD.read_text(encoding="utf-8")
    if not content.strip():
        raise ValueError(f"Source markdown is empty: {SOURCE_MD}")

    doc = Document()
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Inches(0.7)
    section.left_margin = section.right_margin = Inches(0.75)

    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10.5)
    for name in ("Title", "Heading 1", "Heading 2", "Heading 3"):
        doc.styles[name].font.color.rgb = RGBColor.from_string("70263D")

    doc.add_heading("YAO — BÁO CÁO THUẬT TOÁN", 0)
    doc.add_paragraph(
        "Giải thích toàn bộ thuật toán mật mã & an toàn dữ liệu dành cho người mới",
        style="Subtitle",
    )
    doc.add_paragraph("Phiên bản ứng dụng: Yao 0.2.0 · Ngày lập: 24/12/2026")
    doc.add_paragraph()

    add_markdown(doc, SOURCE_MD)
    doc.save(OUTPUT_DOCX)
    print(f"Created: {OUTPUT_DOCX}")


if __name__ == "__main__":
    main()
