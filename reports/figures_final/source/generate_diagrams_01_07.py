"""Deterministic vector SVG + Draw.io (.drawio) + 3000px High-DPI PNG generator for Figures 1-7.

Typography calibrated directly for A4 Word printable width (15.80 cm = 448 pt):
- Logical SVG canvas width: 1000-1040 units -> 1 unit = 0.431..0.448 pt in Word.
- Body/code font size: 22.0-23.0 px (~9.8-10.3 pt in Word); Card/Zone titles: 23.5-26.0 px (~10.5-11.6 pt in Word).
- PNG rasterized at 3.0x scale (3000-3120 px width, ~480-495 DPI).
- Programmatic QFontMetricsF audit verifies zero text overflow across all 7 diagrams.
"""

from __future__ import annotations

import html
import math
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF, QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path("/home/cyberbount/PY_APP")
OUT_DIAG = ROOT / "reports" / "figures_final" / "diagrams"
OUT_SRC = ROOT / "reports" / "figures_final" / "source"

# Reference academic palette
BURGUNDY = "#672B3D"
BURGUNDY_BG = "#FAF4F6"
CREAM = "#F5EDE4"
SLATE = "#3C424B"
SLATE_LIGHT = "#EEF1F4"
LIGHT_BG = "#FAF8F5"
GREEN = "#23533A"
GREEN_BG = "#F3F8F5"
GREEN_HDR = "#E3EFE8"
AMBER = "#7C4D1E"
AMBER_BG = "#FDF8F2"
AMBER_HDR = "#F6E9D7"
RED = "#8B2635"
RED_BG = "#FDF3F4"
RED_HDR = "#FADCE0"
HASH_BG = "#EDF2F7"
HASH_BORDER = "#334E68"
WHITE = "#FFFFFF"
MUTED = "#525866"

SANS = "DejaVu Sans"
MONO = "JetBrains Mono"


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def measure_px(text: str, family: str, size_px: float, bold: bool = False) -> float:
    font = QFont(family)
    font.setPixelSize(int(round(size_px)))
    font.setBold(bold)
    return QFontMetricsF(font).horizontalAdvance(text)


@dataclass
class DrawioCell:
    cid: str
    value: str
    style: str
    x: float = 0
    y: float = 0
    w: float = 0
    h: float = 0
    vertex: bool = True
    points: list[tuple[float, float]] = field(default_factory=list)


