"""One job per subprocess. All remote access goes through yt-dlp or FFmpeg."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from core import FFMPEG, MODEL, QUALITIES, Problem, check, clock, span, website


def event(**fields):
    print(json.dumps(fields, ensure_ascii=True), flush=True)


def report(message, progress=-1):
    event(message=message, progress=progress)


def image_cutout(source, dest):
    report('Opening image…')
    import numpy as np
    from PIL import Image, ImageChops, ImageOps, UnidentifiedImageError
    import onnxruntime as ort
    if not MODEL.is_file():
        raise Problem('The cutout model is missing. Run Install.cmd to repair it.')
    try:
        with Image.open(source) as raw:
            if raw.width * raw.height > 60000000:
                raise Problem('Use an image smaller than 60 megapixels.')
            rgba = ImageOps.exif_transpose(raw).convert('RGBA')
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError):
        raise Problem('Cannot read this image. Try another PNG or JPG file.') from None
    report('Finding the subject…', 18)
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = max(1, min(6, (os.cpu_count() or 4) // 2))
    opt.inter_op_num_threads = 1
    session = ort.InferenceSession(str(MODEL), sess_options=opt, providers=['CPUExecutionProvider'])
    small = rgba.resize((1024, 1024), Image.Resampling.LANCZOS)
    rgb = Image.new('RGB', small.size, (128, 128, 128))
    rgb.paste(small, mask=small.getchannel('A'))
    data = np.asarray(rgb, dtype=np.float32)
    data = data / max(float(data.max()), 1.0) - 0.5
    tensor = np.ascontiguousarray(data.transpose(2, 0, 1)[None, :])
    report('Separating the background…', 42)
    pred = session.run([session.get_outputs()[0].name], {session.get_inputs()[0].name: tensor})[0][0, 0]
    low, high = float(pred.min()), float(pred.max())
    if high - low < 1e-5 or high < 0.03:
        raise Problem('No clear subject found. Try a photo with more contrast.')
    values = np.clip((pred - low) * (255 / (high - low)), 0, 255)
    mask = Image.fromarray(values.round().astype('uint8')).resize(rgba.size, Image.Resampling.LANCZOS)
    alpha = ImageChops.multiply(mask, rgba.getchannel('A'))
    if not alpha.getbbox():
        raise Problem('No visible subject found. Try another image.')
    rgba.putalpha(alpha)
    report('Writing transparent PNG…', 88)
    rgba.save(dest, format='PNG', compress_level=4)


def duration(file):
    p = subprocess.run([str(FFMPEG), '-nostdin', '-hide_banner', '-protocol_whitelist', 'file,pipe',
                        '-i', str(file)], capture_output=True, timeout=40)
    info = p.stderr.decode('utf-8', 'replace')
    match = re.search(r'Duration:\s*(\d+):(\d+):([\d.]+)', info)
    if not match or not re.search(r'Stream #.*Video:', info):
        raise Problem('Cannot read the video or its duration. Try a different file.')
    h, m, s = map(float, match.groups())
    return h * 3600 + m * 60 + s


def check_span(start, end, length):
    if length and start >= length:
        raise Problem('Start is past the end of the video (' + clock(length) + ').')
    if length and end is not None and end > length + 0.55:
        raise Problem('End is past the end of the video (' + clock(length) + ').')
    return (end if end is not None else length) - start if end is not None or length else None


def fit(cap):
    # Fit either orientation without enlarging. H.264 4:2:0 requires even dimensions.
    if cap:
        wide = {720: 1280, 1080: 1920, 2160: 3840}[cap]
        return (f"scale=w='min(iw,if(gte(iw,ih),{wide},{cap}))':"
                f"h='min(ih,if(gte(iw,ih),{cap},{wide}))':"
                "force_original_aspect_ratio=decrease:force_divisible_by=2")
    return "scale=trunc(iw/2)*2:trunc(ih/2)*2"


class EncodingError(Exception):
    pass


def transcode(inputs, dest, start, end, length, cap, remote=False):
    expected = check_span(start, end, length)
    cmd = [str(FFMPEG), '-hide_banner', '-v', 'error', '-nostdin', '-y',
           '-progress', 'pipe:1', '-nostats']
    for stream in inputs:
        if remote:
            addr = stream['url']
            if not addr.startswith(('https://', 'http://')):
                raise EncodingError
            headers = ''.join(k + ': ' + str(v) + '\r\n' for k, v in stream.get('http_headers', {}).items()
                              if k.lower() in ('user-agent', 'referer', 'origin', 'accept-language')
                              and not re.search(r'[\r\n]', str(v)))
            cmd += ['-protocol_whitelist', 'http,https,tls,tcp', '-rw_timeout', '20000000']
            if headers:
                cmd += ['-headers', headers]
        else:
            addr = str(stream)
            cmd += ['-protocol_whitelist', 'file,pipe']
        if start:
            cmd += ['-ss', f'{start:.3f}']
        cmd += ['-i', addr]
    if end is not None:
        cmd += ['-t', f'{end-start:.3f}']
    cmd += ['-map', '0:v:0', '-map', '1:a:0' if len(inputs) == 2 else '0:a:0?',
            '-map_metadata', '-1', '-map_chapters', '-1', '-sn', '-dn', '-vf', fit(cap),
            '-c:v', 'libx264', '-threads', str(max(1, min(8, (os.cpu_count() or 6) - 2))),
            '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
            '-ar', '48000', '-b:a', '192k', '-movflags', '+faststart', str(dest)]
    label = 'Downloading selection…' if remote else 'Encoding MP4…'
    report(label)
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        for line in process.stdout:
            if line.startswith(b'out_time_us='):
                try:
                    done = float(line.split(b'=')[1]) / 1e6
                except ValueError:
                    continue
                report(label, max(0, min(99, int(100 * done / expected))) if expected else -1)
    if process.returncode or not dest.is_file() or dest.stat().st_size < 300:
        raise EncodingError
    try:
        actual = duration(dest)
    except Problem as exc:
        raise EncodingError from exc
    if expected and (actual < min(expected * .93, expected - .12)
                     or (end is not None and actual > expected + .5)):
        raise EncodingError


def friendly_error(error):
    raw = str(error).lower()
    if 'space left' in raw or 'disk full' in raw:
        return 'There is not enough space. Choose another output folder.'
    if any(x in raw for x in ('login', 'log in', 'sign in', 'private', 'cookies', '403', 'bot', '429', 'restricted')):
        return 'The site limited access or requires sign-in. Use a public link or open an authorized local copy.'
    if 'copyright' in raw or 'drm' in raw:
        return 'The site restricts this video. Choose another source.'
    if any(x in raw for x in ('timeout', 'timed out', 'network', 'getaddrinfo', 'connection', 'ssl:')):
        return 'Connection failed. Check your internet connection and try again.'
    return 'Could not download this video. Check the public link or try updating the downloader.'


class Quiet:
    # Avoid writing signed URLs or other request data to disk.
    def debug(self, *_a, **_kw): pass
    def info(self, *_a, **_kw): pass
    def warning(self, *_a, **_kw): pass
    def error(self, *_a, **_kw): pass


def web_video(url, tmp, dest, start, end, cap):
    report('Reading video details…')
    import yt_dlp
    last = 0.0

    def hook(info):
        nonlocal last
        now = time.monotonic()
        if now - last < .25:
            return
        last = now
        size = info.get('total_bytes') or info.get('total_bytes_estimate')
        got = info.get('downloaded_bytes', 0)
        report(f'Downloading source  ·  {got / 1048576:.1f} MB', min(99, int(100 * got / size)) if size else -1)

    options = {
        'noplaylist': True, 'playlist_items': '1', 'quiet': True, 'logger': Quiet(),
        'cachedir': False, 'no_warnings': True, 'socket_timeout': 20, 'retries': 2,
        'fragment_retries': 2, 'skip_unavailable_fragments': False,
        'format': 'bv*+ba/b/bv', 'format_sort': ([f'res:{cap}'] if cap else []) + ['hdr:sdr', 'vcodec:h264'],
        'ffmpeg_location': str(FFMPEG.parent), 'merge_output_format': 'mkv',
        'outtmpl': str(tmp).replace('%', '%%') + os.sep + 'source.%(ext)s', 'progress_hooks': [hook],
        'js_runtimes': {'node': {'path': shutil.which('node.exe')}} if shutil.which('node.exe') else {},
    }
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
            if not info or info.get('_type') in ('playlist', 'multi_video') or info.get('entries') is not None:
                raise Problem('Copy the link to a single video, not a collection.')
            if info.get('is_live') or info.get('live_status') in ('is_upcoming', 'post_live'):
                raise Problem('Wait for the live video to finish processing.')
            if info.get('has_drm'):
                raise Problem('Protected video cannot be imported.')
            title = info.get('title') or 'Video'
            length = info.get('duration') or None
            check_span(start, end, length)
            streams = info.get('requested_formats') or [info]
            if ((start or end is not None) and len(streams) in (1, 2)
                    and all(s.get('protocol') in ('http', 'https') and not s.get('fragments')
                            and not s.get('has_drm') for s in streams)):
                try:
                    transcode(streams, dest, start, end, length, cap, remote=True)
                    return title
                except (EncodingError, OSError):
                    dest.unlink(missing_ok=True)
                    report('This site needs a temporary source download…')
            # For non-seekable streams, let yt-dlp handle fragmented media and merging.
            report('Downloading source…')
            result = ydl.extract_info(url, download=True)
            if not result:
                raise Problem('The site did not return a video.')
            sources = [file for file in tmp.glob('source.*') if file.is_file()
                       and file.suffix.lower() in ('.mp4', '.mkv', '.webm', '.mov', '.flv', '.ts', '.m4v', '.3gp')]
            if len(sources) != 1:
                raise Problem('The source streams could not be combined. Try a different link.')
            source = sources[0]
            transcode([source], dest, start, end, duration(source), cap)
            return title
    except (yt_dlp.utils.YoutubeDLError, OSError, ValueError) as exc:
        raise Problem(friendly_error(exc)) from None


def render(job, tmp):
    check(job)
    source = job['source']
    if job['mode'] == 'image':
        image_cutout(source, tmp / 'render.png')
        return Path(source).stem + ' - cutout', '.png'
    if not FFMPEG.is_file():
        raise Problem('FFmpeg is missing. Run Install.cmd to repair it.')
    start, end = span(job)
    cap = QUALITIES[job['quality']]
    dest = tmp / 'render.mp4'
    if job['mode'] == 'web':
        title = web_video(website(source), tmp, dest, start, end, cap)
    else:
        report('Reading video…')
        title = Path(source).stem
        transcode([Path(source)], dest, start, end, duration(source), cap)
    if job.get('trim'):
        title = title[:50] + ' - ' + clock(start).replace(':', '-') + ' to ' + (clock(end).replace(':', '-') if end else 'end')
    return title, '.mp4'


if __name__ == '__main__':
    try:
        job = json.loads(sys.stdin.buffer.readline())
        if 'group' in job:
            from process_group import join
            join(job['group'])
        from core import EDIT_INPUTS
        if job['mode'] in EDIT_INPUTS:
            from edits import process
            title, suffix, extra = process(job, Path(job['tmp']), report)
        else:
            title, suffix = render(job, Path(job['tmp']))
            extra = {}
        event(done=True, title=title, suffix=suffix, **extra)
    except Problem as err:
        event(error=str(err))
    except EncodingError:
        event(error='Could not export the selected video. Check the times and available disk space.')
    except PermissionError:
        event(error='Cannot access this file. Check the folder permissions or try another location.')
    except Exception as err:
        event(error=f'Processing failed ({type(err).__name__}). Try a different file or repair the installation.')
