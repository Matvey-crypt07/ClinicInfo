from pathlib import Path
"""Общие элементы интерфейса ClinicInfo."""
from PyQt5.QtCore import Qt, QByteArray, QSize
from PyQt5.QtGui import QIcon, QPixmap, QFont, QFontDatabase, QColor
from PyQt5.QtWidgets import (QLabel, QPushButton, QLineEdit, QComboBox, QFrame,
    QTableWidget, QAbstractItemView, QHeaderView, QTableWidgetItem, QHBoxLayout,
    QVBoxLayout, QWidget, QSizePolicy)
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtGui import QPainter

DARK = '#172d32'
GREEN = '#007b66'
GRAY = '#62777c'
PATHS = {
 'catalog': 'M5 4H19Q21 4 21 6V20H5Q3 20 3 18V6Q3 4 5 4 M7 4V20 M11 9H17 M11 13H15',
 'book': 'M8 5H5Q3 5 3 7V20Q3 22 5 22H19Q21 22 21 20V7Q21 5 19 5H16 M8 3H16V7H8Z M8 12H16 M8 17H14',
 'chart': 'M4 20V14H7V20Z M11 20V5H14V20Z M18 20V9H21V20Z',
 'lock': 'M6 10H18Q20 10 20 12V19Q20 21 18 21H6Q4 21 4 19V12Q4 10 6 10 M8 10V7A4 4 0 0 1 16 7V10 M12 14V17',
 'search': 'M17 10.5A6.5 6.5 0 1 1 4 10.5A6.5 6.5 0 1 1 17 10.5 M15 15L21 21',
 'reload': 'M20 5V11H14 M4 19V13H10 M20 11A8 8 0 0 0 5 8 M4 13A8 8 0 0 0 19 16',
 'plus': 'M5 12H19 M12 5V19', 'go': 'M4 12H20 M14 6L20 12L14 18',
 'edit': 'M4 20L5 15L17 3L21 7L9 19Z M14 6L18 10',
 'down': 'M12 3V16 M7 11L12 16L17 11 M4 15V21H20V15',
 'link': 'M13 4H20V11 M20 4L10 14 M10 5H4V20H19V14',
 'filter': 'M3 7H8 M12 7H21 M3 17H13 M17 17H21 M8 5H12V9H8Z M13 15H17V19H13Z',
 'folder': 'M3 5H10L12 8H21V20H3Z M3 11H21',
 'pin': 'M20 10Q20 15 12 22Q4 15 4 10A8 8 0 1 1 20 10 M15 10A3 3 0 1 1 9 10A3 3 0 1 1 15 10',
 'cross': 'M5 5L19 19 M5 19L19 5',
 'building': 'M4 21V4H16V21 M16 9H21V21 M2 21H22 M8 9H12 M10 7V11 M8 21V16H12V21'
}
# Симметричный медицинский крест с мягкими углами.
MARK = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<rect width="64" height="64" rx="17" fill="#007b66"/>
<path fill="#ffffff" d="M28 12 H36 Q39 12 39 15 V25 H49 Q52 25 52 28 V36 Q52 39 49 39 H39 V49 Q39 52 36 52 H28 Q25 52 25 49 V39 H15 Q12 39 12 36 V28 Q12 25 15 25 H25 V15 Q25 12 28 12 Z"/>
</svg>'''


def icon(kind, color=GRAY, size=48):
    content = MARK if kind == 'logo' else (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[kind]}" '
        f'stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>')
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(content.encode())).render(p)
    p.end()
    return QIcon(pm)


def initialize(app):
    families = QFontDatabase().families()
    app.setStyle('Fusion')
    family = next((f for f in ('Inter', 'Noto Sans', 'DejaVu Sans') if f in families), 'Sans Serif')
    app.setFont(QFont(family, 10))
    app.setWindowIcon(icon('logo', size=128))
    app.setStyleSheet("""
        QWidget { color:#172d32; font-size:14px; outline:0; }
        QMainWindow, QWidget#base { background:#f4f7f7; }
        QDialog, QMessageBox, QFrame#top { background:white; }
        QFrame#top { border-bottom:1px solid #dfe7e6; }
        QFrame#paper { background:#fff; border:1px solid #dfe7e6; border-radius:15px; }
        QFrame#tint { background:#e2f5ee; border-radius:13px; }
        QFrame#rule { background:#e4ecea; }
        QLineEdit, QComboBox { background:white; border:1px solid #d0dddb;
            border-radius:9px; padding: 0 12px; min-height:38px; selection-background-color:#007b66; }
        QLineEdit:focus,QComboBox:focus {border:1px solid #007b66;}
        QLineEdit:disabled{background:#f4f7f7;color:#6d8082;}
        QComboBox::drop-down{border:none;width:24px;}
        QComboBox::down-arrow{image:url(chevron.svg);width:14px;height:14px;}
        QComboBox QAbstractItemView {background:white;selection-background-color:#def4eb;selection-color:#006654;}
        QPushButton {border-radius:9px; padding:0 15px; font-size:14px; font-weight:600;
            min-height:38px; color:#274249; border:1px solid #d0dddb; background:white;}
        QPushButton:hover {background:#f0f8f6; border-color:#a1c5bd;}
        QPushButton:pressed {background:#e2f3ee;}
        QPushButton#main {background:#007b66; color:white; border:1px solid #007b66;}
        QPushButton#main:hover {background:#006452;}
        QPushButton#main:pressed {background:#005748;}
        QPushButton#muted, QPushButton#tab {background:transparent; color:#536b70; border:none;}
        QPushButton#muted:hover, QPushButton#tab:hover {background:#f2f6f5;}
        QPushButton#tab:checked, QPushButton#pale {background:#e1f4ec; color:#006a57; border:none;}
        QPushButton#pale:hover {background:#c9ebdf;}
        QPushButton#remove {border:none;color:#b34842;}
        QPushButton#remove:hover {background:#fff1ef;}
        QPushButton:disabled, QPushButton#main:disabled {background:#eff3f2;color:#8da19f; border-color:#eff3f2;}
        QTableWidget {border:none;background:white;selection-background-color:#e3f5ef;
           selection-color:#112e2b;font-size:14px;}
        QTableWidget::item {border-bottom:1px solid #ecf0ef;padding:0 9px;}
        QTableWidget::item:hover {background:#f2f9f7;}
        QTableWidget::item:selected {background:#e3f5ef;color:#143b35;}
        QHeaderView {background:white;}
        QHeaderView::section {padding: 0 9px; color:#60787a; background:#f4f7f7;
           font-size:13px; font-weight:600; border:none; border-bottom:1px solid #deebe8;}
        QScrollBar:vertical{border:none;background:transparent;width:9px;}
        QScrollBar::handle:vertical{background:#c6d6d3;border-radius:4px;min-height:36px;}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
        QMenu {background:white;border:1px solid #dce5e3;padding:6px;}
        QMenu::item {padding:10px 24px 10px 15px;}
        QMenu::item:selected {background:#e1f4ec;color:#006658;}
        QMenu::separator {height:1px;background:#dfe7e6;margin:4px;}
        QToolTip {color:white;background:#193735;border:0;padding:5px;}
        QProgressBar {background:#edf3f1; max-height:12px;border-radius:6px;border:none;}
        QProgressBar::chunk {background:#18a284;border-radius:6px;}
    """.replace("chevron.svg",str(Path(__file__).with_name("chevron.svg"))))


def label(text='', size=14, color=DARK, weight=400, wrap=False):
    x = QLabel(text)
    x.setTextFormat(Qt.PlainText)
    x.setStyleSheet(f'font-size:{size}px; color:{color};font-weight:{weight};background:transparent; border:none;')
    x.setWordWrap(wrap)
    return x


def button(text, fn=None, role='', glyph=None):
    b = QPushButton((' ' if text and glyph else '') + text)
    b.setObjectName(role)
    b.setCursor(Qt.PointingHandCursor)
    b.setAutoDefault(False)
    if glyph:
        color = 'white' if role == 'main' else GREEN if role == 'pale' else GRAY
        b.setIcon(icon(glyph, color))
        b.setIconSize(QSize(18,18))
    if fn:
        b.clicked.connect(lambda _: fn())
    return b


def layout(parent=None, horizontal=False, pad=0, gap=10):
    box = (QHBoxLayout if horizontal else QVBoxLayout)(parent)
    box.setContentsMargins(pad,pad,pad,pad)
    box.setSpacing(gap)
    return box


def row(box, *items, gap=10):
    r = layout(horizontal=True, gap=gap)
    for x in items:
        if x is None:
            r.addStretch()
        elif isinstance(x, int):
            r.addSpacing(x)
        elif isinstance(x, QWidget):
            r.addWidget(x)
        else:
            r.addLayout(x)
    box.addLayout(r)
    return r


def panel(box, pad=20, gap=12, kind='paper', expand=0):
    frame = QFrame()
    frame.setObjectName(kind)
    box.addWidget(frame,expand)
    return layout(frame,pad=pad,gap=gap)


def field(hint='', search=False):
    x = QLineEdit()
    x.setPlaceholderText(hint)
    if search:
        x.addAction(icon('search'), QLineEdit.LeadingPosition)
        x.setClearButtonEnabled(True)
    return x


def combo(options):
    x = QComboBox()
    x.addItems(options)
    x.setCursor(Qt.PointingHandCursor)
    return x


def table(heads, widths):
    t = QTableWidget(0,len(heads))
    t.setHorizontalHeaderLabels(heads)
    h = t.horizontalHeader()
    h.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    h.setFixedHeight(39)
    h.setMinimumSectionSize(35)
    for i, width in enumerate(widths):
        h.setSectionResizeMode(i, QHeaderView.Fixed if width else QHeaderView.Stretch)
        if width:
            t.setColumnWidth(i,width)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(51)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    t.setShowGrid(False)
    t.setWordWrap(True)
    t.setTextElideMode(Qt.ElideNone)
    from PyQt5.QtCore import QTimer
    timer=QTimer(t)
    timer.setSingleShot(True)
    timer.timeout.connect(t.resizeRowsToContents)
    h.sectionResized.connect(lambda *_: timer.start(70))
    t.setCursor(Qt.PointingHandCursor)
    return t


def fill(t, data, emphasis=0, numbers=()):
    t.clearContents()
    t.setRowCount(len(data))
    for i, values in enumerate(data):
        for j, value in enumerate(values):
            cell = QTableWidgetItem(str(value))
            cell.setToolTip(str(value))
            if j == emphasis:
                f = cell.font()
                f.setWeight(QFont.DemiBold)
                cell.setFont(f)
            elif j not in numbers:
                cell.setForeground(QColor('#51696d'))
            if j in numbers:
                cell.setTextAlignment(Qt.AlignCenter)
            t.setItem(i,j,cell)
    t.verticalHeader().setMinimumSectionSize(48)
    t.resizeRowsToContents()
    if data:
        t.selectRow(0)
    t.scrollToTop()
