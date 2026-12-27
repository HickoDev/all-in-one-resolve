"""Automated end-to-end checks using synthetic local fixtures, no Resolve project required."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import main
import core
import worker
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import QImage, QPainter
from PIL import Image


def render_test_image(file):
    # Small illustrated ceramic mug on a studio backdrop for a segmentation smoke test.
    svg = b'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 440">
    <defs>
    <linearGradient id="wall" x2="0" y2="1"><stop stop-color="#929da5"/><stop offset=".67" stop-color="#e1e0dd"/><stop offset="1" stop-color="#c1c4c9"/></linearGradient>
    <linearGradient id="glaze"><stop stop-color="#96341c"/><stop offset=".18" stop-color="#fc6428"/><stop offset=".29" stop-color="#ff844b"/><stop offset=".6" stop-color="#fd5724"/><stop offset="1" stop-color="#982309"/></linearGradient>
    <radialGradient id="shade"><stop stop-color="#474344" stop-opacity=".85"/><stop offset="1" stop-color="#474344" stop-opacity="0"/></radialGradient>
    </defs>
    <rect width="600" height="440" fill="url(#wall)"/>
    <ellipse cx="316" cy="341" rx="213" ry="41" fill="url(#shade)"/>
    <path d="M352 160 C510 74 501 275 353 276" fill="none" stroke="#c32c0c" stroke-width="32"/>
    <path d="M373 150 C510 80 481 262 363 269" fill="none" stroke="#ff712d" stroke-width="10"/>
    <path d="M143 116 L159 312 C164 362 367 365 374 309 L392 116Z" fill="url(#glaze)"/>
    <ellipse cx="267" cy="115" rx="125" ry="34" fill="#ff8541"/>
    <ellipse cx="267" cy="115" rx="116" ry="28" fill="#9e3009"/>
    <ellipse cx="267" cy="121" rx="110" ry="21" fill="#412216"/>
    <ellipse cx="267" cy="122" rx="99" ry="17" fill="#24100b"/>
    <path d="M185 161L193 284" stroke="#ffbc84" stroke-width="7" opacity=".45"/>
    </svg>'''
    image = QImage(600, 440, QImage.Format_ARGB32)
    painter = QPainter(image)
    QSvgRenderer(svg).render(painter)
    painter.end()
    assert image.save(str(file))


def wait(app, window, seconds=100):
    end = time.monotonic() + seconds
    while window.task and time.monotonic() < end:
        app.processEvents()
        time.sleep(.025)
    if window.task:
        window.task.stop()
        raise AssertionError('Timed out')
    app.processEvents()
    print(window.status.text(), flush=True)
    assert window.result.file and window.result.file.exists(), window.status.text()
    return window.result.file


def test(output):
    app = main.application()
    with tempfile.TemporaryDirectory() as sandbox:
        core.DATA = main.DATA = Path(sandbox)
        window = main.Window()
        window.setAttribute(main.Qt.WA_DontShowOnScreen, True)
        window.show()
        window.folder = Path(sandbox)
        window.folder_label.set('D:\\All in One')
        app.processEvents()
        signal = window.folder / 'Test video.mp4'
        subprocess.run([str(core.FFMPEG), '-v', 'error', '-f', 'lavfi', '-i',
                        'testsrc2=size=640x360:rate=30:duration=5', '-f', 'lavfi', '-i',
                        'sine=frequency=440:sample_rate=48000:duration=5', '-c:v', 'libx264',
                        '-preset', 'ultrafast', '-c:a', 'aac', '-movflags', '+faststart', str(signal)], check=True)
        window.choose(signal)
        window.range.group.button(1).click()
        window.times[0].setText('0.75')
        window.times[1].setText('00:03.250')
        window.refresh()
        if output:
            app.processEvents()
            window.grab().save(str(output / 'clip.png'))
        window.go.click()
        mp4 = wait(app, window)
        assert mp4 != signal and abs(worker.duration(mp4) - 2.5) < .04
        check = subprocess.run([str(core.FFMPEG), '-hide_banner', '-i', str(mp4)], capture_output=True)
        assert b'Audio: aac' in check.stderr and b'Video: h264' in check.stderr
        assert (window.folder / 'latest.txt').read_text('utf-8') == str(mp4)
        mug = window.folder / 'Ceramic mug.png'
        render_test_image(mug)
        window.choose(mug)
        window.go.click()
        result = wait(app, window)
        assert result.suffix == '.png' and result != mug
        with Image.open(result) as cutout:
            assert cutout.mode == 'RGBA' and cutout.size == (600, 440)
            alpha = cutout.getchannel('A')
            print('Alpha (corner, subject, handle opening):', *(alpha.getpixel(p) for p in [(8, 8), (260, 215), (420, 195)]))
            assert alpha.getpixel((8, 8)) < 10 and alpha.getpixel((260, 215)) > 240
        if output:
            window.grab().save(str(output / 'cutout.png'))
        window.compare.pressed.emit()
        app.processEvents()
        if output:
            window.grab().save(str(output / 'before.png'))
        window.compare.released.emit()
        window.tabs.group.button(0).click()
        window.range.group.button(0).click()
        window.go.click()
        whole = wait(app, window)
        assert whole != signal and abs(worker.duration(whole) - 5) < .05
        assert not list(window.folder.glob('.aio-*'))
        window.go.click()
        window.go.click()
        wait(app, window)
        assert window.result.file == whole and not list(window.folder.glob('.aio-*'))
        window.close()


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None)
