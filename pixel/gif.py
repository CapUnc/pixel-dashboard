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
STORE = {}  # n -> GIF bytes, the last 20, served at /alert.gif?n=...
_n = [0]


def make(frames, durations, loop=True):
    """A GIF with an exact palette (our frames use few colours: no dithering, pixel for pixel). Holds longer than
    the Pixoo keeps are split into repeated frames. loop=False writes no loop block (the Pixoo loops anyway)."""
    fs, ds = [], []
    for f, ms in zip(frames, durations):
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
    shared = sheet.quantize(colors=256, method=Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE)
    pal = [f.quantize(palette=shared, dither=Image.Dither.NONE) for f in rgb]
    buf = io.BytesIO()
    pal[0].save(buf, 'GIF', save_all=True, append_images=pal[1:], duration=ds, **({'loop': 0} if loop else {}))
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
