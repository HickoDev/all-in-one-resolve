"""Small vector icon set and the palette used by the native Qt window."""
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QPushButton, QLabel

MINT = '#66e6bd'
MUTED = '#a8b1c0'
WHITE = '#eef2f7'
INK = '#09291f'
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
    'logo': '<rect width="24" height="24" rx="7" fill="#66e6bd"/><path d="M3 17 10 6h4L7 17Zm6 0 6-9 6 9h-4l-2-3-2 3Z" fill="#0b2220"/>',
    'youtube': '<rect x="1" y="4.5" width="22" height="15" rx="5" fill="#ff4959"/><path d="M10 8.5v7l6-3.5Z" fill="white"/>',
    'facebook': '<circle cx="12" cy="12" r="11" fill="#5294ff"/><path fill="white" d="M10.5 23V14H8v-3h2.5V9q0-5 6-4v3q-3.1-.5-3.1 1.4V11h3l-.5 3h-2.5v9Z"/>',
    'instagram': '<defs><linearGradient id="c" x1="0" y1="1" x2=".7" y2="0"><stop stop-color="#ffd26a"/><stop offset=".55" stop-color="#ff5278"/><stop offset="1" stop-color="#b979ff"/></linearGradient></defs><rect x="1" y="1" width="22" height="22" rx="6" fill="url(#c)"/><g fill="none" stroke="white" stroke-width="1.7"><rect x="5" y="5" width="14" height="14" rx="4"/><circle cx="12" cy="12" r="3.4"/></g><circle cx="16.3" cy="7.8" r="1" fill="white"/>'
}


def pix(name, size=18, color=MUTED):
    art = SPECIAL.get(name) or (f'<path d="{PATH[name]}" fill="none" stroke="{color}" '
                                'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>')
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">{art}</svg>'
    out = QPixmap(size * 2, size * 2)
    out.fill(Qt.transparent)
    p = QPainter(out)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    out.setDevicePixelRatio(2)
    return out


def icon(name, size=18, color=MUTED):
    return QIcon(pix(name, size, color))


def label(text='', role='text'):
    obj = QLabel(text)
    obj.setTextFormat(Qt.PlainText)
    obj.setObjectName(role)
    return obj


def art(name, size=18, color=MUTED):
    obj = label()
    obj.setPixmap(pix(name, size, color))
    obj.setFixedSize(size, size)
    return obj


def button(text='', symbol='', role='normal', color=MUTED, tip=''):
    b = QPushButton(('  ' if symbol and text else '') + text)
    b.setObjectName(role)
    b.setCursor(Qt.PointingHandCursor)
    if symbol:
        b.setIcon(icon(symbol, 18, color))
        b.setIconSize(QSize(18, 18))
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    return b


CSS = """
QFrame#nav { background:#101318; border-right:1px solid #292f38; }
QLabel#group { font-size:11px; font-weight:700; letter-spacing:1.1px; color:#8592a6; padding-left:11px; }
QLabel#title { font-size:22px; font-weight:650; }
QPushButton#navItem { font-weight:500; font-size:14px; color:#b4bdcb; text-align:left; border:1px solid transparent; background:transparent; padding:11px 10px; }
QPushButton#navItem:hover { background:#232932; color:white; }
QPushButton#navItem:checked { background:#1b3531; color:#76ecc9; font-weight:600; border-color:#2c5149; }
QPushButton#filePick { border:1px dashed #506073; border-radius:10px; background:#1b212b; color:#d6e1ee; font-size:14px; min-height:43px; }
QPushButton#filePick:hover { border-color:#66e6bd; background:#202b32; }
QFrame#note { background:#1c2129; border-radius:8px; }
QWidget { color: #edf1f7; font-family: "Segoe UI"; font-size: 14px; background:transparent; }
QWidget#root, QMessageBox { background:#14171d; }
QToolTip { background:#303541; color:white; padding:5px; border:1px solid #434957; }
QLabel#brand { font-size:23px; font-weight:700; }
QLabel#muted, QLabel#helper { font-size:13px; color:#a4adbd; }
QLabel#helper { font-size:12px; }
QLabel#tag { font-size:12px; color:#9ca7b9; background:#262b34; border-radius:5px; padding:2px 7px; }
QLabel#heading { font-size:14px; font-weight:600; color:#e6eaf2; }
QLabel#strong { font-size:16px; font-weight:600; }
QLabel#good { color:#6deac0; font-size:13px; font-weight:600; }
QLabel#bad { color:#ffae99; font-size:13px; }
QPushButton { border:1px solid #3a414d; border-radius:7px; padding:6px 12px; font-size:13px; font-weight:600; background:#262b34; min-height:19px; }
QPushButton:hover { background:#333943; color:white; }
QPushButton:pressed { background:#1c212a; }
QPushButton:disabled, QLineEdit:disabled { color:#69707e; }
QPushButton:focus { border-color:#63b69e; }
QPushButton#bare, QPushButton#mini { border:1px solid transparent; padding:5px; background:transparent; color:#bfc6d3; }
QPushButton#mini { color:#68e4be; padding:2px 4px; }
QPushButton#bare:hover, QPushButton#mini:hover { background:#282e38; color:#fafcff; }
QPushButton#bare:checked { background:#284038; border:1px solid #3c685b; }
QFrame#segment, QFrame#tabs { background:#0f1217; border:1px solid #292e38; border-radius:10px; }
QPushButton#tab, QPushButton#choice { border:1px solid transparent; background:transparent; padding:6px 8px; color:#a2adbf; }
QPushButton#tab { font-size:14px; min-height:24px; }
QPushButton#tab:hover, QPushButton#choice:hover { color:white; background:#20252d; }
QPushButton#tab:checked { background:#2b323d; border-color:#3a4452; color:#f7fafc; }
QPushButton#choice:checked { background:#233d37; border-color:#396556; color:#82f0cd; }
QFrame#input, QLineEdit { border:1px solid #373e4b; background:#1e232c; border-radius:8px; }
QFrame#input[active="true"], QLineEdit:focus { border-color:#61d8b3; }
QLineEdit { padding:9px 12px; selection-background-color:#36765f; }
QLineEdit#url { border:none; background:transparent; padding:6px 2px; }
QLineEdit#time { font-size:16px; font-family:Consolas; }
QFrame#divider { background:#2b303a; }
QPushButton#main { background:#66e6bd; border:1px solid #79efc9; color:#0b2920; font-size:15px; font-weight:700; border-radius:9px; min-height:32px; }
QPushButton#main:hover { background:#88f3d0; }
QPushButton#main:pressed { background:#4bc99f; }
QPushButton#stop { background:#432c2c; border:1px solid #794746; color:#ffb9a8; font-size:15px; }
QPushButton#stop:hover { background:#563633; }
QFrame#result { background:#1b2928; border:1px solid #335048; border-radius:9px; }
QFrame#drop { background:#1c222b; border:1px dashed #546272; border-radius:10px; }
QFrame#drop:hover { background:#1f2a30; border-color:#66e6bd; }
QProgressBar { border:0; background:#343a47; border-radius:3px; min-height:6px; max-height:6px; }
QProgressBar::chunk { background:#66e6bd; border-radius:3px; }
QScrollArea, QScrollArea > QWidget > QWidget { background:transparent; border:0; }
QScrollBar:vertical { width:7px; background:transparent; margin:0; }
QScrollBar::handle:vertical { background:#414956; min-height:30px; border-radius:3px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:none; }
"""
