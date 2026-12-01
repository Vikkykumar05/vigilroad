"""Shared Operate-mode design tokens, dark QPalette, High-DPI setup, and resize-safe widgets."""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont, QPalette, QPixmap
from PyQt5.QtWidgets import QApplication, QLabel, QSizePolicy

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
QToolTip {{
    background-color: #1e2127;
    color: #f9fafb;
    border: 1px solid #f59e0b;
    padding: 6px 8px;
    border-radius: 5px;
    font-size: 13px;
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QWidget#TableActionCell {{
    background: transparent;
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
    font-size: 16px;
    font-weight: 700;
    color: #f9fafb;
    letter-spacing: 0.2px;
}}
QLabel#MutedLabel {{
    font-size: 13px;
    font-weight: 600;
    color: #d1d5db;
}}
QTabWidget::pane {{
    border: none;
    background: transparent;
}}
QTabBar::tab {{
    background-color: #1e2127;
    color: #d1d5db;
    border: 1px solid #2e3440;
    padding: 9px 20px;
    margin-right: 8px;
    border-radius: 8px;
    font-family: {FONT_DISPLAY};
    font-size: 14px;
    font-weight: 600;
    min-width: 120px;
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
QTabBar::tab:focus {{
    border: 2px solid #fef08a;
}}
QPushButton {{
    background-color: #f59e0b;
    color: #111317;
    font-family: {FONT_DISPLAY};
    font-size: 14px;
    font-weight: 700;
    border: 1px solid #d97706;
    border-radius: 7px;
    padding: 6px 14px;
    min-height: 22px;
}}
QPushButton:hover {{
    background-color: #fbbf24;
    border-color: #fde68a;
}}
QPushButton:focus {{
    border: 2px solid #fef08a;
}}
QPushButton:disabled,
QPushButton#SecondaryBtn:disabled,
QPushButton#DangerBtn:disabled,
QPushButton#SuccessBtn:disabled {{
    background-color: #232730;
    color: #6b7280;
    border: 1px solid #2e3440;
}}
QPushButton#SecondaryBtn {{
    background-color: #272b33;
    color: #f3f4f6;
    border: 1px solid #3f4654;
}}
QPushButton#SecondaryBtn:hover {{
    background-color: #323844;
    border-color: #9ca3af;
}}
QPushButton#DangerBtn {{
    background-color: #dc2626;
    color: #ffffff;
    border: 1px solid #ef4444;
}}
QPushButton#DangerBtn:hover {{
    background-color: #b91c1c;
    border-color: #fca5a5;
}}
QPushButton#SuccessBtn {{
    background-color: #10b981;
    color: #052e16;
    border: 1px solid #059669;
}}
QPushButton#SuccessBtn:hover {{
    background-color: #34d399;
    border-color: #6ee7b7;
}}
QPushButton[compact="true"] {{
    padding: 4px 12px;
    min-height: 18px;
    font-size: 13px;
}}
QPushButton#ChipBtn {{
    background-color: #252932;
    color: #e5e7eb;
    border: 1px solid #3a414e;
    border-radius: 15px;
    padding: 4px 13px;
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
    padding: 5px 10px;
    min-height: 22px;
    font-size: 14px;
    selection-background-color: #f59e0b;
    selection-color: #111317;
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {{
    border: 2px solid #f59e0b;
}}
QComboBox::drop-down, QDateEdit::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    background-color: #252932;
    border-left: 1px solid #3a414e;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
}}
QComboBox::down-arrow, QDateEdit::down-arrow {{
    width: 0px;
    height: 0px;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #f3f4f6;
}}
QComboBox QAbstractItemView {{
    background-color: #1e2127;
    color: #f9fafb;
    border: 1px solid #4b5563;
    selection-background-color: #f59e0b;
    selection-color: #111317;
    font-size: 14px;
    padding: 4px;
}}
QCalendarWidget QWidget {{
    background-color: #1e2127;
    color: #f9fafb;
}}
QCalendarWidget QAbstractItemView:enabled {{
    background-color: #111317;
    color: #f9fafb;
    selection-background-color: #f59e0b;
    selection-color: #111317;
}}
QListWidget {{
    background-color: #111317;
    border: 1px solid #2e3440;
    border-radius: 8px;
    padding: 4px;
}}
QListWidget:focus {{
    border: 2px solid #f59e0b;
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
QTableWidget:focus {{
    border: 2px solid #f59e0b;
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
QCheckBox::indicator:focus {{
    border: 2px solid #fef08a;
}}
QProgressBar {{
    background-color: #111317;
    border: 1px solid #3a414e;
    border-radius: 6px;
    text-align: center;
    color: #ffffff;
    font-family: {FONT_MONO};
    font-size: 12px;
    font-weight: 700;
    min-height: 24px;
}}
QProgressBar::chunk {{
    background-color: #b45309;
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
QSlider::handle:horizontal:focus {{
    border: 2px solid #fef08a;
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


class ScaledVideoLabel(QLabel):
    """QLabel that scales its QPixmap to fit freely on resize without locking min window size."""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._source_pixmap = None
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setMinimumSize(220, 150)

    def setVideoPixmap(self, pixmap: QPixmap):
        self._source_pixmap = pixmap
        self._apply_scaled()

    def clearVideo(self, placeholder_text=""):
        self._source_pixmap = None
        super().clear()
        if placeholder_text:
            self.setText(placeholder_text)

    def _apply_scaled(self):
        if self._source_pixmap is None or self._source_pixmap.isNull():
            return
        target = self.size()
        if target.width() < 20 or target.height() < 20:
            return
        scaled = self._source_pixmap.scaled(target, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        super().setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_scaled()


def clamp_window_to_screen(widget, target_w, target_h):
    """Resize widget cleanly to fit within 92% of the active primary screen."""
    screen = QApplication.primaryScreen()
    if screen is not None:
        avail = screen.availableGeometry()
        w = min(target_w, max(640, int(avail.width() * 0.92)))
        h = min(target_h, max(500, int(avail.height() * 0.92)))
        widget.resize(w, h)
    else:
        widget.resize(target_w, target_h)


def _apply_dark_palette(app):
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#16181c"))
    pal.setColor(QPalette.WindowText, QColor("#f3f4f6"))
    pal.setColor(QPalette.Base, QColor("#111317"))
    pal.setColor(QPalette.AlternateBase, QColor("#1e2127"))
    pal.setColor(QPalette.ToolTipBase, QColor("#1e2127"))
    pal.setColor(QPalette.ToolTipText, QColor("#f9fafb"))
    pal.setColor(QPalette.Text, QColor("#f9fafb"))
    pal.setColor(QPalette.Button, QColor("#272b33"))
    pal.setColor(QPalette.ButtonText, QColor("#f3f4f6"))
    pal.setColor(QPalette.Highlight, QColor("#f59e0b"))
    pal.setColor(QPalette.HighlightedText, QColor("#111317"))
    if hasattr(QPalette, "PlaceholderText"):
        pal.setColor(QPalette.PlaceholderText, QColor("#9ca3af"))
    app.setPalette(pal)


def init_qt_application(argv):
    """Enable High-DPI scaling and initialize QApplication with dark palette & readable font."""
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication.instance() or QApplication(argv)
    app.setStyle("Fusion")
    _apply_dark_palette(app)
    app.setFont(QFont("Segoe UI Variable Text", 11))
    return app
