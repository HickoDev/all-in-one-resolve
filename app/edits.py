"""Render standalone, non-destructive edits using only the first audio and video streams."""
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

from core import AUDIO, FFMPEG, IMAGES, Problem, check


@dataclass
class Media:
    seconds: float
    audio: bool
    width: int
    height: int


def source_args(path):
    return [str(FFMPEG), '-hide_banner', '-nostdin', '-y', '-protocol_whitelist', 'file,pipe',
            '-i', str(path)]


def inspect(path):
    # Read the decoded dimensions so phone rotation tags are applied consistently.
    args = source_args(path)
    if path.suffix.lower() not in AUDIO:
        args += ['-map', '0:V:0', '-frames:v', '1', '-vf', 'showinfo', '-f', 'null', '-']
    p = subprocess.run(args, capture_output=True, timeout=60)
    text = p.stderr.decode('utf-8', 'replace')
    duration = re.search(r'Duration:\s*(\d+):(\d+):([\d.]+)', text)
    size = re.search(r'showinfo.*? s:(\d+)x(\d+)', text)
    audio = bool(re.search(r'Stream #.*?Audio:', text))
    if not duration or not (audio or size):
        raise Problem('Could not read the duration. Choose another local file.')
    h, m, s = map(float, duration.groups())
    return Media(h * 3600 + m * 60 + s, audio, *(map(int, size.groups()) if size else (0, 0)))


