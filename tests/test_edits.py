"""Local checks for the editing tools. Supply a short spoken WAV to exercise Whisper."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import cv2
import numpy as np
from PIL import Image
from types import SimpleNamespace

import core
import captions
import edits
import main
from smoke import wait


def fixture(folder):
    video = folder / 'Moving subject.mp4'
    subprocess.run([str(core.FFMPEG), '-v', 'error', '-y',
                    '-f', 'lavfi', '-i', 'color=black:s=640x360:d=5:r=30',
                    '-f', 'lavfi', '-i', 'color=coral:s=80x120:d=5:r=30',
                    '-f', 'lavfi', '-i', 'sine=f=600:d=5:r=48000',
                    '-filter_complex', "[0:v][1:v]overlay=x='30+t*86':y=120[v];"
                    "[2:a]volume=enable='between(t,1,3)':volume=0[a]",
                    '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-c:a', 'aac', str(video)],
                   check=True)
    return video


class EditTests(unittest.TestCase):
    def test_timestamps_and_words(self):
        self.assertEqual(captions.timestamp(3_661_125), '01:01:01,125')
        words = [SimpleNamespace(word=' One.', start=0, end=0.8),
                 SimpleNamespace(word=' Two', start=1.2, end=1.8),
                 SimpleNamespace(word=' words', start=1.81, end=2.3)]
        self.assertEqual(list(captions.cues(SimpleNamespace(words=words))),
                         [(0, .8, 'One.'), (1.2, 2.3, 'Two words')])

    def test_transparency(self):
        from visuals import palette
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            pixels = Image.new('RGBA', (80, 40), (0, 255, 0, 0))
            pixels.paste((255, 0, 0, 255), (2, 2, 8, 8))
            pixels.save(folder/'original.png')
            codes = palette(folder/'original.png', folder/'colors.png', None, 5, lambda *_: None)
            self.assertEqual(codes, ['#FF0000'])

    def test_window(self):
        app = main.application()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            old = core.DATA, main.DATA
            core.DATA = main.DATA = folder
            try:
                w = main.Window()
                w.setAttribute(main.Qt.WA_DontShowOnScreen, True)
                w.folder = folder
                w.folder_label.set('D:\\All in One')
                w.show()
                video = fixture(folder)
                def render(page, path):
                    w.tabs.group.button(page).click()
                    w.choose(path)
                    app.processEvents()
                    last = w.result.file
                    w.go.click()
                    result = wait(app, w, 300)
                    self.assertNotEqual(result, last, w.status.text())
                    self.assertEqual((folder/'latest.txt').read_text('utf-8'), str(result))
                    return result

                shorter = render(3, video)
                media = edits.inspect(shorter)
                self.assertTrue(media.audio and media.width)
                self.assertAlmostEqual(media.seconds, 3.30, delta=.07)
                voice = render(4, shorter)
                self.assertTrue(edits.inspect(voice).audio)
                self.assertEqual(voice.suffix, '.mp4')
                w.editors['voice'].controls['output'][0].group.button(1).click()
                w.go.click()
                wav = wait(app, w)
                self.assertEqual(wav.suffix, '.wav')
                self.assertAlmostEqual(edits.inspect(wav).seconds, media.seconds, delta=.08)
                framed = render(5, video)
                crop = edits.inspect(framed)
                self.assertEqual(crop.width * 16, crop.height * 9)
                self.assertTrue(crop.audio)
                # A static center crop would lose the subject at both ends.
                capture = cv2.VideoCapture(str(framed))
                seen = 0
                try:
                    while True:
                        ok, frame = capture.read()
                        if not ok:
                            break
                        self.assertGreater(np.count_nonzero(frame[:, :, 2] > 130), 8000)
                        seen += 1
                finally:
                    capture.release()
                self.assertEqual(seen, 150)
                card = render(6, video)
                self.assertTrue(w.editors['palette'].buttons)
                with Image.open(card) as picture:
                    self.assertEqual(picture.size, (1920, 560))
                if speech:
                    w.editors['captions'].controls['language'][0].select(1)
                    srt = render(2, speech)
                    self.assertEqual(srt.suffix, '.srt')
                    content = srt.read_text('utf-8')
                    self.assertRegex(content, r'00:\d\d:\d\d,\d{3} --> 00:\d\d:\d\d,\d{3}')
                    self.assertRegex(content, r'[a-zA-Z]{2,}')
                self.assertFalse(list(folder.glob('.aio-*')))
                w.close()
            finally:
                core.DATA, main.DATA = old


speech = None
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith('.wav'):
        speech = Path(sys.argv.pop(1)).resolve()
    unittest.main(verbosity=2)
