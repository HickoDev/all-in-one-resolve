"""Reusable controls for the All in One window."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

from PySide6.QtCore import Qt, QMimeData, QUrl, Signal, QObject, QRectF
from PySide6.QtGui import QDrag, QPainter, QPainterPath, QImageReader, QColor, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QVBoxLayout,
                                QSizePolicy, QLabel)
from style import art, button, icon, label, MINT, MUTED
from process_group import ProcessGroup


def row(parent=None, spacing=8, margins=(0, 0, 0, 0)):
    layout = QHBoxLayout(parent)
    layout.setSpacing(spacing)
    layout.setContentsMargins(*margins)
    return layout


def column(parent=None, spacing=8, margins=(0, 0, 0, 0)):
    layout = QVBoxLayout(parent)
    layout.setSpacing(spacing)
    layout.setContentsMargins(*margins)
    return layout


def frame(name):
    f = QFrame()
    f.setObjectName(name)
    return f


class Segments(QFrame):
    changed = Signal(int)

    def __init__(self, names, current=0, icons=None):
        super().__init__()
        self.setObjectName('tabs' if icons else 'segment')
        self.group = QButtonGroup(self)
        layout = row(self, 4, (4, 4, 4, 4))
        for i, name in enumerate(names):
            b = button(('  ' if icons else '') + name, role='tab' if icons else 'choice')
            b.setCheckable(True)
            if icons:
                b.setIcon(icon(icons[i]))
                b.toggled.connect(lambda on, target=b, key=icons[i]:
                                  target.setIcon(icon(key, 18, MINT if on else MUTED)))
            self.group.addButton(b, i)
            layout.addWidget(b, 1)
            if current == i:
                b.setChecked(True)
        self.group.idClicked.connect(self.changed)

    def current(self):
        return self.group.checkedId()

    def select(self, i):
        self.group.button(i).setChecked(True)


class Elided(QLabel):
    def __init__(self, role='muted'):
        super().__init__()
        self.setObjectName(role)
        self.setTextFormat(Qt.PlainText)
        self.full = ''
        self.setMinimumWidth(1)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def set(self, text):
        self.full = str(text)
        self.setToolTip(self.full)
        self.updateText()

    def updateText(self):
        self.setText(self.fontMetrics().elidedText(self.full, Qt.ElideMiddle, self.width() - 2))

    def resizeEvent(self, event):
        self.updateText()
        super().resizeEvent(event)


class DropZone(QFrame):
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName('drop')
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(200)
        self.setAccessibleName('Choose image')
        self.setFocusPolicy(Qt.StrongFocus)
        self.preview = None
        self.hint = frame('hints')
        content = column(self.hint, 7)
        content.addWidget(art('upload', 30, MINT), 0, Qt.AlignCenter)
        content.addSpacing(5)
        content.addWidget(label('Drop an image here', 'strong'), 0, Qt.AlignCenter)
        content.addWidget(label('or click to browse your files', 'muted'), 0, Qt.AlignCenter)
        content.addSpacing(6)
        content.addWidget(label('PNG   ·   JPG   ·   WebP   ·   TIFF   ·   BMP', 'helper'), 0, Qt.AlignCenter)
        self.hint.setAttribute(Qt.WA_TransparentForMouseEvents)
        column(self).addWidget(self.hint, 0, Qt.AlignCenter)

    def showFile(self, file):
        self.preview = None
        if file:
            reader = QImageReader(str(file))
            reader.setAutoTransform(True)
            size = reader.size()
            if size.isValid() and size.width() * size.height() <= 60000000:
                reader.setScaledSize(size.scaled(1150, 690, Qt.KeepAspectRatio))
                q = reader.read()
                if not q.isNull():
                    self.preview = QPixmap.fromImage(q)
        self.hint.setVisible(self.preview is None)
        self.update()
        return self.preview is not None

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.preview:
            return
        painter = QPainter(self)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect().adjusted(1, 1, -1, -1)), 9., 9.)
        painter.setClipPath(path)
        for x in range(0, self.width(), 13):
            for y in range(0, self.height(), 13):
                painter.fillRect(x, y, 13, 13, QColor('#292f3a' if (x//13 + y//13) % 2 else '#343a46'))
        pic = self.preview.scaled(self.size() * self.devicePixelRatioF(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pic.setDevicePixelRatio(self.devicePixelRatioF())
        d = pic.deviceIndependentSize()
        painter.drawPixmap(round((self.width()-d.width())/2), round((self.height()-d.height())/2), pic)
        painter.end()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Space):
            self.clicked.emit()
        else:
            super().keyPressEvent(event)


class Result(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName('result')
        self.file = None
        self.pos0 = None
        self.setCursor(Qt.OpenHandCursor)
        box = row(self, 9, (10, 10, 10, 10))
        grip = art('drag', 22, MINT)
        grip.setAttribute(Qt.WA_TransparentForMouseEvents)
        box.addWidget(grip)
        self.title = Elided('heading')
        self.title.setAttribute(Qt.WA_TransparentForMouseEvents)
        text = column(spacing=1)
        text.addWidget(self.title)
        sub = self.sub = label('Drag into the Media Pool', 'good')
        sub.setAttribute(Qt.WA_TransparentForMouseEvents)
        text.addWidget(sub)
        box.addLayout(text, 1)
        self.open = button('', 'open', 'bare', tip='Open exported file')
        self.open.clicked.connect(self.launch)
        self.show_in_folder = button('Show file', 'folder')
        self.show_in_folder.clicked.connect(self.reveal)
        box.addWidget(self.open)
        box.addWidget(self.show_in_folder)

    def updateFile(self, path):
        self.file = path
        self.title.set(path.name)
        self.sub.setText('Drag into Resolve or import as subtitles' if path.suffix == '.srt'
                         else 'Drag into the Media Pool')
        self.setToolTip(str(path))

    def launch(self):
        if self.file and self.file.is_file():
            os.startfile(str(self.file))
        else:
            self.hide()

    def reveal(self):
        if self.file and self.file.is_file():
            subprocess.Popen([str(Path(os.environ['WINDIR'])/'explorer.exe'), '/select,', str(self.file)])
        else:
            self.hide()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.pos0 = event.position()

    def mouseMoveEvent(self, event):
        if (not self.pos0 or not event.buttons() & Qt.LeftButton
                or (event.position() - self.pos0).manhattanLength() < QApplication.startDragDistance()):
            return
        self.pos0 = None
        if not self.file or not self.file.is_file():
            self.hide()
            return
        payload = QMimeData()
        payload.setUrls([QUrl.fromLocalFile(str(self.file))])
        drag = QDrag(self)
        drag.setMimeData(payload)
        drag.setPixmap(self.grab())
        drag.exec(Qt.CopyAction)


class Worker(QObject):
    message = Signal(dict)
    ended = Signal()

    def __init__(self, job):
        super().__init__()
        python = Path(sys.executable).with_name('python.exe')
        self.group = ProcessGroup()
        try:
            self.child = subprocess.Popen([str(python), '-Es', '-X', 'utf8',
                                           str(Path(__file__).with_name('worker.py'))],
                                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
            job['group'] = self.group.name
            self.child.stdin.write(json.dumps(job).encode('ascii') + b'\n')
            self.child.stdin.close()
        except OSError:
            self.group.close()
            raise

    def start(self):
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        try:
            for line in self.child.stdout:
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        self.message.emit(obj)
                except (UnicodeError, ValueError):
                    pass
        finally:
            self.child.stdout.close()
            self.child.wait()
            self.ended.emit()

    def stop(self):
        self.group.cancel()
        try:
            self.child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.child.kill()
