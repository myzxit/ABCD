"""애플리케이션 테마 (QSS)."""

DARK = """
* { font-family: 'Malgun Gothic', 'Apple SD Gothic Neo', 'NanumGothic', sans-serif; }
QWidget { background: #15171C; color: #E6E8EC; font-size: 13px; }
QMainWindow, QDialog { background: #15171C; }
QLabel { background: transparent; }
QCheckBox, QRadioButton { background: transparent; }

QLabel#Title { font-size: 22px; font-weight: 700; color: #FFFFFF; }
QLabel#Subtitle { font-size: 13px; color: #98A2B3; }
QLabel#SectionTitle { font-size: 15px; font-weight: 700; color: #FFFFFF; padding: 4px 0; }
QLabel#Hint { color: #7A8494; font-size: 12px; }
QLabel#Error { color: #FF6B6B; font-size: 12px; }
QLabel#Success { color: #3ECF8E; font-size: 12px; }
QLabel#Badge {
    background: #2D6CDF; color: white; border-radius: 9px;
    padding: 2px 10px; font-size: 11px; font-weight: 700;
}

QFrame#Card {
    background: #1C1F26; border: 1px solid #2A2F3A; border-radius: 12px;
}
QFrame#Line { background: #2A2F3A; max-height: 1px; border: none; }

QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox, QDateEdit {
    background: #22262F; border: 1px solid #333A47; border-radius: 8px;
    padding: 8px 10px; selection-background-color: #2D6CDF; color: #E6E8EC;
}
QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #2D6CDF;
}
QLineEdit:disabled, QComboBox:disabled { background: #1B1E25; color: #6B7280; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView {
    background: #22262F; border: 1px solid #333A47; selection-background-color: #2D6CDF;
}

QPushButton {
    background: #262B35; border: 1px solid #333A47; border-radius: 8px;
    padding: 8px 16px; color: #E6E8EC; font-weight: 600;
}
QPushButton:hover { background: #2E3440; }
QPushButton:pressed { background: #202631; }
QPushButton:disabled { background: #1B1E25; color: #5B6474; }
QPushButton#Primary { background: #2D6CDF; border: none; color: white; }
QPushButton#Primary:hover { background: #3A7BF0; }
QPushButton#Primary:pressed { background: #2559B8; }
QPushButton#Danger { background: #C13B3B; border: none; color: white; }
QPushButton#Danger:hover { background: #D64848; }
QPushButton#Link {
    background: transparent; border: none; color: #7BA7F5;
    padding: 2px 4px; font-weight: 500; text-decoration: underline;
}

QTabWidget::pane { border: 1px solid #2A2F3A; border-radius: 10px; top: -1px; }
QTabBar::tab {
    background: transparent; padding: 9px 18px; margin-right: 4px;
    border-top-left-radius: 8px; border-top-right-radius: 8px; color: #98A2B3;
    font-weight: 600;
}
QTabBar::tab:selected { background: #1C1F26; color: #FFFFFF; border: 1px solid #2A2F3A; border-bottom: none; }
QTabBar::tab:hover { color: #E6E8EC; }

QTableView, QTableWidget {
    background: #1A1D24; alternate-background-color: #1E222A;
    gridline-color: #2A2F3A; border: 1px solid #2A2F3A; border-radius: 8px;
    selection-background-color: #2D6CDF; selection-color: white;
}
QHeaderView::section {
    background: #232833; color: #C3CAD6; padding: 7px; border: none;
    border-right: 1px solid #2A2F3A; font-weight: 700;
}
QTableWidget::item { padding: 4px; }

QProgressBar {
    background: #22262F; border: none; border-radius: 6px; height: 8px; text-align: center;
}
QProgressBar::chunk { background: #2D6CDF; border-radius: 6px; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #3A4150; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #4A5364; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #3A4150; border-radius: 5px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }

QCheckBox, QRadioButton { spacing: 8px; }
QCheckBox::indicator, QRadioButton::indicator { width: 16px; height: 16px; }
QCheckBox::indicator:unchecked {
    border: 1px solid #4A5364; border-radius: 4px; background: #22262F;
}
QCheckBox::indicator:checked { background: #2D6CDF; border: 1px solid #2D6CDF; border-radius: 4px; }

QStatusBar { background: #12141A; color: #98A2B3; }
QMenuBar { background: #12141A; }
QMenuBar::item:selected { background: #262B35; }
QMenu { background: #1C1F26; border: 1px solid #2A2F3A; }
QMenu::item:selected { background: #2D6CDF; }
QToolTip { background: #22262F; color: #E6E8EC; border: 1px solid #333A47; padding: 5px; }
QGroupBox {
    border: 1px solid #2A2F3A; border-radius: 10px; margin-top: 14px; padding-top: 10px;
    font-weight: 700;
}
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #C3CAD6; }
"""

