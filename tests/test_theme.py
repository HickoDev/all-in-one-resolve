"""Exercise the desktop theme without a network, user media or a live Resolve instance."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
from PySide6.QtCore import Qt, QEvent, QPointF
from PySide6.QtGui import QAccessible, QColor, QEnterEvent, QFontInfo, QFocusEvent
from PySide6.QtWidgets import QAbstractButton
from PySide6.QtTest import QTest
import core
import ink
import main
from panels import TOOLS


def luminance(rgb):
    def component(c):
        return c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4
    r, g, b, _ = QColor(rgb).getRgbF()
    return sum(component(x)*k for x, k in zip((r, g, b), (.2126, .7152, .0722)))


def check():
    app = main.application()
    colors = [ink.YELLOW, ink.RED, ink.BLUE, ink.GREEN, ink.ORANGE, ink.PAPER, ink.WHITE]
    for color in colors:
        ratio = (luminance(color)+.05)/.05
        assert ratio >= 4.5, (color, ratio)
        print(color, 'on black or black on fill', round(ratio, 2))
    assert 1.05/(luminance('#545454')+.05) >= 4.5

    window = main.Window()
    window.setAttribute(Qt.WA_DontShowOnScreen, True)
    window.show()
    app.processEvents()
    for widget, weight in [(window.title, 700), (window.status, 400)]:
        actual = QFontInfo(widget.font())
        assert actual.family() == 'Space Grotesk' and actual.weight() == weight
    for b in window.findChildren(QAbstractButton):
        if not b.text().strip():
            assert QAccessible.queryAccessibleInterface(b).text(QAccessible.Name)
    for widget in [window.pin, window.times[0], window.url, window.go, window.tabs.group.button(0)]:
        app.sendEvent(widget, QFocusEvent(QEvent.FocusIn, Qt.TabFocusReason))
        assert window.focus_ring.isVisible() and window.focus_ring.target is widget
        app.sendEvent(widget, QFocusEvent(QEvent.FocusOut, Qt.TabFocusReason))
        assert not window.focus_ring.isVisible()
    b = window.go
    for reduced in (False, True):
        with patch('ink.reduced_motion', return_value=reduced):
            app.sendEvent(b, QEnterEvent(QPointF(8,8), QPointF(8,8), QPointF(8,8)))
            if not reduced:
                QTest.qWait(180)
            assert b.shift == -2, b.shift
            b.setDown(True)
            b.pressed.emit()
            if not reduced:
                QTest.qWait(180)
            assert b.shift == 4
            b.setDown(False)
            app.sendEvent(b, QEvent(QEvent.Leave))
            if not reduced:
                QTest.qWait(180)
            assert b.shift == 0
    window.result.updateFile(Path('Example.srt'))
    window.result.show()
    window.editors['palette'].swatches(colors)
    for w, h in [(760, 721), (691, 620)]:
        window.resize(w, h)
        for i in range(len(TOOLS)):
            window.tabs.group.button(i).click()
            app.processEvents()
            assert window.body.width() <= window.body.parentWidget().width(), (i, window.body.size())
            assert window.tabs.current() == window.pages.currentIndex() == i
    window.close()
    print('PASS: font weights, contrast, focus, accessible names, animation, reduced motion and page widths')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as sandbox:
        core.DATA = main.DATA = Path(sandbox)
        check()
