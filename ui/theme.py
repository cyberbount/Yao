"""Light (Day) and Dark (Night) QSS stylesheet definitions for Yao UI."""

from __future__ import annotations


def build_stylesheet(dark: bool = False) -> str:
    """Build Light (Day) or Dark (Night) rounded stylesheet using JetBrains Mono."""
    if dark:
        bg = "#131318"
        surface = "#1D1D25"
        soft = "#262630"
        input_bg = "#17171E"
        border = "#33323F"
        ink = "#F4EFF2"
        muted = "#A49EA9"
        side_bg = "#1A1A22"
        side_card = "#252530"
        side_border = "#3A3947"
        sec_bg = "#33232B"
        sec_hover = "#452D38"
        sec_ink = "#F2CEDB"
        metric_ink = "#E48AA7"
        disabled_bg = "#25242C"
        disabled_ink = "#6C6772"
        header_bg = "#24242E"
        grid_line = "#2E2D38"
        scroll_handle = "#474554"
    else:
        bg = "#F4F0EA"
        surface = "#FFFCF8"
        soft = "#FAF6F1"
        input_bg = "#FFFFFF"
        border = "#E2DBD6"
        ink = "#29282B"
        muted = "#777174"
        side_bg = "#242429"
        side_card = "#323039"
        side_border = "#4B4754"
        sec_bg = "#EADDE1"
        sec_hover = "#DFC8D0"
        sec_ink = "#70263D"
        metric_ink = "#70263D"
        disabled_bg = "#E9E3E1"
        disabled_ink = "#A59BA0"
        header_bg = "#F4F0EA"
        grid_line = "#EEE7E4"
        scroll_handle = "#D5CCC7"

    return f"""
QWidget {{
    color: {ink};
    font-size: 12px;
    font-family: "JetBrains Mono", monospace;
}}
QMainWindow, QDialog, QMessageBox, QWidget#root, QWidget#page, QScrollArea, QStackedWidget {{
    background: {bg};
}}
QFrame#card QStackedWidget,
QFrame#card QWidget#transparent-pane,
QDialog QStackedWidget#transparent-stack,
QDialog QWidget#transparent-pane,
QDialog QScrollArea#transparent-scroll,
QDialog QScrollArea#transparent-scroll > QWidget > QWidget {{
    background: transparent;
}}
QFrame#sidebar {{
    background: {side_bg};
    border: 1px solid {side_border};
    border-radius: 22px;
}}
QLabel#brand {{ color: #FFFCF8; font-size: 26px; font-weight: 700; }}
QLabel#side-caption {{ color: #B6AFB3; font-size: 10px; }}
QFrame#side-clock {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #352731, stop:1 {side_card});
    border: 1px solid #593949;
    border-radius: 16px;
}}
QLabel#clock-time {{ color: #FFFCF8; font-size: 18px; font-weight: 700; }}
QLabel#clock-date {{ color: #E2C6D0; font-size: 11px; }}
QLabel#clock-engine {{ color: #C5A8B3; font-size: 10px; font-weight: 600; }}
QFrame#side-account {{
    background: {side_card};
    border: 1px solid {side_border};
    border-radius: 16px;
}}
QLabel#side-user {{ color: #FFFCF8; font-size: 12px; font-weight: 600; }}
QPushButton#side-btn {{
    color: #FFFCF8;
    background: #4C4650;
    border: none;
    border-radius: 11px;
    padding: 8px 12px;
    font-size: 11px;
}}
QPushButton#side-btn:hover {{ background: #70263D; }}
QPushButton#nav {{
    text-align: left;
    color: #C9C1C2;
    background: transparent;
    border: none;
    padding: 12px 14px;
    border-radius: 13px;
    font-weight: 500;
}}
QPushButton#nav:checked {{ color: #FFFCF8; background: #70263D; font-weight: 700; }}
QPushButton#nav:hover {{ background: #454047; color: #FFFCF8; }}
QLabel#page-title {{ font-size: 23px; font-weight: 700; }}
QLabel#section-title {{ font-size: 14px; font-weight: 700; }}
QLabel#muted {{ color: {muted}; }}
QLabel#metric {{ font-size: 22px; font-weight: 700; color: {metric_ink}; }}
QLabel#pill {{
    background: {sec_bg};
    color: {sec_ink};
    border-radius: 10px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#hero-pill {{
    background: rgba(255, 252, 248, 0.16);
    color: #FFFCF8;
    border-radius: 10px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 700;
}}
QFrame#card, QFrame#taskbar {{
    background: {surface};
    border: 1px solid {border};
    border-radius: 18px;
}}
QFrame#soft-box {{
    background: {soft};
    border: 1px solid {border};
    border-radius: 14px;
}}
QFrame#hero {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #70263D, stop:1 #8D3550);
    border-radius: 20px;
}}
QFrame#hero QLabel {{ color: #FFFCF8; background: transparent; }}
QLabel#hero-title {{ font-size: 20px; font-weight: 700; }}
QLineEdit, QComboBox, QListWidget, QTableWidget {{
    background: {input_bg};
    color: {ink};
    border: 1px solid {border};
    border-radius: 12px;
    padding: 9px 12px;
}}
QLineEdit:focus, QComboBox:focus, QListWidget:focus {{
    border: 1.5px solid #70263D;
}}
QComboBox::drop-down {{
    border: none;
    width: 28px;
}}
QPushButton {{
    color: {sec_ink};
    background: {sec_bg};
    border: none;
    border-radius: 12px;
    padding: 10px 15px;
    font-weight: 600;
}}
QPushButton:hover {{ background: {sec_hover}; }}
QPushButton#primary {{ color: #FFFCF8; background: #70263D; font-weight: 700; }}
QPushButton#primary:hover {{ background: #842E4A; }}
QPushButton:disabled {{ color: {disabled_ink}; background: {disabled_bg}; }}
QProgressBar {{
    border: none;
    background: {sec_bg};
    border-radius: 6px;
    min-height: 10px;
    max-height: 10px;
}}
QProgressBar::chunk {{ background: #70263D; border-radius: 6px; }}
QHeaderView::section {{
    background: {header_bg};
    color: {muted};
    border: none;
    padding: 9px;
    border-radius: 6px;
}}
QTableWidget {{
    gridline-color: {grid_line};
    selection-background-color: {sec_bg};
    selection-color: {ink};
}}
QCheckBox {{ spacing: 10px; padding: 3px 2px; }}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 6px;
    border: 1.5px solid #9D949B;
    background: {input_bg};
}}
QCheckBox::indicator:hover {{ border-color: #70263D; }}
QCheckBox::indicator:checked {{
    background: #70263D;
    border-color: #70263D;
}}
QTabWidget::pane {{
    border: 1px solid {border};
    border-radius: 14px;
    background: {surface};
}}
QTabBar::tab {{
    background: {sec_bg};
    color: {sec_ink};
    border-radius: 10px;
    padding: 8px 16px;
    margin-right: 6px;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    background: #70263D;
    color: #FFFCF8;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 4px;
}}
QScrollBar::handle:vertical {{
    background: {scroll_handle};
    border-radius: 5px;
    min-height: 28px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
"""


STYLESHEET = build_stylesheet(False)
