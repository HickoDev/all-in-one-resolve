"""Low-resolution analysis, full-resolution crop, and dominant-color swatches."""
import os
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from core import ASPECTS, Problem
from edits import source_args


def samples(src, media, rate, long_side, report, action, max_frames=None):
    scale = min(1, long_side / max(media.width, media.height))
    w, h = max(2, round(media.width * scale)), max(2, round(media.height * scale))
    filters = f'fps={rate:.10f}:round=up,scale={w}:{h}:flags=area'
    cmd = source_args(src) + ['-loglevel', 'error', '-map', '0:V:0', '-vf', filters, '-an']
    if max_frames:
        cmd += ['-frames:v', str(max_frames)]
    cmd += ['-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1']
    count = 0
    last = -1
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            while True:
                raw = proc.stdout.read(w*h*3)
                if len(raw) < w*h*3:
                    break
                pct = min(44, int(44 * count / max(1, media.seconds * rate)))
                if pct != last:
                    report(action, pct)
                    last = pct
                yield np.frombuffer(raw, np.uint8).reshape(h, w, 3)
                count += 1
        finally:
            proc.stdout.close()
    if not count or proc.returncode:
        raise Problem('Could not read the video frames. Try another clip.')


def color_values(pixels, n):
    # Quantization over visible pixels excludes the RGB filling transparent areas.
    if not len(pixels):
        raise Problem('This image is fully transparent. Choose another source.')
    img = Image.fromarray(pixels.reshape((-1, 1, 3)))
    pal = img.quantize(colors=n, method=Image.Quantize.MEDIANCUT, kmeans=2,
                       dither=Image.Dither.NONE)
    rgb = pal.getpalette()
    colors = []
    for _, idx in sorted(pal.getcolors(), reverse=True):
        value = tuple(rgb[3*idx:3*idx + 3])
        if value not in colors:
            colors.append(value)
    return colors


