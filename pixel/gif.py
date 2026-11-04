"""GIFs the Pixoo fetches from the console and plays itself (Device/PlayTFGif). Measured on the device
(docs/device-notes.md): no loading screen, starts in about 0.2 s, keeps each frame's own duration (up to about 1 s),
always loops, and a still sent on top always takes over at once."""
import io
import os
import socket

import requests
from PIL import Image


class Refused(requests.RequestException):
    """The Pixoo answered but wouldn't play the GIF (as opposed to not answering at all)."""


MAX_FRAME_MS = 1000  # the Pixoo cuts longer frames to about 1 s, so longer holds repeat the frame
TWINS = 4  # palette entries kept free to mark those repeats (see make)
STORE = {}  # n -> GIF bytes, the last 20, served at /alert.gif?n=...
_n = [0]


def make(frames, durations, loop=True):
    """A GIF with an exact palette (our frames use few colours: no dithering, pixel for pixel). Holds longer than
    the Pixoo keeps are split into repeated frames. loop=False writes no loop block (the Pixoo loops anyway)."""
    runs = []  # identical neighbours folded into one hold first
    for f, ms in zip(frames, durations):
        if runs and f.tobytes() == runs[-1][0].tobytes():
            runs[-1][1] += ms
        else:
            runs.append([f, ms])
    fs, ds = [], []
    for f, ms in runs:
        while ms > MAX_FRAME_MS:
            fs.append(f)
            ds.append(MAX_FRAME_MS)
            ms -= MAX_FRAME_MS
        fs.append(f)
        ds.append(max(20, round(ms)))
    # One palette for every frame (from all of them side by side): with a palette per frame the same colour gets a
    # new index each frame, so nothing counts as unchanged and every frame is stored whole
    rgb = [f.convert('RGB') for f in fs]
    sheet = Image.new('RGB', (sum(f.width for f in rgb), max(f.height for f in rgb)))
    x = 0
    for f in rgb:
        sheet.paste(f, (x, 0))
        x += f.width
    shared = sheet.quantize(colors=256 - TWINS, method=Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE)
    pal = [f.quantize(palette=shared, dither=Image.Dither.NONE) for f in rgb]
    # Pillow folds a frame identical to the one before into it (one long frame), which would undo the split above.
    # A repeat gets one pixel of its brightest colour swapped for a twin a single step bluer or less blue: the same
    # to the eye, but a frame of its own.
    colours = shared.getpalette()[:(max(i for _, i in shared.getcolors(256)) + 1) * 3]
    twins = {}
    for k in range(1, len(pal)):
        if pal[k].tobytes() != pal[k - 1].tobytes():
            continue
        present = sorted((c for _, c in pal[k].getcolors(256)), key=lambda c: -sum(colours[c * 3:c * 3 + 3]))
        top = next((c for c in present if c in twins), None)
        if top is None and len(twins) < TWINS:
            top = present[0]
            r, g, b = colours[top * 3:top * 3 + 3]
            twins[top] = len(colours) // 3
            colours += [r, g, b ^ 1]
        if top is not None:
            at = pal[k].tobytes().find(bytes([top]))
            pal[k] = pal[k].copy()
            pal[k].putpixel((at % pal[k].width, at // pal[k].width), twins[top])
    for p in pal:
        p.putpalette(colours)
    buf = io.BytesIO()
    pal[0].save(buf, 'GIF', save_all=True, append_images=pal[1:], duration=ds,
                palette=bytes(colours), **({'loop': 0} if loop else {}))  # one global palette, none per frame: the Pixoo
    # reads only the first frame's palette, so per-frame ones (Pillow's default) put every later frame in wrong colours
    return buf.getvalue()


def lan_ip(target):
    """This machine's address on the Pixoo's network (no packet is sent), for the Pixoo to fetch from.
    CONSOLE_HOST overrides it (in a container without host networking it would be the container's)."""
    if os.environ.get('CONSOLE_HOST'):
        return os.environ['CONSOLE_HOST']
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((target, 80))
        return s.getsockname()[0]
    finally:
        s.close()


def play(pixoo_ip, port, data):
    """Have the Pixoo fetch and play these GIF bytes. A fresh address every time, in case it caches."""
    _n[0] += 1
    n = _n[0]
    STORE[n] = data
    STORE.pop(n - 20, None)
    url = f'http://{lan_ip(pixoo_ip)}:{port}/alert.gif?n={n}'
    answer = requests.post(f'http://{pixoo_ip}/post', timeout=5,
                           json={'Command': 'Device/PlayTFGif', 'FileType': 2, 'FileName': url}).json()
    if answer.get('error_code') != 0:
        raise Refused(f'PlayTFGif refused: {answer}')
    return n
