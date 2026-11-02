"""Phase 0 device tests (docs/alert-design-plan.md): numbered test animations for Matt to film on the Pixoo, so the
new alert design is built on measured numbers. Each frame shows the test and setting at the top, its number big,
a bar that grows frame by frame, and a white corner on frame 0, so a phone video gives exact timing.
Started from the console; the display pauses while one runs. Results go to the log and data/device_tests.jsonl."""
import io
import json
import logging
import socket
import time

import requests
from PIL import Image, ImageDraw

from .font import draw_centered, text_width

log = logging.getLogger(__name__)
RESULTS = None  # set by the engine: data/device_tests.jsonl
COLORS = [(255, 210, 74), (47, 211, 176), (255, 122, 89), (90, 160, 255)]


def numbered(i, n, label, color=None):
    """Frame i of n: label on top, the number big in the middle, a bar along the bottom, a white corner on 0."""
    img = Image.new('RGB', (64, 64))
    d = ImageDraw.Draw(img)
    draw_centered(img, 3, label, (160, 160, 160))
    scale = 4 if text_width(str(i), 4) <= 60 else 3
    draw_centered(img, 14, str(i), color or COLORS[i % len(COLORS)], scale)
    d.rectangle([2, 52, 2 + round(59 * (i + 1) / n), 59], fill=(255, 255, 255) if i == 0 else (61, 190, 106))
    if i == 0:
        d.rectangle([0, 0, 9, 9], fill=(255, 255, 255))
    return img


def title(text, sub=''):
    """A still between test parts: what's coming next."""
    img = Image.new('RGB', (64, 64))
    draw_centered(img, 18, text, (255, 255, 255), 2)
    draw_centered(img, 38, sub, (160, 160, 160))
    return img


def clip(n, label):
    return [numbered(i, n, label) for i in range(n)]


def _timed(fn):
    t = time.monotonic()
    fn()
    return round(time.monotonic() - t, 2)


def _post(out, body, timeout=10):
    return requests.post(f'http://{out.pixoo.ip_address}/post', json=body, timeout=timeout).json()


def e1(out):
    """Real playback speed at each PicSpeed: 16 frames each, two loops or more."""
    res = {}
    for ps in (100, 150, 200, 300, 500):
        out._push(title(f'PS {ps}', 'E1 SPEED'))
        time.sleep(1.5)
        res[ps] = {'upload_s': _timed(lambda: out.upload(clip(16, f'E1 PS{ps}'), ps))}
        time.sleep(max(4.0, 16 * ps / 1000 * 2))  # two loops if it played at full PicSpeed; more if faster
    return res


def e2(out):
    """When playback starts against when the upload request returns: compare the loading screen in the video with
    the logged upload time."""
    out._push(title('E2', 'START'))
    time.sleep(1.5)
    res = {'upload_s': _timed(lambda: out.upload(clip(16, 'E2 PS500'), 500))}
    time.sleep(10)
    return res


def e3(out):
    """Does a still replace a playing clip at once? A STILL picture goes out 1.5 s after the upload returns; the
    video shows which frame number it cut in on."""
    out._push(title('E3', 'STILL CUT'))
    time.sleep(1.5)
    up = _timed(lambda: out.upload(clip(16, 'E3 PS300'), 300))
    time.sleep(1.5)
    push = _timed(lambda: out._push(title('STILL', '1.5 S IN')))
    time.sleep(3)
    return {'upload_s': up, 'still_push_s': push}


def e4(out):
    """When does the loading screen appear: at the first frame sent, or later? 30 frames make it long enough."""
    out._push(title('E4', 'LOADING'))
    time.sleep(1.5)
    res = {'upload_s': _timed(lambda: out.upload(clip(30, 'E4 30FR'), 300))}
    time.sleep(8)
    return res


