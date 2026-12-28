"""Generate the formal academic DOCX report for Yao v0.2.0 modeled on course style."""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path("/home/cyberbount/PY_APP")
IMG_DIR = ROOT / "document" / "minh_chung"
OUT_PATH = ROOT / "reports" / "Bao_cao_Yao.docx"
PAGE_MAP_PATH = ROOT / "reports" / ".bao_cao_page_map.json"

FONT_MAIN = "Times New Roman"
FONT_MONO = "DejaVu Sans Mono"
COLOR_TEXT = RGBColor(0x11, 0x18, 0x27)
COLOR_MUTED = RGBColor(0x4B, 0x55, 0x63)
COLOR_BURGUNDY = RGBColor(0x70, 0x26, 0x3D)

FOOTNOTE_RELTYPE = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes"
)
FOOTNOTE_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"
)


def _set_cell_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def _set_cell_margins(cell, top=75, bottom=75, left=110, right=110) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for edge, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_table_borders(table, color: str = "C4C9D0", sz: int = 4) -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _prevent_row_split(row, is_header: bool = False) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))
    if is_header:
        tr_pr.append(OxmlElement("w:tblHeader"))


def _add_page_number_field(paragraph, *, font_size: float = 11.0, italic: bool = False) -> None:
    run_begin = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    run_begin._r.append(fld_begin)

    run_instr = paragraph.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    run_instr._r.append(instr)

    run_sep = paragraph.add_run()
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    run_sep._r.append(fld_sep)

    run_val = paragraph.add_run("1")
    run_val.font.name = FONT_MAIN
    run_val.font.size = Pt(font_size)
    run_val.font.italic = italic
    run_val.font.color.rgb = COLOR_TEXT

    run_end = paragraph.add_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run_end._r.append(fld_end)


def _set_section_page_numbering(section, fmt: str = "decimal", start: int | None = None) -> None:
    sect_pr = section._sectPr
    for old in sect_pr.findall(qn("w:pgNumType")):
        sect_pr.remove(old)
    pg_num = OxmlElement("w:pgNumType")
    pg_num.set(qn("w:fmt"), fmt)
    if start is not None:
        pg_num.set(qn("w:start"), str(start))
    sect_pr.append(pg_num)


def _add_paragraph_bottom_border(paragraph, color: str = "D1D5DB") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="4" w:space="4" w:color="{color}"/>'
        "</w:pBdr>"
    )
    p_pr.append(p_bdr)


