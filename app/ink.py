"""Pixel-aligned faces, shadows and keyboard focus for the existing Qt controls."""
from PySide6.QtCore import Qt, QEvent, QRect, QSize, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QColor, QPainter, QIcon
from PySide6.QtWidgets import (QApplication, QAbstractButton, QFrame, QLabel, QLineEdit,
                               QPushButton, QWidget, QProgressBar)

YELLOW = '#FFEB3B'
RED = '#FF5252'
BLUE = '#2196F3'
BLACK = '#000000'
GREEN = '#4CAF50'
ORANGE = '#FF9800'
PAPER = '#FFFBEB'
WHITE = '#FFFFFF'


def reduced_motion():
    # The native equivalent of prefers-reduced-motion, read at interaction time.
    hints = QApplication.styleHints()
    return hints.accessibility().motionPreference() == Qt.MotionPreference.ReducedMotion


def square(painter, rect, fill, border=3):
    painter.fillRect(rect, QColor(BLACK))
    painter.fillRect(rect.adjusted(border, border, -border, -border), QColor(fill))


class Card(QFrame):
    """Fit the solid shadow inside the existing layout, including clipped stack pages."""
    STYLES = {'note': (YELLOW, 4, 8), 'result': (GREEN, 3, 5), 'input': (WHITE, 4, 0),
              'drop': (WHITE, 4, 6)}

    def __init__(self, name):
        super().__init__()
        self.setObjectName(name)
        self.fill, self.border, self.shadow = self.STYLES[name]
        self.setContentsMargins(0, 0, self.shadow, self.shadow)

    def face(self):
        return self.rect().adjusted(0, 0, -self.shadow, -self.shadow)

    def paintEvent(self, event):
        painter = QPainter(self)
        rect = self.face()
        if self.shadow:
            painter.fillRect(rect.translated(self.shadow, self.shadow), QColor(BLACK))
        fill = YELLOW if self.objectName() == 'drop' and self.underMouse() else self.fill
        square(painter, rect, fill, self.border)
        if self.objectName() == 'input' and self.property('active'):
            painter.fillRect(4, 4, 5, self.height()-8, QColor(BLUE))
        painter.end()


