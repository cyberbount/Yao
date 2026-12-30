"""Publication-grade SVG + 500 DPI PNG benchmark charts (Figures 13 & 14).

Reads directly from unmodified historical benchmark artifacts:
- artifacts/benchmarks/benchmark_mixed_sizes.json
- artifacts/benchmarks/benchmark_profiles.json

No data is fabricated, rounded inconsistently, or re-measured.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF, QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path("/home/cyberbount/PY_APP")
OUT_CHARTS = ROOT / "reports" / "figures_final" / "charts"
OUT_CHARTS.mkdir(parents=True, exist_ok=True)

BURGUNDY = "#672B3D"
BURGUNDY_SOFT = "#9A4A60"
GREEN = "#23533A"
AMBER = "#A86C1E"
SLATE = "#3C424B"
SLATE_BLUE = "#356480"
LIGHT_BG = "#FAF8F5"
GRID = "#DCE0E5"
MUTED = "#525866"
WHITE = "#FFFFFF"

SANS = "DejaVu Sans"
MONO = "JetBrains Mono"


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def render_svg_to_png(svg_str: str, name: str, w: int, h: int, scale: float = 3.0) -> None:
    svg_path = OUT_CHARTS / f"{name}.svg"
    png_path = OUT_CHARTS / f"{name}.png"
    svg_path.write_text(svg_str, encoding="utf-8")

    pw, ph = int(round(w * scale)), int(round(h * scale))
    renderer = QSvgRenderer(QByteArray(svg_str.encode("utf-8")))
    assert renderer.isValid(), f"Invalid SVG in {name}"
    img = QImage(pw, ph, QImage.Format_ARGB32)
    dpi = int(round(pw / (15.80 / 2.54)))
    dpm = int(round(dpi / 0.0254))
    img.setDotsPerMeterX(dpm)
    img.setDotsPerMeterY(dpm)
    img.fill(QColor(WHITE))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    renderer.render(p, QRectF(0, 0, pw, ph))
    p.end()
    img.save(str(png_path))
    print(f"SAVED {name}: SVG={w}x{h}, PNG={pw}x{ph} ({dpi} DPI at 15.8cm)")


def txt(
    els: list[str],
    x: float,
    y: float,
    s: str,
    *,
    size: float = 19.0,
    color: str = SLATE,
    bold: bool = False,
    mono: bool = False,
    anchor: str = "start",
    rotate: float | None = None,
) -> None:
    fam = MONO if mono else SANS
    fw = ' font-weight="bold"' if bold else ""
    tr = f' transform="rotate({rotate} {x:.1f} {y:.1f})"' if rotate is not None else ""
    els.append(
        f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-family="{fam}" '
        f'font-size="{size}"{fw} fill="{color}"{tr}>{esc(s)}</text>'
    )


def build_fig_13() -> None:
    data = json.loads((ROOT / "artifacts" / "benchmarks" / "benchmark_mixed_sizes.json").read_text(encoding="utf-8"))
    rows = data["rows"]
    assert len(rows) == 5

    W, H = 1040, 1210
    els: list[str] = [f'<rect x="0" y="0" width="{W}" height="{H}" fill="{WHITE}"/>']

    # ==========================================================================
    # PANEL A (Top): Processing Latency (s) ± 1 SD across 5 sizes
    # ==========================================================================
    pa_x, pa_y, pa_w, pa_h = 20, 18, 1000, 560
    els.append(f'<rect x="{pa_x}" y="{pa_y}" width="{pa_w}" height="{pa_h}" rx="12" ry="12" fill="{LIGHT_BG}" stroke="{SLATE}" stroke-width="1.8"/>')
    txt(els, pa_x + 22, pa_y + 34, "A. Thời gian xử lý trung bình ± 1 SD (giây) qua 5 mức dung lượng", size=22.0, bold=True, color=BURGUNDY)
    txt(els, pa_x + 22, pa_y + 60, "So sánh Sao lưu (.yaf), Xác minh (Trailer 'T') và Khôi phục qua Staging (thanh sai số: ± 1 SD)", size=18.2, color=MUTED)

    # Plot box A
    gx, gy, gw, gh = 112, 106, 876, 366
    ymax_a = 1.25
    els.append(f'<rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" fill="{WHITE}" stroke="{GRID}" stroke-width="1.2"/>')

    # Y gridlines (0.00 to 1.25 step 0.25)
    for tick in (0.0, 0.25, 0.50, 0.75, 1.00, 1.25):
        yy = gy + gh - (tick / ymax_a) * gh
        els.append(f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx + gw}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1.2" stroke-dasharray="5,4"/>')
        txt(els, gx - 12, yy + 6, f"{tick:.2f}", size=18.0, color=SLATE, mono=True, anchor="end")
    els.append(f'<line x1="{gx}" y1="{gy + gh}" x2="{gx + gw}" y2="{gy + gh}" stroke="{SLATE}" stroke-width="1.8"/>')
    els.append(f'<line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy + gh}" stroke="{SLATE}" stroke-width="1.8"/>')
    txt(els, 42, gy + gh / 2, "Thời gian (giây)", size=19.5, bold=True, color=SLATE, anchor="middle", rotate=-90)

    # Grouped bars (3 series: Backup, Verify, Restore) + ±1 SD error bars
    series_meta = [
        ("backup_seconds", "backup_stddev_seconds", BURGUNDY, "Sao lưu (.yaf)"),
        ("verify_seconds", "verify_stddev_seconds", AMBER, "Xác minh (Verify)"),
        ("restore_seconds", "restore_stddev_seconds", GREEN, "Khôi phục (Restore)"),
    ]
    n_groups = len(rows)
    group_w = gw / n_groups
    bar_w = 38.0
    gap = 8.0

    for gi, r in enumerate(rows):
        cx = gx + (gi + 0.5) * group_w
        start_x = cx - (3 * bar_w + 2 * gap) / 2
        for si, (k_val, k_sd, col, _) in enumerate(series_meta):
            val = float(r[k_val])
            sd = float(r[k_sd])
            bx = start_x + si * (bar_w + gap)
            bh = (val / ymax_a) * gh
            by = gy + gh - bh
            els.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="4" ry="4" fill="{col}" stroke="{SLATE}" stroke-width="1.0"/>')
            # Error bar ± 1 SD
            y_hi = gy + gh - (min(ymax_a, val + sd) / ymax_a) * gh
            y_lo = gy + gh - (max(0.0, val - sd) / ymax_a) * gh
            ex = bx + bar_w / 2
            els.append(f'<line x1="{ex:.1f}" y1="{y_hi:.1f}" x2="{ex:.1f}" y2="{y_lo:.1f}" stroke="#1F242B" stroke-width="2.0"/>')
            els.append(f'<line x1="{ex - 6:.1f}" y1="{y_hi:.1f}" x2="{ex + 6:.1f}" y2="{y_hi:.1f}" stroke="#1F242B" stroke-width="2.0"/>')
            els.append(f'<line x1="{ex - 6:.1f}" y1="{y_lo:.1f}" x2="{ex + 6:.1f}" y2="{y_lo:.1f}" stroke="#1F242B" stroke-width="2.0"/>')
            # Value label cleanly above error bar
            txt(els, ex, y_hi - 7, f"{val:.2f}", size=15.5, bold=True, color=SLATE, mono=True, anchor="middle")

        # X tick label + KDF share hint
        txt(els, cx, gy + gh + 27, f"{r['size_mib']} MiB", size=19.5, bold=True, color=SLATE, anchor="middle")
        txt(els, cx, gy + gh + 49, f"KDF: {r['backup_kdf_seconds']:.2f}s", size=16.5, color=MUTED, mono=True, anchor="middle")

    # Legend A
    lx = gx + 8
    ly = pa_y + pa_h - 22
    for col, lbl, step in [
        (BURGUNDY, "Sao lưu (.yaf)", 215),
        (AMBER, "Xác minh (Verify)", 238),
        (GREEN, "Khôi phục (Restore)", 240),
    ]:
        els.append(f'<rect x="{lx}" y="{ly - 14}" width="20" height="16" rx="3" fill="{col}" stroke="{SLATE}" stroke-width="0.9"/>')
        txt(els, lx + 27, ly, lbl, size=17.5, bold=True, color=SLATE)
        lx += step
    txt(els, gx + gw, ly, "I = ±1 SD (3 lượt)", size=17.0, color=MUTED, mono=True, anchor="end")

    # ==========================================================================
    # PANEL B (Bottom): Throughput (MiB/s) + Peak Python Heap (tracemalloc)
    # ==========================================================================
    pb_x, pb_y, pb_w, pb_h = 20, 598, 1000, 514
    els.append(f'<rect x="{pb_x}" y="{pb_y}" width="{pb_w}" height="{pb_h}" rx="12" ry="12" fill="{LIGHT_BG}" stroke="{SLATE}" stroke-width="1.8"/>')
    txt(els, pb_x + 22, pb_y + 34, "B. Thông lượng trung bình (MiB/s) & Đỉnh bộ nhớ Heap Python (tracemalloc)", size=21.5, bold=True, color=BURGUNDY)
    txt(els, pb_x + 22, pb_y + 60, "Chi phí KDF (~0,10s) được khấu hao khi dữ liệu tăng; Peak Python Heap ổn định <= 4,01 MiB", size=17.8, color=MUTED)

    g2x, g2y, g2w, g2h = 112, 686, 804, 326
    ymax_b = 300.0
    ymax_ram = 10.0  # Right axis: Peak Python Heap (MiB)
    els.append(f'<rect x="{g2x}" y="{g2y}" width="{g2w}" height="{g2h}" fill="{WHITE}" stroke="{GRID}" stroke-width="1.2"/>')

    # Left Y gridlines (0..300 MiB/s) & Right Y ticks (0..10 MiB Heap)
    for i in range(6):
        val_l = i * 60
        val_r = i * 2
        yy = g2y + g2h - (val_l / ymax_b) * g2h
        els.append(f'<line x1="{g2x}" y1="{yy:.1f}" x2="{g2x + g2w}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1.2" stroke-dasharray="5,4"/>')
        txt(els, g2x - 12, yy + 6, f"{val_l}", size=18.0, color=SLATE, mono=True, anchor="end")
        txt(els, g2x + g2w + 12, yy + 6, f"{val_r}", size=18.0, color=SLATE_BLUE, mono=True, anchor="start")

    els.append(f'<line x1="{g2x}" y1="{g2y + g2h}" x2="{g2x + g2w}" y2="{g2y + g2h}" stroke="{SLATE}" stroke-width="1.8"/>')
    els.append(f'<line x1="{g2x}" y1="{g2y}" x2="{g2x}" y2="{g2y + g2h}" stroke="{SLATE}" stroke-width="1.8"/>')
    els.append(f'<line x1="{g2x + g2w}" y1="{g2y}" x2="{g2x + g2w}" y2="{g2y + g2h}" stroke="{SLATE_BLUE}" stroke-width="1.8"/>')

    txt(els, 42, g2y + g2h / 2, "Thông lượng (MiB/s)", size=19.5, bold=True, color=SLATE, anchor="middle", rotate=-90)
    txt(els, 992, g2y + g2h / 2, "Peak Py Heap (MiB)", size=19.0, bold=True, color=SLATE_BLUE, anchor="middle", rotate=90)

    pts_bk, pts_rs, pts_ram = [], [], []
    step_x = g2w / n_groups
    for gi, r in enumerate(rows):
        cx = g2x + (gi + 0.5) * step_x
        ybk = g2y + g2h - (float(r["backup_mib_per_sec"]) / ymax_b) * g2h
        yrs = g2y + g2h - (float(r["restore_mib_per_sec"]) / ymax_b) * g2h
        yram = g2y + g2h - (float(r["peak_py_mib"]) / ymax_ram) * g2h
        pts_bk.append((cx, ybk, float(r["backup_mib_per_sec"])))
        pts_rs.append((cx, yrs, float(r["restore_mib_per_sec"])))
        pts_ram.append((cx, yram, float(r["peak_py_mib"])))

        txt(els, cx, g2y + g2h + 27, f"{r['size_mib']} MiB", size=19.5, bold=True, color=SLATE, anchor="middle")
        txt(els, cx, g2y + g2h + 48, f"Ovh: {r['overhead_pct']:.3f}%", size=16.0, color=MUTED, mono=True, anchor="middle")

    # Draw lines: Backup (solid burgundy), Restore (dashed green), Peak Py Heap (dotted slate-blue)
    els.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pts_ram)}" fill="none" stroke="{SLATE_BLUE}" stroke-width="2.6" stroke-dasharray="5,5"/>')
    els.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pts_bk)}" fill="none" stroke="{BURGUNDY}" stroke-width="3.2"/>')
    els.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pts_rs)}" fill="none" stroke="{GREEN}" stroke-width="3.0" stroke-dasharray="10,5"/>')

    # Markers & non-overlapping data labels
    for gi, ((xb, yb, vb), (xr, yr, vr), (xm, ym, vm)) in enumerate(zip(pts_bk, pts_rs, pts_ram)):
        # Heap square marker (all 5 labels cleanly above the blue dotted line!)
        els.append(f'<rect x="{xm - 6:.1f}" y="{ym - 6:.1f}" width="12" height="12" fill="{WHITE}" stroke="{SLATE_BLUE}" stroke-width="2.4"/>')
        txt(els, xm, ym - 14, f"{vm:.2f} MiB", size=15.5, bold=True, color=SLATE_BLUE, mono=True, anchor="middle")

        # Backup circle marker & Restore diamond marker
        els.append(f'<circle cx="{xb:.1f}" cy="{yb:.1f}" r="7" fill="{BURGUNDY}" stroke="{WHITE}" stroke-width="1.8"/>')
        els.append(f'<polygon points="{xr:.1f},{yr - 8:.1f} {xr + 8:.1f},{yr:.1f} {xr:.1f},{yr + 8:.1f} {xr - 8:.1f},{yr:.1f}" fill="{GREEN}" stroke="{WHITE}" stroke-width="1.6"/>')

        if gi == 0:
            txt(els, xb - 14, yb - 12, f"{vb:.1f}", size=16.5, bold=True, color=BURGUNDY, mono=True, anchor="end")
            txt(els, xr + 16, yr - 16, f"{vr:.1f}", size=16.5, bold=True, color=GREEN, mono=True, anchor="start")
        elif gi == 1:
            txt(els, xb - 16, yb - 12, f"{vb:.1f}", size=16.5, bold=True, color=BURGUNDY, mono=True, anchor="end")
            txt(els, xr + 14, yr + 24, f"{vr:.1f}", size=16.5, bold=True, color=GREEN, mono=True, anchor="start")
        elif gi == 2:
            txt(els, xb - 14, yb - 12, f"{vb:.1f}", size=16.5, bold=True, color=BURGUNDY, mono=True, anchor="end")
            txt(els, xr + 14, yr + 22, f"{vr:.1f}", size=16.5, bold=True, color=GREEN, mono=True, anchor="start")
        elif gi == 3:
            txt(els, xb - 10, yb - 15, f"{vb:.1f}", size=16.5, bold=True, color=BURGUNDY, mono=True, anchor="end")
            txt(els, xr + 10, yr + 24, f"{vr:.1f}", size=16.5, bold=True, color=GREEN, mono=True, anchor="start")
        else:
            txt(els, xb - 10, yb + 26, f"{vb:.1f}", size=16.5, bold=True, color=BURGUNDY, mono=True, anchor="end")
            txt(els, xr, yr - 15, f"{vr:.1f}", size=16.5, bold=True, color=GREEN, mono=True, anchor="middle")

    # Legend B (generous spacing, 0 overlap)
    l2x = g2x + 12
    l2y = pb_y + pb_h - 22
    els.append(f'<line x1="{l2x}" y1="{l2y - 6}" x2="{l2x + 30}" y2="{l2y - 6}" stroke="{BURGUNDY}" stroke-width="3.2"/>')
    els.append(f'<circle cx="{l2x + 15}" cy="{l2y - 6}" r="5.5" fill="{BURGUNDY}"/>')
    txt(els, l2x + 38, l2y, "Sao lưu (MiB/s)", size=17.5, bold=True, color=SLATE)

    l2x += 252
    els.append(f'<line x1="{l2x}" y1="{l2y - 6}" x2="{l2x + 30}" y2="{l2y - 6}" stroke="{GREEN}" stroke-width="3.0" stroke-dasharray="8,4"/>')
    els.append(f'<polygon points="{l2x + 15},{l2y - 12} {l2x + 21},{l2y - 6} {l2x + 15},{l2y} {l2x + 9},{l2y - 6}" fill="{GREEN}"/>')
    txt(els, l2x + 38, l2y, "Khôi phục (MiB/s)", size=17.5, bold=True, color=SLATE)

    l2x += 276
    els.append(f'<line x1="{l2x}" y1="{l2y - 6}" x2="{l2x + 28}" y2="{l2y - 6}" stroke="{SLATE_BLUE}" stroke-width="2.5" stroke-dasharray="4,4"/>')
    els.append(f'<rect x="{l2x + 9}" y="{l2y - 11}" width="10" height="10" fill="{WHITE}" stroke="{SLATE_BLUE}" stroke-width="2"/>')
    txt(els, l2x + 36, l2y, "Peak Py Heap (MiB)", size=17.5, bold=True, color=SLATE_BLUE)

    # Provenance footer
    els.append(f'<rect x="20" y="1126" width="1000" height="68" rx="8" ry="8" fill="{WHITE}" stroke="{SLATE}" stroke-width="1.3" stroke-dasharray="6,4"/>')
    txt(els, 34, 1152, "Nguồn gốc: Linux WSL2/ext4 · Python 3.12 · cryptography==51.0.1 · repeats=3 · SHA-256 100% (trước F-IND-001).", size=15.0, bold=True, color=SLATE)
    txt(els, 34, 1178, "Lưu ý: Peak Py Heap đo bằng tracemalloc (bộ nhớ Python heap, không phải tổng RSS tiến trình); không đại diện Windows NTFS.", size=14.8, color=MUTED)

    svg = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
        + "\n  ".join(els)
        + "\n</svg>\n"
    )
    render_svg_to_png(svg, "fig_13_size_benchmark", W, H, scale=3.0)


def build_fig_14() -> None:
    data = json.loads((ROOT / "artifacts" / "benchmarks" / "benchmark_profiles.json").read_text(encoding="utf-8"))
    rows = data["rows"]
    assert len(rows) == 4

    profile_labels = {
        "mixed": ("mixed", "Hỗn hợp · 10 MiB"),
        "single_large": ("single_large", "1 tệp lớn · 100 MiB"),
        "many_small": ("many_small", "400 tệp nhỏ · 4 MiB"),
        "deep_tree": ("deep_tree", "Cây 12 cấp · 10 MiB"),
    }

    W, H = 1040, 1180
    els: list[str] = [f'<rect x="0" y="0" width="{W}" height="{H}" fill="{WHITE}"/>']

    # ==========================================================================
    # PANEL A (Top): Throughput (MiB/s) across 4 Workload Profiles + Overhead & Peak Py Heap
    # ==========================================================================
    pa_x, pa_y, pa_w, pa_h = 20, 18, 1000, 514
    els.append(f'<rect x="{pa_x}" y="{pa_y}" width="{pa_w}" height="{pa_h}" rx="12" ry="12" fill="{LIGHT_BG}" stroke="{SLATE}" stroke-width="1.8"/>')
    txt(els, pa_x + 22, pa_y + 34, "A. Thông lượng trung bình Sao lưu & Khôi phục (MiB/s) theo 4 cấu trúc tệp", size=22.0, bold=True, color=BURGUNDY)
    txt(els, pa_x + 22, pa_y + 60, "Kèm chi phí dung lượng tăng thêm (Overhead) và đỉnh Python Heap (tracemalloc) trên từng hồ sơ", size=18.2, color=MUTED)

    gx, gy, gw, gh = 112, 104, 876, 300
    ymax_a = 250.0
    els.append(f'<rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" fill="{WHITE}" stroke="{GRID}" stroke-width="1.2"/>')

    for tick in (0, 50, 100, 150, 200, 250):
        yy = gy + gh - (tick / ymax_a) * gh
        els.append(f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx + gw}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1.2" stroke-dasharray="5,4"/>')
        txt(els, gx - 12, yy + 6, f"{tick}", size=18.0, color=SLATE, mono=True, anchor="end")
    els.append(f'<line x1="{gx}" y1="{gy + gh}" x2="{gx + gw}" y2="{gy + gh}" stroke="{SLATE}" stroke-width="1.8"/>')
    els.append(f'<line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy + gh}" stroke="{SLATE}" stroke-width="1.8"/>')
    txt(els, 42, gy + gh / 2, "Thông lượng (MiB/s)", size=19.5, bold=True, color=SLATE, anchor="middle", rotate=-90)

    n_prof = len(rows)
    grp_w = gw / n_prof
    bw = 54.0
    bgap = 12.0

    for idx, r in enumerate(rows):
        cx = gx + (idx + 0.5) * grp_w
        bk_tp = float(r["backup_mib_per_sec"])
        rs_tp = float(r["restore_mib_per_sec"])
        for si, (val, col) in enumerate([(bk_tp, BURGUNDY), (rs_tp, GREEN)]):
            bx = cx - bw - bgap / 2 if si == 0 else cx + bgap / 2
            bh = max(4.0, (val / ymax_a) * gh)
            by = gy + gh - bh
            els.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" ry="4" fill="{col}" stroke="{SLATE}" stroke-width="1.0"/>')
            txt(els, bx + bw / 2, by - 8, f"{val:.1f}", size=17.5, bold=True, color=col, mono=True, anchor="middle")

        short, desc = profile_labels[r["profile"]]
        txt(els, cx, gy + gh + 25, short, size=18.5, bold=True, mono=True, color=SLATE, anchor="middle")
        txt(els, cx, gy + gh + 47, desc, size=17.2, color=SLATE, anchor="middle")
        txt(
            els, cx, gy + gh + 69,
            f"Ovh {r['overhead_pct']:.3f}% | {r['peak_py_mib']:.2f} MiB",
            size=14.8, color=MUTED, mono=True, anchor="middle",
        )

    lx, ly = gx + 14, pa_y + pa_h - 18
    for col, lbl in [(BURGUNDY, "Sao lưu (.yaf)"), (GREEN, "Khôi phục (đã xác thực toàn gói)")]:
        els.append(f'<rect x="{lx}" y="{ly - 14}" width="20" height="16" rx="3" fill="{col}" stroke="{SLATE}" stroke-width="0.9"/>')
        txt(els, lx + 28, ly, lbl, size=18.0, bold=True, color=SLATE)
        lx += 260

    # ==========================================================================
    # PANEL B (Bottom): Restore Time Breakdown (KDF vs Decrypt+Staging vs Merge) ± 1 SD
    # ==========================================================================
    pb_x, pb_y, pb_w, pb_h = 20, 552, 1000, 526
    els.append(f'<rect x="{pb_x}" y="{pb_y}" width="{pb_w}" height="{pb_h}" rx="12" ry="12" fill="{LIGHT_BG}" stroke="{SLATE}" stroke-width="1.8"/>')
    txt(els, pb_x + 22, pb_y + 34, "B. Phân rã thời gian Khôi phục theo 3 công đoạn (giây, thanh sai số ± 1 SD)", size=22.0, bold=True, color=BURGUNDY)
    txt(els, pb_x + 22, pb_y + 60, "Làm rõ chi phí hợp nhất tệp (Merge): ở 400 tệp nhỏ (many_small), Merge chiếm 61,4% tổng thời gian", size=18.2, color=MUTED)

    g2x, g2y, g2w, g2h = 112, 638, 876, 336
    ymax_b = 1.15
    els.append(f'<rect x="{g2x}" y="{g2y}" width="{g2w}" height="{g2h}" fill="{WHITE}" stroke="{GRID}" stroke-width="1.2"/>')

    for tick in (0.0, 0.25, 0.50, 0.75, 1.00):
        yy = g2y + g2h - (tick / ymax_b) * g2h
        els.append(f'<line x1="{g2x}" y1="{yy:.1f}" x2="{g2x + g2w}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1.2" stroke-dasharray="5,4"/>')
        txt(els, g2x - 12, yy + 6, f"{tick:.2f}", size=18.0, color=SLATE, mono=True, anchor="end")
    els.append(f'<line x1="{g2x}" y1="{g2y + g2h}" x2="{g2x + g2w}" y2="{g2y + g2h}" stroke="{SLATE}" stroke-width="1.8"/>')
    els.append(f'<line x1="{g2x}" y1="{g2y}" x2="{g2x}" y2="{g2y + g2h}" stroke="{SLATE}" stroke-width="1.8"/>')
    txt(els, 42, g2y + g2h / 2, "Thời gian khôi phục (giây)", size=19.5, bold=True, color=SLATE, anchor="middle", rotate=-90)

    sbw = 112.0
    for idx, r in enumerate(rows):
        cx = g2x + (idx + 0.5) * grp_w
        bx = cx - sbw / 2
        kdf = float(r["restore_kdf_seconds"])
        dec = float(r["restore_decrypt_staging_seconds"])
        mrg = float(r["restore_merge_seconds"])
        tot = float(r["restore_seconds"])
        sd = float(r["restore_stddev_seconds"])

        # Stacked segments bottom-up: KDF -> Decrypt+Staging -> Merge
        cur_y = g2y + g2h
        for seg_val, seg_col in [(kdf, BURGUNDY), (dec, SLATE_BLUE), (mrg, AMBER)]:
            sh = (seg_val / ymax_b) * g2h
            if sh > 0.5:
                els.append(f'<rect x="{bx:.1f}" y="{cur_y - sh:.1f}" width="{sbw:.1f}" height="{sh:.1f}" fill="{seg_col}" stroke="{WHITE}" stroke-width="1.2"/>')
            cur_y -= sh

        # Total error bar (± 1 SD) centered on top of stacked total
        y_hi = g2y + g2h - (min(ymax_b, tot + sd) / ymax_b) * g2h
        y_lo = g2y + g2h - (max(0.0, tot - sd) / ymax_b) * g2h
        els.append(f'<line x1="{cx:.1f}" y1="{y_hi:.1f}" x2="{cx:.1f}" y2="{y_lo:.1f}" stroke="#1F242B" stroke-width="2.2"/>')
        els.append(f'<line x1="{cx - 8:.1f}" y1="{y_hi:.1f}" x2="{cx + 8:.1f}" y2="{y_hi:.1f}" stroke="#1F242B" stroke-width="2.2"/>')
        els.append(f'<line x1="{cx - 8:.1f}" y1="{y_lo:.1f}" x2="{cx + 8:.1f}" y2="{y_lo:.1f}" stroke="#1F242B" stroke-width="2.2"/>')

        txt(els, cx, y_hi - 9, f"{tot:.3f}s ± {sd:.3f}", size=16.5, bold=True, color=SLATE, mono=True, anchor="middle")

        # Annotate Merge highlight cleanly inside amber bar on 2 lines (0 clipping!)
        if r["profile"] == "many_small":
            mrg_pct = (mrg / tot) * 100.0
            mrg_mid_y = g2y + g2h - ((kdf + dec + mrg / 2) / ymax_b) * g2h
            txt(els, cx, mrg_mid_y - 4, f"{mrg:.3f}s", size=16.0, bold=True, color=WHITE, mono=True, anchor="middle")
            txt(els, cx, mrg_mid_y + 18, f"({mrg_pct:.1f}%)", size=15.5, bold=True, color=WHITE, mono=True, anchor="middle")

        short, _ = profile_labels[r["profile"]]
        txt(els, cx, g2y + g2h + 26, short, size=18.5, bold=True, mono=True, color=SLATE, anchor="middle")
        txt(els, cx, g2y + g2h + 48, f"Merge: {mrg:.4f}s", size=16.0, color=AMBER if mrg > 0.02 else MUTED, mono=True, bold=(mrg > 0.02), anchor="middle")

    # Legend B
    l2x, l2y = g2x + 14, pb_y + pb_h - 18
    for col, lbl in [
        (BURGUNDY, "KDF Argon2id"),
        (SLATE_BLUE, "Giải mã AES-GCM + Staging"),
        (AMBER, "Hợp nhất Staging (Merge)"),
    ]:
        els.append(f'<rect x="{l2x}" y="{l2y - 14}" width="20" height="16" rx="3" fill="{col}" stroke="{SLATE}" stroke-width="0.9"/>')
        txt(els, l2x + 28, l2y, lbl, size=17.8, bold=True, color=SLATE)
        l2x += 276 if col != SLATE_BLUE else 318

    # Provenance footer
    els.append(f'<rect x="20" y="1094" width="1000" height="68" rx="8" ry="8" fill="{WHITE}" stroke="{SLATE}" stroke-width="1.3" stroke-dasharray="6,4"/>')
    txt(els, 34, 1120, "Nguồn gốc: Linux WSL2/ext4 · Python 3.12 · cryptography==51.0.1 · repeats=3 · SHA-256 100% (trước F-IND-001).", size=15.0, bold=True, color=SLATE)
    txt(els, 34, 1146, "Lưu ý: Peak Py Heap (tracemalloc) phản ánh Python heap, không phải tổng bộ nhớ tiến trình; không đại diện Windows NTFS.", size=14.8, color=MUTED)

    svg = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
        + "\n  ".join(els)
        + "\n</svg>\n"
    )
    render_svg_to_png(svg, "fig_14_workload_benchmark", W, H, scale=3.0)


def main() -> None:
    app = QGuiApplication.instance() or QGuiApplication([])
    for ttf in (
        "ui/assets/fonts/JetBrainsMono-Regular.ttf",
        "ui/assets/fonts/JetBrainsMono-Medium.ttf",
        "ui/assets/fonts/JetBrainsMono-SemiBold.ttf",
        "ui/assets/fonts/JetBrainsMono-Bold.ttf",
    ):
        QFontDatabase.addApplicationFont(str(ROOT / ttf))

    build_fig_13()
    build_fig_14()
    print("=== ALL 2 BENCHMARK CHARTS GENERATED ===")


if __name__ == "__main__":
    main()
