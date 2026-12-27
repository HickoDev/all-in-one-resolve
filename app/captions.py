"""Local multilingual speech recognition and editable SubRip output."""
from hashlib import file_digest
import os
import re
import textwrap
from urllib.request import urlopen
import wave

from core import DATA, LANGUAGES, Problem

MODEL = DATA / 'models' / 'whisper-base'
REVISION = 'ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66'
URL = 'https://huggingface.co/Systran/faster-whisper-base/resolve/' + REVISION + '/'
FILES = {
    'config.json': '56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a',
    'tokenizer.json': 'fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab',
    'vocabulary.txt': '34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913',
    'model.bin': 'd01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9',
}


def valid(file, expected):
    if not file.is_file():
        return False
    with file.open('rb') as fp:
        return file_digest(fp, 'sha256').hexdigest() == expected


def ensure_model(report):
    MODEL.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        target = MODEL / name
        if valid(target, digest):
            continue
        # Reuse a partial file only after validating all its bytes.
        part = MODEL / (name + '.part')
        if not valid(part, digest):
            report('Downloading Whisper Base for the first time…')
            try:
                with urlopen(URL + name, timeout=100) as src, part.open('wb') as out:
                    size = int(src.headers.get('Content-Length', 0))
                    while chunk := src.read(1024 * 1024):
                        out.write(chunk)
                        report(f'Downloading {name}  ·  {out.tell()/1e6:.1f} MB',
                               int(out.tell() * 100 / size) if size else -1)
            except OSError as exc:
                raise Problem('Whisper needs a one-time model download. Check internet access and free space.') from exc
        if not valid(part, digest):
            raise Problem('The speech model download was incomplete. Please try again.')
        part.replace(target)


def timestamp(ms):
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'


def cues(segment, short=False):
    """Group speech at pauses and punctuation, preserving Whisper's word boundaries."""
    if not segment.words:
        if segment.text.strip():
            yield segment.start, segment.end, segment.text.strip()
        return
    limit, maximum = (26, 2.7) if short else (74, 5.5)
    buf = ''
    for word in segment.words:
        if buf and (len(buf + word.word) > limit or word.end - start > maximum
                    or word.start - end > .55 or re.search(r'[.?!؟。！…]$', buf.strip())):
            yield start, end, buf.strip()
            buf = ''
        if not buf:
            start = word.start
        buf += word.word
        end = word.end
    if buf.strip():
        yield start, end, buf.strip()


def transcribe(wav, output, job, report):
    report('Checking the local Whisper model…')
    ensure_model(report)
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    os.environ['HF_HOME'] = str(DATA / 'cache')
    from faster_whisper import WhisperModel
    report('Loading Whisper Base on CPU…')
    model = WhisperModel(str(MODEL), device='cpu', compute_type='int8', local_files_only=True,
                         cpu_threads=max(1, min(6, (os.cpu_count() or 4) - 1)))
    short = job.get('lines') == 'Short'
    # FFmpeg already normalized this to 16 kHz mono PCM. Feed the samples directly.
    import numpy as np
    with wave.open(str(wav), 'rb') as stream:
        samples = np.frombuffer(stream.readframes(stream.getnframes()), dtype='<i2').astype('float32')
    samples *= 1/32768
    segments, info = model.transcribe(samples, language=LANGUAGES.get(job.get('language')),
                                      word_timestamps=True, condition_on_previous_text=False,
                                      vad_filter=True, vad_parameters=dict(min_silence_duration_ms=450),
                                      beam_size=3)
    count = last = 0
    report('Transcribing speech…', 0)
    with output.open('w', encoding='utf-8', newline='\r\n') as fp:
        for segment in segments:
            for t0, t1, text in cues(segment, short):
                start = max(last, round(1000 * t0))
                last = max(start + 1, round(1000 * t1))
                lines = textwrap.fill(' '.join(text.split()), width=27 if short else 40,
                                      break_on_hyphens=False)
                if not lines:
                    continue
                count += 1
                fp.write(f'{count}\n{timestamp(start)} --> {timestamp(last)}\n{lines}\n\n')
            report(f'Transcribing  ·  {info.language.upper()}  ·  {count} captions',
                   min(99, int(segment.end / max(.001, info.duration) * 100)))
    if not count:
        raise Problem('No speech detected. Check the audio and try choosing a language.')
    return f'{count} captions  ·  {info.language.upper()}  ·  SRT'
