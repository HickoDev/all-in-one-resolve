"""Local integration tests. All network media comes from a loopback test server."""
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import subprocess
import sys
from threading import Thread
import unittest
from unittest.mock import patch

import yt_dlp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import core
import worker


class Tests(unittest.TestCase):
    def test_inputs(self):
        for value in ['youtu.be/abc', 'https://www.youtube.com/shorts/a', 'https://www.facebook.com/watch/?v=1',
                      'https://fb.watch/abc', 'www.instagram.com/reel/xyz/']:
            self.assertTrue(core.website(value).startswith('https://'))
        for value in ['file:///movie', 'https://youtu.be.example.org/watch', 'https://attacker@youtube.com/abc',
                      'https://notyoutube.com/abc', 'http://youtube.com:8000/watch', '', 'https://instagram.com/']:
            self.assertRaises(core.Problem, core.website, value)
        self.assertEqual(core.seconds('1:02:03.456'), 3723.456)
        self.assertEqual(core.seconds('75:10'), 4510)
        for value in ['0:73', '1:60:01', '-01', '0.0005', 'abc', 'NaN', '1e7']:
            self.assertRaises(core.Problem, core.seconds, value)
        self.assertRaises(core.Problem, core.span, dict(trim=True, start='1:30', end='1:30'))
        self.assertRaises(core.Problem, worker.check_span, 5, None, 5)
        self.assertEqual(core.span(dict(trim=True, start='22.2', end='')), (22.2, None))
        self.assertEqual(core.span(dict(trim=True, start='', end='01:20')), (0, 80))

    def test_extractors_match(self):
        from yt_dlp.extractor import gen_extractor_classes
        for url, prefix in [('https://www.youtube.com/watch?v=jNQXAC9IVRw','Youtube'),
                            ('https://www.instagram.com/reel/Cx12AbcDefg/','Instagram'),
                            ('https://www.facebook.com/watch/?v=123456789012345','Facebook')]:
            matched = next(cls.ie_key() for cls in gen_extractor_classes() if cls.suitable(core.website(url)))
            self.assertTrue(matched.lower().startswith(prefix.lower()), matched)

    def test_http_and_fallback(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            file = base / 'source_test.mp4'
            subprocess.run([str(core.FFMPEG), '-v', 'error', '-f', 'lavfi', '-i',
                            'testsrc2=size=320x480:rate=30:duration=5', '-f', 'lavfi', '-i',
                            'sine=frequency=440:sample_rate=48000:duration=5', '-c:v', 'libx264', '-g', '30',
                            '-c:a', 'aac', '-movflags', '+faststart', str(file)], check=True)
            data = file.read_bytes()

            class TestHandler(BaseHTTPRequestHandler):
                def log_message(self, *args): pass

                def do_GET(self):
                    r = self.headers.get('Range')
                    start = int(r.split('=')[1].split('-')[0]) if r else 0
                    self.send_response(206 if r else 200)
                    if r:
                        self.send_header('Content-Range', f'bytes {start}-{len(data)-1}/{len(data)}')
                    self.send_header('Accept-Ranges', 'bytes')
                    self.send_header('Content-Type', 'video/mp4')
                    self.send_header('Content-Length', str(len(data)-start))
                    self.end_headers()
                    try:
                        self.wfile.write(data[start:])
                    except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                        pass

            with ThreadingHTTPServer(('127.0.0.1', 0), TestHandler) as server:
                Thread(target=server.serve_forever, daemon=True).start()
                url = f'http://127.0.0.1:{server.server_port}/fixture.mp4'
                try:
                    with patch.object(worker, 'report') as events:
                        cut = base / 'cut.mp4'
                        worker.web_video(url, base, cut, 1.25, 3.25, 720)
                        self.assertAlmostEqual(worker.duration(cut), 2, delta=.04)
                        self.assertFalse(list(base.glob('source.*')), events.call_args_list)
                        self.assertTrue(any('Downloading selection' in a.args[0] for a in events.call_args_list))
                        full = base / 'full.mp4'
                        worker.web_video(url, base, full, 0, None, 1080)
                        self.assertTrue(list(base.glob('source.*')))
                        self.assertAlmostEqual(worker.duration(full), 5, delta=.05)
                finally:
                    server.shutdown()


if __name__ == '__main__':
    unittest.main(verbosity=2)