class ReportBuilder:
    def __init__(self, page_map: dict[str, str] | None = None) -> None:
        self.doc = Document()
        self.page_map = page_map or {}
        self.footnotes: list[str] = []
        self.toc_entries: list[tuple[int, str, str]] = []
        self.table_entries: list[tuple[str, str]] = []
        self.figure_entries: list[tuple[str, str]] = []
        self.table_idx = 0
        self.figure_idx = 0
        self._configure_base_styles()

    def _configure_base_styles(self) -> None:
        sec = self.doc.sections[0]
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.4)
        sec.bottom_margin = Cm(2.4)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(2.2)

        normal = self.doc.styles["Normal"]
        normal.font.name = FONT_MAIN
        normal.font.size = Pt(13)
        normal.font.color.rgb = COLOR_TEXT
        normal.paragraph_format.line_spacing = 1.35
        normal.paragraph_format.space_after = Pt(6)
        rpr = normal.element.get_or_add_rPr()
        rfonts = rpr.get_or_add_rFonts()
        rfonts.set(qn("w:ascii"), FONT_MAIN)
        rfonts.set(qn("w:hAnsi"), FONT_MAIN)
        rfonts.set(qn("w:cs"), FONT_MAIN)

    def _page_lookup(self, key: str, fallback: str = "") -> str:
        return self.page_map.get(key, fallback)

    def _style_run(
        self,
        run,
        *,
        size: float = 13.0,
        bold: bool = False,
        italic: bool = False,
        color: RGBColor = COLOR_TEXT,
        mono: bool = False,
    ) -> None:
        name = FONT_MONO if mono else FONT_MAIN
        run.font.name = name
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
        rpr = run._r.get_or_add_rPr()
        rf = rpr.get_or_add_rFonts()
        rf.set(qn("w:ascii"), name)
        rf.set(qn("w:hAnsi"), name)

    def add_rich_paragraph(
        self,
        segments: list[tuple[str, dict]] | str,
        *,
        align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_before: float = 0,
        space_after: float = 6,
        line_spacing: float = 1.35,
        first_line_cm: float = 0.0,
        footnote_text: str | None = None,
        keep_with_next: bool = False,
    ):
        p = self.doc.add_paragraph()
        p.alignment = align
        pf = p.paragraph_format
        pf.space_before = Pt(space_before)
        pf.space_after = Pt(space_after)
        pf.line_spacing = line_spacing
        pf.keep_with_next = keep_with_next
        if first_line_cm:
            pf.first_line_indent = Cm(first_line_cm)

        if isinstance(segments, str):
            segments = [(segments, {})]
        for text, opts in segments:
            r = p.add_run(text)
            self._style_run(
                r,
                size=opts.get("size", 13.0),
                bold=opts.get("bold", False),
                italic=opts.get("italic", False),
                color=opts.get("color", COLOR_TEXT),
                mono=opts.get("mono", False),
            )
        if footnote_text:
            self._append_footnote(p, footnote_text)
        return p

    def _append_footnote(self, paragraph, text: str) -> None:
        self.footnotes.append(text)
        fid = len(self.footnotes)
        run = paragraph.add_run()
        rpr = run._r.get_or_add_rPr()
        vert = OxmlElement("w:vertAlign")
        vert.set(qn("w:val"), "superscript")
        rpr.append(vert)
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), "20")
        rpr.append(sz)
        ref = OxmlElement("w:footnoteReference")
        ref.set(qn("w:id"), str(fid))
        run._r.append(ref)

    def finalize_footnotes(self) -> None:
        if not self.footnotes:
            return
        ns = nsdecls("w")
        parts_xml = [
            f'<w:footnotes {ns}>',
            '<w:footnote w:type="separator" w:id="-1">'
            "<w:p><w:pPr><w:spacing w:after=\"0\" w:line=\"240\" w:lineRule=\"auto\"/></w:pPr>"
            "<w:r><w:separator/></w:r></w:p></w:footnote>",
            '<w:footnote w:type="continuationSeparator" w:id="0">'
            "<w:p><w:pPr><w:spacing w:after=\"0\" w:line=\"240\" w:lineRule=\"auto\"/></w:pPr>"
            "<w:r><w:continuationSeparator/></w:r></w:p></w:footnote>",
        ]
        for idx, text in enumerate(self.footnotes, start=1):
            escaped = (
                text.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            parts_xml.append(
                f'<w:footnote w:id="{idx}">'
                "<w:p><w:pPr><w:spacing w:after=\"40\" w:line=\"260\" w:lineRule=\"auto\"/></w:pPr>"
                f'<w:r><w:rPr><w:rFonts w:ascii="{FONT_MAIN}" w:hAnsi="{FONT_MAIN}"/><w:vertAlign w:val="superscript"/><w:sz w:val="18"/></w:rPr><w:footnoteRef/></w:r>'
                f'<w:r><w:rPr><w:rFonts w:ascii="{FONT_MAIN}" w:hAnsi="{FONT_MAIN}"/><w:sz w:val="20"/></w:rPr><w:t xml:space="preserve"> {escaped}</w:t></w:r>'
                "</w:p></w:footnote>"
            )
        parts_xml.append("</w:footnotes>")
        xml_bytes = "\n".join(parts_xml).encode("utf-8")
        part = Part(
            PackURI("/word/footnotes.xml"),
            FOOTNOTE_CONTENT_TYPE,
            xml_bytes,
            self.doc.part.package,
        )
        self.doc.part.relate_to(part, FOOTNOTE_RELTYPE)

    def add_bullet(self, text: str, *, lead_bold: str = "") -> None:
        segs = [("•  ", {"bold": True})]
        if lead_bold:
            segs.append((lead_bold, {"bold": True}))
        segs.append((text, {}))
        self.add_rich_paragraph(segs, space_after=4, first_line_cm=0.35)

    def add_chapter(self, title: str, *, page_break: bool = True) -> None:
        p = self.doc.add_paragraph(style="Heading 1")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.page_break_before = page_break
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(10)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        self._style_run(r, size=15.5, bold=True, color=COLOR_BURGUNDY)
        self.toc_entries.append((1, title, self._page_lookup(title)))

    def add_front_heading(self, title: str, *, page_break: bool = True) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.page_break_before = page_break
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(12)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        self._style_run(r, size=15.0, bold=True, color=COLOR_TEXT)
        if title not in ("MỤC LỤC",):
            self.toc_entries.append((1, title, self._page_lookup(title)))

    def add_h2(self, title: str) -> None:
        p = self.doc.add_paragraph(style="Heading 2")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        self._style_run(r, size=13.5, bold=True, color=COLOR_TEXT)
        self.toc_entries.append((2, title, self._page_lookup(title)))

    def add_h3(self, title: str) -> None:
        p = self.doc.add_paragraph(style="Heading 3")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        self._style_run(r, size=13.0, bold=True, italic=True, color=COLOR_TEXT)

    def add_table(
        self,
        title: str,
        headers: list[str],
        rows: list[list[str]],
        col_widths_cm: list[float],
        *,
        record_in_list: bool = True,
        font_size: float = 11.0,
    ) -> None:
        self.table_idx += 1
        caption = f"Bảng {self.table_idx}. {title}"
        if record_in_list:
            self.table_entries.append((caption, self._page_lookup(caption)))
        p_cap = self.doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(8)
        p_cap.paragraph_format.space_after = Pt(4)
        p_cap.paragraph_format.keep_with_next = True
        r_lbl = p_cap.add_run(f"Bảng {self.table_idx}. ")
        self._style_run(r_lbl, size=12.0, bold=True)
        r_txt = p_cap.add_run(title)
        self._style_run(r_txt, size=12.0, italic=True)

        tbl = self.doc.add_table(rows=1 + len(rows), cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        _set_table_borders(tbl)

        hdr_row = tbl.rows[0]
        _prevent_row_split(hdr_row, is_header=True)
        for idx, h_text in enumerate(headers):
            cell = hdr_row.cells[idx]
            cell.width = Cm(col_widths_cm[idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_shading(cell, "EFE7EA")
            _set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(h_text)
            self._style_run(r, size=font_size, bold=True, color=COLOR_BURGUNDY)

        for r_idx, row_vals in enumerate(rows):
            row = tbl.rows[r_idx + 1]
            _prevent_row_split(row, is_header=False)
            for c_idx, val in enumerate(row_vals):
                cell = row.cells[c_idx]
                cell.width = Cm(col_widths_cm[c_idx])
                cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                if r_idx % 2 == 1:
                    _set_cell_shading(cell, "FAF8F9")
                _set_cell_margins(cell, top=65, bottom=65, left=100, right=100)
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.15
                is_first = c_idx == 0
                r = p.add_run(str(val))
                self._style_run(r, size=font_size, bold=is_first)

        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(4)

    def add_figure(self, filename: str, caption: str, *, width_cm: float = 14.6) -> None:
        img_path = IMG_DIR / filename
        if not img_path.exists():
            raise FileNotFoundError(f"Missing image asset: {img_path}")
        self.figure_idx += 1
        full_caption = f"Hình {self.figure_idx}. {caption}"
        self.figure_entries.append((full_caption, self._page_lookup(full_caption)))

        p_img = self.doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(8)
        p_img.paragraph_format.space_after = Pt(4)
        p_img.paragraph_format.keep_with_next = True
        p_img.add_run().add_picture(str(img_path), width=Cm(width_cm))

        p_cap = self.doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(8)
        r1 = p_cap.add_run(f"Hình {self.figure_idx}. ")
        self._style_run(r1, size=12.0, bold=True)
        r2 = p_cap.add_run(caption)
        self._style_run(r2, size=12.0, italic=True)

    def add_dot_leader_line(self, label: str, page_str: str, *, indent_cm: float = 0.0, bold: bool = False) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.25
        if indent_cm:
            p.paragraph_format.left_indent = Cm(indent_cm)
        p.paragraph_format.tab_stops.add_tab_stop(
            Cm(15.6), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
        )
        r1 = p.add_run(label)
        self._style_run(r1, size=12.5, bold=bold)
        r_tab = p.add_run("\t")
        self._style_run(r_tab, size=12.5)
        r2 = p.add_run(page_str if page_str else "...")
        self._style_run(r2, size=12.5, bold=bold)

    def build_cover(self) -> None:
        sec = self.doc.sections[0]
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.4)
        sec.bottom_margin = Cm(2.4)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(2.2)
        sec.different_first_page_header_footer = False
        sec.header.is_linked_to_previous = False
        sec.footer.is_linked_to_previous = False
        sec.header.paragraphs[0].text = ""
        sec.footer.paragraphs[0].text = ""

        for text, sz, bold, space in (
            ("TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN", 14, True, 2),
            ("VÀ TRUYỀN THÔNG", 14, True, 4),
            ("KHOA CÔNG NGHỆ THÔNG TIN", 14, True, 46),
            ("BÁO CÁO BÀI TẬP LỚN", 20, True, 16),
            ("HỌC PHẦN MẬT MÃ HỌC", 15, True, 2),
            ("VÀ CHỨNG THỰC ĐIỆN TỬ", 15, True, 36),
            ("ĐỀ TÀI 2", 15, True, 10),
            ("XÂY DỰNG CÔNG CỤ SAO LƯU VÀ KHÔI PHỤC", 15.5, True, 2),
            ("DỮ LIỆU CÓ MÃ HÓA (YAO)", 15.5, True, 54),
        ):
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(space)
            r = p.add_run(text)
            self._style_run(
                r,
                size=sz,
                bold=bold,
                color=COLOR_BURGUNDY if "BÁO CÁO" in text else COLOR_TEXT,
            )

        for field in (
            "Giảng viên hướng dẫn: ................................................",
            "Sinh viên thực hiện: .....................................................",
            "Lớp: ..............................................................................",
            "Mã sinh viên: ................................................................",
        ):
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.left_indent = Cm(2.8)
            p.paragraph_format.space_after = Pt(6)
            r = p.add_run(field)
            self._style_run(r, size=13.0)

        p_loc = self.doc.add_paragraph()
        p_loc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_loc.paragraph_format.space_before = Pt(36)
        p_loc.paragraph_format.space_after = Pt(0)
        r_loc = p_loc.add_run("Thái Nguyên, năm 2026")
        self._style_run(r_loc, size=13.0, bold=True)

    def start_front_matter_section(self) -> None:
        sec = self.doc.add_section(WD_SECTION_START.NEW_PAGE)
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.4)
        sec.bottom_margin = Cm(2.4)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(2.2)
        sec.header.is_linked_to_previous = False
        sec.footer.is_linked_to_previous = False
        sec.different_first_page_header_footer = False
        sec.header.paragraphs[0].text = ""
        _set_section_page_numbering(sec, fmt="lowerRoman", start=1)
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _add_page_number_field(fp, font_size=11.0)

    def start_body_section(self) -> None:
        sec = self.doc.add_section(WD_SECTION_START.NEW_PAGE)
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.4)
        sec.bottom_margin = Cm(2.4)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(2.2)
        sec.header.is_linked_to_previous = False
        sec.footer.is_linked_to_previous = False
        sec.different_first_page_header_footer = False
        _set_section_page_numbering(sec, fmt="decimal", start=1)

        hp = sec.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hp.paragraph_format.space_after = Pt(4)
        _add_paragraph_bottom_border(hp, "D5D9E0")
        rh = hp.add_run("ĐỀ TÀI 2 – CÔNG CỤ SAO LƯU VÀ KHÔI PHỤC DỮ LIỆU CÓ MÃ HÓA (YAO)")
        self._style_run(rh, size=10.0, italic=True, color=COLOR_MUTED)

        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _add_page_number_field(fp, font_size=11.0)

    def build_full_report(self) -> None:
        bench = json.loads((ROOT / "reports" / "benchmark_results.json").read_text(encoding="utf-8"))
        val_meta = json.loads(
            (IMG_DIR / "local-validation-20261227T131145Z" / "metadata.json").read_text(encoding="utf-8")
        )

        # SECTION 1 & 2: COVER (no header/footer) + FRONT MATTER (i, ii, iii...)
        self.build_cover()
        self.start_front_matter_section()

        self.add_front_heading("LỜI GIỚI THIỆU", page_break=False)
        self.add_rich_paragraph(
            "Báo cáo trình bày kết quả nghiên cứu, thiết kế và triển khai công cụ sao lưu và khôi phục "
            "dữ liệu có mã hóa Yao (phiên bản 0.2.0), được xây dựng nhằm đáp ứng trọn vẹn tám yêu cầu "
            "của Đề tài 2 trong học phần Mật mã học và Chứng thực điện tử. Nội dung liên kết chặt chẽ "
            "kiến thức mật mã hiện đại trong giáo trình học phần với phân tích mối đe dọa, kiến trúc "
            "phần mềm, mã nguồn thực thi và các phép kiểm chứng tự động."
        )
        self.add_rich_paragraph(
            "Hình thức và văn phong báo cáo tham khảo cấu trúc bốn chương chuẩn mực của tài liệu mẫu "
            "cùng học phần (khảo sát và phân tích, thiết kế hệ thống, triển khai, kiểm thử và đối chiếu "
            "tiêu chí). Các ảnh chụp màn hình ứng dụng đều được trích xuất trực tiếp từ giao diện Yao v0.2.0 "
            "chạy thực tế; dữ liệu người dùng minh họa là dữ liệu thử nghiệm giả lập; kết quả đo hiệu năng "
            "và kết quả kiểm thử phản ánh đúng số liệu quan sát được sau khi tinh gọn bộ kiểm thử chỉ còn "
            "lại 30 kịch bản tập trung vào bảo mật, toàn vẹn và phân quyền."
        )
        self.add_rich_paragraph(
            "Thông tin cá nhân trên trang bìa (Giảng viên hướng dẫn, Sinh viên thực hiện, Lớp, Mã sinh viên) "
            "được để trống theo dạng trường điền tay khi chưa có dữ liệu xác nhận chính thức. Báo cáo không "
            "tự ý sao chép tỷ lệ kiểm tra tương đồng, chữ ký hoặc điểm chấm từ bất kỳ tài liệu nào khác; người "
            "học cần điền thông tin cá nhân và kiểm tra quy định trình bày của bộ môn trước khi nộp."
        )

        # Placeholders for TOC / Lists that will be populated cleanly on Pass 2 via PAGE_MAP
        self.add_front_heading("MỤC LỤC")
        toc_anchor = self.doc.add_paragraph()
        toc_anchor.paragraph_format.space_after = Pt(2)

        self.add_front_heading("DANH SÁCH BẢNG")
        tbl_anchor = self.doc.add_paragraph()
        tbl_anchor.paragraph_format.space_after = Pt(2)

        self.add_front_heading("DANH SÁCH HÌNH VẼ")
        fig_anchor = self.doc.add_paragraph()
        fig_anchor.paragraph_format.space_after = Pt(2)

        self.add_front_heading("DANH MỤC TỪ VIẾT TẮT")
        self.add_table(
            "Các thuật ngữ và từ viết tắt sử dụng trong báo cáo",
            ["Từ viết tắt", "Ý nghĩa"],
            [
                ["AAD", "Additional Authenticated Data — Dữ liệu liên kết được xác thực nhưng không mã hóa"],
                ["AEAD", "Authenticated Encryption with Associated Data — Mã hóa có xác thực dữ liệu liên kết"],
                ["AES-256-GCM", "Advanced Encryption Standard (khóa 256-bit) ở chế độ Galois/Counter Mode"],
                ["CSPRNG", "Cryptographically Secure Pseudo-Random Number Generator (os.urandom, secrets)"],
                ["CSV", "Comma-Separated Values — Định dạng tệp bảng văn bản xuất lịch sử tác vụ"],
                ["CSRF", "Cross-Site Request Forgery — Tấn công giả mạo yêu cầu thông qua trạng thái biểu mẫu"],
                ["DoS", "Denial of Service — Tấn công từ chối dịch vụ làm cạn kiệt CPU/RAM"],
                ["GF(2^128)", "Trường hữu hạn Galois 2^128 dùng trong phép nhân xác thực GHASH của GCM"],
                ["GUI", "Graphical User Interface — Giao diện đồ họa người dùng trên nền PySide6"],
                ["KDF", "Key Derivation Function — Hàm dẫn xuất khóa từ mật khẩu (Argon2id)"],
                ["MiB / KiB", "Mebibyte (1.048.576 byte) / Kibibyte (1.024 byte) theo chuẩn nhị phân IEC"],
                ["NIST", "National Institute of Standards and Technology — Viện Tiêu chuẩn Hoa Kỳ"],
                ["OAuth 2.0 PKCE", "Authorization Code Flow với Proof Key for Code Exchange (RFC 7636)"],
                ["SPN", "Substitution-Permutation Network — Mạng thay thế–hoán vị nền tảng của AES"],
                ["SQLi", "SQL Injection — Tấn công chèn mã truy vấn cơ sở dữ liệu"],
                ["WSL2", "Windows Subsystem for Linux 2 — Môi trường Linux vận hành trên nhân Windows"],
            ],
            [3.6, 12.2],
            font_size=11.0,
        )

        # SECTION 3: BODY (1, 2, 3...)
        self.start_body_section()

        # MỞ ĐẦU
        self.add_front_heading("MỞ ĐẦU", page_break=False)
        self.add_h2("Lý do lựa chọn đề tài")
        self.add_rich_paragraph(
            "Dữ liệu cá nhân, mã nguồn dự án và tài liệu công việc thường được sao lưu thủ công sang ổ đĩa "
            "rời, phân vùng phụ hoặc thư mục lưu trữ đồng bộ. Cách làm sao chép trực tiếp hoặc nén ZIP truyền "
            "thống bộc lộ hai rủi ro lớn: thứ nhất, dữ liệu nhạy cảm tồn tại ở dạng rõ trên thiết bị lưu trữ "
            "nếu bị thất lạc hoặc đánh cắp; thứ hai, tệp nén truyền thống (như ZIP Crypto hoặc chỉ kiểm tra "
            "CRC32) không bảo đảm tính xác thực mật mã nên kẻ tấn công có thể chỉnh sửa âm thầm tệp sao lưu "
            "hoặc lợi dụng lỗ hổng giải nén tràn đường dẫn (Path Traversal).",
            footnote_text="Giáo trình Học phần Mật mã học và Chứng thực điện tử (tài liệu học phần), Bài 1 (Chương 1, mục 1.1, tr. 1–3) và Bài 4 (Chương 4, mục 4.6.4, tr. 86–87).",
        )
        self.add_rich_paragraph(
            "Đề tài 2 đặt bài toán xây dựng một công cụ sao lưu và khôi phục dữ liệu có mã hóa bảo đảm đồng "
            "thời tính bí mật, tính toàn vẹn, cấu trúc thư mục gốc và khả năng xử lý an toàn trước các tình huống "
            "nhầm mật khẩu hoặc tệp sao lưu bị hỏng. Thay vì nạp toàn bộ dữ liệu lớn vào RAM hoặc tự phát minh "
            "thuật toán mật mã mới, Yao lựa chọn kết hợp Argon2id (RFC 9106) để dẫn xuất khóa 256-bit từ mật "
            "khẩu, kết hợp AES-256-GCM (NIST SP 800-38D) theo từng khối luồng (chunk 1 MiB) gắn dữ liệu liên "
            "kết AAD và cơ chế khôi phục hai pha qua thư mục đệm Staging."
        )

        self.add_h2("Mục tiêu, phương pháp và phạm vi")
        self.add_rich_paragraph(
            "Mục tiêu tổng quát là xây dựng ứng dụng desktop hoàn chỉnh chạy trên máy trạm (Linux / WSL2 / "
            "Windows) sao cho mọi lựa chọn mật mã đều giải thích được từ nguyên lý giáo trình tới dòng mã triển "
            "khai và bằng chứng kiểm thử. Mục tiêu cụ thể gồm: bảo vệ nội dung và siêu dữ liệu thư mục sao lưu "
            "bằng Argon2id + AES-256-GCM; phát hiện tức thì mọi sai khác mật khẩu, chỉnh sửa bit, hoán đổi "
            "chunk hoặc chèn dữ liệu dư ở cuối tệp; bảo toàn dữ liệu đích bằng Staging và tiền kiểm xung đột "
            "hoặc symlink; bổ sung xác thực tài khoản cục bộ (kèm khóa brute-force), đăng nhập Google PKCE, "
            "cấp quyền Đọc/Ghi theo thiết bị và thống kê hiệu năng phân rã qua 4 mức dung lượng."
        )
        self.add_rich_paragraph(
            "Phương pháp thực hiện kết hợp phân tích yêu cầu Đề tài 2, đối chiếu bộ tiêu chí 3 lần kiểm tra, "
            "cài đặt dựa trên thư viện chuẩn (cryptography, argon2-cffi, PySide6, sqlite3) và kiểm chứng thực "
            "nghiệm. Sau khi tinh gọn mã kiểm thử loại bỏ các bài test giao diện/chức năng thừa, hệ thống được "
            "kiểm tra đồng thời bằng 30 ca kiểm thử bảo mật tự động (kèm test vector NIST SP 800-38D và RFC "
            "9106), phân tích tĩnh (bandit, ruff) và đo hiệu năng trên tập dữ liệu hỗn hợp 1, 10, 50, 100 MiB. "
            "Phạm vi hiện tại tập trung vào một máy trạm cục bộ; ứng dụng không cung cấp tính năng khôi phục "
            "mật khẩu bản sao khi người dùng làm mất mật khẩu gốc và không ngăn được kẻ tấn công đã chiếm quyền "
            "quản trị hệ điều hành (root/Administrator) đọc bộ nhớ khi phiên đang giải mã."
        )
        self.add_table(
            "Mục tiêu, phương pháp và kết quả bàn giao của dự án Yao v0.2.0",
            ["Hạng mục", "Kết quả bàn giao đã kiểm chứng"],
            [
                ["Phần mềm", "Ứng dụng desktop PySide6 gồm gói lõi yao/ (10 mô-đun), giao diện ui/ (7 mô-đun), app.py và benchmark.py"],
                ["Lưu trữ & Định dạng", "Cơ sở dữ liệu cục bộ SQLite state.sqlite3 (5 bảng); gói sao lưu gồm data.enc (chuẩn YAO1) và metadata.json"],
                ["Kiểm chứng", "30/30 ca kiểm thử bảo mật đạt (unittest); ruff 0 lỗi; bandit 0 cảnh báo (6.154 LOC); benchmark 4 mức 1–100 MiB khớp 100% byte"],
                ["Tài liệu", "Báo cáo DOCX hoàn chỉnh kèm sơ đồ kiến trúc/bảo mật, ảnh chụp giao diện thực tế, nhật ký đối chiếu tiêu chí 3 lần và hướng dẫn demo"],
            ],
            [4.2, 11.6],
        )

        # CHƯƠNG 1
        self.add_chapter("CHƯƠNG 1. CƠ SỞ LÝ THUYẾT")
        self.add_h2("1.1. Mô hình hệ thống thông tin cần bảo vệ")
        self.add_rich_paragraph(
            "Theo chuẩn ISO/IEC 27000 và mô hình X.800 trong giáo trình, bảo vệ công cụ sao lưu không dừng lại "
            "ở việc giấu nội dung các tệp bằng một khóa bất kỳ. Các tài sản cần bảo vệ bao gồm: nội dung tệp tin "
            "gốc, cấu trúc cây thư mục và tên đường dẫn tương đối, tham số dẫn xuất khóa trong header tệp sao "
            "lưu, thông tin tài khoản người dùng, danh sách quyền đọc/ghi theo định danh thiết bị và nhật ký lịch "
            "sử thực thi.",
            footnote_text="Giáo trình Học phần Mật mã học và Chứng thực điện tử, Bài 1 (Chương 1, mục 1.1 và 1.5, Bảng 1.1 và 1.6, tr. 1–3, 12–13).",
        )
        self.add_rich_paragraph(
            "Năm mục tiêu an toàn cơ bản được ánh xạ trực tiếp sang các cơ chế kỹ thuật và cách quan sát trong "
            "Yao. Tính bí mật ngăn người không có mật khẩu đọc bản rõ kể cả khi chiếm được tệp data.enc. Tính "
            "toàn vẹn bảo đảm mọi thay đổi dù một bit lên bản mã, header hoặc cấu trúc chunk đều bị từ chối trước "
            "khi chạm tới thư mục đích. Tính xác thực kiểm chứng đồng thời nguồn gốc tài khoản sử dụng (đăng nhập "
            "cục bộ/Google PKCE) và tính xác thực thông điệp từng khối bản mã nhờ thẻ GCM 128-bit. Tính sẵn "
            "sàng và an toàn khôi phục bảo đảm dữ liệu đích không bị ghi đè dở dang khi lỗi hoặc khi người dùng "
            "bấm hủy tác vụ."
        )
        self.add_table(
            "Mô hình mục tiêu an toàn và cơ chế ánh xạ trong Yao v0.2.0",
            ["Mục tiêu", "Tài sản liên quan", "Cơ chế trong Yao", "Cách quan sát / kiểm chứng"],
            [
                ["Bí mật", "Tệp nguồn, mật khẩu, khóa phiên", "AES-256-GCM; Argon2id + salt 16B; không lưu mật khẩu/khóa vào metadata.json hay SQLite", "Đọc thô data.enc / metadata.json không chứa bản rõ hay khóa; sai mật khẩu bị chặn"],
                ["Toàn vẹn", "Header YAO1, từng chunk 1 MiB, đường dẫn, EOF", "Thẻ GCM 128-bit gắn AAD (header + kind|path|size|idx|len); kiểm marker 'E' và expected_sizes", "Sửa 1 byte ciphertext hoặc chèn byte cuối gây AuthenticationError / InvalidArchiveError"],
                ["Xác thực", "Danh tính người dùng & dữ liệu bản sao", "Argon2id + hmac.compare_digest; OAuth2 PKCE + CSRF state; thẻ xác thực GCM từng khối", "Khóa sau 5 lần sai/300s; mã callback dùng một lần; tag sai không giải mã"],
                ["Kiểm soát truy cập", "Thư mục đọc/ghi trên thiết bị, đường dẫn khôi phục", "Preflight R/W gắn device_id SHA-256; chặn Path Traversal và symlink khi merge", "Tạo/khôi phục vượt phạm vi bị chặn; ../ và symlink đích đều bị từ chối"],
                ["Sẵn sàng / Nguyên tử", "Dữ liệu đang có tại thư mục đích, tiến trình nền", "Tạo bản sao qua tệp tạm .tmp + fsync; khôi phục qua Staging .yao-restore-* và tiền kiểm xung đột", "Xung đột tệp ở cuối gói hoặc bấm Hủy không làm hỏng hay để rác tại thư mục đích"],
            ],
            [2.4, 3.6, 5.2, 4.6],
        )

        self.add_h2("1.2. Xác thực, phân quyền thiết bị và xác thực dữ liệu tách lớp")
        self.add_rich_paragraph(
            "Yao tách bạch rạch ròi trách nhiệm giữa các lớp bảo vệ để tránh hiện tượng một lớp yếu làm sụp đổ "
            "toàn hệ thống hoặc gây nhầm lẫn nguyên nhân lỗi. Lớp xác thực tài khoản (yao/auth.py) xác định ai "
            "đang thao tác trên máy trạm thông qua mật khẩu cục bộ (băm Argon2id kèm salt riêng) hoặc luồng "
            "Google OAuth 2.0 PKCE trên máy chủ localhost 127.0.0.1. Lớp phân quyền thiết bị (yao/permissions.py) "
            "gắn quyền đọc nguồn và quyền ghi đích với dấu vân tay máy tính (device_id), bảo đảm tài khoản không "
            "vô tình truy cập trái đường dẫn khi di chuyển hồ sơ SQLite giữa các máy.",
            footnote_text="Giáo trình Học phần Mật mã học và Chứng thực điện tử, Bài 1 (Chương 1, mục 1.1, tr. 2) và Bài 9 (Chương 9, mục 9.4, tr. 152–153).",
        )
        self.add_rich_paragraph(
            "Lớp mật mã cốt lõi (yao/crypto.py, yao/archive.py) chịu trách nhiệm dẫn xuất khóa phiên độc lập cho "
            "từng bản sao lưu và xác thực từng bản ghi nhị phân. Cuối cùng, lớp toàn vẹn lưu trữ hoàn tất ghi nhận "
            "lịch sử vào SQLite bằng truy vấn tham số hóa và làm sạch ký tự đầu ô khi xuất CSV. Sự phân công "
            "sáu tầng bảo mật này được trực quan hóa ở Hình 1."
        )
        self.add_figure(
            "diagram_1_security_layers.png",
            "Phân công trách nhiệm sáu lớp bảo mật từ xác thực người dùng đến toàn vẹn lưu trữ trong Yao.",
            width_cm=14.4,
        )

        self.add_h2("1.3. Hàm dẫn xuất khóa Argon2id và bảo vệ mật khẩu")
        self.add_rich_paragraph(
            "Mật khẩu do con người ghi nhớ thường có entropy thấp hơn rất nhiều so với khóa 256-bit ngẫu nhiên. "
            "Nếu dùng trực tiếp SHA-256 hoặc băm đơn lượt không muối, kẻ tấn công có thể dùng bảng cầu vồng "
            "(rainbow table) hoặc GPU tốc độ hàng tỷ phép thử mỗi giây để dò ra mật khẩu. Do đó, kỹ thuật kéo giãn "
            "khóa (key stretching) và hàm băm tốn bộ nhớ (memory-hard) là yêu cầu bắt buộc.",
            footnote_text="Giáo trình Học phần Mật mã học và Chứng thực điện tử, Bài 7 (Chương 7, mục 7.7.2, Định nghĩa 7.9 và Bảng 7.4, tr. 130–131).",
        )
        self.add_rich_paragraph(
            "Yao lựa chọn Argon2id (chuẩn RFC 9106, biến thể kết hợp Argon2i chống tấn công kênh kề truy cập "
            "bộ nhớ và Argon2d chống phần cứng ASIC/GPU song song) làm cơ chế duy nhất cho cả hai tác vụ: lưu "
            "trữ bản băm đăng nhập cục bộ trong SQLite và dẫn xuất khóa AES-256 từ mật khẩu bản sao. Mỗi lần tạo "
            "tài khoản hoặc tạo bản sao, hàm new_salt() sinh ngẫu nhiên 16 byte (128 bit) bằng os.urandom(16), "
            "sau đó derive_key() gọi argon2-cffi với tham số mặc định t = 3 vòng lặp, m = 65.536 KiB (64 MiB RAM), "
            "p = 2 luồng song song để sinh đúng 32 byte khóa.",
            footnote_text="A. Biryukov, D. Dinu và D. Khovratovich, 'Argon2: Memory-Hard Function for Password Hashing and Proof-of-Work Applications,' RFC 9106, 2021, mục 5.3.",
        )
        self.add_rich_paragraph(
            "Một rủi ro thực tế khi đọc tham số KDF từ header tệp sao lưu không tin cậy là tấn công từ chối dịch "
            "vụ (DoS): kẻ tấn công có thể sửa trường memory_cost_kib lên hàng chục GiB hoặc time_cost lên hàng "
            "triệu vòng khiến ứng dụng treo cứng hoặc cạn RAM ngay khi mở bản sao. Để phòng vệ, KdfParams.from_dict() "
            "trong yao/crypto.py áp đặt ngưỡng chặn cứng: 1 <= time_cost <= 20, 8.192 <= memory_cost_kib <= 1.048.576 "
            "(từ 8 MiB đến 1 GiB), 1 <= parallelism <= 16 và hash_length == 32; đồng thời yao/archive.py từ chối "
            "mọi header vượt quá HEADER_LIMIT = 128 KiB."
        )
        self.add_table(
            "So sánh các phương pháp dẫn xuất khóa / bảo vệ mật khẩu và lựa chọn Argon2id",
            ["Thuật toán", "Chi phí bộ nhớ", "Chống GPU/ASIC", "Sử dụng trong Yao"],
            [
                ["MD5 / SHA-256 thuần", "Rất thấp (vài byte)", "Kém (~hàng tỷ hash/s trên GPU)", "Không dùng cho mật khẩu; SHA-256 chỉ dùng băm PKCE & định danh thiết bị"],
                ["PBKDF2-HMAC-SHA256", "Thấp (chỉ lặp CPU)", "Trung bình (ASIC tính lặp nhanh)", "Không ưu tiên vì tốn ít RAM hơn scrypt/Argon2"],
                ["bcrypt", "Cố định nhỏ (~4 KiB)", "Khá với CPU nhưng yếu với FPGA", "Không dùng"],
                ["Argon2id (RFC 9106)", "Cao, cấu hình được (mặc định 64 MiB)", "Mạnh nhất hiện nay (OWASP/NIST khuyến nghị)", "Được chọn cho cả mật khẩu tài khoản lẫn dẫn xuất khóa 256-bit bản sao lưu"],
            ],
            [3.8, 3.6, 4.2, 4.2],
        )

        self.add_h2("1.4. Mã hóa khối AES-256 và lựa chọn chế độ xác thực AEAD (GCM)")
        self.add_rich_paragraph(
            "Mật mã khối AES (Rijndael, FIPS 197) hoạt động trên khối 128-bit theo kiến trúc mạng thay thế–hoán vị "
            "(SPN), kết hợp bốn phép biến đổi SubBytes, ShiftRows, MixColumns và AddRoundKey nhằm đạt đồng thời "
            "hai nguyên lý gây rối (confusion) và khuếch tán (diffusion) của Shannon. Với khóa 256-bit (AES-256, "
            "14 vòng lặp), không gian khóa đạt 2^256 — ngay cả dưới phân tích thuật toán lượng tử Grover, mức an "
            "toàn còn lại vẫn đạt ngưỡng 128-bit.",
            footnote_text="Giáo trình Học phần Mật mã học và Chứng thực điện tử, Bài 4 (Chương 4, mục 4.1, 4.5, tr. 71, 78–84) và Bài 9 (mục 9.6, tr. 155–156).",
        )
        self.add_rich_paragraph(
            "Tuy nhiên, như giáo trình phân tích ở Chương 4, thuật toán khối mạnh sẽ trở nên mong manh nếu ghép với "
            "chế độ hoạt động yếu. Chế độ ECB làm lộ hoa văn bản rõ lặp lại; chế độ CBC hoặc CTR thuần chỉ bảo "
            "đảm tính bí mật mà không có cơ chế phát hiện sửa đổi bản mã (thậm chí CBC kèm đệm PKCS#7 có thể rơi "
            "vào tấn công Padding Oracle nếu ứng dụng để lộ lỗi giải đệm). Vì vậy, Yao sử dụng chế độ AES-256-GCM "
            "(NIST SP 800-38D): nhánh CTR mã hóa bản rõ với tốc độ cao và cho phép xử lý luồng không cần padding, "
            "trong khi nhánh GHASH trên trường hữu hạn GF(2^128) sinh thẻ xác thực 128-bit bao trùm đồng thời toàn "
            "bộ bản mã và dữ liệu liên kết AAD.",
            footnote_text="Giáo trình Học phần Mật mã học và Chứng thực điện tử, Bài 4 (Chương 4, mục 4.6 và 4.7, Bảng 4.9, tr. 84–89).",
        )
        self.add_table(
            "So sánh các chế độ hoạt động mật mã khối và lý do chọn AES-256-GCM",
            ["Chế độ", "Cần padding?", "Lộ mẫu bản rõ?", "Xác thực toàn vẹn & AAD?", "Đánh giá với bài toán sao lưu"],
            [
                ["AES-ECB", "Có (PKCS#7)", "Có (nghiêm trọng)", "Không", "Loại bỏ hoàn toàn vì lộ cấu trúc dữ liệu"],
                ["AES-CBC", "Có (PKCS#7)", "Không (nếu IV ngẫu nhiên)", "Không (dễ dính Padding Oracle nếu thiếu MAC đúng chuẩn)", "Phải ghép thêm HMAC rời và đồng bộ timing"],
                ["AES-CTR", "Không", "Không (nếu nonce duy nhất)", "Không", "Chỉ bảo mật nội dung, không phát hiện giả mạo bit"],
                ["AES-256-GCM", "Không", "Không (nonce 96-bit ngẫu nhiên)", "Có (Tag 128-bit bao phủ cả bản mã và AAD)", "Được chọn: bí mật + toàn vẹn + xác thực nguồn theo từng chunk"],
            ],
            [2.6, 2.5, 3.0, 4.0, 3.7],
        )

        self.add_h2("1.5. Cấu trúc tệp YAO1, Nonce 96-bit và dữ liệu liên kết AAD")
        self.add_rich_paragraph(
            "Nếu mã hóa toàn bộ thư mục hàng trăm MiB hoặc hàng GiB trong một lần gọi encrypt() duy nhất, toàn bộ "
            "bộ đệm sẽ chiếm hết RAM và không thể xác thực sớm từng phần hay cho phép hủy tức thì. Ngược lại, "
            "nếu chia nhỏ thành nhiều chunk mà chỉ mã hóa độc lập từng chunk, kẻ tấn công có thể tráo thứ tự hai "
            "chunk, cắt bớt phần đuôi tệp sao lưu hoặc ghép một chunk từ tệp khác sang mà từng bản ghi riêng lẻ "
            "vẫn hợp lệ thẻ GCM.",
        )
        self.add_rich_paragraph(
            "Thiết kế định dạng YAO1 trong yao/archive.py giải quyết triệt để vấn đề này bằng cơ chế ràng buộc AAD "
            "(Additional Authenticated Data). Trước khi mã hóa bất kỳ tệp nào, chương trình tuần tự hóa Header JSON "
            "(chứa định dạng, phiên bản, kích thước chunk mặc định 1 MiB, danh sách tên nguồn, salt và tham số Argon2id). "
            "Mỗi bản ghi ('D' cho thư mục hoặc 'F' cho từng chunk tệp) nhận một Nonce 96-bit (12 byte) ngẫu nhiên từ "
            "os.urandom(12) và gắn chuỗi AAD = HeaderJSON + '\\n' + 'kind|relative_path|file_size|chunk_index|plaintext_len'. "
            "Nhờ AAD gắn chặt ngữ cảnh vào thẻ GCM 16 byte, việc đổi tên đường dẫn, thay đổi tổng kích thước tệp, "
            "đảo thứ tự chunk hay sửa header JSON đều làm giải mã ném ngoại lệ InvalidTag ngay tại bản ghi đầu tiên "
            "bị tác động. Kết thúc luồng là ký tự đánh dấu EOF 'E' và hàm kiểm tra trailing data chống nối thêm dữ liệu lạ."
        )
        self.add_figure(
            "diagram_2_crypto_flow.png",
            "Quy trình dẫn xuất khóa Argon2id, tính toán AES-256-GCM với AAD và bố cục nhị phân của data.enc (YAO1).",
            width_cm=15.0,
        )

        self.add_h2("1.6. Xác thực trình duyệt cục bộ và giao thức OAuth 2.0 PKCE (S256)")
        self.add_rich_paragraph(
            "Bên cạnh biểu mẫu đăng nhập nội bộ trên hộp thoại PySide6, Yao tích hợp máy chủ xác thực tạm thời "
            "LocalAuthServer chỉ lắng nghe trên địa chỉ loopback 127.0.0.1 với cổng ngẫu nhiên do hệ điều hành cấp. "
            "Mỗi phiên mở trình duyệt sinh một mã state CSRF ngẫu nhiên 24 byte (token_urlsafe(24)) và một mã "
            "callback chỉ dùng một lần rồi xóa khỏi bộ nhớ (_codes.pop(code, None)). Mọi phép đối chiếu tham số "
            "state và bản băm mật khẩu đều sử dụng hmac.compare_digest để giảm thiểu rò rỉ thời gian so sánh.",
            footnote_text="Giáo trình Học phần Mật mã học và Chứng thực điện tử, Bài 9 (Chương 9, mục 9.4.2, Hình 9.4, tr. 153).",
        )
        self.add_rich_paragraph(
            "Khi người dùng cấu hình Google OAuth Desktop Client ID trong Cài đặt, luồng đăng nhập áp dụng "
            "chuẩn PKCE (RFC 7636) với phương thức S256: máy khách sinh bí mật code_verifier 48 byte và băm "
            "SHA-256 kết hợp mã hóa Base64url không đệm để gửi code_challenge trong URL ủy quyền. Chỉ khi nhận "
            "được mã code trả về kèm state khớp chính xác, Yao mới trao đổi code lấy id_token/access_token và đọc "
            "hồ sơ email qua HTTPS để gắn phiên người dùng cục bộ."
        )
        self.add_table(
            "Các tham số bảo mật trong luồng LocalAuthServer và OAuth 2.0 PKCE",
            ["Tham số", "Cách sinh / Xác minh", "Vai trò bảo vệ"],
            [
                ["state (cục bộ & Google)", "secrets.token_urlsafe(24); kiểm bằng hmac.compare_digest", "Ngăn giả mạo yêu cầu CSRF khi trình duyệt chuyển hướng callback về localhost"],
                ["code_verifier", "secrets.token_urlsafe(48) chỉ giữ trong RAM của LocalAuthServer", "Bằng chứng sở hữu phiên khởi tạo khi đổi authorization_code lấy token từ Google"],
                ["code_challenge", "Base64url(SHA-256(ASCII(code_verifier))) (method S256)", "Ràng buộc yêu cầu ủy quyền ban đầu mà không truyền bí mật verifier qua URL"],
                ["code callback cục bộ", "secrets.token_urlsafe(24), lưu _codes dict và pop ngay khi dùng", "Chống phát lại liên kết callback trên trình duyệt"],
            ],
            [3.6, 5.8, 6.4],
        )

        self.add_h2("1.7. Định danh thiết bị, hàm băm SHA-256 và giới hạn an toàn")
        self.add_rich_paragraph(
            "Để tách quyền truy cập thư mục giữa các máy tính khác nhau (ví dụ khi người dùng sao chép file "
            "state.sqlite3 sang máy mới), hàm _read_machine_fingerprint() đọc dấu vân tay phần cứng hệ điều hành "
            "(/etc/machine-id hoặc thông tin DMI/CPU nếu có, fallback tên máy + nền tảng) rồi băm một chiều bằng "
            "SHA-256 lấy 12 ký tự hexa viết hoa (device_id). Do SHA-256 có tính chất kháng tiền ảnh một chiều, định "
            "danh machine-id thô không bị lưu trực tiếp dưới dạng rõ trong bảng device_permissions hay file xuất CSV.",
            footnote_text="Giáo trình Học phần Mật mã học và Chứng thực điện tử, Bài 7 (Chương 7, mục 7.1 và 7.4, tr. 122–127) và Bài 1 (Chương 1, mục 1.7 Nguyên lý Kerckhoffs, tr. 16–17).",
        )
        self.add_rich_paragraph(
            "Theo nguyên lý Kerckhoffs trình bày ở Chương 1, độ an toàn của Yao hoàn toàn không dựa vào việc "
            "giấu mã nguồn hay cấu trúc định dạng tệp YAO1 — mã nguồn đóng gói công khai, nhưng nếu không có mật "
            "khẩu đúng, việc khôi phục khóa phiên 256-bit hoặc giải mã thẻ GCM là bất khả thi về mặt tính toán. "
            "Đồng thời, thiết kế ghi nhận rõ giới hạn: nếu người dùng tự chọn mật khẩu quá ngắn dễ đoán (ví dụ '123456') "
            "hoặc máy tính bị mã độc kiểm soát quyền cao nhất khi mật khẩu đang nằm trong RAM, cơ chế mật mã tệp tin "
            "không thể tự bù đắp hoàn toàn rủi ro ngoại biên đó."
        )

        self.add_h2("1.8. Công nghệ triển khai và liên hệ với giáo trình")
        self.add_rich_paragraph(
            "Yao được phát triển bằng Python 3.12 kết hợp bộ thư viện chuẩn (sqlite3, hmac, hashlib, secrets, os, "
            "http.server) cùng ba thư viện chuyên ngành được kiểm chứng rộng rãi: cryptography (khai thác AESGCM trên "
            "lõi OpenSSL/Rust), argon2-cffi (chuẩn tham chiếu C của Argon2) và PySide6 (giao diện desktop đa nền tảng). "
            "Bảng 7 thiết lập ánh xạ truy vết trực tiếp từ từng chương kiến thức trong giáo trình tới vị trí mã nguồn "
            "và tên ca kiểm thử bảo mật tương ứng."
        )
        self.add_table(
            "Ánh xạ kiến thức Giáo trình – Mã nguồn triển khai – Minh chứng kiểm thử",
            ["Nội dung giáo trình", "Vị trí vận dụng trong mã nguồn", "Minh chứng kiểm thử tương ứng"],
            [
                ["Chương 1 (mục 1.1, 1.5, 1.7): Mục tiêu an toàn & Nguyên lý Kerckhoffs", "Toàn bộ cấu trúc công khai định dạng YAO1 (yao/archive.py); tách biệt khóa khỏi metadata.json (yao/folder_backup.py)", "test_folder_metadata_and_archive_header_never_leak_secrets"],
                ["Chương 4 (mục 4.1, 4.5, 4.6.4, 4.7): AES-256, chế độ AEAD GCM, AAD & tránh Padding Oracle", "encrypt_chunk / decrypt_chunk dùng AESGCM(key) (yao/crypto.py); _record_aad() ràng buộc Header + Metadata (yao/archive.py)", "test_nist_sp800_38d_aes_256_gcm_test_vectors; test_modified_archive_is_rejected; test_trailing_data_after_end_marker_rejected"],
                ["Chương 7 (mục 7.1, 7.4, 7.7.2): SHA-256, salt ngẫu nhiên & Argon2id", "KdfParams, new_salt(), derive_key() (yao/crypto.py); KdfParams.from_dict() chặn DoS; _read_machine_fingerprint() (yao/permissions.py)", "test_rfc9106_argon2id_vector_and_cross_implementation; test_kdf_params_anti_dos_bounds_and_forged_header_rejected; test_wrong_password_is_rejected"],
                ["Chương 7 (mục 7.6): So sánh thời gian hằng (constant-time comparison)", "hmac.compare_digest() trong authenticate_local_user và kiểm tra state LocalAuthServer (yao/auth.py)", "test_register_authenticate_and_change_password; test_login_rate_limiting_and_reset_on_success; test_local_auth_server_register_and_single_use_callback"],
                ["Chương 9 (mục 9.4.2, 9.6): OAuth 2.0 PKCE & Mức an toàn khóa 256-bit", "build_google_auth_url(), _pkce_challenge() S256 (yao/auth.py); khóa AES-256 bảo toàn 128-bit hậu lượng tử (Grover)", "test_google_oauth_pkce_url_and_callback_flow"],
                ["An toàn hệ thống & dữ liệu đầu vào (bổ trợ)", "Truy vấn SQLite tham số ? (yao/state.py); _safe_relative_path(), _merge_staging() (yao/archive.py); _sanitize_csv_cell() (ui/main_window.py)", "test_state_store_resists_sql_injection_payloads; test_unsafe_relative_paths_rejected_against_traversal; test_csv_formula_injection_neutralized"],
            ],
            [4.5, 5.7, 5.6],
            font_size=10.5,
        )

        # CHƯƠNG 2
        self.add_chapter("CHƯƠNG 2. KHẢO SÁT VÀ PHÂN TÍCH HỆ THỐNG")
        self.add_h2("2.1. Bối cảnh sử dụng và quy trình nghiệp vụ")
        self.add_rich_paragraph(
            "Quá trình khảo sát bài toán xuất phát trực tiếp từ tám yêu cầu kỹ thuật của Đề tài 2 kết hợp phân "
            "tích rủi ro vận hành trên máy trạm cá nhân (hỗ trợ cả đường dẫn Linux thuần lẫn phân vùng Windows gắn "
            "qua WSL2 /mnt/c, /mnt/d...). Người dùng có nhu cầu chọn một hoặc nhiều thư mục/tệp tin từ nhiều vị trí "
            "khác nhau, quét trước số lượng và dung lượng dữ liệu (bỏ qua liên kết tượng trưng hoặc thư mục không có "
            "quyền hệ điều hành), nhập mật khẩu bảo vệ có phản hồi độ mạnh trực quan, rồi tạo gói sao lưu đóng gói "
            "dưới dạng thư mục chứa đúng hai thành phần: data.enc và metadata.json."
        )
        self.add_rich_paragraph(
            "Ở chiều ngược lại, khi khôi phục, người dùng chọn thư mục bản sao, ứng dụng đọc kiểm tra trước tệp "
            "metadata.json mà chưa cần giải mã, xác minh tính hợp lệ của mật khẩu và toàn bộ dữ liệu trong data.enc "
            "qua thư mục đệm Staging, rồi mới hợp nhất sang vị trí đích. Toàn bộ lịch sử thao tác đều được ghi vết "
            "vào cơ sở dữ liệu cùng phiên làm việc, phiên bản ứng dụng, mã thiết bị và hỗ trợ xuất CSV có kiểm soát."
        )

        self.add_h2("2.2. Phân tích yêu cầu chức năng theo Đề tài 2")
        self.add_rich_paragraph(
            "Tám yêu cầu của Đề tài 2 được cụ thể hóa thành tám nhóm chức năng FR01–FR08 gắn với mô-đun xử lý và "
            "điều kiện nghiệm thu rõ ràng, kết hợp các cơ chế bảo vệ bổ trợ nhằm bảo đảm ứng dụng đạt tính an toàn "
            "thực tế thay vì chỉ là kịch bản dòng lệnh đơn giản."
        )
        self.add_table(
            "Phân tích yêu cầu chức năng theo Đề tài 2 và ánh xạ triển khai",
            ["Mã", "Yêu cầu theo Đề tài 2", "Chức năng triển khai trong Yao", "Điều kiện nghiệm thu"],
            [
                ["FR01", "Giao diện chọn tệp/thư mục nguồn và nơi lưu", "Trang Sao lưu/Khôi phục PySide6, PathPickerDialog, quét ổ đĩa Windows/Linux và danh sách chọn đa nguồn", "Chọn được một hoặc nhiều nguồn/ổ đĩa; quét không khóa luồng GUI"],
                ["FR02", "Sao lưu nhiều loại tệp, giữ cấu trúc thư mục", "iter_sources() lưu cả bản ghi 'D' (thư mục rỗng) và 'F' (tệp bất kỳ nhị phân/văn bản/rỗng)", "Khôi phục giữ nguyên tên Unicode, cây thư mục con và từng byte nội dung"],
                ["FR03", "Thiết lập mật khẩu bảo vệ bản sao", "Ô nhập mật khẩu có nút ẩn/hiện, xác nhận lại và thanh đo độ mạnh 0–100 trực tiếp", "Từ chối mật khẩu rỗng hoặc nhập lại không khớp trước khi chạy"],
                ["FR04", "Dẫn xuất khóa KDF và mã hóa AES-GCM", "Argon2id (t=3, m=64 MiB, p=2, salt 16B) + AES-256-GCM từng chunk 1 MiB kèm AAD", "Khớp test vector NIST SP 800-38D và RFC 9106; header không chứa khóa"],
                ["FR05", "Lưu bản sao cùng metadata giải mã/khôi phục", "Đóng gói thư mục gồm data.enc (YAO1 header + chunks) và metadata.json (tóm tắt an toàn)", "Đọc metadata trước khôi phục; metadata không rò rỉ password hay key"],
                ["FR06", "Khôi phục đúng nội dung và cấu trúc", "Giải mã qua Staging .yao-restore-* và hợp nhất vào thư mục đích (hỗ trợ đa nguồn không ghi đè)", "Toàn bộ tệp sau khôi phục khớp byte 100% và đúng cây thư mục"],
                ["FR07", "Xử lý sai mật khẩu, thiếu tệp, tệp sửa/hỏng", "Bắt InvalidTag -> AuthenticationError; từ chối thiếu metadata/header vượt ngưỡng/EOF lỗi/sửa byte", "Mọi lỗi dừng trước bước merge; thư mục đích hoàn toàn sạch sẽ"],
                ["FR08", "Thống kê thời gian sao lưu/khôi phục >= 3 mức", "benchmark.py đo 4 mức (1, 10, 50, 100 MiB) tách riêng KDF, Encrypt/Decrypt, Merge + BenchmarkDialog", "Xuất JSON, vẽ biểu đồ hiệu năng và xem trực tiếp trên giao diện GUI"],
            ],
            [1.3, 4.0, 5.4, 5.1],
            font_size=10.5,
        )

        self.add_h2("2.3. Yêu cầu phi chức năng và tiêu chí chất lượng")
        self.add_table(
            "Yêu cầu phi chức năng và tiêu chí kiểm chứng",
            ["Nhóm", "Yêu cầu thiết kế", "Cách kiểm tra và giới hạn"],
            [
                ["Toàn vẹn nguyên tử", "Không để tệp giải mã dở hoặc làm hỏng thư mục đích khi lỗi/trùng tên/hủy", "Tiền kiểm xung đột + Staging .yao-restore-* và tệp .tmp + fsync"],
                ["Bảo mật bộ nhớ & SQL", "Giải phóng khóa phiên sau tác vụ; chống SQLi và CSV Formula Injection", "finally: del key; truy vấn tham số ?; hàm _sanitize_csv_cell() + 30 test tự động"],
                ["Xác thực & Chống dò", "Không cho brute-force cục bộ hoặc giả mạo callback trình duyệt", "Khóa 5 lần sai/300s (login_attempts); state CSRF & PKCE S256 một lần"],
                ["Hiệu năng streaming", "Xử lý tệp lớn ổn định theo khối 1 MiB, không dồn toàn bộ vào RAM", "Đo 4 mức 1–100 MiB trên hỗn hợp dữ liệu nhị phân/văn bản; đạt >315 MiB/s ở 100 MiB"],
                ["Khả dụng giao diện", "Tiếng Việt rõ ràng, giao diện sáng/tối, luồng nền QThread không đơ", "6 ảnh chụp giao diện thực tế (Tổng quan, Sao lưu, Khôi phục, Lịch sử, Cài đặt, Hiệu năng)"],
                ["Phân tích tĩnh & phụ thuộc", "Không chứa lỗ hổng mã hóa/tiến trình nguy hiểm; tương thích thư viện", "bandit (0 cảnh báo / 6.154 LOC), ruff (0 lỗi) và pip check"],
            ],
            [3.2, 6.0, 6.6],
            font_size=10.5,
        )

        self.add_h2("2.4. Tác nhân, phạm vi quyền và sơ đồ Use Case")
        self.add_rich_paragraph(
            "Hệ thống vận hành trên máy trạm với một tác nhân chính là Người dùng cục bộ đã xác thực phiên "
            "cùng hai tác nhân ngoài là Nhà cung cấp định danh Google OAuth 2.0 (khi người dùng chọn đăng nhập "
            "Google PKCE) và Hệ điều hành / Ổ đĩa lưu trữ (nơi kiểm tra quyền R/W, quét phân vùng WSL2/USB và thực "
            "hiện các thao tác ghi nguyên tử). Người dùng chưa mở khóa tài khoản không được phép đi vào không gian "
            "sao lưu, khôi phục hay đọc lịch sử tác vụ."
        )
        self.add_figure(
            "diagram_3_use_case.png",
            "Biểu đồ Use Case tổng quát của hệ thống Yao v0.2.0.",
            width_cm=14.6,
        )
        self.add_table(
            "Phân định tác nhân và phạm vi quyền thao tác trong Yao",
            ["Tác nhân / Trạng thái", "Hành động được phép", "Hành động bị ngăn chặn"],
            [
                ["Người dùng chưa đăng nhập", "Mở AuthDialog, đăng ký/đăng nhập cục bộ hoặc mở Google OAuth PKCE qua LocalAuthServer", "Truy cập trang Tổng quan, Sao lưu, Khôi phục, Lịch sử hoặc Cài đặt"],
                ["Người dùng đã mở khóa", "Quét nguồn, cấp/thu hồi quyền thiết bị, tạo bản sao, khôi phục, xem/xuất CSV lịch sử, chạy Benchmark", "Sao lưu lồng vào chính thư mục nguồn; khôi phục đè lên thư mục bản sao; ghi vào đường dẫn chưa cấp quyền"],
                ["Hệ điều hành / Thiết bị", "Kiểm tra khả năng đọc/ghi thực tế, báo dung lượng trống và khóa quyền truy cập hệ thống", "Tự động bỏ qua symlink khi sao lưu và báo lỗi ngay nếu phát hiện symlink tại đường dẫn đích khi khôi phục"],
            ],
            [3.8, 6.2, 5.8],
        )

        self.add_h2("2.5. Đặc tả Use Case Tạo bản sao mã hóa (UC03)")
        self.add_table(
            "Đặc tả Use Case UC03 — Tạo bản sao lưu có mã hóa",
            ["Thành phần", "Nội dung đặc tả UC03"],
            [
                ["Tác nhân chính", "Người dùng đã mở khóa ứng dụng và được cấp quyền đọc nguồn / ghi đích"],
                ["Tiền điều kiện", "Có ít nhất một đường dẫn nguồn hợp lệ; thư mục đích chưa tồn tại; đích nằm ngoài mọi thư mục nguồn; mật khẩu khác rỗng và khớp ô xác nhận"],
                ["Dữ liệu đầu vào", "Danh sách nguồn (tệp/thư mục/ổ đĩa), đường dẫn thư mục đích mới, chuỗi mật khẩu"],
                ["Luồng chính", "1. Kiểm tra tiền điều kiện và quyền R/W -> 2. Tạo thư mục tạm .yao-backup-* -> 3. Sinh salt 16B & dẫn xuất khóa 256-bit bằng Argon2id -> 4. Ghi MAGIC 'YAO1', Header JSON vào data.enc.tmp -> 5. Duyệt cây nguồn, mã hóa từng khối 1 MiB bằng AES-256-GCM + AAD + nonce 96-bit riêng -> 6. Ghi marker EOF 'E', fsync -> 7. Tạo metadata.json không chứa khóa/mật khẩu -> 8. os.replace() xuất thư mục bản sao và ghi log lịch sử SQLite"],
                ["Ngoại lệ & Xử lý", "Thiếu quyền/nguồn, đích đã tồn tại, đích lồng trong nguồn, người dùng bấm Hủy -> xóa sạch .yao-backup-* tạm thời, giữ nguyên dữ liệu nguồn, ghi trạng thái 'failed'/'cancelled'"],
                ["Hậu điều kiện thành công", "Xuất hiện thư mục chứa duy nhất data.enc và metadata.json; key bị xóa trong khối finally"],
                ["Kiểm thử liên quan", "test_backup_and_restore_directory, test_empty_password_rejected_without_archive, test_backup_inside_source_and_restore_into_backup_rejected, test_existing_backup_folder_and_missing_metadata_rejected, test_cancel_during_backup_cleans_temporary_artifacts_only, test_folder_metadata_and_archive_header_never_leak_secrets"],
            ],
            [3.8, 12.0],
            font_size=10.5,
        )

        self.add_h2("2.6. Đặc tả Use Case Khôi phục dữ liệu (UC04)")
        self.add_table(
            "Đặc tả Use Case UC04 — Khôi phục dữ liệu qua Staging và kiểm tra toàn vẹn",
            ["Thành phần", "Nội dung đặc tả UC04"],
            [
                ["Tác nhân chính", "Người dùng đã mở khóa và chọn thư mục bản sao chứa data.enc + metadata.json"],
                ["Tiền điều kiện", "Đích khôi phục tách biệt hoàn toàn với thư mục chứa bản sao; metadata.json đúng lược đồ; người dùng có quyền đọc bản sao và ghi thư mục đích"],
                ["Dữ liệu đầu vào", "Thư mục bản sao, mật khẩu giải mã, thư mục đích, tùy chọn xử lý trùng tên (dừng hoặc ghi đè)"],
                ["Luồng chính", "1. Kiểm tra metadata.json & quyền ghi -> 2. Đọc MAGIC 'YAO1' & Header JSON (<=128 KiB), kiểm ngưỡng KdfParams chống DoS -> 3. Argon2id dẫn xuất lại khóa 256-bit -> 4. Giải mã từng bản ghi qua AES-256-GCM + AAD ghi vào Staging .yao-restore-* -> 5. Kiểm tra marker 'E' (không có byte thừa) và đối chiếu kích thước expected_sizes -> 6. Tiền kiểm xung đột tên và symlink trên toàn cây đích -> 7. Hợp nhất _merge_staging() sang thư mục đích, xóa Staging và xóa key"],
                ["Ngoại lệ mật mã & đường dẫn", "Sai mật khẩu / sửa 1 bit bản mã hoặc AAD -> AuthenticationError; Header quá lớn/tham số KdfParams sai ngưỡng/EOF sai/sai kích thước -> InvalidArchiveError; Path traversal ../ hoặc symlink đích -> UnsafePathError; Trùng tệp đích -> FileExistsError"],
                ["Hậu điều kiện thất bại", "Xóa toàn bộ thư mục .yao-restore-*; thư mục đích giữ nguyên trạng 100% không có tệp khôi phục dở dang"],
                ["Kiểm thử liên quan", "test_wrong_password_is_rejected, test_modified_archive_is_rejected, test_trailing_data_after_end_marker_rejected, test_kdf_params_anti_dos_bounds_and_forged_header_rejected, test_unsafe_relative_paths_rejected_against_traversal, test_existing_file_and_partial_restore_conflict_protection"],
            ],
            [3.8, 12.0],
            font_size=10.5,
        )

        self.add_h2("2.7. Hoạt động kiểm tra đa lớp và các nhánh từ chối")
        self.add_rich_paragraph(
            "Điểm cốt lõi tạo nên sự khác biệt giữa giải pháp mật mã học thuật và một tiện ích giải nén thông "
            "thường nằm ở thứ tự sắp xếp các cổng kiểm tra (Security Gates) trước khi đụng vào thư mục đích của "
            "người dùng. Yao thực hiện kiểm tra từ lớp ngoài (điều kiện thư mục, metadata) tới lớp bảo vệ tài "
            "nguyên (HEADER_LIMIT, ngưỡng KdfParams chống DoS), tiếp đến xác thực mật mã từng bản ghi qua AES-256-GCM "
            "+ AAD và cuối cùng mới kiểm tra toàn vẹn luồng ('E', kích thước tệp, xung đột tên, symlink) trước "
            "pha hợp nhất Staging. Hình 4 minh họa chi tiết chuỗi cổng kiểm tra và các ngoại lệ dừng sớm."
        )
        self.add_figure(
            "diagram_4_verify_gate.png",
            "Chuỗi cổng kiểm tra (Security Gates) theo thứ tự thực thi trước khi hợp nhất dữ liệu vào thư mục đích.",
            width_cm=15.0,
        )

        self.add_h2("2.8. Biểu đồ trình tự và tính nguyên tử (Staging + Merge)")
        self.add_rich_paragraph(
            "Nếu ứng dụng giải mã trực tiếp từng chunk lên thư mục đích của người dùng, một lỗi sai thẻ GCM "
            "hoặc lỗi trùng tên xuất hiện ở tệp thứ 50 trong tổng số 100 tệp sẽ để lại 49 tệp khôi phục nửa vời "
            "gây nhiễm dữ liệu hiện hữu. Biểu đồ trình tự ở Hình 5 thể hiện cách Yao cô lập toàn bộ quá trình "
            "giải mã vào thư mục đệm ẩn .yao-restore-* và chỉ thực hiện _merge_staging() sau khi mọi chữ ký thẻ "
            "GCM, kích thước tệp, điểm kết thúc 'E' và kiểm tra symlink đều vượt qua 100%."
        )
        self.add_figure(
            "diagram_5_sequence.png",
            "Biểu đồ trình tự quá trình khôi phục nguyên tử qua Staging và giải phóng khóa an toàn.",
            width_cm=15.0,
        )

        self.add_h2("2.9. Quy tắc xử lý xung đột, hủy tác vụ và thông báo lỗi")
        self.add_table(
            "Các quy tắc xử lý tình huống biên trong sao lưu và khôi phục",
            ["Tình huống", "Quy tắc xử lý trong Yao", "Lý do an toàn"],
            [
                ["Thư mục bản sao đã tồn tại", "Từ chối tạo bản sao mới (FileExistsError)", "Không vô tình ghi đè làm mất bản sao lưu cũ quý giá"],
                ["Thư mục đích nằm bên trong nguồn", "Chặn trước khi quét/mã hóa (ValueError)", "Ngăn vòng lặp đệ quy vô tận tự đọc chính tệp data.enc đang ghi"],
                ["Khôi phục đè lên thư mục bản sao", "Chặn ở restore_folder_backup() (ValueError)", "Bảo vệ gói gốc data.enc và metadata.json không bị tự phá hủy"],
                ["Phát hiện trùng tệp ở chế độ an toàn", "Quét trước toàn bộ Staging vs Đích -> nâng FileExistsError", "Ngăn trạng thái khôi phục dở dang nửa cũ nửa mới"],
                ["Đích chứa liên kết tượng trưng (symlink)", "Chặn bằng kiểm tra đệ quy toàn đường dẫn tổ tiên -> UnsafePathError", "Ngăn tấn công bẻ hướng ghi tệp ra ngoài thư mục đích"],
                ["Người dùng nhấn Hủy giữa chừng", "Kiểm tra Cancelled -> xóa sạch .tmp/.yao-backup-*/.yao-restore-*", "Không để sót bản sao lỗi hoặc thư mục tạm trên ổ đĩa"],
                ["Gặp tệp/thư mục không đủ quyền đọc", "Bỏ qua mục lỗi quyền và tăng bộ đếm skipped", "Không làm sập toàn bộ tác vụ sao lưu ổ đĩa chứa thư mục hệ thống"],
            ],
            [4.2, 5.8, 5.8],
            font_size=10.5,
        )

        self.add_h2("2.10. Mô hình đe dọa, rủi ro và ranh giới bảo vệ")
        self.add_rich_paragraph(
            "Mọi hệ thống bảo mật đều tồn tại ranh giới rõ ràng giữa phạm vi thuật toán bảo vệ được và những giả "
            "định tin cậy ngoài biên hệ điều hành. Bảng 14 trình bày ma trận phân tích mối đe dọa – hậu quả – cơ "
            "chế phòng vệ hiện có và phần còn giới hạn để làm rõ trung thực phạm vi của Yao v0.2.0."
        )
        self.add_table(
            "Ma trận mối đe dọa, cơ chế phòng vệ và ranh giới bảo vệ của Yao",
            ["Mối đe dọa / Tấn công", "Hậu quả tiềm tàng", "Cơ chế phòng vệ trong Yao", "Giới hạn / Ranh giới còn lại"],
            [
                ["Đọc trộm data.enc / lộ file sao lưu", "Lộ dữ liệu cá nhân nhạy cảm", "AES-256-GCM + khóa dẫn xuất từ Argon2id kèm salt 128-bit riêng", "Không bảo vệ nếu người dùng tự đặt mật khẩu yếu dễ đoán (ví dụ < 8 ký tự)"],
                ["Sửa bit ciphertext, tráo chunk, cắt đuôi tệp", "Khôi phục ra dữ liệu sai hỏng hoặc bị chèn mã độc", "Thẻ GCM 128-bit kèm AAD gắn header + metadata từng chunk; marker EOF 'E'; Staging", "Không thay thế bản sao dự phòng đa bản nếu cả data.enc lẫn bản gốc đều hỏng vật lý"],
                ["Giả mạo header KDF đòi RAM lớn (DoS)", "Treo ứng dụng, cạn kiệt bộ nhớ khi mở bản sao lạ", "HEADER_LIMIT = 128 KiB và chặn ngưỡng KdfParams (m <= 1 GiB, t <= 20, p <= 16)", "Không thể bảo vệ nếu hệ thống khác dùng phần cứng quá yếu < 64 MiB RAM trống"],
                ["Path Traversal / Zip Slip (../) & Symlink", "Ghi đè tệp hệ thống ngoài thư mục đích", "_safe_relative_path() chặn .., \\, /, NUL, '.'; kiểm symlink tổ tiên", "Phụ thuộc việc hệ điều hành không thay đổi symlink song song sau lúc merge"],
                ["Brute-force form đăng nhập cục bộ", "Dò mật khẩu mở khóa giao diện trên localhost", "Argon2id + khóa 5 lần sai trong 300s (login_attempts) + CSRF state", "Kẻ tấn công có quyền mở tệp trên ổ đĩa vẫn có thể dò offline nếu có quyền đọc state.sqlite3"],
                ["SQL Injection & CSV Formula Injection", "Phá hủy bảng SQLite hoặc chạy lệnh Excel khi mở CSV", "Mọi truy vấn SQL dùng tham số ?; _sanitize_csv_cell() thêm nháy đơn trước =,+,-,@,\\t,\\r,\\n", "Người có quyền sửa trực tiếp tệp state.sqlite3 từ ngoài ứng dụng không bị chặn bởi app"],
                ["Chiếm quyền Root / Mất mật khẩu gốc", "Đọc bộ nhớ RAM lúc giải mã hoặc mất quyền truy cập bản sao", "finally: del key giải phóng tham chiếu Python; cảnh báo không khôi phục nếu quên mật khẩu", "Không có backdoor khôi phục mật khẩu; nếu OS đã bị rootkit, mật khẩu nhập từ bàn phím không còn an toàn"],
            ],
            [3.2, 3.2, 5.0, 4.4],
            font_size=10.0,
        )

        self.add_h2("2.11. Kế hoạch thực hiện và tiêu chí bàn giao")
        self.add_rich_paragraph(
            "Dự án được triển khai bám sát lộ trình ba giai đoạn kiểm tra của học phần: Giai đoạn 1 xây dựng nền "
            "tảng phân tích, mô hình YAO1, kiến trúc 3 tầng và bộ khung chạy được; Giai đoạn 2 tích hợp đầy đủ "
            "Argon2id + AES-256-GCM + Staging, xác thực cục bộ và OAuth PKCE cùng xử lý ngoại lệ đầu vào; Giai "
            "đoạn 3 hoàn thiện giao diện PySide6, bổ sung đo hiệu năng 4 mức, bảo vệ nâng cao (rate limit, chống CSV "
            "injection, test vector NIST/RFC), tinh gọn bộ kiểm thử tập trung hoàn toàn vào 30 ca bảo mật và biên "
            "soạn báo cáo hoàn chỉnh."
        )

        # CHƯƠNG 3
        self.add_chapter("CHƯƠNG 3. THIẾT KẾ HỆ THỐNG")
        self.add_h2("3.1. Kiến trúc tổng thể 3 tầng")
        self.add_rich_paragraph(
            "Yao áp dụng kiến trúc phân tầng rõ ràng nhằm tách biệt giao diện đồ họa (ui/), lớp logic nghiệp vụ "
            "và mật mã thuần (yao/), và lớp lưu trữ bền vững (SQLite + tệp nhị phân YAO1). Toàn bộ các tác vụ "
            "nặng (quét cây thư mục, dẫn xuất khóa Argon2id, mã hóa/giải mã AES-256-GCM, đo Benchmark) đều chạy trên "
            "luồng nền QThread thông qua TaskWorker để vòng lặp giao diện PySide6 không bao giờ bị đóng băng và luôn "
            "tiếp nhận tín hiệu Hủy tác vụ đúng thời điểm."
        )
        self.add_figure(
            "diagram_6_architecture.png",
            "Kiến trúc triển khai 3 tầng của ứng dụng desktop Yao v0.2.0 trên máy trạm.",
            width_cm=15.0,
        )

        self.add_h2("3.2. Thiết kế cơ sở dữ liệu quan hệ SQLite")
        self.add_rich_paragraph(
            "Trạng thái cục bộ được lưu trong tệp state.sqlite3 tại thư mục dữ liệu chuẩn của người dùng "
            "(ví dụ ~/.local/share/Yao/state.sqlite3 trên Linux/WSL2) thông qua lớp StateStore trong yao/state.py. "
            "Mô hình gồm 5 bảng chính: users, device_permissions, login_attempts, history và settings. Phương thức "
            "_ensure_history_columns() tự động kiểm tra PRAGMA table_info(history) khi khởi tạo để nâng cấp trơn tru "
            "các tệp cơ sở dữ liệu cũ (từ v0.1.0 chưa có các cột ngữ cảnh mới như session_name, app_version, "
            "device_id, username, source) mà không làm mất lịch sử của người dùng."
        )
        self.add_figure(
            "diagram_7_erd.png",
            "Sơ đồ cấu trúc 5 bảng dữ liệu trong cơ sở dữ liệu cục bộ state.sqlite3.",
            width_cm=15.0,
        )

        self.add_h2("3.3. Từ điển dữ liệu tài khoản, phân quyền thiết bị và chống dò mật khẩu")
        self.add_table(
            "Từ điển dữ liệu các bảng users, device_permissions và login_attempts",
            ["Bảng / Trường", "Kiểu SQLite", "Ràng buộc và ý nghĩa nghiệp vụ"],
            [
                ["users.id", "INTEGER", "Khóa chính tự tăng nội bộ"],
                ["users.username", "TEXT", "UNIQUE, NOT NULL; chuẩn hóa strip().casefold() chống trùng hoa/thường"],
                ["users.password_salt", "TEXT", "NOT NULL; salt ngẫu nhiên 16 byte mã hóa Base64 riêng từng tài khoản"],
                ["users.password_hash", "TEXT", "NOT NULL; bản băm Argon2id 32 byte dạng Base64 (không lưu mật khẩu gốc)"],
                ["users.kdf_params", "TEXT", "NOT NULL; JSON lưu time_cost, memory_cost_kib, parallelism, hash_length"],
                ["users.created_at", "TEXT", "NOT NULL; mốc thời gian tạo tài khoản dạng ISO-8601 kèm múi giờ"],
                ["device_permissions.id", "INTEGER", "Khóa chính bản ghi cấp quyền"],
                ["(username, device_id, scope, path)", "TEXT", "Ràng buộc UNIQUE; tách quyền scope='read'|'write' theo từng thiết bị SHA-256"],
                ["device_permissions.granted_at", "TEXT", "NOT NULL; thời điểm người dùng bấm phê duyệt trên PermissionDialog"],
                ["login_attempts.(username, source_key, attempted_at)", "TEXT / INTEGER", "Lưu từng lần đăng nhập sai theo cặp username + IP nguồn (index idx_login_attempts_lookup); tự xóa bản ghi quá cửa sổ 300s"],
            ],
            [4.5, 2.5, 8.8],
            font_size=10.5,
        )

        self.add_h2("3.4. Từ điển dữ liệu nhật ký lịch sử và cấu hình hệ thống")
        self.add_table(
            "Từ điển dữ liệu các bảng history và settings",
            ["Bảng / Trường", "Kiểu SQLite", "Ý nghĩa và vai trò kiểm vết"],
            [
                ["history.id", "INTEGER", "Khóa chính bản ghi lịch sử"],
                ["history.created", "TEXT", "Thời điểm hoàn tất/lỗi (ISO-8601 có offset múi giờ hệ thống)"],
                ["history.kind", "TEXT", "Loại tác vụ: 'backup' (Sao lưu) hoặc 'restore' (Khôi phục)"],
                ["history.destination", "TEXT", "Đường dẫn lưu bản sao hoặc thư mục đích khôi phục"],
                ["history.source", "TEXT", "Danh sách nguồn dữ liệu được sao lưu hoặc bản sao nguồn khôi phục"],
                ["history.status", "TEXT", "Trạng thái cuối: 'success', 'failed' hoặc 'cancelled'"],
                ["history.files / bytes / seconds", "INT / INT / REAL", "Số lượng tệp, tổng dung lượng byte và thời gian thực thi (giây)"],
                ["history.message", "TEXT", "Thông báo kết quả hoặc lý do lỗi chi tiết"],
                ["history.session_name / app_version", "TEXT", "Tên phiên làm việc (vd session-...) và phiên bản ứng dụng (Yao 0.2.0)"],
                ["history.device_id / username", "TEXT", "Định danh SHA-256 thiết bị và tài khoản thực hiện tại thời điểm ghi"],
                ["settings.key / value", "TEXT / TEXT", "Cặp khóa/giá trị JSON lưu thư mục mặc định, theme, tùy chọn xóa mật khẩu và google_client_id"],
            ],
            [4.5, 2.5, 8.8],
            font_size=10.5,
        )

        self.add_h2("3.5. Thiết kế định dạng nhị phân data.enc (YAO1) và metadata.json")
        self.add_rich_paragraph(
            "Mỗi thư mục bản sao do create_folder_backup() tạo ra gồm hai tệp đồng hành: metadata.json chứa thông "
            "tin mô tả tóm tắt phục vụ xem trước nhanh trên giao diện Khôi phục (số tệp, số thư mục, tổng dung "
            "lượng gốc, ngày tạo, nguồn gốc) tuyệt đối không chứa mật khẩu hay khóa giải mã; và data.enc chứa toàn "
            "bộ luồng dữ liệu nhị phân tuân thủ đặc tả YAO1 được chi tiết hóa trong Bảng 17."
        )
        self.add_table(
            "Đặc tả cấu trúc nhị phân của tệp data.enc (YAO1) và metadata.json",
            ["Thành phần", "Kích thước / Định dạng", "Nội dung & Quy tắc xác minh"],
            [
                ["MAGIC", "4 byte cố định", "Chuỗi byte b'YAO1'; sai định danh từ chối ngay InvalidArchiveError"],
                ["header_size", "U32 Big-endian (4 byte)", "Độ dài Header JSON tính bằng byte; phải <= HEADER_LIMIT (128 KiB)"],
                ["Header JSON", "UTF-8 compact JSON", "Gồm format='YAO', version=1, created_at, source_name, source_names, chunk_size, cipher='AES-256-GCM', kdf={name:'argon2id', salt, params}"],
                ["Bản ghi 'D' / 'F'", "Biến thiên (luồng liên tiếp)", "1B kind + U32 len(path) (<=32 KiB) + path UTF-8 + U64 size + U32 chunk_idx + U32 len(pt) + 12B Nonce + (len(pt)+16)B Ciphertext+Tag GCM"],
                ["AAD cho từng bản ghi", "Không ghi ra đĩa (tính đồng thời)", "HeaderJSON + b'\\n' + b'|'.join([kind, path, size, idx, len(pt)]); dùng kiểm tra thẻ Tag 16B"],
                ["EOF Marker", "1 byte cuối b'E'", "Đánh dấu kết thúc hợp lệ; đọc thêm 1 byte phải trả rỗng (b''), ngược lại báo có trailing data lạ"],
                ["metadata.json", "UTF-8 JSON <= 128 KiB", "format='Yao backup folder', version=1, payload='data.enc', files, directories, bytes, created_at, sources"],
            ],
            [3.2, 3.6, 9.0],
            font_size=10.5,
        )

        self.add_h2("3.6. Thiết kế giao thức xác thực cục bộ và OAuth 2.0 PKCE")
        self.add_table(
            "Các tuyến (Routes) của máy chủ xác thực cục bộ LocalAuthServer (127.0.0.1)",
            ["Phương thức & Đường dẫn", "Tham số / Xác thực", "Hành vi & Đáp ứng"],
            [
                ["GET /auth?state=...", "Kiểm tra hmac.compare_digest(req_state, server.state)", "Hiển thị giao diện Đăng nhập / Tạo tài khoản / nút Đăng nhập Google; sai state trả HTTP 403"],
                ["POST /auth/login", "Body <= 16 KiB, CSRF state, username, password", "Kiểm tra lockout 5 lần/300s theo client IP; xác minh Argon2id; đúng sinh callback code một lần"],
                ["POST /auth/register", "Body <= 16 KiB, CSRF state, username, password, confirm", "Kiểm tra hợp lệ username/độ mạnh, băm Argon2id salt riêng, lưu SQLite và cấp callback code"],
                ["GET /callback?state=...&code=...", "Kiểm tra state; _codes.pop(code, None)", "Mã code chỉ dùng được đúng một lần; đánh thức on_authenticated(username) mở khóa GUI"],
                ["GET /oauth/google/callback", "Kiểm tra google_state; đổi authorization_code với PKCE code_verifier", "Xác minh qua Google Token/UserInfo HTTPS; tạo/khớp người dùng cục bộ theo email và mở khóa app"],
            ],
            [4.0, 5.2, 6.6],
            font_size=10.5,
        )

        self.add_h2("3.7. Thiết kế xử lý ngoại lệ và phân tầng trạng thái nhất quán")
        self.add_table(
            "Phân tầng ngoại lệ bảo mật (yao/errors.py) và xử lý nhất quán",
            ["Lớp ngoại lệ / Lỗi", "Điều kiện phát sinh", "Tác động lên dữ liệu & trạng thái"],
            [
                ["InvalidArchiveError", "Thiếu MAGIC 'YAO1', Header > 128 KiB, KdfParams vượt ngưỡng DoS, thiếu marker 'E', sai expected_sizes, thiếu metadata.json", "Dừng trước hợp nhất; xóa thư mục .yao-restore-* (hoặc không tạo); ghi lịch sử 'failed'"],
                ["AuthenticationError", "Thẻ xác thực GCM không khớp (InvalidTag) do sai mật khẩu hoặc bản mã/AAD bị chỉnh sửa", "Dừng ngay tại chunk lỗi, xóa key & Staging; báo rõ 'Mật khẩu sai hoặc bản sao lưu đã bị thay đổi'"],
                ["UnsafePathError", "Đường dẫn chứa ../, \\, ký tự NUL, rỗng, '.' hoặc thư mục đích chứa symlink", "Chặn ngay tại _safe_relative_path() hoặc _merge_staging(); đích nguyên vẹn"],
                ["TaskCancelledError", "Người dùng nhấn nút Hủy trong lúc quét, sao lưu hoặc khôi phục", "Xóa tệp/thư mục tạm đang xử lý; dữ liệu đích & nguồn không đổi; ghi log 'cancelled'"],
                ["FileExistsError / ValueError", "Thư mục bản sao đã tồn tại, trùng tên tại đích, mật khẩu rỗng, đích lồng vào nguồn", "Từ chối sớm trước pha ghi chính; giữ nguyên tệp đích đang có"],
            ],
            [3.6, 5.8, 6.4],
            font_size=10.5,
        )

        self.add_h2("3.8. Thiết kế bảo vệ đầu vào, bộ nhớ, SQLite và xuất CSV")
        self.add_rich_paragraph(
            "Toàn bộ truy vấn CSDL trong yao/state.py (bao gồm tạo người dùng, kiểm tra khóa đăng nhập sai, ghi "
            "lịch sử và cấp/thu hồi quyền thiết bị) sử dụng cơ chế ràng buộc tham số dấu chấm hỏi '?' của sqlite3, "
            "ngăn chặn triệt để mọi chuỗi đầu vào chứa ký tự điều khiển SQL như nháy đơn hay dấu chấm phẩy phá vỡ "
            "câu lệnh. Khóa phiên dẫn xuất từ Argon2id chỉ sống trong phạm vi khối try...finally và được xóa tham "
            "chiếu (del key) ngay khi hoàn tất hoặc gặp ngoại lệ."
        )
        self.add_rich_paragraph(
            "Ở tầng xuất báo cáo, hàm _export_history() trong ui/main_window.py xuất tệp CSV dùng mã hóa UTF-8 BOM "
            "(utf-8-sig) hiển thị chuẩn tiếng Việt trong Excel/LibreOffice với 7 dòng siêu dữ liệu đầu trang "
            "(ứng dụng, phiên xuất báo cáo, ngày giờ kèm múi giờ UTC, thiết bị xuất, tài khoản xuất, đường dẫn tệp "
            "CSV xuất, tổng số bản ghi) và 19 cột chi tiết. Mọi giá trị chuỗi đều đi qua hàm _sanitize_csv_cell() "
            "tự động chèn dấu nháy đơn phía trước nếu chuỗi (sau khi cắt khoảng trắng đầu) bắt đầu bằng '=', '+', "
            "'-', '@', '\\t', '\\r' hoặc '\\n' để vô hiệu hóa tấn công CSV Formula Injection."
        )

        self.add_h2("3.9. Thiết kế giao diện người dùng và trải nghiệm sử dụng")
        self.add_rich_paragraph(
            "Giao diện desktop PySide6 (ui/) hỗ trợ chế độ Sáng/Tối, thanh điều hướng năm trang chức năng (Tổng "
            "quan, Sao lưu, Khôi phục, Lịch sử, Cài đặt), bộ đếm thời gian thực trên thanh bên cùng các hộp thoại "
            "chuyên biệt: AuthDialog (mở khóa ban đầu), PermissionDialog (phê duyệt quyền Đọc/Ghi theo đường dẫn "
            "trên thiết bị), DeviceInspectorDialog (kiểm tra danh sách ổ đĩa gắn ngoài / phân vùng WSL2) và "
            "BenchmarkDialog (đo hiệu năng 4 mức trực tiếp). Tại trang Sao lưu, thanh đo độ mạnh mật khẩu theo thang "
            "0–100 (evaluate_password_strength() phân 4 mức: Yếu, Trung bình, Mạnh, Rất mạnh) giúp người dùng chọn "
            "mật khẩu an toàn ngay trước khi tạo bản sao."
        )

        # CHƯƠNG 4
        self.add_chapter("CHƯƠNG 4. TRIỂN KHAI, KIỂM THỬ VÀ ĐÁNH GIÁ")
        self.add_h2("4.1. Môi trường triển khai và cấu trúc mã nguồn sau tinh gọn")
        self.add_rich_paragraph(
            f"Hệ thống được kiểm chứng trên nền tảng {val_meta['platform']} với {val_meta['logical_cpus']} luồng "
            f"CPU logic, Python {val_meta['python'].split()[0]}, các thư viện cốt lõi argon2-cffi 25.1.0, "
            "cryptography 45.0.7 và PySide6 6.12.1. Theo yêu cầu hoàn thiện sạch sẽ mã nguồn, toàn bộ các tệp và "
            "thư mục kiểm thử thừa phục vụ thử nghiệm giao diện đồ họa, đóng cửa sổ hay kiểm thử chức năng rời "
            "(test_ui.py, probe_ui_close.py, test_functional.py, test_folder_backup.py cùng 15 thư mục kết quả cũ) "
            "đã được loại bỏ; các kiểm thử bảo mật thiết yếu được hợp nhất chặt chẽ vào bộ kiểm thử bảo mật gồm 3 "
            "mô-đun độc lập (tổng cộng 30 ca test)."
        )
        self.add_table(
            "Cấu trúc mã nguồn cốt lõi và bộ kiểm thử bảo mật của Yao v0.2.0",
            ["Thành phần / Tệp", "Nhóm vai trò", "Chức năng chính khi trình diễn / bảo vệ"],
            [
                ["app.py", "Điểm khởi chạy", "Khởi tạo giao diện PySide6 thông qua ui.main_window.run()"],
                ["yao/crypto.py", "Lõi mật mã", "Argon2id KdfParams (kèm ngưỡng chống DoS), AES-256-GCM, đo độ mạnh mật khẩu 0–100"],
                ["yao/archive.py", "Đóng gói YAO1", "create_backup/restore_backup streaming 1 MiB, AAD, Staging .yao-restore-*, _safe_relative_path, chặn symlink"],
                ["yao/folder_backup.py", "Gói thư mục", "Đóng gói data.enc + metadata.json; cấm ghi đè bản sao cũ hoặc khôi phục ngược vào thư mục bản sao"],
                ["yao/auth.py", "Xác thực & PKCE", "Xác thực Argon2id, khóa brute-force 5/300s, LocalAuthServer CSRF state, Google OAuth 2.0 PKCE"],
                ["yao/permissions.py & devices.py", "Thiết bị & Quyền", "Định danh thiết bị SHA-256, tiền kiểm quyền R/W, quét ổ đĩa Linux/WSL2/USB"],
                ["yao/state.py", "CSDL SQLite", "StateStore 5 bảng dùng ? binding, di trú lược đồ history, đếm login_attempts"],
                ["ui/*.py", "Giao diện Desktop", "MainWindow, các trang chức năng, Dialog xác thực/quyền/thiết bị/Benchmark, xuất CSV an toàn"],
                ["benchmark.py", "Đo hiệu năng", "Đo 4 mức 1, 10, 50, 100 MiB phân rã KDF/Encrypt/Decrypt/Merge và xuất benchmark_results.json"],
                ["tests/test_archive.py (8 ca)", "Kiểm thử mật mã", "Test vector NIST SP 800-38D & RFC 9106, sửa ciphertext, sai mật khẩu, byte dư sau EOF"],
                ["tests/test_auth_permissions.py (10 ca)", "Kiểm thử xác thực", "Đăng ký/đăng nhập/đổi mật khẩu, lockout 5/300s, CSRF, Google PKCE, quyền R/W thiết bị"],
                ["tests/test_security_controls.py (12 ca)", "Kiểm thử bảo mật hệ thống", "Path Traversal, KDF DoS bounds, SQLi SQLite, CSV Formula Injection, Staging/xung đột, rò rỉ khóa"],
            ],
            [4.5, 3.2, 8.1],
            font_size=10.0,
        )

        self.add_h2("4.2. Hướng dẫn cài đặt và vận hành cục bộ")
        self.add_table(
            "Quy trình cài đặt và chạy kiểm chứng ứng dụng Yao trên máy trạm",
            ["Bước", "Lệnh / Thao tác thực hiện", "Kết quả mong đợi"],
            [
                ["1", "python3 -m venv .venv && .venv/bin/pip install -r requirements.txt", "Cài đặt thành công PySide6, cryptography và argon2-cffi"],
                ["2", ".venv/bin/python -m unittest discover -s tests -v", "Chạy toàn bộ 30 ca kiểm thử bảo mật và trả về OK (0 failures, 0 errors)"],
                ["3", ".venv/bin/python app.py", "Hiện màn hình khởi động Splash, mở AuthDialog đăng ký/đăng nhập lần đầu"],
                ["4", "Trong app: chọn nguồn -> nhập mật khẩu mạnh -> Tạo bản sao", "Sinh thư mục chứa data.enc + metadata.json và lưu log vào Lịch sử"],
                ["5", "Chọn Khôi phục -> nhập mật khẩu -> Khôi phục dữ liệu", "Giải mã kiểm chứng từng chunk qua Staging, hợp nhất 100% đúng nội dung"],
                ["6", "Lịch sử -> Xuất CSV; hoặc Tổng quan -> Thống kê hiệu năng", "Xuất báo cáo CSV 19 cột chống công thức độc hại và bảng đo 4 mức dung lượng"],
            ],
            [1.3, 7.6, 6.9],
            font_size=10.5,
        )

        self.add_h2("4.3. Kết quả triển khai giao diện Tổng quan và Quản trị thiết bị")
        self.add_rich_paragraph(
            "Trang Tổng quan đóng vai trò trung tâm giám sát trạng thái mật mã Argon2id · AES-256-GCM, hiển thị "
            "định danh thiết bị hiện tại (mã SHA-256 rút gọn), tài khoản đang mở khóa, số lượng bản sao hoàn tất, "
            "biểu đồ hoạt động 7 ngày gần nhất và trạng thái các phân vùng ổ đĩa kèm nút truy cập nhanh hộp thoại "
            "Quét thiết bị / Thống kê hiệu năng."
        )
        self.add_figure(
            "tong-quan.png",
            "Giao diện Tổng quan của Yao v0.2.0 hiển thị thông tin thiết bị, tác vụ hoàn tất và tình trạng ổ đĩa.",
            width_cm=14.8,
        )

        self.add_h2("4.4. Kết quả triển khai quy trình Sao lưu, Đo độ mạnh mật khẩu và Khôi phục")
        self.add_rich_paragraph(
            "Trang Sao lưu cho phép chọn đa nguồn, quét thống kê trước kích thước và cập nhật tức thời thanh đo "
            "độ mạnh mật khẩu từ 0 đến 100 điểm trước khi khóa người dùng tạo bản sao. Trang Khôi phục hỗ trợ đọc "
            "metadata.json độc lập ở bước 1 trước khi người dùng chọn thư mục đích và chế độ xử lý xung đột tên tệp."
        )
        self.add_figure(
            "sao-luu.png",
            "Giao diện Sao lưu với thanh đo độ mạnh mật khẩu (100/100 – Rất mạnh) và tùy chọn nguồn đa đường dẫn.",
            width_cm=14.4,
        )
        self.add_figure(
            "khoi-phuc.png",
            "Giao diện Khôi phục dữ liệu với bước đọc thông tin bản sao (metadata.json) và chọn chính sách trùng tên.",
            width_cm=14.4,
        )

        self.add_h2("4.5. Kết quả triển khai Lịch sử, Xuất CSV và Cài đặt hệ thống")
        self.add_rich_paragraph(
            "Trang Lịch sử liệt kê đầy đủ nhật ký theo tài khoản và thiết bị, đồng thời cung cấp nút Xuất CSV an "
            "toàn qua bộ lọc chống tiêm công thức. Trang Cài đặt cho phép lưu cấu hình mặc định, quản lý tùy chọn "
            "Google OAuth Client ID, đổi mật khẩu tài khoản cục bộ và thu hồi nhanh các quyền Đọc/Ghi đã cấp trên "
            "thiết bị hiện tại."
        )
        self.add_figure(
            "lich-su.png",
            "Giao diện Lịch sử tác vụ với chức năng dùng lại bản sao và xuất tệp CSV đầy đủ ngữ cảnh phiên.",
            width_cm=14.4,
        )
        self.add_figure(
            "cai-dat.png",
            "Giao diện Cài đặt mặc định, quản trị tài khoản cục bộ/Google OAuth PKCE và thu hồi quyền thiết bị.",
            width_cm=14.4,
        )

        self.add_h2("4.6. Kết quả kiểm thử bảo mật tự động (30/30 ca đạt)")
        self.add_rich_paragraph(
            "Bộ kiểm thử bảo mật sau khi loại bỏ các bài test giao diện/chức năng thừa được thực thi lại thông qua "
            "công cụ xác thực cục bộ (kết quả lưu tại document/minh_chung/local-validation-20261227T131145Z/tests.json). "
            "Toàn bộ 30 ca kiểm thử trên cả 3 mô-đun đều đạt trong 2,674 giây với 0 lỗi (errors) và 0 thất bại (failures)."
        )
        self.add_table(
            "Kết quả nhóm kiểm thử mật mã và định dạng YAO1 (tests/test_archive.py – 8 ca)",
            ["STT", "Tên ca kiểm thử", "Mục đích kiểm chứng", "Kết quả"],
            [
                ["01", "test_nist_sp800_38d_aes_256_gcm_test_vectors", "Đối chiếu AES-256-GCM với Test Case 15 & 16 của NIST SP 800-38D (cả trường hợp AAD đúng/sai)", "Đạt"],
                ["02", "test_rfc9106_argon2id_vector_and_cross_implementation", "Đối chiếu Argon2id với RFC 9106 mục 5.3 và kiểm chéo OpenSSL/Rust", "Đạt"],
                ["03", "test_backup_and_restore_directory", "Đóng gói thư mục bằng Argon2id + AES-256-GCM và khôi phục đối chiếu từng byte", "Đạt"],
                ["04", "test_wrong_password_is_rejected", "Khôi phục bằng mật khẩu sai bị chặn tại cổng GCM, không tạo bản rõ", "Đạt"],
                ["05", "test_modified_archive_is_rejected", "Đảo 1 bit trong phần bản mã data.enc bị AuthenticationError từ chối", "Đạt"],
                ["06", "test_empty_file_is_preserved", "Tệp 0 byte vẫn được mã hóa, gắn AAD và xác thực toàn vẹn chính xác", "Đạt"],
                ["07", "test_trailing_data_after_end_marker_rejected", "Nối thêm dữ liệu sau marker 'E' bị InvalidArchiveError từ chối", "Đạt"],
                ["08", "test_password_strength_scoring_and_timings_breakdown", "Đánh giá thang điểm 0–100 và ghi nhận phân rã timings KDF/IO/Merge", "Đạt"],
            ],
            [1.1, 6.2, 6.8, 1.7],
            font_size=10.0,
        )
        self.add_table(
            "Kết quả nhóm kiểm thử xác thực, phân quyền và thiết bị (tests/test_auth_permissions.py – 10 ca)",
            ["STT", "Tên ca kiểm thử", "Mục đích kiểm chứng", "Kết quả"],
            [
                ["09", "test_register_authenticate_and_change_password", "Đăng ký tài khoản mới, xác thực đúng/sai mật khẩu và đổi mật khẩu Argon2id", "Đạt"],
                ["10", "test_login_rate_limiting_and_reset_on_success", "Khóa tạm thời sau 5 lần đăng nhập sai trong 300s và xóa bộ đếm khi đúng", "Đạt"],
                ["11", "test_local_auth_server_register_and_single_use_callback", "Chặn sai CSRF state (403), mã callback chỉ dùng một lần và kích hoạt mở khóa", "Đạt"],
                ["12", "test_preflight_permissions_and_persistent_grants", "Phân tách scope read/write gắn device_id SHA-256 trong StateStore", "Đạt"],
                ["13", "test_preflight_reports_missing_or_unreadable_source", "Báo lỗi nguồn thiếu hoặc không có quyền đọc trước khi khởi tạo tác vụ", "Đạt"],
                ["14", "test_open_url_in_browser_uses_detected_chrome_executable", "Ưu tiên trình duyệt phát hiện an toàn mà không dùng shell tùy tiện", "Đạt"],
                ["15", "test_open_url_in_browser_falls_back_when_chrome_absent", "Cơ chế dự phòng mở trình duyệt mặc định khi vắng mặt Chrome", "Đạt"],
                ["16", "test_device_profile_includes_real_machine_metadata", "Kiểm chứng hồ sơ thiết bị hostname, hệ điều hành và mã fingerprint 12 hexa", "Đạt"],
                ["17", "test_google_oauth_pkce_url_and_callback_flow", "Sinh PKCE code_challenge S256, xác thực google_state và đổi token Google", "Đạt"],
                ["18", "test_storage_device_classification_and_host_usb_ssd_hdd_detection", "Phân loại chính xác USB, SSD/NVMe, HDD và phân vùng WSL2", "Đạt"],
            ],
            [1.1, 6.2, 6.8, 1.7],
            font_size=10.0,
        )
        self.add_table(
            "Kết quả nhóm kiểm thử kiểm soát bảo mật hệ thống (tests/test_security_controls.py – 12 ca)",
            ["STT", "Tên ca kiểm thử", "Mục đích kiểm chứng", "Kết quả"],
            [
                ["19", "test_empty_password_rejected_without_archive", "Từ chối mật khẩu rỗng, không sinh tệp sao lưu không mã hóa", "Đạt"],
                ["20", "test_missing_source_or_archive_rejected_without_partial_output", "Nguồn hoặc bản sao không tồn tại không tạo tệp/thư mục đích rác", "Đạt"],
                ["21", "test_backup_inside_source_and_restore_into_backup_rejected", "Ngăn tạo bản sao bên trong nguồn hoặc khôi phục ngược vào thư mục bản sao", "Đạt"],
                ["22", "test_unsafe_relative_paths_rejected_against_traversal", "Chặn tất cả biến thể Path Traversal: ../, /etc/passwd, C:\\..., ký tự NUL, '.'", "Đạt"],
                ["23", "test_existing_file_and_partial_restore_conflict_protection", "Bảo toàn tệp cũ và chứng minh tính nguyên tử Staging khi tệp thứ 2 trùng tên", "Đạt"],
                ["24", "test_existing_backup_folder_and_missing_metadata_rejected", "Từ chối ghi đè thư mục bản sao sẵn có hoặc khôi phục khi thiếu metadata.json", "Đạt"],
                ["25", "test_folder_metadata_and_archive_header_never_leak_secrets", "Xác nhận metadata.json và phần rõ data.enc không lộ mật khẩu hay khóa", "Đạt"],
                ["26", "test_cancel_during_backup_cleans_temporary_artifacts_only", "Hủy tác vụ giữa chừng tự xóa sạch .yao-backup-* tạm thời", "Đạt"],
                ["27", "test_scan_isolates_unreadable_subdirectory", "Cô lập thư mục bị khóa quyền POSIX chmod 000 mà không làm gián đoạn quét", "Đạt"],
                ["28", "test_kdf_params_anti_dos_bounds_and_forged_header_rejected", "Chặn KdfParams giả mạo vượt ngưỡng DoS và từ chối header vượt 128 KiB / sai magic", "Đạt"],
                ["29", "test_state_store_resists_sql_injection_payloads", "Chèn payload SQLi vào username/source/destination; cả 5 bảng SQLite an toàn nguyên vẹn", "Đạt"],
                ["30", "test_csv_formula_injection_neutralized", "Vô hiệu hóa các chuỗi mở đầu bằng =, +, -, @, \\t, \\r, \\n và khoảng trắng dẫn công thức", "Đạt"],
            ],
            [1.1, 6.2, 6.8, 1.7],
            font_size=10.0,
        )

        self.add_h2("4.7. Đối chiếu Vector chuẩn quốc tế (NIST SP 800-38D, RFC 9106) và phân tích tĩnh")
        self.add_rich_paragraph(
            "Bên cạnh các ca kiểm thử nghiệp vụ, độ đúng đắn thuật toán được chứng minh độc lập bằng hai bộ test "
            "vector chuẩn quốc tế: Test Case 15 (bản rõ 64 byte, AAD rỗng) và Test Case 16 (bản rõ 60 byte, AAD 20 "
            "byte) của NIST SP 800-38D cho AES-256-GCM; cùng vector mục 5.3 trong RFC 9106 (salt 16 byte 0x02, "
            "32 byte mật khẩu 0x01, t=3, p=4, m=32 KiB, AD 12 byte 0x04, secret 8 byte 0x03) và đối chiếu chéo hai "
            "triển khai argon2-cffi vs cryptography cho Argon2id. Kết quả so khớp chính xác toàn bộ 32 byte đầu ra."
        )
        self.add_rich_paragraph(
            "Về chất lượng mã nguồn và an toàn phần mềm, quét bằng ruff trên toàn bộ mã nguồn sản phẩm (yao/, ui/, "
            "app.py, benchmark.py) ghi nhận 0 cảnh báo. Quét bảo mật tĩnh bằng bandit 1.9.4 trên 6.154 dòng mã "
            "ghi nhận 0 cảnh báo (CONFIDENCE/SEVERITY ở mức 0 toàn bộ; có 2 vị trí ngoại lệ có chú thích giải thích "
            "rõ trong yao/devices.py đối với lệnh PowerShell cố định shell=False để liệt kê ổ đĩa vật lý khi chạy WSL2)."
        )

        self.add_h2("4.8. Đánh giá hiệu năng đa mức dung lượng (1–100 MiB) và giao diện thống kê")
        self.add_rich_paragraph(
            "Thử nghiệm hiệu năng được thực hiện bằng benchmark.py trên tập dữ liệu hỗn hợp (50% dữ liệu nhị phân "
            "ngẫu nhiên + 50% văn bản có cấu trúc CSV) qua 4 mức 1, 10, 50 và 100 MiB. Bảng 25 trình bày số liệu "
            "đo đã lưu trong reports/benchmark_results.json (được BenchmarkDialog nạp hiển thị trực tiếp tại "
            "Hình 14) và biểu đồ trực quan tại Hình 13; lần chạy đối chứng độc lập trong thư mục xác thực sau tinh "
            "gọn (local-validation-20261227T131145Z/benchmark.json) cũng đạt 100% bytes_match ở cả 4 mức với "
            "thông lượng tối đa 316,60 MiB/s sao lưu và 284,14 MiB/s khôi phục ở mốc 100 MiB."
        )
        b_rows = []
        for row in bench["rows"]:
            b_rows.append([
                f"{row['size_mib']} MiB",
                f"{row['backup_kdf_seconds']:.4f}",
                f"{row['backup_encrypt_io_seconds']:.4f}",
                f"{row['backup_seconds']:.4f} ({row['backup_mib_per_sec']:.2f} MiB/s)",
                f"{row['restore_kdf_seconds']:.4f}",
                f"{row['restore_decrypt_staging_seconds']:.4f} + {row['restore_merge_seconds']:.4f}",
                f"{row['restore_seconds']:.4f} ({row['restore_mib_per_sec']:.2f} MiB/s)",
                "100% Khớp" if row["bytes_match"] else "Lỗi",
            ])
        self.add_table(
            "Số liệu đo hiệu năng phân rã 4 mức dung lượng (reports/benchmark_results.json)",
            ["Dung lượng", "KDF Lưu (s)", "Mã hóa + I/O (s)", "Tổng Lưu", "KDF Hồi (s)", "Giải mã + Merge (s)", "Tổng Hồi", "Toàn vẹn"],
            b_rows,
            [1.6, 1.6, 1.9, 2.7, 1.6, 2.3, 2.7, 1.4],
            font_size=9.5,
        )
        self.add_rich_paragraph(
            "Nhận xét kỹ thuật: Thời gian dẫn xuất khóa Argon2id duy trì gần như hằng định (~0,091–0,107 giây mỗi lượt "
            "không phụ thuộc kích thước dữ liệu). Vì thế ở mức 1 MiB, chi phí KDF chiếm tới ~91,7% tổng thời gian "
            "sao lưu (0,1032s / 0,1125s), khiến thông lượng hiệu dụng chỉ đạt 8,89 MiB/s. Khi dung lượng tăng lên "
            "50 MiB và 100 MiB, chi phí KDF được chia đều nên thông lượng AES-256-GCM luồng tăng vọt đạt "
            "333,08 MiB/s khi sao lưu và 317,42 MiB/s khi khôi phục, chứng minh hiệu quả rõ rệt của kiến trúc "
            "streaming 1 MiB kết hợp tăng tốc phần cứng."
        )
        self.add_figure(
            "benchmark_chart.png",
            "Biểu đồ so sánh thời gian xử lý và thông lượng trung bình của Yao ở 4 mức 1, 10, 50 và 100 MiB.",
            width_cm=15.0,
        )
        self.add_figure(
            "hieu-nang.png",
            "Hộp thoại Thống kê & Phân rã Hiệu năng tích hợp trực tiếp trong giao diện Yao.",
            width_cm=14.4,
        )

        self.add_h2("4.9. Đối chiếu tiêu chí lần 1")
        self.add_table(
            "Ma trận đối chiếu minh chứng theo bộ tiêu chí Lần 1 (10 tiêu chí)",
            ["STT", "Tiêu chí đánh giá Lần 1", "Minh chứng trong sản phẩm và báo cáo"],
            [
                ["1", "Xác định mục tiêu dự án", "Phần Mở đầu: phân tích bài toán sao lưu cá nhân, mục tiêu và Bảng 2 kết quả bàn giao"],
                ["2", "Phân tích yêu cầu chức năng", "Mục 2.2 (Bảng 8: FR01–FR08) và sơ đồ Use Case UC01–UC06 (Hình 3)"],
                ["3", "Phân tích yêu cầu bảo mật", "Mục 1.1 (Bảng 3) và Mục 2.10 (Bảng 14 ma trận rủi ro & ranh giới bảo vệ)"],
                ["4", "Lựa chọn thuật toán mật mã", "Mục 1.3–1.5: lý do chọn Argon2id + AES-256-GCM + AAD thay cho MD5/PBKDF2/ECB/CBC"],
                ["5", "Thiết kế kiến trúc hệ thống", "Mục 3.1 (Hình 6): kiến trúc 3 tầng ui/, yao/, SQLite + gói YAO1"],
                ["6", "Thiết kế quy trình xử lý dữ liệu", "Mục 2.7–2.8 (Hình 4 cổng kiểm tra và Hình 5 trình tự Staging + Merge)"],
                ["7", "Thiết kế lưu trữ dữ liệu", "Mục 3.2–3.5 (Hình 7 ERD 5 bảng SQLite và Bảng 15–17 cấu trúc YAO1/metadata.json)"],
                ["8", "Xây dựng giao diện ban đầu", "Mục 3.9 và các ảnh giao diện thực tế tại mục 4.3–4.5 (Hình 8–12)"],
                ["9", "Xây dựng và chạy được nền tảng", "Môi trường .venv + PySide6/cryptography/argon2-cffi chạy trực tiếp app.py"],
                ["10", "Báo cáo tiến độ và giải thích thiết kế", "Mục 2.11 và cách phân tách các lớp bảo vệ có thể kiểm chứng độc lập"],
            ],
            [1.1, 4.8, 9.9],
            font_size=10.5,
        )

        self.add_h2("4.10. Đối chiếu tiêu chí lần 2")
        self.add_table(
            "Ma trận đối chiếu minh chứng theo bộ tiêu chí Lần 2 (10 tiêu chí)",
            ["STT", "Tiêu chí đánh giá Lần 2", "Minh chứng thực thi có thể chạy lại"],
            [
                ["1", "Hoàn thiện các chức năng đầu vào", "Kiểm soát chọn nguồn/đích, chặn mật khẩu rỗng, đếm nguồn quét và kiểm tra quyền R/W"],
                ["2", "Tích hợp thư viện mật mã", "cryptography (AESGCM), argon2-cffi (Argon2id low-level), secrets/os.urandom, hmac.compare_digest"],
                ["3", "Triển khai chức năng mật mã chính", "create_backup / encrypt_chunk tạo bản sao chuẩn YAO1 kèm Header JSON + AAD + EOF 'E'"],
                ["4", "Triển khai chức năng xác minh/khôi phục", "restore_backup / decrypt_chunk kiểm tra tag GCM, expected_sizes và giải mã qua Staging"],
                ["5", "Quản lý khóa và tham số bảo mật", "Salt 16B & Nonce 12B ngẫu nhiên riêng mỗi bản sao/chunk; finally: del key; chặn KdfParams DoS"],
                ["6", "Tích hợp mật mã vào quy trình nghiệp vụ", "Thanh đo độ mạnh mật khẩu và luồng QThread trên GUI nối trực tiếp tới yao/archive.py & folder_backup.py"],
                ["7", "Xử lý đầu vào không hợp lệ", "Ca test 19–22, 24, 28: từ chối mật khẩu rỗng, thiếu metadata, header giả, ../ traversal"],
                ["8", "Phát hiện xác minh thất bại", "Ca test 04–07: sai mật khẩu, sửa 1 bit bản mã, thêm byte cuối sau 'E' đều bị chặn trước Merge"],
                ["9", "Kiểm thử chức năng mật mã (>=3 kịch bản)", "Bộ 30 ca kiểm thử bảo mật tự động (test_archive, test_auth_permissions, test_security_controls)"],
                ["10", "Trình diễn tiến độ và giải thích mã nguồn", "Phụ lục A kịch bản trình diễn; giải thích chi tiết hàm derive_key, _record_aad và _merge_staging"],
            ],
            [1.1, 4.8, 9.9],
            font_size=10.5,
        )

        self.add_h2("4.11. Đối chiếu tiêu chí lần 3 và thang điểm quy đổi")
        self.add_rich_paragraph(
            "Mỗi lần kiểm tra theo quy định bộ đề tài gồm 10 tiêu chí, tối đa 1 điểm cho mỗi tiêu chí theo 5 mức "
            "quy đổi (1,00; 0,75; 0,50; 0,25; 0,00) với gợi ý trọng số 30%–30%–40%. Việc điểm số chính thức thuộc "
            "thẩm quyền chấm của giảng viên hướng dẫn dựa trên minh chứng trình diễn và hỏi đáp phản biện; báo cáo "
            "chỉ cung cấp bảng đối chiếu đầy đủ vị trí minh chứng."
        )
        self.add_table(
            "Ma trận đối chiếu minh chứng theo bộ tiêu chí Lần 3 (10 tiêu chí)",
            ["STT", "Tiêu chí đánh giá Lần 3", "Minh chứng bàn giao hoàn chỉnh"],
            [
                ["1", "Hoàn thiện chức năng ứng dụng", "FR01–FR08 hoạt động đầy đủ: sao lưu/khôi phục đa nguồn, lịch sử, CSV, cài đặt, quét ổ đĩa"],
                ["2", "Hoàn thiện giao diện và khả năng sử dụng", "5 trang chính + 4 hộp thoại PySide6 tiếng Việt, theme Sáng/Tối, thanh đo độ mạnh mật khẩu"],
                ["3", "Đảm bảo tính đúng đắn thuật toán mật mã", "Khớp test vector NIST SP 800-38D (TC15/16) và RFC 9106 (§5.3); benchmark 100% khớp byte"],
                ["4", "Đảm bảo an toàn quản lý khóa và dữ liệu", "Khóa dẫn xuất không lưu đĩa, del key; chống SQLi/CSV injection; lockout đăng nhập 5/300s"],
                ["5", "Kiểm thử chức năng thông thường", "Sao lưu/khôi phục thư mục giữ cấu trúc, tệp rỗng, đa mức dung lượng 1–100 MiB (test 03, 06, 08)"],
                ["6", "Kiểm thử tình huống mất an toàn (>=3)", "30 ca kiểm thử bảo mật (sai mật khẩu, sửa ciphertext, chèn đuôi, traversal, DoS KDF, SQLi, CSV)"],
                ["7", "Phân tích kết quả và giới hạn an toàn", "Mục 2.10, 4.8 và 4.12 nêu rõ phân tích KDF/IO và các giới hạn về mất mật khẩu / quyền root"],
                ["8", "Hoàn thiện mã nguồn và hướng dẫn triển khai", "Cấu trúc thư mục tinh gọn sau xóa file test thừa; requirements.txt, benchmark.py, bảng hướng dẫn"],
                ["9", "Hoàn thiện báo cáo dự án", "Báo cáo 4 chương đầy đủ sơ đồ, từ điển dữ liệu, ánh xạ giáo trình, kiểm chứng và phụ lục"],
                ["10", "Trình diễn và trả lời phản biện", "Phụ lục A kịch bản trình diễn thực tế trên một máy kèm 8 câu hỏi trọng tâm"],
            ],
            [1.1, 4.8, 9.9],
            font_size=10.5,
        )

        self.add_h2("4.12. Vận hành an toàn, sao lưu cấu hình và các giới hạn còn lại")
        self.add_rich_paragraph(
            "Khi sử dụng lâu dài, người dùng cần lưu ý giữ nguyên cả cặp tệp data.enc và metadata.json trong mỗi "
            "thư mục bản sao (thiếu một trong hai tệp thì bước đọc siêu dữ liệu sẽ từ chối khôi phục). Tệp trạng "
            "thái state.sqlite3 chỉ lưu danh sách tài khoản băm Argon2id, quyền thiết bị và lịch sử tác vụ — việc "
            "mất state.sqlite3 không làm mất khả năng khôi phục bản sao lưu miễn là người dùng vẫn nhớ mật khẩu giải mã."
        )
        self.add_rich_paragraph(
            "Bốn giới hạn kỹ thuật được nêu thẳng thắn để phân biệt với hướng mở rộng tương lai: (1) Python quản lý "
            "bộ nhớ tự động nên lệnh del key giải phóng tham chiếu đối tượng Python chứ chưa xóa vật lý mức vùng "
            "nhớ C/mlock; (2) ứng dụng thuần cục bộ nên chưa tích hợp sao lưu đồng bộ đám mây hoặc thay đổi khóa "
            "không giải mã lại toàn bộ gói; (3) trên môi trường WSL2, quét ổ đĩa vật lý gắn ngoài phụ thuộc lệnh "
            "PowerShell của máy chủ Windows; (4) không tồn tại cơ chế 'quên mật khẩu' cho gói đã mã hóa bằng "
            "mật khẩu mất."
        )

        # KẾT LUẬN
        self.add_chapter("KẾT LUẬN")
        self.add_rich_paragraph(
            "Dự án đã xây dựng và hoàn thiện công cụ sao lưu và khôi phục dữ liệu có mã hóa Yao (v0.2.0) đáp ứng "
            "đầy đủ tám yêu cầu của Đề tài 2. Kiến trúc phần mềm kết hợp Argon2id (t=3, m=64 MiB, p=2), luồng "
            "AES-256-GCM theo chunk 1 MiB gắn AAD và cơ chế Staging nguyên tử giúp vừa xử lý hiệu quả tập dữ liệu "
            "lớn (đạt 333,08 MiB/s sao lưu ở mức 100 MiB và khớp 100% từng byte), vừa ngăn chặn toàn bộ rủi ro "
            "giả mạo bản mã, cắt xén dữ liệu, DoS tham số header hay ghi đè ngoài ý muốn lên thư mục đích."
        )
        self.add_rich_paragraph(
            "Sau khi tinh gọn loại bỏ các tệp kiểm thử giao diện và chức năng trùng lặp, toàn bộ 30 ca kiểm thử bảo "
            "mật chuyên sâu đều đạt 100% (bao gồm test vector NIST SP 800-38D và RFC 9106, chống Path Traversal, "
            "SQL Injection, CSV Formula Injection và brute-force đăng nhập), song song với kết quả 0 cảnh báo từ "
            "ruff và bandit trên 6.154 dòng mã. Các giới hạn về vòng đời đối tượng bytes trong Python và tính "
            "không thể khôi phục khi mất mật khẩu đã được phân tích trung thực, làm cơ sở vững chắc cho hướng phát "
            "triển tiếp theo như bọc khóa bằng mô-đun phần cứng/TPM hoặc đồng bộ hóa gói YAO1 lên lưu trữ đám mây."
        )

        # TÀI LIỆU THAM KHẢO
        self.add_chapter("TÀI LIỆU THAM KHẢO")
        refs = [
            "Giáo trình Học phần Mật mã học và Chứng thực điện tử (tài liệu nội bộ khóa học: Bài 1 – Tổng quan về An toàn thông tin và Mật mã học, Bài 4 – Mật mã khối, Bài 7 – Hàm băm và Mã xác thực thông điệp, Bài 9 – Giao thức bảo mật và Ứng dụng thực tế).",
            "Đề tài dự án học phần Mật mã học (mục Đề tài 2 trong tệp ĐỀ TÀI DỰ ÁN HỌC PHẦN MẬT MÃ HỌC.docx; kết hợp bộ tiêu chí đánh giá 3 lần kiểm tra của học phần trong document/nguon/de_tai_16_25.docx).",
            "National Institute of Standards and Technology (NIST). 'Specification for the Advanced Encryption Standard (AES).' FIPS PUB 197, 2001.",
            "Dworkin, M. 'Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and GMAC.' NIST SP 800-38D, 2007.",
            "Biryukov, A., Dinu, D., và Khovratovich, D. 'Argon2: Memory-Hard Function for Password Hashing and Proof-of-Work Applications.' RFC 9106, 2021.",
            "Sakimura, N., Bradley, J., và Agarwal, N. 'Proof Key for Code Exchange by OAuth Public Clients (PKCE).' RFC 7636, 2015.",
            "Python Cryptography Authority (PyCA). 'cryptography — Authenticated Encryption (AESGCM).' Tài liệu thư viện chính thức.",
            "Hynek Schlawack. 'argon2-cffi — Argon2 Password Hashing for Python.' Tài liệu thư viện chính thức.",
            "Tài liệu tham khảo cấu trúc trình bày: Báo cáo mẫu Đề tài 3 cùng học phần (tham khảo bố cục bìa, mục lục, danh sách bảng/hình vẽ, bốn chương và phụ lục; mọi số liệu, mã nguồn và kết quả kiểm thử trong báo cáo này thuộc hoàn toàn về dự án Yao v0.2.0).",
        ]
        for idx, ref in enumerate(refs, start=1):
            self.add_rich_paragraph(f"[{idx}]  {ref}", space_after=5)

        # PHỤ LỤC A
        self.add_chapter("PHỤ LỤC A. KỊCH BẢN TRÌNH DIỄN VÀ TÁI LẬP")
        self.add_h2("A.1. Kịch bản trình diễn đầy đủ trên một máy")
        self.add_bullet("Khởi chạy .venv/bin/python app.py, giới thiệu màn hình mở khóa cục bộ và thử nhập sai 5 lần liên tiếp để minh họa khóa tạm thời 300 giây, sau đó đăng nhập đúng (hoặc dùng Google PKCE nếu có Client ID).", lead_bold="Bước 1 (Xác thực & Chống dò): ")
        self.add_bullet("Trên trang Tổng quan, mở Thiết bị & Bộ nhớ để đối chiếu định danh thiết bị SHA-256 và danh sách ổ đĩa được phát hiện.", lead_bold="Bước 2 (Giám sát thiết bị): ")
        self.add_bullet("Sang trang Sao lưu, chọn thư mục tài liệu hỗn hợp, bấm Quét nguồn, nhập mật khẩu mạnh quan sát thanh đo đạt 100/100 và tạo bản sao lưu mới (phê duyệt quyền R/W khi hộp thoại hiện lên).", lead_bold="Bước 3 (Sao lưu mã hóa): ")
        self.add_bullet("Mở thư mục bản sao cho hội đồng xem chỉ có data.enc và metadata.json; mở metadata.json chứng minh không lộ mật khẩu/khóa.", lead_bold="Bước 4 (Kiểm tra cấu trúc gói): ")
        self.add_bullet("Chuyển sang trang Khôi phục, nhập sai mật khẩu để quan sát từ chối ngay; sau đó khôi phục đúng sang thư mục mới và so khớp tệp gốc.", lead_bold="Bước 5 (Khôi phục & Lỗi mật khẩu): ")
        self.add_bullet("Vào Lịch sử xuất tệp CSV mở xem 19 cột ngữ cảnh; mở Thống kê hiệu năng trên Tổng quan để xem bảng phân rã 1–100 MiB và chạy lệnh unittest chạy lại 30 ca kiểm thử bảo mật.", lead_bold="Bước 6 (CSV, Benchmark & Security Tests): ")

        self.add_h2("A.2. Câu hỏi trọng tâm khi bảo vệ")
        qas = [
            ("1. Vì sao không chỉ dùng SHA-256 hoặc PBKDF2 để dẫn xuất khóa từ mật khẩu?",
             "SHA-256 quá nhanh trên GPU và không làm chậm kẻ dò mật khẩu; PBKDF2 lặp CPU nhưng tốn rất ít RAM nên dễ tăng tốc bằng ASIC. Yao dùng Argon2id (64 MiB RAM, t=3, p=2) kèm salt 16 byte riêng cho mỗi bản sao để chống cả CPU/GPU song song lẫn tấn công kênh kề."),
            ("2. Vì sao chọn AES-256-GCM thay vì AES-CBC?",
             "AES-CBC chỉ mã hóa mà không tự xác thực toàn vẹn, đòi hỏi đệm PKCS#7 và dễ dính tấn công Padding Oracle nếu cài đặt ghép MAC sai thứ tự. AES-256-GCM là chế độ AEAD không cần padding, vừa mã hóa tốc độ cao trên luồng 1 MiB vừa gắn thẻ xác thực 128-bit phát hiện mọi sửa đổi."),
            ("3. Cơ chế AAD giải quyết rủi ro gì khi chia nhỏ thành nhiều chunk 1 MiB?",
             "Nếu không có AAD, kẻ tấn công có thể tráo đổi vị trí hai chunk hoặc ghép chunk từ bản sao khác cùng mật khẩu. Nhờ đưa Header JSON và chuỗi kind|path|size|index|len vào AAD, mọi sự tráo chunk hay đổi tên đường dẫn đều bị thẻ GCM từ chối ngay."),
            ("4. Vì sao sinh Nonce 96-bit ngẫu nhiên bằng os.urandom(12) cho từng bản ghi có an toàn?",
             "Mỗi bản sao tạo ra một khóa phiên K mới hoàn toàn nhờ salt 16 byte ngẫu nhiên riêng, và mỗi bản ghi (1 MiB) dùng nonce 96-bit ngẫu nhiên từ CSPRNG hệ điều hành. Do không bao giờ tái sử dụng cùng cặp (khóa, nonce) qua nhiều lần sao lưu khác nhau, xác suất trùng nonce trong một gói là không đáng kể."),
            ("5. Cơ chế Staging khi khôi phục có tác dụng bảo mật gì?",
             "Giải mã trực tiếp vào thư mục đích có nguy cơ làm hỏng tệp cũ hoặc để lại dữ liệu nửa vời nếu chunk cuối bị sửa hỏng. Khôi phục vào thư mục đệm .yao-restore-* và chỉ hợp nhất sau khi kiểm tra tag GCM, marker 'E', expected_sizes, xung đột và symlink bảo đảm tính nguyên tử tuyệt đối."),
            ("6. Nếu tệp data.enc lạ giả mạo header đòi 64 GiB RAM Argon2id thì sao?",
             "Yao đọc Header giới hạn tối đa 128 KiB và ép qua KdfParams.from_dict() chặn cứng m <= 1 GiB, t <= 20, p <= 16, hash_len == 32 trước khi cấp phát bộ nhớ, loại bỏ nguy cơ DoS cạn RAM."),
            ("7. Việc xóa các file test giao diện/chức năng thừa có làm giảm độ tin cậy bảo mật không?",
             "Không. Tất cả ca kiểm thử bảo mật từ các tệp cũ (Path Traversal, chặn lồng nguồn/đích, tính nguyên tử Staging, không rò khóa metadata, cô lập lỗi quyền OS và chống CSV Formula Injection) đã được trích xuất hợp nhất cùng hai ca mới (SQLi và DoS KdfParams) vào tests/test_security_controls.py, tạo thành bộ 30 ca kiểm thử bảo mật tinh gọn đạt 100%."),
            ("8. Người dùng quên mật khẩu bản sao thì công cụ có khôi phục được dữ liệu không?",
             "Không. Do tuân thủ thiết kế mật mã không cửa hậu (zero-knowledge local backup) và không lưu mật khẩu hay khóa ở bất kỳ đâu, mất mật khẩu đồng nghĩa không thể dẫn xuất lại khóa AES-256."),
        ]
        for q, a in qas:
            self.add_rich_paragraph([(q, {"bold": True})], space_before=4, space_after=2)
            self.add_rich_paragraph(a, space_after=5, first_line_cm=0.35)

        self.add_h2("A.3. Danh mục bàn giao và lưu ý hoàn thiện thông tin")
        self.add_rich_paragraph(
            "Bộ bàn giao hiện tại bao gồm toàn bộ mã nguồn sạch sẽ (yao/, ui/, app.py, benchmark.py, scripts/), "
            "30 kịch bản kiểm thử bảo mật tự động (tests/test_archive.py, tests/test_auth_permissions.py, "
            "tests/test_security_controls.py), bằng chứng chạy kiểm chứng và đo hiệu năng mới nhất, bộ ảnh giao diện "
            "v0.2.0 cùng tài liệu báo cáo DOCX hoàn chỉnh tại reports/Bao_cao_Yao.docx."
        )
        self.add_rich_paragraph(
            "Lưu ý trước khi nộp: người thực hiện vui lòng điền đúng thông tin Trường/Khoa, Giảng viên hướng dẫn, "
            "Họ tên, Lớp và Mã sinh viên vào các dòng trống trên trang bìa; khi mở tệp DOCX trên Microsoft Word, "
            "nếu có chỉnh sửa thêm đoạn văn hoặc phân trang, hãy nhấn Ctrl+A rồi F9 để cập nhật trường số trang tự động.",
            space_after=10,
        )

        # Populate exact MỤC LỤC / DANH SÁCH BẢNG / DANH SÁCH HÌNH VẼ if page_map provided
        self._populate_front_lists(toc_anchor, tbl_anchor, fig_anchor)
        self.finalize_footnotes()

    def _insert_dot_line_before(self, anchor_p, label: str, page_str: str, indent_cm: float = 0.0, bold: bool = False):
        p = anchor_p.insert_paragraph_before()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(2.0)
        p.paragraph_format.line_spacing = 1.2
        if indent_cm:
            p.paragraph_format.left_indent = Cm(indent_cm)
        p.paragraph_format.tab_stops.add_tab_stop(
            Cm(15.7), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
        )
        r1 = p.add_run(label)
        self._style_run(r1, size=11.5, bold=bold)
        r_tab = p.add_run("\t")
        self._style_run(r_tab, size=11.5)
        r2 = p.add_run(page_str if page_str else "...")
        self._style_run(r2, size=11.5, bold=bold)

    def _populate_front_lists(self, toc_anchor, tbl_anchor, fig_anchor) -> None:
        for level, title, pg in self.toc_entries:
            self._insert_dot_line_before(
                toc_anchor,
                title,
                pg,
                indent_cm=0.0 if level == 1 else 0.7,
                bold=(level == 1),
            )
        for caption, pg in self.table_entries:
            self._insert_dot_line_before(tbl_anchor, caption, pg)
        for caption, pg in self.figure_entries:
            self._insert_dot_line_before(fig_anchor, caption, pg)

    def save(self, out_path: Path = OUT_PATH) -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        self.doc.save(str(out_path))


DEFAULT_PAGE_MAP: dict[str, str] = {
    "LỜI GIỚI THIỆU": "i",
    "DANH SÁCH BẢNG": "iv",
    "DANH SÁCH HÌNH VẼ": "v",
    "DANH MỤC TỪ VIẾT TẮT": "vi",
    "MỞ ĐẦU": "1",
    "Lý do lựa chọn đề tài": "1",
    "Mục tiêu, phương pháp và phạm vi": "1",
    "CHƯƠNG 1. CƠ SỞ LÝ THUYẾT": "3",
    "1.1. Mô hình hệ thống thông tin cần bảo vệ": "3",
    "1.2. Xác thực, phân quyền thiết bị và xác thực dữ liệu tách lớp": "4",
    "1.3. Hàm dẫn xuất khóa Argon2id và bảo vệ mật khẩu": "5",
    "1.4. Mã hóa khối AES-256 và lựa chọn chế độ xác thực AEAD (GCM)": "6",
    "1.5. Cấu trúc tệp YAO1, Nonce 96-bit và dữ liệu liên kết AAD": "7",
    "1.6. Xác thực trình duyệt cục bộ và giao thức OAuth 2.0 PKCE (S256)": "8",
    "1.7. Định danh thiết bị, hàm băm SHA-256 và giới hạn an toàn": "9",
    "1.8. Công nghệ triển khai và liên hệ với giáo trình": "10",
    "CHƯƠNG 2. KHẢO SÁT VÀ PHÂN TÍCH HỆ THỐNG": "12",
    "2.1. Bối cảnh sử dụng và quy trình nghiệp vụ": "12",
    "2.2. Phân tích yêu cầu chức năng theo Đề tài 2": "12",
    "2.3. Yêu cầu phi chức năng và tiêu chí chất lượng": "13",
    "2.4. Tác nhân, phạm vi quyền và sơ đồ Use Case": "14",
    "2.5. Đặc tả Use Case Tạo bản sao mã hóa (UC03)": "15",
    "2.6. Đặc tả Use Case Khôi phục dữ liệu (UC04)": "16",
    "2.7. Hoạt động kiểm tra đa lớp và các nhánh từ chối": "17",
    "2.8. Biểu đồ trình tự và tính nguyên tử (Staging + Merge)": "18",
    "2.9. Quy tắc xử lý xung đột, hủy tác vụ và thông báo lỗi": "19",
    "2.10. Mô hình đe dọa, rủi ro và ranh giới bảo vệ": "20",
    "2.11. Kế hoạch thực hiện và tiêu chí bàn giao": "20",
    "CHƯƠNG 3. THIẾT KẾ HỆ THỐNG": "22",
    "3.1. Kiến trúc tổng thể 3 tầng": "22",
    "3.2. Thiết kế cơ sở dữ liệu quan hệ SQLite": "22",
    "3.3. Từ điển dữ liệu tài khoản, phân quyền thiết bị và chống dò mật khẩu": "23",
    "3.4. Từ điển dữ liệu nhật ký lịch sử và cấu hình hệ thống": "24",
    "3.5. Thiết kế định dạng nhị phân data.enc (YAO1) và metadata.json": "25",
    "3.6. Thiết kế giao thức xác thực cục bộ và OAuth 2.0 PKCE": "26",
    "3.7. Thiết kế xử lý ngoại lệ và phân tầng trạng thái nhất quán": "26",
    "3.8. Thiết kế bảo vệ đầu vào, bộ nhớ, SQLite và xuất CSV": "27",
    "3.9. Thiết kế giao diện người dùng và trải nghiệm sử dụng": "27",
    "CHƯƠNG 4. TRIỂN KHAI, KIỂM THỬ VÀ ĐÁNH GIÁ": "29",
    "4.1. Môi trường triển khai và cấu trúc mã nguồn sau tinh gọn": "29",
    "4.2. Hướng dẫn cài đặt và vận hành cục bộ": "30",
    "4.3. Kết quả triển khai giao diện Tổng quan và Quản trị thiết bị": "31",
    "4.4. Kết quả triển khai quy trình Sao lưu, Đo độ mạnh mật khẩu và Khôi phục": "31",
    "4.5. Kết quả triển khai Lịch sử, Xuất CSV và Cài đặt hệ thống": "32",
    "4.6. Kết quả kiểm thử bảo mật tự động (30/30 ca đạt)": "34",
    "4.7. Đối chiếu Vector chuẩn quốc tế (NIST SP 800-38D, RFC 9106) và phân tích tĩnh": "37",
    "4.8. Đánh giá hiệu năng đa mức dung lượng (1–100 MiB) và giao diện thống kê": "37",
    "4.9. Đối chiếu tiêu chí lần 1": "39",
    "4.10. Đối chiếu tiêu chí lần 2": "40",
    "4.11. Đối chiếu tiêu chí lần 3 và thang điểm quy đổi": "41",
    "4.12. Vận hành an toàn, sao lưu cấu hình và các giới hạn còn lại": "42",
    "KẾT LUẬN": "43",
    "TÀI LIỆU THAM KHẢO": "44",
    "PHỤ LỤC A. KỊCH BẢN TRÌNH DIỄN VÀ TÁI LẬP": "45",
    "A.1. Kịch bản trình diễn đầy đủ trên một máy": "45",
    "A.2. Câu hỏi trọng tâm khi bảo vệ": "45",
    "A.3. Danh mục bàn giao và lưu ý hoàn thiện thông tin": "47",
    "Bảng 1. Các thuật ngữ và từ viết tắt sử dụng trong báo cáo": "vi",
    "Bảng 2. Mục tiêu, phương pháp và kết quả bàn giao của dự án Yao v0.2.0": "2",
    "Bảng 3. Mô hình mục tiêu an toàn và cơ chế ánh xạ trong Yao v0.2.0": "3",
    "Bảng 4. So sánh các phương pháp dẫn xuất khóa / bảo vệ mật khẩu và lựa chọn Argon2id": "6",
    "Bảng 5. So sánh các chế độ hoạt động mật mã khối và lý do chọn AES-256-GCM": "7",
    "Bảng 6. Các tham số bảo mật trong luồng LocalAuthServer và OAuth 2.0 PKCE": "9",
    "Bảng 7. Ánh xạ kiến thức Giáo trình – Mã nguồn triển khai – Minh chứng kiểm thử": "10",
    "Bảng 8. Phân tích yêu cầu chức năng theo Đề tài 2 và ánh xạ triển khai": "12",
    "Bảng 9. Yêu cầu phi chức năng và tiêu chí kiểm chứng": "13",
    "Bảng 10. Phân định tác nhân và phạm vi quyền thao tác trong Yao": "15",
    "Bảng 11. Đặc tả Use Case UC03 — Tạo bản sao lưu có mã hóa": "15",
    "Bảng 12. Đặc tả Use Case UC04 — Khôi phục dữ liệu qua Staging và kiểm tra toàn vẹn": "16",
    "Bảng 13. Các quy tắc xử lý tình huống biên trong sao lưu và khôi phục": "19",
    "Bảng 14. Ma trận mối đe dọa, cơ chế phòng vệ và ranh giới bảo vệ của Yao": "20",
    "Bảng 15. Từ điển dữ liệu các bảng users, device_permissions và login_attempts": "23",
    "Bảng 16. Từ điển dữ liệu các bảng history và settings": "24",
    "Bảng 17. Đặc tả cấu trúc nhị phân của tệp data.enc (YAO1) và metadata.json": "25",
    "Bảng 18. Các tuyến (Routes) của máy chủ xác thực cục bộ LocalAuthServer (127.0.0.1)": "26",
    "Bảng 19. Phân tầng ngoại lệ bảo mật (yao/errors.py) và xử lý nhất quán": "26",
    "Bảng 20. Cấu trúc mã nguồn cốt lõi và bộ kiểm thử bảo mật của Yao v0.2.0": "29",
    "Bảng 21. Quy trình cài đặt và chạy kiểm chứng ứng dụng Yao trên máy trạm": "30",
    "Bảng 22. Kết quả nhóm kiểm thử mật mã và định dạng YAO1 (tests/test_archive.py – 8 ca)": "34",
    "Bảng 23. Kết quả nhóm kiểm thử xác thực, phân quyền và thiết bị (tests/test_auth_permissions.py – 10 ca)": "35",
    "Bảng 24. Kết quả nhóm kiểm thử kiểm soát bảo mật hệ thống (tests/test_security_controls.py – 12 ca)": "36",
    "Bảng 25. Số liệu đo hiệu năng phân rã 4 mức dung lượng (reports/benchmark_results.json)": "38",
    "Bảng 26. Ma trận đối chiếu minh chứng theo bộ tiêu chí Lần 1 (10 tiêu chí)": "39",
    "Bảng 27. Ma trận đối chiếu minh chứng theo bộ tiêu chí Lần 2 (10 tiêu chí)": "40",
    "Bảng 28. Ma trận đối chiếu minh chứng theo bộ tiêu chí Lần 3 (10 tiêu chí)": "41",
    "Hình 1. Phân công trách nhiệm sáu lớp bảo mật từ xác thực người dùng đến toàn vẹn lưu trữ trong Yao.": "5",
    "Hình 2. Quy trình dẫn xuất khóa Argon2id, tính toán AES-256-GCM với AAD và bố cục nhị phân của data.enc (YAO1).": "8",
    "Hình 3. Biểu đồ Use Case tổng quát của hệ thống Yao v0.2.0.": "14",
    "Hình 4. Chuỗi cổng kiểm tra (Security Gates) theo thứ tự thực thi trước khi hợp nhất dữ liệu vào thư mục đích.": "18",
    "Hình 5. Biểu đồ trình tự quá trình khôi phục nguyên tử qua Staging và giải phóng khóa an toàn.": "19",
    "Hình 6. Kiến trúc triển khai 3 tầng của ứng dụng desktop Yao v0.2.0 trên máy trạm.": "22",
    "Hình 7. Sơ đồ cấu trúc 5 bảng dữ liệu trong cơ sở dữ liệu cục bộ state.sqlite3.": "23",
    "Hình 8. Giao diện Tổng quan của Yao v0.2.0 hiển thị thông tin thiết bị, tác vụ hoàn tất và tình trạng ổ đĩa.": "31",
    "Hình 9. Giao diện Sao lưu với thanh đo độ mạnh mật khẩu (100/100 – Rất mạnh) và tùy chọn nguồn đa đường dẫn.": "32",
    "Hình 10. Giao diện Khôi phục dữ liệu với bước đọc thông tin bản sao (metadata.json) và chọn chính sách trùng tên.": "32",
    "Hình 11. Giao diện Lịch sử tác vụ với chức năng dùng lại bản sao và xuất tệp CSV đầy đủ ngữ cảnh phiên.": "33",
    "Hình 12. Giao diện Cài đặt mặc định, quản trị tài khoản cục bộ/Google OAuth PKCE và thu hồi quyền thiết bị.": "33",
    "Hình 13. Biểu đồ so sánh thời gian xử lý và thông lượng trung bình của Yao ở 4 mức 1, 10, 50 và 100 MiB.": "38",
    "Hình 14. Hộp thoại Thống kê & Phân rã Hiệu năng tích hợp trực tiếp trong giao diện Yao.": "39",
}


def main() -> None:
    page_map = dict(DEFAULT_PAGE_MAP)
    if PAGE_MAP_PATH.exists():
        page_map.update(json.loads(PAGE_MAP_PATH.read_text(encoding="utf-8")))
    builder = ReportBuilder(page_map=page_map)
    builder.build_full_report()
    builder.save(OUT_PATH)
    print(f"Exported {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")
    print(f"Items: {len(builder.toc_entries)} headings, {len(builder.table_entries)} tables, {len(builder.figure_entries)} figures, {len(builder.footnotes)} footnotes")


if __name__ == "__main__":
    main()
