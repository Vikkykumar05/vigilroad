"""Shared Operate-mode design tokens, High-DPI setup, and PyQt5 stylesheet for VigilRoad.

Visual World: Municipal Traffic Operations — Asphalt Charcoal surfaces, Signal Amber primary
accent, Highway DIN (`Bahnschrift`) display/controls, `Segoe UI Variable Text` body, and
`Cascadia Mono` tabular telemetry.
"""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication

FONT_DISPLAY = "'Bahnschrift', 'Segoe UI Variable Display', 'Segoe UI', sans-serif"
FONT_BODY = "'Segoe UI Variable Text', 'Segoe UI', Arial, sans-serif"
FONT_MONO = "'Cascadia Mono', 'Consolas', monospace"

APP_STYLE = f"""
QWidget {{
    background-color: #16181c;
    color: #f3f4f6;
    font-family: {FONT_BODY};
    font-size: 14px;
}}
QFrame#Card {{
    background-color: #1e2127;
    border: 1px solid #2e3440;
    border-radius: 10px;
}}
QFrame#StatPill {{
    background-color: #15171c;
    border: 1px solid #2e3440;
    border-radius: 8px;
}}
QLabel {{
    background: transparent;
    color: #f3f4f6;
}}
QLabel#SectionTitle {{
    font-family: {FONT_DISPLAY};
    font-size: 17px;
    font-weight: 700;
    color: #f9fafb;
    letter-spacing: 0.3px;
}}
QLabel#MutedLabel {{
    font-size: 13px;
    font-weight: 600;
    color: #d1d5db;
}}
QLabel#MonoValue {{
    font-family: {FONT_MONO};
    font-size: 13px;
    color: #f3f4f6;
}}
QTabWidget::pane {{
    border: none;
    background: transparent;
}}
QTabBar::tab {{
    background-color: #1e2127;
    color: #d1d5db;
    border: 1px solid #2e3440;
    padding: 10px 24px;
    margin-right: 8px;
    border-radius: 8px;
    font-family: {FONT_DISPLAY};
    font-size: 15px;
    font-weight: 600;
    min-width: 130px;
}}
QTabBar::tab:selected {{
    background-color: #f59e0b;
    color: #111317;
    border-color: #fbbf24;
    font-weight: 700;
}}
QTabBar::tab:hover:!selected {{
    background-color: #272b33;
    color: #ffffff;
    border-color: #4b5563;
}}
QPushButton {{
    background-color: #f59e0b;
    color: #111317;
    font-family: {FONT_DISPLAY};
    font-size: 14px;
    font-weight: 700;
    border: 1px solid #d97706;
    border-radius: 7px;
    padding: 7px 15px;
    min-height: 22px;
}}
QPushButton:hover {{
    background-color: #fbbf24;
    border-color: #fde68a;
}}
QPushButton:focus {{
    border: 2px solid #fef08a;
}}
QPushButton:disabled {{
    background-color: #262a32;
    color: #6b7280;
    border-color: #2e3440;
}}
QPushButton#SecondaryBtn {{
    background-color: #272b33;
    color: #f3f4f6;
    border: 1px solid #3f4654;
}}
QPushButton#SecondaryBtn:hover {{
    background-color: #323844;
    border-color: #6b7280;
}}
QPushButton#DangerBtn {{
    background-color: #dc2626;
    color: #ffffff;
    border-color: #ef4444;
}}
QPushButton#DangerBtn:hover {{
    background-color: #b91c1c;
    border-color: #fca5a5;
}}
QPushButton#SuccessBtn {{
    background-color: #10b981;
    color: #052e16;
    border-color: #059669;
}}
QPushButton#SuccessBtn:hover {{
    background-color: #34d399;
    border-color: #6ee7b7;
}}
QPushButton#ChipBtn {{
    background-color: #252932;
    color: #e5e7eb;
    border: 1px solid #3a414e;
    border-radius: 16px;
    padding: 5px 14px;
    font-family: {FONT_DISPLAY};
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#ChipBtn:hover {{
    border-color: #f59e0b;
    color: #ffffff;
    background-color: #2d323d;
}}
QPushButton#ChipBtn[active="true"] {{
    background-color: #f59e0b;
    border-color: #fbbf24;
    color: #111317;
    font-weight: 700;
}}
QLineEdit, QComboBox, QDateEdit, QSpinBox {{
    background-color: #111317;
    color: #f9fafb;
    border: 1px solid #3a414e;
    border-radius: 7px;
    padding: 6px 10px;
    min-height: 22px;
    font-size: 14px;
    selection-background-color: #f59e0b;
    selection-color: #111317;
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {{
    border: 1px solid #f59e0b;
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background-color: #1e2127;
    color: #f9fafb;
    border: 1px solid #3a414e;
    selection-background-color: #f59e0b;
    selection-color: #111317;
    font-size: 14px;
    padding: 4px;
}}
QListWidget {{
    background-color: #111317;
    border: 1px solid #2e3440;
    border-radius: 8px;
    outline: none;
    padding: 4px;
}}
QListWidget::item {{
    background-color: #1e2127;
    border: 1px solid #2e3440;
    border-radius: 8px;
    margin: 4px;
}}
QListWidget::item:hover {{
    border-color: #4b5563;
    background-color: #252932;
}}
QListWidget::item:selected {{
    background-color: #2a2417;
    border: 1px solid #f59e0b;
}}
QTableWidget {{
    background-color: #111317;
    border: 1px solid #2e3440;
    border-radius: 8px;
    gridline-color: #262a33;
    color: #f3f4f6;
    font-size: 13px;
}}
QTableWidget::item {{
    padding: 6px 8px;
}}
QHeaderView::section {{
    background-color: #1e2127;
    color: #d1d5db;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #3a414e;
    font-family: {FONT_DISPLAY};
    font-size: 13px;
    font-weight: 700;
}}
QCheckBox {{
    spacing: 8px;
    color: #e5e7eb;
    font-size: 13px;
    font-weight: 600;
    background: transparent;
}}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid #4b5563;
    background-color: #111317;
}}
QCheckBox::indicator:checked {{
    background-color: #f59e0b;
    border-color: #fbbf24;
}}
QProgressBar {{
    background-color: #111317;
    border: 1px solid #3a414e;
    border-radius: 6px;
    text-align: center;
    color: #f9fafb;
    font-family: {FONT_MONO};
    font-size: 12px;
    font-weight: 700;
    min-height: 22px;
}}
QProgressBar::chunk {{
    background-color: #d97706;
    border-radius: 5px;
}}
QSlider::groove:horizontal {{
    height: 6px;
    background: #272b33;
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: #f59e0b;
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
}}
QScrollBar:vertical {{
    background: #111317;
    width: 10px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: #3a414e;
    border-radius: 5px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: #4b5563;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
"""


def init_qt_application(argv):
    """Enable High-DPI scaling and initialize QApplication with readable typography."""
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication.instance() or QApplication(argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI Variable Text", 11))
    return app