def lan_ip(target):
    """This Mac's address on the Pixoo's network (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((target, 80))
        return s.getsockname()[0]
    finally:
        s.close()


def gif_bytes():
    """E5's GIF: frames 0-4 at 100 ms, frame 5 held 1 s, 6-9 at 100 ms, to see if per-frame timing survives."""
    frames = [numbered(i, 10, 'E5 GIF') for i in range(10)]
    buf = io.BytesIO()
    frames[0].save(buf, 'GIF', save_all=True, append_images=frames[1:], loop=0,
                   duration=[100] * 5 + [1000] + [100] * 4)
    return buf.getvalue()


def e5(out, port=8064):
    """Can the Pixoo play a GIF from a web address (served by the console), and does it skip the loading screen
    or keep per-frame timing?"""
    out._push(title('E5', 'GIF URL'))
    time.sleep(1.5)
    url = f'http://{lan_ip(out.pixoo.ip_address)}:{port}/devtest.gif'
    t = time.monotonic()
    answer = _post(out, {'Command': 'Device/PlayTFGif', 'FileType': 2, 'FileName': url}, timeout=20)
    res = {'url': url, 'answer': answer, 'request_s': round(time.monotonic() - t, 2)}
    time.sleep(10)
    _post(out, {'Command': 'Draw/ResetHttpGifId'})  # back to our pictures: start the ids over
    out.pixoo._Pixoo__counter = 0
    return res


def e6(out):
    """Upload time against frame count (no video needed)."""
    res = {}
    for n in (8, 16, 24, 32):
        res[n] = _timed(lambda: out.upload(clip(n, f'E6 {n}FR'), 300))
        time.sleep(1)
    return res


def e7(out):
    """Can stills keep up? 16 numbered stills at 4 a second, then at 6 a second; the video shows any skipped."""
    res = {}
    for rate in (4, 6):
        out._push(title(f'{rate} / S', 'E7 STILLS'))
        time.sleep(1.5)
        times = []
        for i in range(16):
            t = time.monotonic()
            out._push(numbered(i, 16, f'E7 {rate}/S'))
            times.append(round(time.monotonic() - t, 3))
            time.sleep(max(0, 1 / rate - times[-1]))
        res[rate] = {'push_s': times, 'slowest': max(times)}
    time.sleep(1)
    return res


TESTS = {
    'E1': ('Playback speed', 'Film the whole run (about 40 s). Five speeds, each starts with a PS title.', e1),
    'E2': ('When playback starts', 'Film from the E2 title until the numbers loop.', e2),
    'E3': ('Still cutting in', 'Film until the STILL picture; note the number it cut in on.', e3),
    'E4': ('Loading screen', 'Film from the E4 title: when does the loading screen appear and go?', e4),
    'E5': ('GIF from a web address', 'Film from the E5 title. Watch for a loading screen and the long frame 5.', e5),
    'E6': ('Upload time', 'No filming needed: it times uploads of 8 to 32 frames.', e6),
    'E7': ('Stills per second', 'Film both runs: are all 16 numbers seen, evenly?', e7),
}

FILMED = ['E1', 'E2', 'E3', 'E4', 'E5', 'E7']  # 'ALL' runs these back to back, for one video


def run_all(out, port=8064):
    """Every test that needs filming, one after another, with an END card at the finish."""
    entries = [run(n, out, port) for n in FILMED]
    out._push(title('END', 'STOP FILMING'))
    time.sleep(3)
    return entries


def run(name, out, port=8064):
    """Run one test on the Pixoo (the caller pauses the display) and record the result."""
    label, _, fn = TESTS[name]
    started = time.time()
    try:
        result = fn(out, port) if name == 'E5' else fn(out)
    except requests.RequestException as e:
        result = {'error': str(e)}
    entry = {'test': name, 'title': label, 'at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(started)),
             'result': result}
    log.info('device test %s: %s', name, json.dumps(result))
    if RESULTS:
        with open(RESULTS, 'a') as f:
            f.write(json.dumps(entry) + '\n')
    out.last_bytes = None  # the display picks up again from a clean slate
    return entry
