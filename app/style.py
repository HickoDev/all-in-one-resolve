"""All in One • native Qt theme using the bundled Google Fonts typeface."""
from pathlib import Path
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPixmap, QPainter, QPalette
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel, QSizePolicy

from ink import BLACK, BLUE, ORANGE, PAPER, RED, WHITE, Button, Highlight

PATH = {
    'captions': 'M5 4h14q3 0 3 3v10q0 3-3 3H5q-3 0-3-3V7q0-3 3-3ZM6 11h5m3 0h4M6 15h2m3 0h7',
    'scissors': 'M8 7a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM8 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM8 8l13 11M8 16l13-11',
    'voice': 'M2 10v4m4-8v12m4-15v18m4-14v10m4-12v14m4-9v4',
    'reframe': 'M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5M9 5h6v14H9Z',
    'palette': 'M4 4h6v13a3 3 0 0 1-6 0ZM10 9l5-5 4 4-9 10m4-5h7v7H7m0-3h.1',
    'download': 'M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
    'film': 'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M3 9h18M8 4 5 9m9-5-3 5m9-5-3 5',
    'cutout': 'M13 5H5a2 2 0 0 0-2 2v12q0 2 2 2h12a2 2 0 0 0 2-2v-8M3 17l5-5 4 4 2-2 5 5M18 1q0 5-5 5 5 0 5 5 0-5 5-5-5 0-5-5Z',
    'paste': 'M8 5H6Q4 5 4 7v12q0 2 2 2h12q2 0 2-2V7q0-2-2-2h-2M8 3h8v4H8ZM8 12h8m-8 4h6',
    'file': 'M13 2H6q-2 0-2 2v16q0 2 2 2h12q2 0 2-2V9ZM13 2v7h7M8 14h8m-8 4h5',
    'folder': 'M2 7V6q0-2 2-2h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2ZM2 10h20',
    'pin': 'm14 4 6 6m-5-5-6 5-4 1-1 1 8 8 1-1 1-4 5-6M8 16l-5 5',
    'help': 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 4 3c-1 .6-1 1-1 2m0 3h.01',
    'close': 'M6 6l12 12M6 18 18 6',
    'arrow': 'M4 12h16m-6-6 6 6-6 6',
    'upload': 'M12 16V3m-5 5 5-5 5 5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
    'open': 'M14 4h6v6m0-6L10 14m10 0v4q0 2-2 2H6q-2 0-2-2V6q0-2 2-2h5',
    'check': 'm4 12 5 5L20 6',
    'clock': 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 6v6l4 2',
    'link': 'M10 7l2-2a5 5 0 0 1 7 7l-3 3a5 5 0 0 1-7 0M14 17l-2 2a5 5 0 0 1-7-7l3-3a5 5 0 0 1 7 0',
    'drag': 'M9 6h.1m6 0h.1M9 12h.1m6 0h.1M9 18h.1m6 0h.1',
    'eye': 'M2 12q10-16 20 0-10 16-20 0ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
}
SPECIAL = {
    'logo': '<rect width="24" height="24" fill="#000"/><rect x="1.5" y="1.5" width="19" height="19" fill="#FF5252"/><path d="M3 16 9 6h3L6 16Zm5 0 5-8 5 8h-3l-2-3-2 3Z" fill="#000"/>',
    'youtube': '<rect x="1" y="4" width="22" height="16" rx="3" fill="#FF5252" stroke="black" stroke-width="2"/><path d="M10 8v8l6-4Z" fill="black"/>',
    'facebook': '<circle cx="12" cy="12" r="10.5" fill="#2196F3" stroke="black" stroke-width="2"/><path fill="black" d="M10.5 22V14H8v-3h2.5V9q0-5 6-4v3q-3.1-.5-3.1 1.4V11h3l-.5 3h-2.5v8Z"/>',
    'instagram': '<rect x="1.5" y="1.5" width="21" height="21" rx="4" fill="#FF9800" stroke="black" stroke-width="2"/><circle cx="12" cy="12" r="5" fill="none" stroke="black" stroke-width="2.2"/><circle cx="18" cy="6" r="1.6" fill="black"/>'
}


def pix(name, size=18, color=BLACK):
    art = SPECIAL.get(name) or (f'<path d="{PATH[name]}" fill="none" stroke="{color}" '
                                'stroke-width="2.3" stroke-linecap="square" stroke-linejoin="miter"/>')
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">{art}</svg>'
    out = QPixmap(size * 2, size * 2)
    out.fill(Qt.transparent)
    p = QPainter(out)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    out.setDevicePixelRatio(2)
    return out


