"""Dark theme stylesheet for SwarmDash Qt GUI."""

# --- Color palette ---
BG_DARK = "#1a1b2e"
BG_SURFACE = "#252640"
BG_CARD = "#2d2e4a"
BG_HOVER = "#353660"
BG_SIDEBAR = "#14152a"
BORDER = "#3a3b5c"
BORDER_SUBTLE = "#2e2f50"

TEXT_PRIMARY = "#e2e4f0"
TEXT_SECONDARY = "#9395b0"
TEXT_MUTED = "#6b6d88"

ACCENT_GREEN = "#4ade80"
ACCENT_YELLOW = "#facc15"
ACCENT_RED = "#f87171"
ACCENT_BLUE = "#60a5fa"
ACCENT_PURPLE = "#a78bfa"

# --- QSS Stylesheet ---
DARK_THEME_QSS = f"""
/* ===== Global ===== */
QMainWindow {{
    background-color: {BG_DARK};
    color: {TEXT_PRIMARY};
    font-family: "Inter", "Segoe UI", "Helvetica Neue", Arial, sans-serif;
    font-size: 13px;
}}

QWidget {{
    background-color: {BG_DARK};
    color: {TEXT_PRIMARY};
    font-family: "Inter", "Segoe UI", "Helvetica Neue", Arial, sans-serif;
    font-size: 13px;
    border: none;
}}

/* ===== Sidebar ===== */
QWidget#sidebar {{
    background-color: {BG_SIDEBAR};
    border-right: 1px solid {BORDER_SUBTLE};
}}

QLabel#sidebar-logo {{
    color: {ACCENT_PURPLE};
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
    padding: 8px 0px;
    background-color: transparent;
}}

QPushButton#sidebar-btn {{
    background-color: transparent;
    color: {TEXT_MUTED};
    border: none;
    border-left: 3px solid transparent;
    font-size: 22px;
    padding: 14px 0px;
    min-width: 56px;
    min-height: 44px;
}}

QPushButton#sidebar-btn:hover {{
    color: {TEXT_PRIMARY};
    background-color: rgba(255, 255, 255, 0.04);
}}

QPushButton#sidebar-btn[active="true"] {{
    color: {ACCENT_PURPLE};
    border-left: 3px solid {ACCENT_PURPLE};
    background-color: rgba(167, 139, 250, 0.08);
}}

/* ===== Cards ===== */
QFrame#card {{
    background-color: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    padding: 16px;
    margin: 4px;
}}

QFrame#card:hover {{
    border: 1px solid {BORDER};
    background-color: {BG_HOVER};
}}

/* ===== Labels ===== */
QLabel {{
    background-color: transparent;
    border: none;
    color: {TEXT_PRIMARY};
}}

QLabel#heading {{
    font-size: 18px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
    padding: 4px 0px;
}}

QLabel#subheading {{
    font-size: 14px;
    font-weight: 600;
    color: {TEXT_SECONDARY};
    padding: 2px 0px;
}}

QLabel#muted {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}

QLabel#stat-value {{
    font-size: 28px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#stat-label {{
    font-size: 11px;
    font-weight: 600;
    color: {TEXT_SECONDARY};
    text-transform: uppercase;
    letter-spacing: 1px;
}}

/* ===== Status badges ===== */
QLabel#badge-green {{
    background-color: rgba(74, 222, 128, 0.15);
    color: {ACCENT_GREEN};
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}

QLabel#badge-yellow {{
    background-color: rgba(250, 204, 21, 0.15);
    color: {ACCENT_YELLOW};
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}

QLabel#badge-red {{
    background-color: rgba(248, 113, 113, 0.15);
    color: {ACCENT_RED};
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}

QLabel#badge-blue {{
    background-color: rgba(96, 165, 250, 0.15);
    color: {ACCENT_BLUE};
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}

QLabel#badge-purple {{
    background-color: rgba(167, 139, 250, 0.15);
    color: {ACCENT_PURPLE};
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}

/* ===== Buttons ===== */
QPushButton {{
    background-color: {BG_SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {BG_HOVER};
    border: 1px solid {ACCENT_PURPLE};
}}

QPushButton:pressed {{
    background-color: {BG_CARD};
}}

QPushButton#primary {{
    background-color: {ACCENT_PURPLE};
    color: #ffffff;
    border: none;
}}

QPushButton#primary:hover {{
    background-color: #9678e8;
}}

/* ===== Tables ===== */
QTableWidget {{
    background-color: {BG_SURFACE};
    alternate-background-color: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    gridline-color: {BORDER_SUBTLE};
    selection-background-color: rgba(167, 139, 250, 0.2);
    selection-color: {TEXT_PRIMARY};
    font-size: 13px;
}}

QTableWidget::item {{
    padding: 8px 12px;
    border-bottom: 1px solid {BORDER_SUBTLE};
}}

QTableWidget::item:hover {{
    background-color: {BG_HOVER};
}}

QHeaderView {{
    background-color: {BG_SURFACE};
    border: none;
}}

QHeaderView::section {{
    background-color: {BG_SURFACE};
    color: {TEXT_SECONDARY};
    border: none;
    border-bottom: 2px solid {BORDER};
    padding: 10px 12px;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}

QHeaderView::section:hover {{
    color: {TEXT_PRIMARY};
}}

/* ===== Scroll Areas ===== */
QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollBar:vertical {{
    background-color: {BG_DARK};
    width: 8px;
    margin: 0;
    border-radius: 4px;
}}

QScrollBar::handle:vertical {{
    background-color: {BORDER};
    min-height: 30px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {TEXT_MUTED};
}}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {{
    height: 0;
}}

QScrollBar:horizontal {{
    background-color: {BG_DARK};
    height: 8px;
    margin: 0;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal {{
    background-color: {BORDER};
    min-width: 30px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal:hover {{
    background-color: {TEXT_MUTED};
}}

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal {{
    width: 0;
}}

/* ===== Splitter ===== */
QSplitter {{
    background-color: transparent;
}}

QSplitter::handle {{
    background-color: {BORDER_SUBTLE};
    margin: 1px;
}}

QSplitter::handle:horizontal {{
    width: 1px;
}}

QSplitter::handle:vertical {{
    height: 1px;
}}

/* ===== Status Bar ===== */
QStatusBar {{
    background-color: {BG_SIDEBAR};
    color: {TEXT_MUTED};
    border-top: 1px solid {BORDER_SUBTLE};
    font-size: 12px;
    padding: 2px 12px;
    min-height: 24px;
}}

QStatusBar::item {{
    border: none;
}}

QStatusBar QLabel {{
    color: {TEXT_MUTED};
    font-size: 12px;
    padding: 0 8px;
}}

/* ===== Tool tips ===== */
QToolTip {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 4px;
    padding: 6px 10px;
    font-size: 12px;
}}

/* ===== Line Edit / Input ===== */
QLineEdit {{
    background-color: {BG_SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 13px;
    selection-background-color: rgba(167, 139, 250, 0.3);
}}

QLineEdit:focus {{
    border: 1px solid {ACCENT_PURPLE};
}}

/* ===== Combo Box ===== */
QComboBox {{
    background-color: {BG_SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 13px;
}}

QComboBox:hover {{
    border: 1px solid {ACCENT_PURPLE};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox QAbstractItemView {{
    background-color: {BG_SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    selection-background-color: {BG_HOVER};
    selection-color: {TEXT_PRIMARY};
}}

/* ===== Tab Widget ===== */
QTabWidget::pane {{
    background-color: {BG_DARK};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    margin-top: -1px;
}}

QTabBar::tab {{
    background-color: {BG_SURFACE};
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER_SUBTLE};
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 16px;
    margin-right: 2px;
    font-size: 12px;
    font-weight: 600;
}}

QTabBar::tab:selected {{
    background-color: {BG_DARK};
    color: {TEXT_PRIMARY};
    border-bottom: 2px solid {ACCENT_PURPLE};
}}

QTabBar::tab:hover:!selected {{
    background-color: {BG_HOVER};
    color: {TEXT_PRIMARY};
}}

/* ===== Progress Bar ===== */
QProgressBar {{
    background-color: {BG_SURFACE};
    border: none;
    border-radius: 4px;
    height: 6px;
    text-align: center;
    font-size: 1px;
}}

QProgressBar::chunk {{
    background-color: {ACCENT_PURPLE};
    border-radius: 4px;
}}

/* ===== Context Menus ===== */
QMenu {{
    background-color: {BG_SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 4px;
    color: {TEXT_PRIMARY};
    font-size: 13px;
}}

QMenu::item {{
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}}

QMenu::item:selected {{
    background-color: {BG_HOVER};
}}

QMenu::separator {{
    height: 1px;
    background-color: {BORDER_SUBTLE};
    margin: 4px 8px;
}}

/* ===== Plain Text Edit ===== */
QPlainTextEdit {{
    background-color: {BG_SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 13px;
    selection-background-color: rgba(167, 139, 250, 0.3);
}}

QPlainTextEdit:focus {{
    border: 1px solid {ACCENT_PURPLE};
}}

/* ===== Dialog ===== */
QDialog {{
    background-color: {BG_DARK};
    color: {TEXT_PRIMARY};
}}

/* ===== Group Box ===== */
QGroupBox {{
    background-color: transparent;
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    margin-top: 16px;
    padding-top: 16px;
    font-size: 13px;
    font-weight: 600;
    color: {TEXT_SECONDARY};
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 8px;
    color: {TEXT_SECONDARY};
}}

/* ===== Activity Panel ===== */
#activity-event {{
    background-color: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 4px;
    padding: 4px 8px;
    margin: 1px 0px;
}}

#activity-event:hover {{
    background-color: {BG_HOVER};
    border: 1px solid {BORDER};
}}

#activity-token-bar {{
    background-color: {BG_SURFACE};
    border-top: 1px solid {BORDER_SUBTLE};
    border-radius: 0px;
}}

QCheckBox#activity-filter {{
    color: {TEXT_SECONDARY};
    font-size: 12px;
    spacing: 4px;
}}

QCheckBox#activity-filter::indicator {{
    width: 14px;
    height: 14px;
    border: 1px solid {BORDER};
    border-radius: 3px;
    background-color: {BG_SURFACE};
}}

QCheckBox#activity-filter::indicator:checked {{
    background-color: {ACCENT_PURPLE};
    border: 1px solid {ACCENT_PURPLE};
}}

/* ===== Unread Badge ===== */
#unread-badge {{
    background-color: {ACCENT_RED};
    color: white;
    border-radius: 10px;
    min-width: 20px;
    max-width: 20px;
    min-height: 20px;
    max-height: 20px;
    font-size: 11px;
    font-weight: bold;
    qproperty-alignment: AlignCenter;
}}
"""