def palette(src, dest, media, n, report):
    if n not in (3, 5, 7):
        raise Problem('Choose 3, 5 or 7 colors.')
    if media:
        if not media.width:
            raise Problem('Choose an image or a video with picture.')
        rate = 12 / max(media.seconds, .1)
        frames = samples(src, media, rate, 192, report, 'Sampling video colors…', 12)
        pixels = np.concatenate([frame.reshape(-1, 3) for frame in frames])
    else:
        report('Sampling visible pixels…', 20)
        with Image.open(src) as im:
            if im.width * im.height > 60000000:
                raise Problem('Use an image smaller than 60 megapixels.')
            image = ImageOps.exif_transpose(im).convert('RGBA')
            image.thumbnail((640, 640), Image.Resampling.BOX)
            rgba = np.asarray(image)
            pixels = rgba[rgba[:, :, 3] > 12][:, :3]
    report('Finding dominant colors…', 62)
    colors = color_values(pixels, n)
    codes = ['#%02X%02X%02X' % rgb for rgb in colors]
    # A reference card sized to drop directly onto a 1920-wide timeline.
    card = Image.new('RGB', (1920, 560), '#15191f')
    draw = ImageDraw.Draw(card)
    try:
        font = ImageFont.truetype(str(Path(os.environ['WINDIR']) / 'Fonts' / 'consola.ttf'), 43)
    except OSError:
        font = ImageFont.load_default(size=36)
    for i, rgb in enumerate(colors):
        a, b = round(i*1920/len(colors)), round((i+1)*1920/len(colors))
        draw.rectangle((a, 0, b-1, 447), fill=rgb)
        draw.text(((a+b)//2, 502), codes[i], fill='white', font=font, anchor='mm')
    card.save(dest)
    return codes


def follow_frames(frames, mode):
    import cv2
    cv2.setNumThreads(2)
    finder = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    centers, cuts = [], []
    previous = None
    last = None
    hits = 0
    for i, frame in enumerate(frames):
        h, w = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
        diff = cv2.absdiff(previous, gray) if previous is not None else None
        if diff is not None and float(diff.mean()) > 47:
            cuts.append(i)
            last = None
            diff = None
        previous = gray
        faces = []
        if mode != 'Motion' and not finder.empty():
            faces = finder.detectMultiScale(cv2.equalizeHist(gray), scaleFactor=1.15,
                                            minNeighbors=5, minSize=(22, 22))
        if len(faces):
            # Prefer a large face near the last one to reduce jumps in group shots.
            def score(box):
                x, y, bw, bh = box
                d = 0 if last is None else abs((x+bw*.5)/w - last[0])
                return bw*bh / (1+3*d)
            x, y, bw, bh = max(faces, key=score)
            point = ((x + bw*.5)/w, (y + bh*.78)/h)
            hits += 1
        else:
            # Motion is useful even when there is no frontal face. Fall back to
            # contrast against the border on static product shots and title cards.
            mask = None if diff is None else diff > 24
            if mask is None or mask.mean() < .001 or mask.mean() > .38:
                edge = np.concatenate((frame[0], frame[-1], frame[:, 0], frame[:, -1]))
                bg = np.median(edge, axis=0)
                mask = np.max(np.abs(frame.astype(np.float32) - bg), axis=2) > 44
            if .001 <= mask.mean() <= .65:
                yy, xx = np.nonzero(mask)
                point = (float(xx.mean()/w), float(yy.mean()/h))
            else:
                point = last if last is not None else (.5, .5)
        last = point
        centers.append(point)
    # Smooth both directions within shots. Never interpolate across a hard cut.
    coords = np.array(centers)
    edges = [0] + cuts + [len(centers)]
    for start, end in zip(edges, edges[1:]):
        for axis in (0, 1):
            values = np.pad(coords[start:end, axis], 2, mode='edge')
            coords[start:end, axis] = np.convolve(values, [1, 2, 4, 2, 1], 'valid')/10
    return coords, set(cuts), hits


def track(src, tmp, media, job, report):
    ratio = job.get('ratio', '9:16')
    mode = job.get('focus', 'Auto')
    a, b = ASPECTS[ratio]
    k = int(min(media.width/a, media.height/b)) // 2 * 2
    if k < 2:
        raise Problem('This video is too small for that aspect ratio.')
    width, height = a*k, b*k

    def offset(pos):
        return (2 * round(max(0, min(media.width-width, media.width*pos[0]-width/2))/2),
                2 * round(max(0, min(media.height-height, media.height*pos[1]-height/2))/2))

    start_x, start_y = offset((.5, .5))
    prefix = ''
    note = 'Center crop'
    if mode != 'Center' and (width < media.width-1 or height < media.height-1):
        rate = 4
        frames = samples(src, media, rate, 384, report, 'Following the subject…')
        coords, cuts, hits = follow_frames(frames, mode)
        start_x, start_y = offset(coords[0])
        prev = None
        with (tmp / 'track.txt').open('w', encoding='ascii') as fp:
            for i, (x, y) in enumerate(coords):
                # Interpolate commands to 24 Hz to avoid a stepping crop.
                for j in range(6):
                    alpha = j / 6 if i+1 < len(coords) and i+1 not in cuts else 0
                    nxt = coords[min(i+1, len(coords)-1)]
                    cx, cy = offset((x + alpha*(nxt[0]-x), y + alpha*(nxt[1]-y)))
                    if prev != (cx, cy):
                        fp.write(f'{(i+j/6)/rate:.6f} crop@follow x {cx},crop@follow y {cy};\n')
                        prev = (cx, cy)
        prefix = 'sendcmd=f=track.txt,'
        note = 'Face tracking with motion fallback' if hits else 'Motion and contrast tracking'
    vf = f'{prefix}crop@follow={width}:{height}:{start_x}:{start_y},setsar=1'
    return vf, f'{note}  ·  {width} × {height}'