def encode(src, dest, args, length, report, message, progress_from=0):
    report(message, progress_from)
    cmd = source_args(src) + ['-loglevel', 'error', '-progress', 'pipe:1', '-nostats']
    cmd += args + ['-map_metadata', '-1', '-map_chapters', '-1', '-sn', '-dn']
    if dest.suffix == '.mp4':
        cmd += ['-c:v', 'libx264', '-threads', '6', '-crf', '18', '-preset', 'veryfast',
                '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-ar', '48000', '-b:a', '192k',
                '-movflags', '+faststart']
    else:
        cmd += ['-c:a', 'pcm_s16le' if dest.name == 'speech.wav' else 'pcm_s24le']
    with subprocess.Popen(cmd + [str(dest)], cwd=dest.parent, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as proc:
        # Drain both streams together to avoid blocking on repeated decoder warnings.
        # FFmpeg emits the progress stream on stdout. Only retain the final error for local diagnostics.
        from collections import deque
        from threading import Thread
        errors = deque(maxlen=1)
        reader = Thread(target=lambda: errors.extend(proc.stderr), daemon=True)
        reader.start()
        for line in proc.stdout:
            if line.startswith(b'out_time_us='):
                try:
                    t = int(line.split(b'=')[1]) / 1e6
                except ValueError:
                    continue
                report(message, min(99, progress_from + int(max(0, t) / max(.01, length) * (100-progress_from))))
        reader.join()
    if proc.returncode or not dest.is_file() or dest.stat().st_size < 80:
        detail = ' Check free space.' if errors and b'space' in errors[-1].lower() else ''
        raise Problem('FFmpeg could not render this media.' + detail)


def voice_filter(level):
    hp, reduction, floor = {'Light': (65, 7, -54), 'Balanced': (82, 14, -46),
                            'Strong': (100, 22, -39)}[level]
    return (f'highpass=f={hp},afftdn=nr={reduction}:nf={floor}:tn=1:gs=5,'
            'acompressor=threshold=0.125:ratio=2.4:attack=12:release=180:makeup=1.45,'
            'alimiter=limit=0.9:level=0:latency=1')


def find_gaps(src, length, job, report):
    threshold = {'Quiet': -45, 'Normal': -35, 'Noisy': -28}[job.get('room', 'Normal')]
    minimum = float(job.get('pause', '0.7'))
    pad = {'Tight': .06, 'Natural': .15, 'Relaxed': .22}[job.get('padding', 'Natural')]
    report('Listening for pauses…')
    proc = subprocess.run(source_args(src) + ['-map', '0:a:0', '-vn', '-af',
                          f'aresample=48000:async=1:first_pts=0,silencedetect=n={threshold}dB:d={minimum}',
                          '-nostats', '-f', 'null', '-'], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if proc.returncode:
        raise Problem('Could not analyze this audio track.')
    data = proc.stderr.decode('utf-8', 'ignore')
    starts = [float(x) for x in re.findall(r'silence_start:\s*([0-9.eE+-]+)', data)]
    ends = [float(x) for x in re.findall(r'silence_end:\s*([0-9.eE+-]+)', data)]
    if len(ends) < len(starts):
        ends.append(length)
    gaps = []
    for start, stop in zip(starts, ends):
        a = 0 if start < .02 else round(start + pad, 2)
        b = round(length, 2) if abs(stop - length) < .05 else round(stop - pad, 2)
        if b - a >= .05:
            gaps.append((a, b))
    if not gaps:
        raise Problem('No matching pauses. Try a shorter pause or the Noisy setting.')
    if length - sum(b-a for a, b in gaps) < .12:
        raise Problem('Almost the entire clip is quiet. Try the Quiet setting or another source.')
    return gaps


def cut_expression(gaps, elapsed=False):
    """Balanced lookups keep the expressions shallow for long interviews."""
    removed = [0.]
    for a, b in gaps:
        removed.append(removed[-1] + b - a)

    def tree(lo, hi):
        if lo >= hi:
            return f'{removed[lo]:.3f}' if elapsed else '1'
        mid = (lo + hi) // 2
        a, b = gaps[mid]
        left = tree(lo, mid)
        right = tree(mid + 1, hi)
        if elapsed:
            return f'if(lt(T,{b:.3f}),{left},{right})'
        return f'if(lt(t,{a:.3f}),{left},if(lt(t,{b:.3f}),0,{right}))'
    return tree(0, len(gaps))


def remove_silence(src, dest, media, job, report):
    gaps = find_gaps(src, media.seconds, job, report)
    removed = sum(b-a for a, b in gaps)
    keep = cut_expression(gaps)
    audio = ("[0:a:0]aresample=48000:async=1:first_pts=0,asetnsamples=n=480:p=0,"
             f"aselect='{keep}',asetpts=N/SR/TB[a]")
    graph = audio
    args = ['-/filter_complex', 'cuts.txt']
    if media.width:
        elapsed = cut_expression(gaps, True)
        graph += (f";[0:V:0]select='{keep}',setpts='PTS-({elapsed})/TB',"
                  "scale=trunc(iw/2)*2:trunc(ih/2)*2[v]")
        args += ['-map', '[v]', '-fps_mode:v', 'vfr']
    args += ['-map', '[a]']
    (dest.parent / 'cuts.txt').write_text(graph, encoding='ascii')
    encode(src, dest, args, media.seconds - removed, report, 'Joining speech and picture…', 20)
    return f'Removed {removed:.2f} s across {len(gaps)} pause' + ('s' if len(gaps) != 1 else '')


def process(job, tmp, report):
    check(job)
    src = Path(job['source']).resolve()
    mode = job['mode']
    report('Reading local file…')
    media = None if src.suffix.lower() in IMAGES else inspect(src)
    if mode in ('captions', 'voice', 'silence') and not media.audio:
        raise Problem('This file has no audio track. Choose a video with sound or an audio file.')
    if mode == 'captions':
        from captions import transcribe
        wav = tmp / 'speech.wav'
        encode(src, wav, ['-map', '0:a:0', '-ac', '1', '-ar', '16000'], media.seconds,
               report, 'Preparing speech…')
        note = transcribe(wav, tmp / 'render.srt', job, report)
        return src.stem[:58] + ' - subtitles', '.srt', {'note': note}
    if mode == 'palette':
        from visuals import palette
        colors = palette(src, tmp / 'render.png', media, int(job.get('colors', 5)), report)
        return src.stem[:58] + ' - palette', '.png', {'colors': colors, 'note': 'Click any color to copy its HEX code'}
    if mode == 'reframe':
        from visuals import track
        if not media.width:
            raise Problem('Select a video with a picture track.')
        vf, note = track(src, tmp, media, job, report)
        encode(src, tmp / 'render.mp4', ['-map', '0:V:0', '-map', '0:a:0?', '-vf', vf],
               media.seconds, report, 'Rendering new frame…', 45)
        tag = job.get('ratio', '9:16').replace(':', 'x')
        return src.stem[:58] + ' - ' + tag, '.mp4', {'note': note}
    video = media.width and (mode == 'silence' or job.get('output') != 'WAV')
    suffix = '.mp4' if video else '.wav'
    dest = tmp / ('render' + suffix)
    if mode == 'silence':
        note = remove_silence(src, dest, media, job, report)
        return src.stem[:58] + ' - tightened', suffix, {'note': note}
    args = ['-map', '0:a:0', '-af', voice_filter(job.get('strength', 'Balanced')), '-ar', '48000']
    if video:
        args += ['-map', '0:V:0', '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2']
    encode(src, dest, args, media.seconds, report, 'Reducing noise and evening out speech…')
    return src.stem[:58] + ' - clean voice', suffix, {'note': 'Cleaned voice  ·  48 kHz'}