class VectorCanvas:
    def __init__(self, width: int, height: int, name: str):
        self.w = width
        self.h = height
        self.name = name
        self.els: list[str] = [
            f'<rect x="0" y="0" width="{width}" height="{height}" fill="{WHITE}"/>'
        ]
        self.cells: list[DrawioCell] = []
        self._id = 2
        self.overflows: list[str] = []

    def _next_id(self) -> str:
        cid = f"c{self._id}"
        self._id += 1
        return cid

    def _check_fit(self, text: str, max_w: float, family: str, size: float, bold: bool, ctx: str) -> None:
        actual = measure_px(text, family, size, bold)
        if actual > max_w + 2.0:
            self.overflows.append(f"[{self.name}] {ctx}: {actual:.1f}px > {max_w:.1f}px :: {text!r}")

    def zone(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        *,
        fill: str = LIGHT_BG,
        stroke: str = SLATE,
        dashed: bool = False,
        title_size: float = 23.5,
    ) -> str:
        dash_attr = ' stroke-dasharray="9,6"' if dashed else ""
        self.els.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" ry="12" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="2.3"{dash_attr}/>'
        )
        self._check_fit(title, w - 36, SANS, title_size, True, "zone-title")
        self.els.append(
            f'<text x="{x + 18}" y="{y + 34}" font-family="{SANS}" font-size="{title_size}" '
            f'font-weight="bold" fill="{stroke}">{esc(title)}</text>'
        )
        self.els.append(
            f'<line x1="{x + 14}" y1="{y + 47}" x2="{x + w - 14}" y2="{y + 47}" '
            f'stroke="{stroke}" stroke-width="1.2" stroke-opacity="0.35"/>'
        )
        cid = self._next_id()
        d_style = (
            f"rounded=1;whiteSpace=wrap;html=1;verticalAlign=top;align=left;spacingLeft=12;spacingTop=6;"
            f"fillColor={fill};strokeColor={stroke};fontColor={stroke};fontStyle=1;fontSize=15;"
            + ("dashed=1;" if dashed else "")
        )
        self.cells.append(DrawioCell(cid, title, d_style, x, y, w, h))
        return cid

    def card(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        lines: list[tuple[str, str]] | list[str],
        *,
        hdr_fill: str = CREAM,
        body_fill: str = WHITE,
        stroke: str = BURGUNDY,
        badge: str | None = None,
        badge_fill: str | None = None,
        dashed: bool = False,
        double_border: bool = False,
        hdr_h: float = 44,
        title_size: float = 23.0,
        body_size: float = 21.5,
        line_gap: float = 29.0,
    ) -> str:
        dash_attr = ' stroke-dasharray="8,5"' if dashed else ""
        self.els.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" ry="10" '
            f'fill="{body_fill}" stroke="{stroke}" stroke-width="2.2"{dash_attr}/>'
        )
        if double_border:
            self.els.append(
                f'<rect x="{x + 4}" y="{y + 4}" width="{w - 8}" height="{h - 8}" rx="7" ry="7" '
                f'fill="none" stroke="{stroke}" stroke-width="1.1"/>'
            )
        r = 10
        self.els.append(
            f'<path d="M {x+r},{y} H {x+w-r} A {r},{r} 0 0 1 {x+w},{y+r} V {y+hdr_h} '
            f'H {x} V {y+r} A {r},{r} 0 0 1 {x+r},{y} Z" fill="{hdr_fill}" '
            f'stroke="{stroke}" stroke-width="1.6"{dash_attr}/>'
        )

        avail_title_w = w - 28
        if badge:
            bw = measure_px(badge, SANS, 18.5, True) + 22
            avail_title_w -= bw + 12
            bx = x + w - bw - 12
            by = y + (hdr_h - 28) / 2
            bf = badge_fill or stroke
            self.els.append(
                f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="28" rx="6" ry="6" fill="{bf}"/>'
            )
            self.els.append(
                f'<text x="{bx + bw/2:.1f}" y="{by + 20:.1f}" text-anchor="middle" '
                f'font-family="{SANS}" font-size="18.5" font-weight="bold" fill="{WHITE}">{esc(badge)}</text>'
            )

        self._check_fit(title, avail_title_w, SANS, title_size, True, f"card-title({title[:22]})")
        self.els.append(
            f'<text x="{x + 14}" y="{y + hdr_h/2 + title_size*0.36:.1f}" font-family="{SANS}" '
            f'font-size="{title_size}" font-weight="bold" fill="{stroke}">{esc(title)}</text>'
        )

        cy = y + hdr_h + 28
        plain_lines = []
        for entry in lines:
            if isinstance(entry, tuple):
                kind, txt = entry
            else:
                kind, txt = "sans", entry
            fam = MONO if kind == "mono" else SANS
            bold = kind in ("bold", "accent")
            fsize = body_size - 1.0 if kind == "mono" else body_size
            col = BURGUNDY if kind == "accent" else (MUTED if kind == "muted" else SLATE)
            self._check_fit(txt, w - 28, fam, fsize, bold, f"card-body({title[:18]})")
            fw = ' font-weight="bold"' if bold else ""
            self.els.append(
                f'<text x="{x + 14}" y="{cy:.1f}" font-family="{fam}" font-size="{fsize}"{fw} fill="{col}">{esc(txt)}</text>'
            )
            plain_lines.append(txt)
            cy += line_gap

        cid = self._next_id()
        val = f"<b>{esc(title)}</b>" + (f" [{esc(badge)}]" if badge else "") + "<br/>" + "<br/>".join(esc(t) for t in plain_lines)
        d_style = (
            f"rounded=1;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacingLeft=10;spacingTop=6;"
            f"fillColor={body_fill};strokeColor={stroke};fontColor={SLATE};fontSize=13;"
            + ("dashed=1;" if dashed else "")
        )
        self.cells.append(DrawioCell(cid, val, d_style, x, y, w, h))
        return cid

    def pill(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        lines: list[tuple[str, str]] | list[str],
        *,
        fill: str = LIGHT_BG,
        stroke: str = SLATE,
        dashed: bool = False,
        rx: float = 10,
        font_size: float = 21.5,
        center: bool = True,
    ) -> str:
        dash_attr = ' stroke-dasharray="7,5"' if dashed else ""
        self.els.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" ry="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="2.1"{dash_attr}/>'
        )
        n = len(lines)
        line_h = font_size + 7
        start_y = y + (h - n * line_h) / 2 + font_size * 0.84
        plain = []
        for idx, entry in enumerate(lines):
            if isinstance(entry, tuple):
                kind, txt = entry
            else:
                kind, txt = ("bold" if idx == 0 else "sans"), entry
            fam = MONO if kind == "mono" else SANS
            bold = kind in ("bold", "accent_bold")
            col = stroke if kind in ("bold", "accent", "accent_bold") else SLATE
            fsize = font_size - 1.0 if kind == "mono" else font_size
            self._check_fit(txt, w - 24, fam, fsize, bold, "pill")
            fw = ' font-weight="bold"' if bold else ""
            if center:
                self.els.append(
                    f'<text x="{x + w/2:.1f}" y="{start_y + idx*line_h:.1f}" text-anchor="middle" '
                    f'font-family="{fam}" font-size="{fsize}"{fw} fill="{col}">{esc(txt)}</text>'
                )
            else:
                self.els.append(
                    f'<text x="{x + 14:.1f}" y="{start_y + idx*line_h:.1f}" '
                    f'font-family="{fam}" font-size="{fsize}"{fw} fill="{col}">{esc(txt)}</text>'
                )
            plain.append(txt)
        cid = self._next_id()
        d_style = (
            f"rounded=1;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};fontColor={SLATE};fontSize=13;"
            + ("dashed=1;" if dashed else "")
        )
        self.cells.append(DrawioCell(cid, "<br/>".join(esc(t) for t in plain), d_style, x, y, w, h))
        return cid

    def ellipse_uc(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        lines: list[str],
        *,
        fill: str = BURGUNDY_BG,
        stroke: str = BURGUNDY,
        dashed: bool = False,
        font_size: float = 21.0,
    ) -> str:
        dash_attr = ' stroke-dasharray="7,5"' if dashed else ""
        self.els.append(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="2.3"{dash_attr}/>'
        )
        line_h = font_size + 6
        start_y = cy - ((len(lines) - 1) * line_h) / 2 + font_size * 0.35
        for idx, txt in enumerate(lines):
            bold = idx == 0 and txt.startswith("UC")
            # Chord width inside ellipse at +/- line_h/2 is ~1.72 * rx
            self._check_fit(txt, rx * 1.72, SANS, font_size, bold, "usecase-oval")
            fw = ' font-weight="bold"' if bold else ""
            self.els.append(
                f'<text x="{cx}" y="{start_y + idx*line_h:.1f}" text-anchor="middle" '
                f'font-family="{SANS}" font-size="{font_size}"{fw} fill="{SLATE}">{esc(txt)}</text>'
            )
        cid = self._next_id()
        d_style = (
            f"ellipse;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};fontColor={SLATE};fontSize=13;"
            + ("dashed=1;" if dashed else "")
        )
        self.cells.append(DrawioCell(cid, "<br/>".join(esc(t) for t in lines), d_style, cx - rx, cy - ry, rx * 2, ry * 2))
        return cid

    def actor(self, cx: float, top_y: float, lines: list[str], *, stroke: str = BURGUNDY) -> str:
        hy = top_y + 16
        self.els.append(f'<circle cx="{cx}" cy="{hy}" r="16" fill="{LIGHT_BG}" stroke="{stroke}" stroke-width="2.5"/>')
        self.els.append(f'<line x1="{cx}" y1="{hy+16}" x2="{cx}" y2="{hy+56}" stroke="{stroke}" stroke-width="2.5"/>')
        self.els.append(f'<line x1="{cx-25}" y1="{hy+31}" x2="{cx+25}" y2="{hy+31}" stroke="{stroke}" stroke-width="2.5"/>')
        self.els.append(f'<line x1="{cx}" y1="{hy+56}" x2="{cx-20}" y2="{hy+86}" stroke="{stroke}" stroke-width="2.5"/>')
        self.els.append(f'<line x1="{cx}" y1="{hy+56}" x2="{cx+20}" y2="{hy+86}" stroke="{stroke}" stroke-width="2.5"/>')
        ty = hy + 112
        for idx, line in enumerate(lines):
            self.els.append(
                f'<text x="{cx}" y="{ty + idx*26}" text-anchor="middle" font-family="{SANS}" '
                f'font-size="21.5" font-weight="bold" fill="{SLATE}">{esc(line)}</text>'
            )
        cid = self._next_id()
        d_style = f"shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor={stroke};fillColor={LIGHT_BG};fontSize=13;fontStyle=1;"
        self.cells.append(DrawioCell(cid, "<br/>".join(esc(t) for t in lines), d_style, cx - 22, top_y, 44, 88))
        return cid

    def arrow(
        self,
        pts: list[tuple[float, float]],
        *,
        color: str = SLATE,
        width: float = 2.3,
        dashed: bool = False,
        head: bool = True,
        open_head: bool = False,
        label: str = "",
        lx: float | None = None,
        ly: float | None = None,
        label_bg: bool = True,
        label_size: float = 19.5,
    ) -> None:
        assert len(pts) >= 2
        dash_attr = ' stroke-dasharray="8,5"' if dashed else ""
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dist, dy / dist

        end_x = x2 - ux * (10 if head and not open_head else 0)
        end_y = y2 - uy * (10 if head and not open_head else 0)
        mod_pts = [*pts[:-1], (end_x, end_y)]
        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in mod_pts)
        self.els.append(
            f'<polyline points="{pts_str}" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"{dash_attr}/>'
        )
        if head:
            hlen = 13.0
            hw = 6.5
            bx = x2 - ux * hlen
            by = y2 - uy * hlen
            px1, py1 = bx - uy * hw, by + ux * hw
            px2, py2 = bx + uy * hw, by - ux * hw
            if open_head:
                self.els.append(
                    f'<polyline points="{px1:.1f},{py1:.1f} {x2:.1f},{y2:.1f} {px2:.1f},{py2:.1f}" '
                    f'fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>'
                )
            else:
                self.els.append(
                    f'<polygon points="{x2:.1f},{y2:.1f} {px1:.1f},{py1:.1f} {px2:.1f},{py2:.1f}" fill="{color}"/>'
                )
        if label:
            mx = lx if lx is not None else (pts[0][0] + pts[-1][0]) / 2
            my = ly if ly is not None else (pts[0][1] + pts[-1][1]) / 2
            tw = measure_px(label, SANS, label_size, True) + 14
            if label_bg:
                self.els.append(
                    f'<rect x="{mx - tw/2:.1f}" y="{my - label_size + 1:.1f}" width="{tw:.1f}" '
                    f'height="{label_size + 7:.1f}" rx="4" ry="4" fill="{WHITE}" fill-opacity="0.95"/>'
                )
            self.els.append(
                f'<text x="{mx:.1f}" y="{my + 2:.1f}" text-anchor="middle" font-family="{SANS}" '
                f'font-size="{label_size}" font-weight="bold" fill="{color}">{esc(label)}</text>'
            )

        cid = self._next_id()
        e_style = (
            f"endArrow={'open' if open_head else ('classic' if head else 'none')};html=1;"
            f"strokeColor={color};strokeWidth=2;fontSize=12;fontColor={color};"
            + ("dashed=1;" if dashed else "")
        )
        self.cells.append(DrawioCell(cid, label, e_style, vertex=False, points=pts))

    def text(
        self,
        x: float,
        y: float,
        txt: str,
        *,
        size: float = 21.5,
        color: str = SLATE,
        bold: bool = False,
        italic: bool = False,
        mono: bool = False,
        anchor: str = "start",
    ) -> None:
        fam = MONO if mono else SANS
        fw = ' font-weight="bold"' if bold else ""
        fs = ' font-style="italic"' if italic else ""
        self.els.append(
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-family="{fam}" '
            f'font-size="{size}"{fw}{fs} fill="{color}">{esc(txt)}</text>'
        )

    def to_svg(self) -> str:
        body = "\n  ".join(self.els)
        return (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}">\n  {body}\n</svg>\n'
        )

    def to_drawio(self) -> str:
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<mxfile host="app.diagrams.net" type="device"><diagram id="{self.name}" name="{self.name}">',
            f'<mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" pageHeight="{self.h}">',
            "<root>",
            '<mxCell id="0"/>',
            '<mxCell id="1" parent="0"/>',
        ]
        for c in self.cells:
            if c.vertex:
                lines.append(
                    f'<mxCell id="{c.cid}" value="{esc(c.value)}" style="{esc(c.style)}" vertex="1" parent="1">'
                    f'<mxGeometry x="{c.x:.1f}" y="{c.y:.1f}" width="{c.w:.1f}" height="{c.h:.1f}" as="geometry"/></mxCell>'
                )
            else:
                sx, sy = c.points[0]
                tx, ty = c.points[-1]
                mid = ""
                if len(c.points) > 2:
                    pts_xml = "".join(f'<mxPoint x="{px:.1f}" y="{py:.1f}"/>' for px, py in c.points[1:-1])
                    mid = f'<Array as="points">{pts_xml}</Array>'
                lines.append(
                    f'<mxCell id="{c.cid}" value="{esc(c.value)}" style="{esc(c.style)}" edge="1" parent="1">'
                    f'<mxGeometry relative="1" as="geometry">'
                    f'<mxPoint x="{sx:.1f}" y="{sy:.1f}" as="sourcePoint"/>'
                    f'<mxPoint x="{tx:.1f}" y="{ty:.1f}" as="targetPoint"/>{mid}</mxGeometry></mxCell>'
                )
        lines.extend(["</root>", "</mxGraphModel>", "</diagram>", "</mxfile>\n"])
        return "\n".join(lines)

    def save_all(self, scale: float = 3.0) -> list[str]:
        if self.overflows:
            return self.overflows

        svg_str = self.to_svg()
        svg_path = OUT_DIAG / f"{self.name}.svg"
        png_path = OUT_DIAG / f"{self.name}.png"
        drawio_path = OUT_SRC / f"{self.name}.drawio"

        svg_path.write_text(svg_str, encoding="utf-8")
        drawio_path.write_text(self.to_drawio(), encoding="utf-8")

        pw = int(round(self.w * scale))
        ph = int(round(self.h * scale))
        renderer = QSvgRenderer(QByteArray(svg_str.encode("utf-8")))
        assert renderer.isValid(), f"Invalid SVG generated for {self.name}"
        img = QImage(pw, ph, QImage.Format_ARGB32)
        dpi = int(round(pw / (15.80 / 2.54)))
        dpm = int(round(dpi / 0.0254))
        img.setDotsPerMeterX(dpm)
        img.setDotsPerMeterY(dpm)
        img.fill(QColor(WHITE))
        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        renderer.render(painter, QRectF(0, 0, pw, ph))
        painter.end()
        img.save(str(png_path))
        print(f"SAVED {self.name}: SVG={self.w}x{self.h}, PNG={pw}x{ph} ({dpi} DPI at 15.8cm), DrawIO={len(self.cells)} cells")
        return []