class Highlight(QLabel):
    def paintEvent(self, event):
        painter = QPainter(self)
        h = self.height()
        painter.fillRect(0, h//2, self.width(), h//2, QColor(YELLOW))
        painter.end()
        super().paintEvent(event)


class Button(QPushButton):
    """Draw just the face. Qt retains the button's hit area, signals and accessibility."""
    HEIGHT = {'navItem': 43, 'bare': 39, 'mini': 34, 'choice': 37, 'tab': 40, 'normal': 36,
              'main': 47, 'stop': 47, 'filePick': 55, 'swatch': 80}

    def __init__(self, text, role):
        super().__init__(text)
        self.setObjectName(role)
        self.setAttribute(Qt.WA_Hover)
        self.shift = 0
        self.hovered = False
        self.swatch = None
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(100)
        self.animation.setEasingCurve(QEasingCurve.OutCubic)
        self.animation.valueChanged.connect(self._move)
        self.pressed.connect(self._position)
        self.released.connect(self._position)

    def _move(self, value):
        self.shift = round(value)
        self.update()

    def _position(self):
        target = 4 if self.isDown() else (-2 if self.hovered and self.isEnabled() else 0)
        self.animation.stop()
        if reduced_motion() or target == self.shift:
            self._move(target)
        else:
            self.animation.setStartValue(float(self.shift))
            self.animation.setEndValue(float(target))
            self.animation.start()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.hovered = True
        self._position()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.hovered = False
        self._position()

    def sizeHint(self):
        role = self.objectName()
        w = self.fontMetrics().horizontalAdvance(self.text().strip())
        if not self.icon().isNull():
            w += self.iconSize().width() + (6 if self.text().strip() else 0)
        pad = {'navItem': 25, 'choice': 24, 'swatch': 12, 'mini': 28}.get(role, 32)
        return QSize(39 if role == 'bare' else w+pad, self.HEIGHT.get(role, 38))

    def minimumSizeHint(self):
        size = self.sizeHint()
        if self.objectName() in ('filePick', 'swatch', 'navItem'):
            size.setWidth(40)
        return size

    def face(self):
        return self.rect().adjusted(2, 2, -6, -6).translated(self.shift, self.shift)

    def colors(self):
        role = self.objectName()
        if not self.isEnabled():
            return '#E8E4D7', BLACK
        if role == 'main':
            return BLACK, BLUE
        if role == 'stop':
            return RED, BLACK
        if role == 'swatch':
            return self.swatch, BLACK
        if role == 'bare':
            return (GREEN if self.isChecked() else self.property('fill') or WHITE), BLACK
        if role == 'navItem':
            return (WHITE if self.isChecked() else PAPER), BLACK
        if role in ('choice', 'tab'):
            return (BLUE if self.isChecked() else (YELLOW if self.hovered else WHITE)), BLACK
        if role == 'filePick':
            return (YELLOW if self.hovered else WHITE), BLACK
        return (ORANGE if role == 'mini' else YELLOW), BLACK

    def paintEvent(self, event):
        role = self.objectName()
        face = self.face()
        fill, shadow = self.colors()
        painter = QPainter(self)
        nav = role == 'navItem'
        if not nav or self.isChecked() or self.hovered or self.isDown():
            if self.isEnabled():
                painter.fillRect(face.translated(4-self.shift, 4-self.shift), QColor(shadow))
            square(painter, face, fill, 4 if role in ('main', 'filePick') else 3)
        text = self.text().strip()
        painter.setFont(self.font())
        metrics = painter.fontMetrics()
        has_icon = not self.icon().isNull()
        icon_w = self.iconSize().width() if has_icon else 0
        gap = 6 if text and has_icon else 0
        if self.swatch:
            # Seven colors still need legible, complete labels at the minimum window width.
            if metrics.horizontalAdvance(text) > face.width()-4:
                font = self.font()
                font.setPixelSize(11)
                painter.setFont(font)
                metrics = painter.fontMetrics()
            chip = QRect(face.left(), face.center().y()-10, face.width(), 21)
            painter.fillRect(chip, QColor(BLACK))
            painter.setPen(QColor(WHITE))
            painter.drawText(chip, Qt.AlignCenter, text)
            painter.end()
            return
        pad = 8 if nav else 5
        text = metrics.elidedText(text, Qt.ElideMiddle, max(0, face.width()-2*pad-icon_w-gap))
        width = metrics.horizontalAdvance(text)
        x = face.left()+pad if nav else face.left()+(face.width()-icon_w-gap-width)//2
        if has_icon:
            side = QRect(x, face.top() + (face.height()-icon_w)//2, icon_w, icon_w)
            self.icon().paint(painter, side, Qt.AlignCenter, QIcon.Normal)
            x += icon_w+gap
        target = QRect(x, face.top(), width+1, face.height())
        painter.setPen(QColor(WHITE if fill == BLACK else BLACK))
        painter.drawText(target, Qt.AlignCenter, text)
        if role in ('choice', 'tab') and self.isChecked():
            painter.fillRect(face.left()+3, face.bottom()-4, face.width()-6, 2, QColor(BLACK))
        painter.end()


class FocusRing(QWidget):
    """Keyboard-only, outer focus ring. An isolation gap works even on a black face."""
    def __init__(self, window):
        super().__init__(window)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.NoFocus)
        self.target = None
        self.hide()
        QApplication.instance().installEventFilter(self)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.FocusIn and isinstance(obj, QWidget) and obj.window() is self.window():
            if (event.reason() != Qt.MouseFocusReason and
                    (isinstance(obj, (QAbstractButton, QLineEdit)) or obj.objectName() == 'drop')):
                self.target = obj
                self.place()
        elif kind in (QEvent.FocusOut, QEvent.Hide, QEvent.MouseButtonPress) and obj is self.target:
            self.target = None
            self.hide()
        elif self.target and kind in (QEvent.Move, QEvent.Resize) and isinstance(obj, QWidget):
            if obj is self.target or obj.isAncestorOf(self.target):
                self.place()
        return False

    def place(self):
        target = self.target
        if target.objectName() == 'url':
            target = target.parentWidget()
        bounds = target.face() if isinstance(target, (Button, Card)) else target.rect()
        top = target.mapTo(self.window(), bounds.topLeft())
        self.setGeometry(QRect(top, bounds.size()).adjusted(-8, -8, 8, 8))
        self.raise_()
        self.show()

    def paintEvent(self, event):
        painter = QPainter(self)
        for inset, width, color in ((0, 4, BLACK), (4, 4, WHITE)):
            r = self.rect().adjusted(inset, inset, -inset, -inset)
            for edge in (QRect(r.left(), r.top(), r.width(), width),
                         QRect(r.left(), r.bottom()-width+1, r.width(), width),
                         QRect(r.left(), r.top(), width, r.height()),
                         QRect(r.right()-width+1, r.top(), width, r.height())):
                painter.fillRect(edge, QColor(color))
        painter.end()


class Progress(QProgressBar):
    def paintEvent(self, event):
        if self.maximum() or not reduced_motion():
            return super().paintEvent(event)
        painter = QPainter(self)
        square(painter, self.rect(), WHITE)
        for x in range(3, self.width()-3, 18):
            painter.fillRect(x, 3, min(10, self.width()-3-x), self.height()-6, QColor(BLUE))
        painter.end()