def icon(name, size=18, color=BLACK):
    return QIcon(pix(name, size, color))


def label(text='', role='text'):
    obj = Highlight(text) if role == 'title' else QLabel(text)
    obj.setTextFormat(Qt.PlainText)
    obj.setObjectName(role)
    if role == 'group':
        obj.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
    return obj


def art(name, size=18, color=BLACK):
    obj = label()
    obj.setPixmap(pix(name, size, color))
    obj.setFixedSize(size, size)
    return obj


def button(text='', symbol='', role='normal', color=BLACK, tip=''):
    b = Button(text, role)
    b.setCursor(Qt.PointingHandCursor)
    if symbol:
        b.setIcon(icon(symbol, 18, color))
        b.setIconSize(QSize(18, 18))
        if role == 'bare':
            b.setProperty('fill', {'help': ORANGE, 'close': RED, 'open': WHITE}.get(symbol, WHITE))
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip if not text else text)
        b.setAccessibleDescription(tip)
    return b


def install_theme(app):
    face = Path(__file__).resolve().parent / 'fonts' / 'SpaceGrotesk.ttf'
    if not app.property('allInOneFont'):
        font_id = QFontDatabase.addApplicationFont(str(face))
        app.setProperty('allInOneFont', font_id >= 0)
    app.setFont(QFont(['Space Grotesk', 'Segoe UI', 'sans-serif'], 10))
    palette = app.palette()
    for role, color in [(QPalette.Window, PAPER), (QPalette.Base, WHITE), (QPalette.Text, BLACK),
                        (QPalette.WindowText, BLACK), (QPalette.ButtonText, BLACK),
                        (QPalette.Button, WHITE), (QPalette.Highlight, BLUE),
                        (QPalette.HighlightedText, BLACK), (QPalette.PlaceholderText, '#545454')]:
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(CSS)


CSS = """
QWidget { color:#000000; font-family:"Space Grotesk","Segoe UI",sans-serif; font-size:14px;
          font-weight:400; background:transparent; border-radius:0; }
QWidget#root, QMessageBox { background:#FFFBEB; }
QToolTip { background:black; color:white; padding:6px 9px; border:2px solid #FFEB3B; font-weight:700; }
QFrame#nav { background:#FFEB3B; border-right:4px solid black; }
QLabel#brand { font-size:23px; font-weight:700; letter-spacing:-0.46px; }
QLabel#title { font-size:26px; font-weight:700; letter-spacing:-0.52px; padding:0 5px; }
QLabel#group, QLabel#tag { background:black; color:white; font-size:12px;
                           font-weight:700; letter-spacing:1px; padding:2px 8px; }
QLabel#group { margin-left:9px; }
QLabel#muted { font-size:13px; font-weight:700; }
QLabel#helper { font-size:12px; font-weight:400; }
QLabel#heading { font-size:16px; font-weight:700; letter-spacing:-0.32px; }
QLabel#strong { font-size:18px; font-weight:700; letter-spacing:-0.36px; }
QLabel#good { font-weight:700; font-size:13px; }
QLabel#bad { font-weight:700; font-size:13px; background:#FF5252; padding:3px; }
QPushButton { font-weight:700; font-size:13px; border:0; padding:0; }
QPushButton#navItem, QPushButton#filePick { font-size:14px; letter-spacing:-0.25px; }
QPushButton#main, QPushButton#stop { font-size:16px; }
QPushButton#swatch { font:700 12px Consolas; }
QLineEdit { border:4px solid black; background:white; padding:7px 10px; font-family:Consolas,monospace;
            font-size:14px; font-weight:700; color:black; selection-color:black;
            selection-background-color:#2196F3; placeholder-text-color:#545454; }
QLineEdit#url { border:0; padding:6px 2px; }
QLineEdit#time { font-size:16px; }
QLineEdit#time:focus { background:#FFFBEB; }
QFrame#divider { background:black; }
QProgressBar { border:3px solid black; background:white; min-height:8px; max-height:8px; }
QProgressBar::chunk { background:#4CAF50; }
QScrollArea { background:transparent; border:0; }
QScrollBar:vertical { width:9px; background:#FFFBEB; margin:0; }
QScrollBar::handle:vertical { background:black; min-height:30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:none; }
QMessageBox QPushButton { background:black; color:white; padding:6px 18px; border:3px solid black; }
QMessageBox QPushButton:focus { color:black; background:#FFEB3B; }
QMessageBox QPushButton:pressed { color:black; background:#2196F3; }
"""