# ==============================================================================
# FIGURE 1 — Phân công trách nhiệm sáu lớp bảo mật
# ==============================================================================
def build_fig_01() -> list[str]:
    c = VectorCanvas(1040, 1295, "fig_01_security_layers")

    # Zone A: Session & Device Access (Desktop GUI only; independent of archive password)
    c.zone(
        20, 18, 1000, 358,
        "Vùng A — Kiểm soát phiên & Thiết bị Desktop (Độc lập mật khẩu .yaf)",
        fill=LIGHT_BG, stroke=SLATE, dashed=True, title_size=22.0,
    )

    c.card(
        42, 78, 548, 130,
        "Lớp 1: Xác thực cục bộ",
        [
            "• yao/auth.py: Argon2id + salt 16B (>= 8 ký tự)",
            "• Hợp nhất khóa 5 lần sai / 300s ('local')",
        ],
        hdr_fill=SLATE_LIGHT, stroke=SLATE, badge="Phiên GUI", title_size=22.0, body_size=20.0,
    )
    c.card(
        614, 78, 384, 130,
        "Google OIDC",
        [
            "• OAuth 2.0 + PKCE S256",
            "• JWKS RS256/ES256 · (iss, sub)",
        ],
        hdr_fill=WHITE, body_fill=WHITE, stroke=MUTED, dashed=True,
        badge="Tùy chọn", badge_fill=MUTED, title_size=22.0, body_size=20.0,
    )
    c.arrow([(614, 143), (590, 143)], color=MUTED, dashed=True, open_head=True)

    c.card(
        42, 234, 956, 122,
        "Lớp 2: Nhận diện thiết bị & Phân quyền (yao/permissions.py)",
        [
            "• device_id = SHA-256(vân tay máy)[:12] (tham chiếu cục bộ, không phải khóa)",
            "• Cấp và thu hồi quyền Đọc / Ghi (read / write) theo thiết bị trên máy trạm",
        ],
        hdr_fill=SLATE_LIGHT, stroke=SLATE, badge="Phân quyền", title_size=22.0, body_size=20.2,
    )
    c.arrow([(316, 208), (316, 234)], color=SLATE)

    # Explicit Trust / Key Isolation Boundary
    c.pill(
        28, 394, 984, 54,
        [("accent_bold", "RANH GIỚI KHÓA: Tài khoản ứng dụng KHÔNG thay thế mật khẩu bảo vệ tệp .yaf")],
        fill=AMBER_BG, stroke=AMBER, dashed=True, font_size=20.5,
    )
    c.arrow([(520, 376), (520, 394)], color=AMBER, dashed=True, head=False)
    c.arrow([(520, 448), (520, 470)], color=BURGUNDY)

    # Zone B: Core Cryptographic & Recovery Safety Layers (Shared by Desktop GUI & yao-cli)
    c.zone(
        20, 470, 1000, 806,
        "Vùng B — Bốn lớp mật mã & an toàn dữ liệu cốt lõi (GUI & yao-cli)",
        fill=BURGUNDY_BG, stroke=BURGUNDY, title_size=22.0,
    )

    c.card(
        42, 532, 956, 158,
        "Lớp 3: Tiền kiểm đầu vào & Đường dẫn (path_safety.py)",
        [
            "• Chống DoS trước cấp phát RAM: header <= 128 KiB, JSON strict, KDF <= 1 GiB-pass",
            "• Kiểm biên ct_len khung 'R'/'T'; chặn ../, NUL, Win32/ADS & va chạm hoa thường",
            "• Chặn symlink/junction tại đích & mọi thư mục tổ tiên trước Staging và merge",
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, badge="DoS & Path", title_size=22.0, body_size=20.2,
    )

    c.card(
        42, 716, 956, 158,
        "Lớp 4: Quản lý, Dẫn xuất & Phân tách khóa (yao/crypto.py)",
        [
            "• Mật khẩu bản sao mới >= 12 ký tự (không áp hồi tố); salt & archive_id 16B",
            "• Argon2id (t=3, m=64 MiB, p=2) -> master_key -> HKDF-SHA256(header_hash)",
            "• Tách riêng enc_key (khung 'R') và manifest_key (Trailer 'T'); del master_key",
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, badge="Quản lý khóa", title_size=22.0, body_size=20.2,
    )
    c.arrow([(520, 690), (520, 716)], color=BURGUNDY)

    c.card(
        42, 900, 956, 160,
        "Lớp 5: Mã hóa AEAD & Toàn vẹn YAF v2 (archive.py)",
        [
            "• AES-256-GCM 1 MiB/chunk, Nonce tất định (Y2RC/Y2TR || U64(seq)), AAD 45B",
            "• Mã hóa & xác thực nội dung tệp cùng siêu dữ liệu nhạy cảm (đường dẫn, cỡ)",
            "• Tích lũy stream_sha256 niêm phong trong Trailer 'T' (manifest_key) + 0B dư",
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, double_border=True, badge="Bí mật & Toàn vẹn", title_size=22.0, body_size=20.2,
    )
    c.arrow([(520, 874), (520, 900)], color=BURGUNDY)

    c.card(
        42, 1086, 956, 170,
        "Lớp 6: Staging, Rollback & Lưu trữ (staging.py · state.py)",
        [
            "• Verify-before-Commit: xác minh toàn gói trên .yao-restore-* (0o700 POSIX)",
            "• Best-effort rollback qua .yao-rollback-* (giữ nguyên bản sao nếu hoàn tác lỗi)",
            "• SQLite tham số hóa '?' (chmod 0o600 POSIX) & xuất CSV lọc công thức độc hại",
        ],
        hdr_fill=GREEN_HDR, stroke=GREEN, badge="Khôi phục & DB", badge_fill=GREEN, title_size=22.0, body_size=20.2,
    )
    c.arrow([(520, 1060), (520, 1086)], color=GREEN)

    return c.save_all(3.0)


# ==============================================================================
# FIGURE 2 — Luồng mật mã và cấu trúc nhị phân YAF v2
# ==============================================================================
def build_fig_02() -> list[str]:
    c = VectorCanvas(1040, 1455, "fig_02_yaf_crypto_pipeline")

    # Legend (4 distinct visual styles: dashed public, burgundy secret, slate-blue hash, double-border AEAD)
    c.pill(20, 16, 198, 48, [("sans", "[RÕ] Công khai")], fill=LIGHT_BG, stroke=SLATE, dashed=True, font_size=16.5)
    c.pill(228, 16, 258, 48, [("bold", "[BÍ MẬT] Mật khẩu / Khóa")], fill=BURGUNDY_BG, stroke=BURGUNDY, font_size=16.5)
    c.pill(496, 16, 286, 48, [("bold", "[BĂM] SHA-256 (Không mã)")], fill=HASH_BG, stroke=HASH_BORDER, font_size=16.5)
    c.pill(792, 16, 228, 48, [("bold", "[AEAD] Bản mã + Tag")], fill=CREAM, stroke=BURGUNDY, font_size=16.5)

    # ZONE 1: Cryptographic Key Derivation, AEAD & Stream Digest
    c.zone(
        20, 80, 1000, 856,
        "Vùng 1 — Luồng dẫn xuất khóa, mã hóa AEAD và băm luồng YAF v2",
        fill=WHITE, stroke=BURGUNDY, title_size=22.5,
    )

    # Row 1: Password (secret), Salt & Archive ID (public), Header JSON (public)
    c.card(
        40, 140, 294, 126,
        "Mật khẩu",
        [
            "Tạo mới >= 12 ký tự",
            "Không lưu đĩa / DB",
        ],
        hdr_fill=BURGUNDY_BG, stroke=BURGUNDY, badge="BÍ MẬT", title_size=21.5, body_size=20.0,
    )
    c.card(
        352, 140, 302, 126,
        "salt & archive_id",
        [
            "16B + 16B os.urandom()",
            "Sinh mới mỗi tệp .yaf",
        ],
        hdr_fill=LIGHT_BG, stroke=SLATE, dashed=True, badge="RÕ", badge_fill=SLATE, title_size=21.0, body_size=20.0,
    )
    c.card(
        672, 140, 328, 126,
        "header_bytes",
        [
            "6 trường JSON công khai:",
            "format, version=2, kdf...",
        ],
        hdr_fill=LIGHT_BG, stroke=SLATE, dashed=True, badge="RÕ", badge_fill=SLATE, title_size=21.5, body_size=20.0,
    )

    # Row 2: Argon2id + SHA-256(header_bytes)
    c.card(
        40, 302, 614, 130,
        "Argon2id KDF (RFC 9106 · crypto.py)",
        [
            "t = 3, m = 65.536 KiB (64 MiB), p = 2, L = 32B",
            "Sinh master_key (32B); del ngay sau bước HKDF",
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, badge="KDF", title_size=21.5, body_size=20.2,
    )
    c.card(
        672, 302, 328, 130,
        "SHA-256 Header",
        [
            ("mono", "header_hash ="),
            ("mono", "SHA-256(header_bytes)"),
        ],
        hdr_fill=HASH_BG, stroke=HASH_BORDER, badge="BĂM", badge_fill=HASH_BORDER, title_size=21.0, body_size=20.0,
    )
    c.arrow([(187, 266), (187, 302)], color=BURGUNDY)
    c.arrow([(503, 266), (503, 302)], color=SLATE, dashed=True)
    c.arrow([(836, 266), (836, 302)], color=HASH_BORDER)

    # Row 3: HKDF-SHA256 Key Separation
    c.card(
        40, 468, 614, 126,
        "HKDF-SHA256 (RFC 5869)",
        [
            "IKM = master_key (32B) | salt = header_hash (32B)",
            "Tách 2 khóa con 256-bit độc lập; del master_key",
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, badge="TÁCH KHÓA", title_size=21.5, body_size=20.2,
    )
    c.arrow([(347, 432), (347, 468)], color=BURGUNDY, label="master_key", lx=262, ly=454)
    c.arrow([(836, 432), (836, 531), (654, 531)], color=HASH_BORDER, label="salt = header_hash", lx=758, ly=517)

    # Derived Keys
    c.pill(
        40, 628, 464, 72,
        [("bold", "[KHÓA RAM] enc_key (32B)"), ("mono", 'info = b"YAO2-RECORD-AEAD"')],
        fill=BURGUNDY_BG, stroke=BURGUNDY, font_size=20.5,
    )
    c.pill(
        536, 628, 464, 72,
        [("bold", "[KHÓA RAM] manifest_key (32B)"), ("mono", 'info = b"YAO2-TRAILER-AEAD"')],
        fill=BURGUNDY_BG, stroke=BURGUNDY, font_size=20.5,
    )
    c.arrow([(240, 594), (240, 628)], color=BURGUNDY)
    c.arrow([(560, 594), (560, 610), (768, 610), (768, 628)], color=BURGUNDY)

    # Row 4: AES-256-GCM Record 'R' | Stream SHA-256 | AES-256-GCM Trailer 'T'
    c.card(
        40, 734, 330, 184,
        "AES-256-GCM Khung 'R'",
        [
            ("sans", "Rõ: INNER(19B)||path||data"),
            ("mono", 'Nonce: b"Y2RC"||U64(seq)'),
            ("mono", "AAD: header_hash||prefix_R"),
            ("bold", "-> ct_and_tag_R (+16B Tag)"),
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, double_border=True, title_size=21.0, body_size=19.0, line_gap=26.5,
    )
    c.card(
        388, 734, 264, 184,
        "SHA-256 Luồng",
        [
            ("sans", "Hàm băm tích lũy:"),
            ("mono", 'b"YAO2"||len||hdr'),
            ("mono", "+ (prefix_R||ct_R)"),
            ("bold", "-> stream_sha256"),
        ],
        hdr_fill=HASH_BG, stroke=HASH_BORDER, title_size=21.0, body_size=19.0, line_gap=26.5,
    )
    c.card(
        670, 734, 330, 184,
        "AES-256-GCM Trailer 'T'",
        [
            ("sans", "Rõ: TrailerJSON + digest"),
            ("mono", 'Nonce: b"Y2TR"||U64(N)'),
            ("mono", "AAD: header_hash||prefix_T"),
            ("bold", "-> ct_and_tag_T (+16B Tag)"),
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, double_border=True, title_size=21.0, body_size=19.0, line_gap=26.5,
    )
    c.arrow([(205, 700), (205, 734)], color=BURGUNDY)
    c.arrow([(835, 700), (835, 734)], color=BURGUNDY)
    c.arrow([(370, 826), (388, 826)], color=HASH_BORDER)
    c.arrow([(652, 826), (670, 826)], color=HASH_BORDER)

    # ZONE 2: YAF v2 Binary File Structure (.yaf, magic b"YAO2", Big-Endian)
    c.zone(
        20, 956, 1000, 478,
        'Vùng 2 — Bố cục nhị phân .yaf (YAF v2, Magic b"YAO2", Big-Endian)',
        fill=LIGHT_BG, stroke=SLATE, title_size=22.5,
    )

    c.text(42, 1030, "A. Phần đầu dạng rõ [CÔNG KHAI — nhận diện & dẫn xuất khóa, preview_verified=False]:", size=18.2, bold=True, color=SLATE)

    c.card(
        42, 1046, 186, 148,
        "MAGIC (4B)",
        [
            ("mono", 'b"YAO2"'),
            ("mono", "0x59414F32"),
            ("muted", "Chuẩn YAF v2"),
        ],
        hdr_fill=WHITE, stroke=SLATE, dashed=True, title_size=20.5, body_size=19.0, line_gap=26,
    )
    c.card(
        242, 1046, 224, 148,
        "header_len (4B)",
        [
            ("mono", "U32 (>I)"),
            ("mono", "2 .. 131.072 B"),
            ("muted", "(Trần 128 KiB)"),
        ],
        hdr_fill=WHITE, stroke=SLATE, dashed=True, title_size=20.5, body_size=19.0, line_gap=26,
    )
    c.card(
        480, 1046, 518, 148,
        "header_bytes (UTF-8 JSON — 6 trường)",
        [
            ("mono", 'format="YAO", version=2, archive_id,'),
            ("mono", 'chunk_size, cipher="AES-256-GCM",'),
            ("mono", "kdf={argon2id, salt(16B), t, m, p, 32}"),
        ],
        hdr_fill=WHITE, stroke=SLATE, dashed=True, title_size=20.5, body_size=19.0, line_gap=26,
    )

    c.text(42, 1230, "B. Chuỗi khung bản ghi [TIỀN TỐ 13B RÕ GẮN AAD + BẢN MÃ & THẺ GCM 16B]:", size=19.5, bold=True, color=BURGUNDY)

    c.card(
        42, 1246, 434, 166,
        "Khung 'R' seq = 0..N-1 (enc_key)",
        [
            ("mono", 'Prefix 13B: b"R"||U64(seq)||U32(len)'),
            ("sans", "AEAD: INNER(19B) + path_utf8"),
            ("sans", "+ data (<= 1 MiB) + Tag GCM 16B"),
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, double_border=True, title_size=20.5, body_size=18.8, line_gap=26.5,
    )
    c.card(
        490, 1246, 380, 166,
        "Trailer 'T' seq = N (man_key)",
        [
            ("mono", 'Prefix: b"T"||U64(N)||U32(len)'),
            ("sans", "AEAD: TrailerJSON (stream_sha256,"),
            ("sans", "bộ đếm, source_names) + Tag 16B"),
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, double_border=True, title_size=20.5, body_size=18.8, line_gap=26.5,
    )
    c.card(
        884, 1246, 114, 166,
        "EOF",
        [
            ("bold", "0 byte"),
            ("bold", "dư"),
            ("muted", "Bắt buộc"),
        ],
        hdr_fill=GREEN_HDR, stroke=GREEN, title_size=20.5, body_size=18.8, line_gap=26.5,
    )

    return c.save_all(3.0)


# ==============================================================================
# FIGURE 3 — UML Use Case Diagram
# ==============================================================================
def build_fig_03() -> list[str]:
    c = VectorCanvas(1080, 980, "fig_03_use_case")

    bx, by, bw, bh = 246, 22, 588, 934
    c.els.append(
        f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="{LIGHT_BG}" '
        f'stroke="{SLATE}" stroke-width="2.4"/>'
    )
    c.text(bx + bw / 2, by + 36, "Hệ thống Yao v0.2.0 (Desktop GUI & CLI)", size=23.5, bold=True, color=BURGUNDY, anchor="middle")
    c.els.append(f'<line x1="{bx+16}" y1="{by+50}" x2="{bx+bw-16}" y2="{by+50}" stroke="{SLATE}" stroke-width="1.2" stroke-opacity="0.35"/>')
    c.cells.append(
        DrawioCell(
            c._next_id(),
            "Hệ thống Yao v0.2.0 (Desktop GUI & CLI)",
            f"rounded=0;whiteSpace=wrap;html=1;verticalAlign=top;fillColor={LIGHT_BG};strokeColor={SLATE};fontStyle=1;fontSize=15;",
            bx, by, bw, bh,
        )
    )

    c.actor(104, 196, ["Người dùng", "Desktop (GUI)"], stroke=BURGUNDY)
    c.actor(104, 624, ["Người dùng", "CLI (yao-cli)"], stroke=SLATE)
    c.actor(976, 108, ["Google OIDC", "(Tùy chọn)"], stroke=MUTED)
    c.actor(976, 548, ["Hệ thống tệp", "(ext4 / NTFS)"], stroke=GREEN)

    c.ellipse_uc(404, 128, 138, 48, ["UC01: Đăng nhập", "tài khoản cục bộ"], fill=WHITE, stroke=SLATE, font_size=19.5)
    c.ellipse_uc(716, 128, 102, 46, ["Đăng nhập", "Google OIDC"], fill=WHITE, stroke=MUTED, dashed=True, font_size=19.0)

    c.ellipse_uc(540, 250, 224, 48, ["UC02: Quản lý thiết bị &", "Phân quyền thư mục"], fill=WHITE, stroke=SLATE, font_size=20.5)
    c.ellipse_uc(540, 374, 228, 50, ["UC03: Tạo bản sao lưu", "có mã hóa (.yaf)"], fill=BURGUNDY_BG, stroke=BURGUNDY, font_size=20.5)
    c.ellipse_uc(540, 502, 232, 50, ["UC04: Xem thông tin sơ bộ", "& Kiểm tra toàn vẹn"], fill=BURGUNDY_BG, stroke=BURGUNDY, font_size=20.5)
    c.ellipse_uc(540, 646, 232, 50, ["UC05: Khôi phục dữ liệu", "và cấu trúc thư mục"], fill=BURGUNDY_BG, stroke=BURGUNDY, font_size=20.5)
    c.ellipse_uc(540, 772, 220, 48, ["UC06: Xem lịch sử &", "Xuất báo cáo CSV"], fill=GREEN_BG, stroke=GREEN, font_size=20.5)
    c.ellipse_uc(540, 888, 230, 48, ["UC07: Cấu hình & Thống kê", "thời gian (Benchmark)"], fill=GREEN_BG, stroke=GREEN, font_size=20.5)

    # Route cleanly from outer bus x=196 (right of left-actor labels!) and x=884 (left of right-actor labels!)
    c.arrow([(136, 244), (196, 244)], color=BURGUNDY, head=False, width=2.0)
    for target_pt in [(266, 128), (316, 250), (312, 374), (308, 502), (308, 646), (320, 772), (310, 882)]:
        c.arrow([(196, 244), target_pt], color=BURGUNDY, head=False, width=1.9)

    c.arrow([(136, 672), (196, 672)], color=SLATE, head=False, width=2.0)
    for target_pt in [(312, 388), (308, 514), (308, 654), (310, 894)]:
        c.arrow([(196, 672), target_pt], color=SLATE, head=False, width=1.9)

    c.arrow([(818, 128), (884, 152), (944, 152)], color=MUTED, head=False, width=1.9)

    c.arrow([(884, 594), (944, 594)], color=GREEN, head=False, width=2.0)
    for src_pt in [(764, 250), (768, 374), (772, 502), (772, 646), (770, 888)]:
        c.arrow([src_pt, (884, 594)], color=GREEN, head=False, width=1.9)

    # UML <<extend>> and <<include>>
    c.arrow([(614, 128), (542, 128)], color=MUTED, dashed=True, open_head=True, label="«extend»", lx=578, ly=106, label_size=18.2)
    c.arrow([(540, 596), (540, 552)], color=BURGUNDY, dashed=True, open_head=True, label="«include»", lx=608, ly=578, label_size=18.8)

    return c.save_all(2.85)


# ==============================================================================
# FIGURE 4 — Năm Security Gates khi xác minh & khôi phục
# ==============================================================================
def build_fig_04() -> list[str]:
    c = VectorCanvas(1040, 1380, "fig_04_security_gates")

    c.pill(
        22, 18, 654, 68,
        [
            ("bold", "Yêu cầu Khôi phục / Kiểm tra toàn vẹn"),
            ("sans", "Đầu vào: archive (.yaf / YAO1 / B2), mật khẩu, đích target"),
        ],
        fill=LIGHT_BG, stroke=SLATE, font_size=20.5,
    )
    c.arrow([(349, 86), (349, 114)], color=SLATE)

    gates = [
        (
            114,
            "Cổng 1: Nhận diện nội dung & Kiểm chuỗi đích",
            [
                "• detect_backup_kind() theo magic b'YAO2'/b'YAO1'",
                "• validate_destination_root_no_symlinks(target):",
                "  chặn symlink/junction ở đích & mọi thư mục cha",
            ],
            CREAM, BURGUNDY,
            "Từ chối sớm",
            [
                "FileNotFoundError /",
                "InvalidArchiveError /",
                "UnsafePathError",
                "(Chưa chạm đích)",
            ],
        ),
        (
            304,
            "Cổng 2: Phân tích Header & Chống DoS KDF",
            [
                "• 2 <= header_len <= 128 KiB; JSON strict (chặn bool)",
                "• Trần KDF: t<=10, m<=256 MiB, p<=8, <= 1 GiB-pass",
                "• Argon2id -> HKDF-SHA256 -> (enc_key, manifest_key)",
            ],
            CREAM, BURGUNDY,
            "Từ chối KDF/Header",
            [
                "InvalidArchiveError /",
                "LegacyKdfLimitError",
                "(Xóa Staging;",
                "đích nguyên vẹn)",
            ],
        ),
        (
            494,
            "Cổng 3: Giải mã khung 'R' trên Staging 0o700",
            [
                "• Kiểm seq_idx 0..N-1 & biên ct_len trước đọc RAM",
                "• AES-256-GCM + AAD 45B; cập nhật stream_sha256",
                "• _safe_relative_path() + chống va chạm hoa thường",
            ],
            CREAM, BURGUNDY,
            "Hủy & Dọn Staging",
            [
                "AuthenticationError /",
                "InvalidArchiveError /",
                "UnsafePathError",
                "(Đích nguyên vẹn)",
            ],
        ),
        (
            684,
            "Cổng 4: Xác thực Trailer 'T', 0B dư & B2",
            [
                "• Giải mã Trailer 'T' (manifest_key) + 0 byte dư EOF",
                "• Khớp bộ đếm, kích thước & stream_sha256",
                "• Đối chiếu metadata.json B2 (verify dừng tại đây)",
            ],
            CREAM, BURGUNDY,
            "Hủy & Dọn Staging",
            [
                "AuthenticationError /",
                "InvalidArchiveError /",
                "MetadataMismatch",
                "(Đích nguyên vẹn)",
            ],
        ),
    ]

    for idx, (gy, gtitle, glines, ghdr, gstroke, rtitle, rlines) in enumerate(gates):
        c.card(
            22, gy, 654, 156,
            gtitle, glines,
            hdr_fill=ghdr, stroke=gstroke, title_size=21.5, body_size=20.0, line_gap=27.5,
        )
        c.card(
            742, gy, 276, 156,
            rtitle, rlines,
            hdr_fill=RED_HDR, body_fill=RED_BG, stroke=RED, dashed=True,
            title_size=20.0, body_size=19.0, line_gap=24.5, hdr_h=40,
        )
        c.arrow([(676, gy + 78), (742, gy + 78)], color=RED, label="Lỗi", lx=706, ly=gy + 66, label_size=18.5)
        if idx < 3:
            c.arrow([(349, gy + 156), (349, gy + 190)], color=GREEN, label="Đạt", lx=382, ly=gy + 178, label_size=19.0)

    c.arrow([(349, 840), (349, 872)], color=GREEN)
    c.pill(
        22, 872, 996, 56,
        [("accent_bold", "VERIFY-BEFORE-COMMIT: Chỉ đạt đủ Cổng 1–4 mới được phép ghi thư mục đích")],
        fill=GREEN_BG, stroke=GREEN, font_size=20.0,
    )
    c.arrow([(349, 928), (349, 960)], color=GREEN)

    c.card(
        22, 960, 654, 164,
        "Cổng 5: Tiền kiểm (_preflight_merge) & Commit",
        [
            "• Kiểm lại chuỗi tổ tiên đích, tên cấm Win32/ADS",
            "• Kiểm xung đột tệp (overwrite=False) tại đích",
            "• Sao lưu vào .yao-rollback-* rồi os.replace() sang đích",
        ],
        hdr_fill=GREEN_HDR, stroke=GREEN, title_size=21.5, body_size=20.0, line_gap=27.5,
    )
    c.card(
        742, 960, 276, 164,
        "Lỗi pha Commit",
        [
            "Trước ghi: FileExists /",
            "UnsafePath (đích sạch)",
            "Lỗi I/O: Rollback;",
            "lỗi kép -> giữ rollback-*",
        ],
        hdr_fill=RED_HDR, body_fill=RED_BG, stroke=RED, dashed=True,
        title_size=20.0, body_size=19.0, line_gap=25.0, hdr_h=40,
    )
    c.arrow([(676, 1042), (742, 1042)], color=RED, label="Lỗi", lx=706, ly=1030, label_size=18.5)
    c.arrow([(349, 1124), (349, 1158)], color=GREEN, label="Đạt", lx=382, ly=1146, label_size=19.0)

    c.pill(
        22, 1158, 654, 70,
        [
            ("bold", "Hoàn tất: Xóa Staging & .yao-rollback-*"),
            ("sans", "Trả trạng thái verified (hoặc legacy_unverified với YAO1)"),
        ],
        fill=GREEN_BG, stroke=GREEN, font_size=20.0,
    )

    c.pill(
        22, 1248, 996, 112,
        [
            ("bold", "Giới hạn an toàn công bố trung thực (Residual Risk):"),
            ("sans", "• Kiểm tra symlink/junction chạy tại user-space (thu hẹp nhưng không loại bỏ tuyệt đối race TOCTOU)."),
            ("sans", "• Hoàn tác qua .yao-rollback-* là nỗ lực tối đa (best-effort), không nguyên tử phần cứng khi mất điện."),
        ],
        fill=AMBER_BG, stroke=AMBER, dashed=True, font_size=18.0, center=False,
    )

    return c.save_all(3.0)


# ==============================================================================
# FIGURE 5 — UML Sequence Diagram: Khôi phục qua Staging & Rollback
# ==============================================================================
def build_fig_05() -> list[str]:
    c = VectorCanvas(1040, 1410, "fig_05_restore_sequence")

    lifelines = [
        (100, "GUI Worker", "/ yao-cli", SLATE),
        (305, "ArchiveCore", "(archive.py)", BURGUNDY),
        (520, "PathSafety", "(path_safety.py)", AMBER),
        (725, "Crypto", "(crypto.py)", BURGUNDY),
        (925, "Staging & FS", "(staging.py)", GREEN),
    ]

    top_y = 20
    box_h = 76
    end_y = 1378

    for cx, _, _, col in lifelines:
        c.els.append(
            f'<line x1="{cx}" y1="{top_y + box_h}" x2="{cx}" y2="{end_y}" '
            f'stroke="{MUTED}" stroke-width="1.9" stroke-dasharray="7,6"/>'
        )

    for cx, l1, l2, col in lifelines:
        c.pill(cx - 96, top_y, 192, box_h, [("bold", l1), ("mono", l2)], fill=LIGHT_BG, stroke=col, rx=6, font_size=17.8)

    def act_bar(cx: float, y1: float, y2: float, col: str = BURGUNDY) -> None:
        c.els.append(
            f'<rect x="{cx - 7}" y="{y1}" width="14" height="{y2 - y1}" '
            f'fill="{CREAM}" stroke="{col}" stroke-width="1.7"/>'
        )

    act_bar(305, 130, 1346, BURGUNDY)
    act_bar(520, 172, 216, AMBER)
    act_bar(725, 352, 404, BURGUNDY)
    act_bar(925, 942, 1236, GREEN)

    def msg(x1: float, x2: float, y: float, text: str, *, ret: bool = False, col: str = SLATE) -> None:
        c.arrow([(x1, y), (x2, y)], color=col, dashed=ret, open_head=ret, width=2.2)
        lx = min(x1, x2) + 12
        tw = measure_px(text, SANS, 19.2, not ret)
        c.els.append(
            f'<rect x="{lx - 4:.1f}" y="{y - 26:.1f}" width="{tw + 8:.1f}" height="22" '
            f'fill="{WHITE}" fill-opacity="0.94"/>'
        )
        c.text(lx, y - 9, text, size=19.2, bold=not ret, color=col)

    def self_msg(cx: float, y: float, lines: list[str], *, col: str = BURGUNDY) -> None:
        c.arrow([(cx + 7, y), (cx + 44, y), (cx + 44, y + 28), (cx + 7, y + 28)], color=col, width=2.1)
        for idx, t in enumerate(lines):
            tw = measure_px(t, SANS, 19.0, idx == 0)
            c._check_fit(t, c.w - (cx + 68), SANS, 19.0, idx == 0, "seq-self-msg")
            c.els.append(
                f'<rect x="{cx + 52:.1f}" y="{y - 9 + idx*24:.1f}" width="{tw + 8:.1f}" height="22" '
                f'fill="{WHITE}" fill-opacity="0.95"/>'
            )
            c.text(cx + 56, y + 8 + idx * 24, t, size=19.0, bold=(idx == 0), color=col)

    def fragment(x: float, y: float, w: float, h: float, tag: str, guard: str, stroke: str = BURGUNDY) -> None:
        c.els.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{stroke}" stroke-width="2.0"/>')
        tw = measure_px(tag, SANS, 18.5, True) + 22
        c.els.append(
            f'<polygon points="{x},{y} {x+tw},{y} {x+tw},{y+19} {x+tw-10},{y+29} {x},{y+29}" '
            f'fill="{CREAM}" stroke="{stroke}" stroke-width="1.6"/>'
        )
        c.text(x + 8, y + 21, tag, size=18.5, bold=True, color=stroke)
        gw = measure_px(guard, SANS, 19.0, True) + 10
        c._check_fit(guard, w - tw - 24, SANS, 19.0, True, f"fragment({tag})")
        c.els.append(f'<rect x="{x + tw + 8:.1f}" y="{y + 4}" width="{gw:.1f}" height="23" fill="{WHITE}" fill-opacity="0.95"/>')
        c.text(x + tw + 12, y + 22, guard, size=19.0, bold=True, color=SLATE)
        c.cells.append(
            DrawioCell(
                c._next_id(), f"[{tag}] {guard}",
                f"shape=umlFrame;whiteSpace=wrap;html=1;strokeColor={stroke};fillColor=none;fontSize=12;fontStyle=1;",
                x, y, w, h,
            )
        )

    msg(100, 298, 136, "1. restore_backup(archive, target, password, overwrite)", col=SLATE)
    msg(312, 513, 176, "2. validate_destination_root_no_symlinks(target)", col=AMBER)
    msg(513, 312, 212, "OK (hoặc ném UnsafePathError trước tạo Staging)", ret=True, col=AMBER)

    msg(312, 925, 256, '3. mkdtemp(".yao-restore-*", chmod 0o700 POSIX)', col=GREEN)
    self_msg(305, 286, ["4. Đọc magic, HeaderJSON (<=128 KiB), kiểm trần KDF"])

    msg(312, 718, 356, "5. derive_key(Argon2id) + derive_archive_keys(HKDF)", col=BURGUNDY)
    msg(718, 312, 396, "Trả (enc_key, manifest_key); del master_key", ret=True, col=BURGUNDY)

    fragment(252, 426, 760, 206, "loop", "[Mỗi khung bản ghi 'R' (seq = 0 .. N-1)]", stroke=BURGUNDY)
    self_msg(305, 470, [
        "6a. Kiểm seq_idx & biên ct_len; băm stream_sha256;",
        "    giải mã AES-256-GCM(enc_key, Nonce_R, AAD_R)",
    ])
    msg(312, 520, 554, "6b. _safe_relative_path(raw_path)", col=AMBER)
    msg(312, 925, 602, "6c. Ghi vào Staging + kiểm va chạm hoa thường", col=GREEN)

    self_msg(305, 658, [
        "7. Giải mã Trailer 'T' (manifest_key) + kiểm 0B dư EOF",
        "   + compare_digest(stream_sha256) + kiểm B2 (nếu có)",
    ])

    fragment(34, 742, 982, 616, "alt", "[Xác thực mật mã / cấu trúc / B2 / đường dẫn thất bại]", stroke=RED)
    msg(312, 925, 804, "8a. finally: rmtree(staging) + xóa tham chiếu khóa", col=RED)
    msg(298, 100, 848, "8b. Ném AuthenticationError / InvalidArchiveError / UnsafePathError", ret=True, col=RED)

    c.els.append(f'<line x1="34" y1="878" x2="1016" y2="878" stroke="{RED}" stroke-width="1.8" stroke-dasharray="8,5"/>')
    c.els.append(f'<rect x="48" y="886" width="570" height="25" fill="{WHITE}" fill-opacity="0.96"/>')
    c.text(52, 905, "[Đạt đủ Cổng 1–4: Verify-before-Commit -> Hợp nhất sang đích]", size=19.2, bold=True, color=GREEN)

    msg(312, 918, 946, "9. _merge_staging(staging, target, overwrite)", col=GREEN)
    msg(918, 520, 990, "10. _preflight_merge(): tổ tiên, Win32/ADS", col=AMBER)

    c.arrow([(918, 1020), (882, 1020), (882, 1046), (918, 1046)], color=GREEN, width=2.0)
    t11 = "11. Sao lưu vào .yao-rollback-* rồi os.replace() sang đích"
    tw11 = measure_px(t11, SANS, 19.0, True)
    c.els.append(f'<rect x="{874 - tw11:.1f}" y="1018" width="{tw11 + 8:.1f}" height="23" fill="{WHITE}" fill-opacity="0.95"/>')
    c.text(878, 1036, t11, size=19.0, bold=True, color=GREEN, anchor="end")

    fragment(252, 1068, 746, 124, "opt", "[Lỗi I/O (ENOSPC/EACCES) hoặc Hủy giữa pha Commit]", stroke=AMBER)
    t12a = "12a. _perform_rollback(): khôi phục từ .yao-rollback-*"
    t12b = "(Nếu hoàn tác lỗi -> giữ nguyên .yao-rollback-* & báo RollbackFailedError)"
    for idx, tx in enumerate((t12a, t12b)):
        twx = measure_px(tx, SANS, 18.8, idx == 0)
        c._check_fit(tx, 714, SANS, 18.8, idx == 0, "seq-opt")
        c.els.append(f'<rect x="268" y="{1108 + idx*27}" width="{twx + 10:.1f}" height="23" fill="{WHITE}" fill-opacity="0.95"/>')
        c.text(272, 1126 + idx * 27, tx, size=18.8, bold=(idx == 0), color=AMBER)

    msg(918, 312, 1228, "13. Hợp nhất hoàn tất (xóa .yao-rollback-*)", ret=True, col=GREEN)
    msg(312, 925, 1278, "14. finally: rmtree(staging) + xóa tham chiếu khóa", col=SLATE)
    msg(298, 100, 1328, "15. RestoreStats(task_status='success', verification_status='verified')", ret=True, col=GREEN)

    return c.save_all(3.0)


# ==============================================================================
# FIGURE 6 — Kiến trúc phân tầng hệ thống & Hướng phụ thuộc
# ==============================================================================
def build_fig_06() -> list[str]:
    c = VectorCanvas(1040, 1230, "fig_06_system_architecture")

    c.pill(20, 16, 492, 46, [("bold", "──▶ Phụ thuộc mã / gọi API trực tiếp")], fill=LIGHT_BG, stroke=SLATE, font_size=18.8)
    c.pill(524, 16, 496, 46, [("bold", "- - ▶ Đọc / ghi tệp hoặc kiểm chéo")], fill=LIGHT_BG, stroke=BURGUNDY, dashed=True, font_size=18.8)

    # Tier 1: Presentation & Entry Points
    c.zone(20, 78, 720, 218, "Tầng 1 — Giao diện & Điểm vào (Entry Points)", fill=LIGHT_BG, stroke=SLATE, title_size=22.0)

    c.card(
        38, 136, 408, 142,
        "Desktop GUI (PySide6)",
        [
            ("mono", "app.py · ui/main_window.py"),
            ("mono", "pages.py · dialogs.py · picker.py"),
            ("sans", "Điều phối qua QThread TaskWorker"),
        ],
        hdr_fill=SLATE_LIGHT, stroke=SLATE, title_size=21.0, body_size=19.0, line_gap=26,
    )
    c.card(
        462, 136, 260, 142,
        "Headless CLI",
        [
            ("mono", "yao/cli.py"),
            ("sans", "0 phụ thuộc PySide6"),
            ("sans", "backup/verify/restore"),
        ],
        hdr_fill=SLATE_LIGHT, stroke=SLATE, title_size=21.0, body_size=19.0, line_gap=26,
    )

    # Tier 2: Yao Core Library
    c.zone(
        20, 336, 720, 542,
        "Tầng 2 — Lõi Yao Core (yao/ · Độc lập PySide6)",
        fill=BURGUNDY_BG, stroke=BURGUNDY, title_size=22.0,
    )

    c.card(
        38, 396, 334, 150,
        "Nghiệp vụ Archive",
        [
            ("mono", "yao/archive.py (YAF/YAO1)"),
            ("mono", "yao/folder_backup.py (B2)"),
            ("mono", "yao/sources.py"),
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, title_size=21.0, body_size=19.0, line_gap=26,
    )
    c.card(
        388, 396, 334, 150,
        "Đường dẫn & Giao dịch",
        [
            ("mono", "yao/path_safety.py"),
            ("mono", "yao/staging.py"),
            ("mono", "yao/errors.py"),
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, title_size=21.0, body_size=19.0, line_gap=26,
    )

    c.card(
        38, 572, 334, 150,
        "Lõi Mật mã Chuẩn hóa",
        [
            ("mono", "yao/crypto.py"),
            ("sans", "• argon2-cffi (Argon2id)"),
            ("sans", "• cryptography (HKDF/GCM)"),
        ],
        hdr_fill=CREAM, stroke=BURGUNDY, double_border=True, title_size=21.0, body_size=19.0, line_gap=26,
    )
    c.card(
        388, 572, 334, 150,
        "Phiên, Thiết bị & Đo đạc",
        [
            ("mono", "yao/state.py · benchmark.py"),
            ("mono", "yao/auth.py · auth_html.py"),
            ("mono", "permissions.py · devices.py"),
        ],
        hdr_fill=SLATE_LIGHT, stroke=SLATE, title_size=20.5, body_size=19.0, line_gap=26,
    )

    c.pill(
        38, 744, 684, 114,
        [
            ("bold", "Bất biến kiến trúc (AGENTS.md):"),
            ("sans", "• Gói yao/ tuyệt đối KHÔNG import PySide6 hay bất kỳ mô-đun ui/."),
            ("sans", "• GUI và CLI dùng chung một nguồn mật mã & kiểm đường dẫn."),
        ],
        fill=WHITE, stroke=BURGUNDY, font_size=19.0, center=False,
    )

    # Right Isolated Reference Reader (compact cards, bottom arrow drops cleanly with 0 crossings!)
    c.zone(
        758, 78, 262, 760,
        "Đối chứng độc lập",
        fill=AMBER_BG, stroke=AMBER, dashed=True, title_size=21.0,
    )
    c.card(
        774, 136, 230, 198,
        "Đặc tả YAF v2",
        [
            ("mono", "docs/YAF_FORMAT"),
            ("mono", "_SPEC.md"),
            ("sans", "Công bố cấu trúc"),
            ("sans", "nhị phân, KDF,"),
            ("sans", "nonce, Trailer"),
        ],
        hdr_fill=AMBER_HDR, stroke=AMBER, title_size=20.5, body_size=19.0, line_gap=25,
    )
    c.card(
        774, 374, 230, 444,
        "Ref. Reader",
        [
            ("mono", "docs/reference_"),
            ("mono", "yaf_reader.py"),
            ("bold", "0 import yao/"),
            ("bold", "0 import ui/"),
            ("sans", "Tự cài đặt giải mã"),
            ("sans", "Argon2id + HKDF"),
            ("sans", "+ AES-GCM + 'T'"),
            ("sans", "và kiểm tổ tiên"),
            ("muted", "Ngăn lỗi đồng quy"),
            ("muted", "giữa writer/reader"),
        ],
        hdr_fill=AMBER_HDR, stroke=AMBER, double_border=True, title_size=20.5, body_size=18.6, line_gap=28,
    )
    c.arrow([(889, 334), (889, 374)], color=AMBER, dashed=True)

    # Tier 3: Persistent Storage & Filesystem
    c.zone(20, 934, 1000, 278, "Tầng 3 — Hệ thống tệp (ext4 / NTFS) & Cơ sở dữ liệu trạng thái", fill=GREEN_BG, stroke=GREEN, title_size=22.0)

    c.card(
        38, 992, 560, 202,
        "Tệp YAF v2 (.yaf, b'YAO2') & Di sản (YAO1, B2)",
        [
            ("sans", "• Tệp đơn .yaf tự chứa đủ Header + 'R' + Trailer 'T'"),
            ("bold", "• KHÔNG cần SQLite để xác minh hay khôi phục"),
            ("sans", "• Đọc ngược không phá hủy YAO1 & thư mục B2"),
            ("sans", "• Vùng tạm: .yao-restore-* & .yao-rollback-*"),
        ],
        hdr_fill=GREEN_HDR, stroke=GREEN, title_size=20.0, body_size=19.0, line_gap=27.5,
    )
    c.card(
        616, 992, 386, 202,
        "SQLite Cục bộ (state.sqlite3)",
        [
            ("sans", "• 5 bảng: users, history, settings,"),
            ("sans", "  device_permissions, login_attempts"),
            ("sans", "• Chỉ phục vụ GUI & lịch sử cục bộ"),
            ("sans", "• KHÔNG lưu mật khẩu/khóa .yaf"),
        ],
        hdr_fill=SLATE_LIGHT, stroke=SLATE, title_size=20.0, body_size=18.5, line_gap=27.5,
    )

    # Clean non-overlapping layered dependency arrows (ZERO box/text crossings!)
    c.arrow([(242, 278), (242, 336)], color=SLATE, label="QThread gọi API", lx=144, ly=312, label_size=18.0)
    c.arrow([(592, 278), (592, 336)], color=BURGUNDY, label="CLI gọi Core", lx=512, ly=312, label_size=18.0)

    c.arrow([(372, 470), (388, 470)], color=BURGUNDY)
    c.arrow([(205, 546), (205, 572)], color=BURGUNDY)

    # Clean separated bottom channels between Tier 2 (y=878) and Tier 3 (y=934)
    c.arrow([(160, 878), (160, 934)], color=GREEN, dashed=True, label="Đọc / Ghi .yaf & Staging", lx=292, ly=910, label_size=18.0)
    c.arrow([(889, 818), (889, 892), (510, 892), (510, 934)], color=AMBER, dashed=True, label="Xác minh chéo .yaf", lx=628, ly=882, label_size=18.0)
    c.arrow([(708, 878), (708, 934)], color=SLATE, label="SQLite '?'", lx=782, ly=916, label_size=18.0)

    return c.save_all(3.0)


# ==============================================================================
# FIGURE 7 — ERD cơ sở dữ liệu SQLite (yao/state.py — exact 5 tables)
# ==============================================================================
def build_fig_07() -> list[str]:
    c = VectorCanvas(1040, 1215, "fig_07_database_erd")

    c.pill(
        20, 16, 1000, 66,
        [
            ("bold", "Lược đồ thực tế trong yao/state.py (state.sqlite3 — POSIX chmod 0o700 / 0o600):"),
            ("sans", "5 bảng độc lập; KHÔNG khai báo FOREIGN KEY vật lý (nét đứt = tham chiếu logic qua username)."),
        ],
        fill=LIGHT_BG, stroke=SLATE, font_size=19.5, center=False,
    )

    def erd_table(
        x: float,
        y: float,
        w: float,
        name: str,
        rows: list[tuple[str, str, str]],
        notes: list[str],
        *,
        stroke: str = BURGUNDY,
        hdr_fill: str = CREAM,
    ) -> float:
        hdr_h = 44
        row_h = 27.5
        note_h = len(notes) * 25 + (16 if notes else 0)
        h = hdr_h + 14 + len(rows) * row_h + note_h
        c.els.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" ry="9" fill="{WHITE}" stroke="{stroke}" stroke-width="2.2"/>')
        r = 9
        c.els.append(
            f'<path d="M {x+r},{y} H {x+w-r} A {r},{r} 0 0 1 {x+w},{y+r} V {y+hdr_h} '
            f'H {x} V {y+r} A {r},{r} 0 0 1 {x+r},{y} Z" fill="{hdr_fill}" stroke="{stroke}" stroke-width="1.6"/>'
        )
        c.text(x + 14, y + 30, name, size=22.5, bold=True, mono=True, color=stroke)

        cy = y + hdr_h + 24
        plain = []
        for tag, col_name, col_type in rows:
            if tag:
                tag_col = BURGUNDY if "PK" in tag else (AMBER if "UQ" in tag else HASH_BORDER)
                c.text(x + 12, cy, tag, size=18.0, bold=True, mono=True, color=tag_col)
            c.text(x + 68, cy, col_name, size=19.2, bold=("PK" in tag), mono=True, color=SLATE)
            c.text(x + w - 12, cy, col_type, size=18.0, mono=True, color=MUTED, anchor="end")
            # Ensure column name + type never collide!
            used = 68 + measure_px(col_name, MONO, 19.2, "PK" in tag) + measure_px(col_type, MONO, 18.0, False) + 24
            if used > w:
                c.overflows.append(f"[{c.name}] erd-row({name}.{col_name}): {used:.1f} > {w}")
            plain.append(f"{tag:4s} {col_name} : {col_type}")
            cy += row_h

        if notes:
            c.els.append(f'<line x1="{x+10}" y1="{cy - 14}" x2="{x+w-10}" y2="{cy - 14}" stroke="{stroke}" stroke-width="1.1" stroke-opacity="0.35"/>')
            ny = cy + 7
            for nt in notes:
                c._check_fit(nt, w - 24, SANS, 18.2, False, f"erd-note({name})")
                c.text(x + 12, ny, nt, size=18.2, italic=True, color=MUTED)
                plain.append(nt)
                ny += 25

        c.cells.append(
            DrawioCell(
                c._next_id(),
                f"<b>{esc(name)}</b><hr/>" + "<br/>".join(esc(p) for p in plain),
                f"rounded=1;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacingLeft=8;fillColor={WHITE};strokeColor={stroke};fontSize=12;",
                x, y, w, h,
            )
        )
        return h

    h_users = erd_table(
        20, 106, 486, "users",
        [
            ("PK", "id", "INTEGER"),
            ("UQ", "username", "TEXT NOT NULL"),
            ("", "password_salt", "TEXT NOT NULL"),
            ("", "password_hash", "TEXT NOT NULL"),
            ("", "kdf_params", "TEXT NOT NULL"),
            ("", "created_at", "TEXT NOT NULL"),
            ("", "auth_provider", "TEXT DEFAULT 'local'"),
            ("UQ*", "oauth_issuer", "TEXT DEFAULT ''"),
            ("UQ*", "oauth_sub", "TEXT DEFAULT ''"),
            ("", "email", "TEXT DEFAULT ''"),
            ("", "email_verified", "INTEGER DEFAULT 0"),
            ("", "display_name", "TEXT DEFAULT ''"),
        ],
        [
            "UQ*: UNIQUE INDEX idx_users_oauth_identity",
            "ON (oauth_issuer, oauth_sub) WHERE != ''",
        ],
        stroke=BURGUNDY, hdr_fill=CREAM,
    )

    y_perm = 106 + h_users + 52
    h_perm = erd_table(
        20, y_perm, 486, "device_permissions",
        [
            ("PK", "id", "INTEGER"),
            ("UQ1", "username", "TEXT NOT NULL"),
            ("UQ1", "device_id", "TEXT NOT NULL"),
            ("UQ1", "scope", "TEXT NOT NULL"),
            ("UQ1", "path", "TEXT NOT NULL"),
            ("", "granted_at", "TEXT NOT NULL"),
        ],
        [
            "UQ1: UNIQUE(username, device_id, scope, path)",
            "Liên kết logic với users.username (không FK)",
        ],
        stroke=AMBER, hdr_fill=AMBER_HDR,
    )

    y_att = y_perm + h_perm + 36
    erd_table(
        20, y_att, 486, "login_attempts",
        [
            ("PK", "id", "INTEGER"),
            ("IX1", "username", "TEXT NOT NULL"),
            ("IX1", "source_key", "TEXT NOT NULL"),
            ("IX1", "attempted_at", "INTEGER NOT NULL"),
        ],
        [
            "IX1: INDEX idx_login_attempts_lookup",
            "Độc lập (ghi cả username chưa tồn tại, 5/300s)",
        ],
        stroke=RED, hdr_fill=RED_HDR,
    )

    h_hist = erd_table(
        548, 106, 472, "history",
        [
            ("PK", "id", "INTEGER"),
            ("", "created", "TEXT NOT NULL"),
            ("", "kind", "TEXT NOT NULL"),
            ("", "destination", "TEXT NOT NULL"),
            ("", "status", "TEXT NOT NULL"),
            ("", "files", "INTEGER NOT NULL"),
            ("", "bytes", "INTEGER NOT NULL"),
            ("", "seconds", "REAL NOT NULL"),
            ("", "message", "TEXT NOT NULL"),
            ("", "session_name", "TEXT DEFAULT ''"),
            ("", "app_version", "TEXT DEFAULT ''"),
            ("", "device_id", "TEXT DEFAULT ''"),
            ("LOG", "username", "TEXT DEFAULT ''"),
            ("", "source", "TEXT DEFAULT ''"),
            ("", "task_status", "TEXT DEFAULT ''"),
            ("", "verification_status", "TEXT DEFAULT ''"),
            ("", "skipped", "INTEGER DEFAULT 0"),
            ("", "failed", "INTEGER DEFAULT 0"),
            ("", "warnings", "TEXT DEFAULT '[]'"),
        ],
        [
            "LOG: tham chiếu logic tới users.username;",
            "không đặt FK để bảo toàn vết kiểm toán",
        ],
        stroke=GREEN, hdr_fill=GREEN_HDR,
    )

    y_set = 106 + h_hist + 32
    h_set = erd_table(
        548, y_set, 472, "settings",
        [
            ("PK", "key", "TEXT PRIMARY KEY"),
            ("", "value", "TEXT NOT NULL"),
        ],
        [
            "Lưu JSON cấu hình (backup_dir, restore_dir,",
            "theme, clear_password, google_client_id)",
        ],
        stroke=SLATE, hdr_fill=SLATE_LIGHT,
    )

    c.arrow(
        [(263, 106 + h_users), (263, y_perm)],
        color=AMBER, dashed=True, open_head=True,
        label="Liên kết logic: username (1 .. 0..*)", lx=263, ly=106 + h_users + 28, label_size=18.5,
    )
    c.arrow(
        [(506, 192), (527, 192), (527, 496), (548, 496)],
        color=GREEN, dashed=True, open_head=True,
    )
    c.pill(
        548, y_set + h_set + 26, 472, 72,
        [
            ("bold", "Nét đứt xanh: users -> history (username)"),
            ("sans", "Tham chiếu logic 0..1 .. 0..* (không FK)"),
        ],
        fill=GREEN_BG, stroke=GREEN, dashed=True, rx=6, font_size=17.5,
    )

    return c.save_all(3.0)


def main() -> None:
    app = QGuiApplication.instance() or QGuiApplication([])
    for ttf in (
        "ui/assets/fonts/JetBrainsMono-Regular.ttf",
        "ui/assets/fonts/JetBrainsMono-Medium.ttf",
        "ui/assets/fonts/JetBrainsMono-SemiBold.ttf",
        "ui/assets/fonts/JetBrainsMono-Bold.ttf",
    ):
        QFontDatabase.addApplicationFont(str(ROOT / ttf))

    all_err: list[str] = []
    for builder in (build_fig_01, build_fig_02, build_fig_03, build_fig_04, build_fig_05, build_fig_06, build_fig_07):
        all_err.extend(builder())

    if all_err:
        for e in all_err:
            print("OVERFLOW:", e)
        raise SystemExit(f"Found {len(all_err)} overflow(s)")
    print("=== ALL 7 TECHNICAL DIAGRAMS GENERATED WITH 0 OVERFLOWS ===")


if __name__ == "__main__":
    main()