LIGHT = """
* { font-family: 'Malgun Gothic', 'Apple SD Gothic Neo', 'NanumGothic', sans-serif; }
QWidget { background: #F5F6F8; color: #1B1F27; font-size: 13px; }
QLabel { background: transparent; }
QCheckBox, QRadioButton { background: transparent; }

QLabel#Title { font-size: 22px; font-weight: 700; color: #11151C; }
QLabel#Subtitle { font-size: 13px; color: #5C6675; }
QLabel#SectionTitle { font-size: 15px; font-weight: 700; padding: 4px 0; }
QLabel#Hint { color: #7A8494; font-size: 12px; }
QLabel#Error { color: #D23B3B; font-size: 12px; }
QLabel#Success { color: #159E63; font-size: 12px; }
QLabel#Badge { background: #2D6CDF; color: white; border-radius: 9px; padding: 2px 10px; font-size: 11px; font-weight: 700; }

QFrame#Card { background: #FFFFFF; border: 1px solid #E1E5EC; border-radius: 12px; }
QFrame#Line { background: #E1E5EC; max-height: 1px; border: none; }

QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox, QDateEdit {
    background: #FFFFFF; border: 1px solid #D5DAE3; border-radius: 8px; padding: 8px 10px;
}
QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus { border: 1px solid #2D6CDF; }

QPushButton {
    background: #FFFFFF; border: 1px solid #D5DAE3; border-radius: 8px;
    padding: 8px 16px; font-weight: 600;
}
QPushButton:hover { background: #F0F3F8; }
QPushButton#Primary { background: #2D6CDF; border: none; color: white; }
QPushButton#Primary:hover { background: #3A7BF0; }
QPushButton#Danger { background: #D23B3B; border: none; color: white; }
QPushButton#Link { background: transparent; border: none; color: #2D6CDF; text-decoration: underline; }

QTabWidget::pane { border: 1px solid #E1E5EC; border-radius: 10px; top: -1px; background: #FFFFFF; }
QTabBar::tab { background: transparent; padding: 9px 18px; margin-right: 4px; color: #5C6675; font-weight: 600; }
QTabBar::tab:selected { background: #FFFFFF; color: #11151C; border: 1px solid #E1E5EC; border-bottom: none; }

QTableView, QTableWidget {
    background: #FFFFFF; alternate-background-color: #F7F9FC; gridline-color: #E5E9F0;
    border: 1px solid #E1E5EC; border-radius: 8px; selection-background-color: #2D6CDF; selection-color: white;
}
QHeaderView::section { background: #EEF1F6; padding: 7px; border: none; border-right: 1px solid #E1E5EC; font-weight: 700; }

QProgressBar { background: #E8ECF2; border: none; border-radius: 6px; height: 8px; }
QProgressBar::chunk { background: #2D6CDF; border-radius: 6px; }
QGroupBox { border: 1px solid #E1E5EC; border-radius: 10px; margin-top: 14px; padding-top: 10px; font-weight: 700; background: #FFFFFF; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
QStatusBar { background: #EEF1F6; color: #5C6675; }
"""


def stylesheet(theme: str = "dark") -> str:
    return LIGHT if theme == "light" else DARK
