"""Validation and shared file conventions. No UI or network dependencies."""
import math
import os
from pathlib import Path
import re
from urllib.parse import urlsplit, urlunsplit
import uuid

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'AllInOneResolve'
MODEL = DATA / 'models' / 'isnet-general-use.onnx'
FFMPEG = DATA / 'bin' / 'ffmpeg.exe'
SITES = ('youtube.com', 'youtu.be', 'youtube-nocookie.com', 'facebook.com', 'fb.com',
         'fb.watch', 'instagram.com', 'instagr.am')
IMAGES = ('.png', '.jpg', '.jpeg', '.webp', '.bmp', '.tif', '.tiff')
VIDEOS = ('.mp4', '.m4v', '.mkv', '.mov', '.avi', '.webm', '.mts', '.m2ts', '.wmv', '.flv', '.mxf')
QUALITIES = {'720p': 720, '1080p': 1080, '4K': 2160, 'Best': 0}
AUDIO = ('.wav', '.mp3', '.m4a', '.flac', '.aac', '.ogg', '.opus', '.aif', '.aiff')
EXPORTS = ('.mp4', '.png', '.wav', '.srt')
EDIT_INPUTS = {'captions': VIDEOS + AUDIO, 'silence': VIDEOS + AUDIO, 'voice': VIDEOS + AUDIO,
               'reframe': VIDEOS, 'palette': IMAGES + VIDEOS}
LANGUAGES = {'Auto': None, 'English': 'en', 'Arabic': 'ar', 'French': 'fr', 'Spanish': 'es'}
ASPECTS = {'9:16': (9, 16), '4:5': (4, 5), '1:1': (1, 1), '16:9': (16, 9)}


class Problem(Exception):
    """Actionable error safe to display to the user."""


def website(value):
    value = value.strip()
    if not value:
        raise Problem('Paste a video link or choose a local video.')
    if len(value) > 8192 or re.search(r'[\s\\\x00-\x1f\x7f]', value):
        raise Problem('Paste just the link to one video.')
    if '://' not in value:
        value = 'https://' + value
    try:
        parsed = urlsplit(value)
        host = (parsed.hostname or '').lower()
        valid = (parsed.scheme in ('https', 'http') and parsed.username is None
                 and parsed.password is None and parsed.port is None and parsed.netloc.lower() == host)
    except ValueError:
        raise Problem('That link appears to be incomplete.') from None
    if not valid or not any(host == s or host.endswith('.' + s) for s in SITES):
        raise Problem('Use a YouTube, Facebook or Instagram video link.')
    if parsed.path in ('', '/') or parsed.path.rstrip('/').lower() in ('/playlist', '/feed', '/reels', '/shorts'):
        raise Problem('Open a single video and copy its link.')
    return urlunsplit(('https', host, parsed.path, parsed.query, ''))


def seconds(text):
    value = text.strip()
    if not re.fullmatch(r'(?:[0-9]+:){0,2}[0-9]+(?:\.[0-9]{1,3})?', value) or len(value) > 18:
        raise Problem('Use seconds, MM:SS or HH:MM:SS. For example, 1:25.5.')
    parts = [float(x) for x in value.split(':')]
    if any(x >= 60 for x in parts[1:]):
        raise Problem('Each number after a colon must be less than 60.')
    total = sum(n * 60 ** i for i, n in enumerate(reversed(parts)))
    if not math.isfinite(total) or total > 604800:
        raise Problem('Enter a time within the first 7 days.')
    return total


def span(job):
    if not job.get('trim'):
        return 0, None
    start = seconds(job.get('start', '').strip() or '0')
    end = seconds(job['end']) if job.get('end', '').strip() else None
    if end is None and not start:
        raise Problem('Enter a start or end time, or choose Full video.')
    if end is not None and end <= start:
        raise Problem('End time must be later than start time.')
    return start, end


def clock(t):
    ms = round(t * 1000)
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}' + (
        f'.{ms % 1000:03d}'.rstrip('0') if ms % 1000 else '')


def check(job):
    mode = job['mode']
    if mode in EDIT_INPUTS:
        file = Path(job.get('source') or '')
        if file.suffix.lower() not in EDIT_INPUTS[mode] or not file.is_file():
            kind = {'palette': 'an image or video', 'reframe': 'a video'}.get(mode, 'a video or audio file')
            raise Problem(f'Choose {kind} to begin.')
        return
    if mode not in ('web', 'local', 'image'):
        raise Problem('Choose an image or video.')
    if mode == 'web':
        website(job['source'])
    else:
        file = Path(job['source'])
        if file.suffix.lower() not in (IMAGES if mode == 'image' else VIDEOS) or not file.is_file():
            raise Problem('Choose a supported image.' if mode == 'image' else 'Choose a local video file.')
    if mode != 'image':
        if job['quality'] not in QUALITIES:
            raise Problem('Select a video quality.')
        span(job)


def output_path(folder, title, suffix):
    safe = re.sub(r'[\x00-\x1f<>:"/\\|?*]+', ' ', title)
    safe = ' '.join(safe.split())[:76].strip(' .') or 'Media'
    if safe.split('.')[0].upper() in ('CON', 'PRN', 'AUX', 'NUL', *('COM'+str(x) for x in range(10)),
                                     *('LPT'+str(x) for x in range(10))):
        safe = 'AIO ' + safe
    for number in range(1, 10001):
        candidate = folder / (safe + ('' if number == 1 else f' ({number})') + suffix)
        if not candidate.exists():
            return candidate
    raise Problem('Choose another output folder.')


def remember(file):
    """A one-line path for the explicit Resolve import script. No source URL or executable code."""
    DATA.mkdir(parents=True, exist_ok=True)
    pending = DATA / (uuid.uuid4().hex + '.tmp')
    pending.write_text(str(file.resolve()), encoding='utf-8')
    pending.replace(DATA / 'latest.txt')
