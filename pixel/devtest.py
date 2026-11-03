"""Phase 0 device tests (docs/alert-design-plan.md): numbered test animations for Matt to film on the Pixoo, so the
new alert design is built on measured numbers. Each frame shows the test and setting at the top, its number big,
a bar that grows frame by frame, and a white corner on frame 0, so a phone video gives exact timing.
Started from the console; the display pauses while one runs. Results go to the log and data/device_tests.jsonl."""
import io
import json
import logging
import os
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
    """This machine's address on the Pixoo's network (no packet is sent), for GIFs the Pixoo fetches from the
    console. CONSOLE_HOST overrides it (in a container without host networking it would be the container's)."""
    if os.environ.get('CONSOLE_HOST'):
        return os.environ['CONSOLE_HOST']
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((target, 80))
        return s.getsockname()[0]
    finally:
        s.close()


GIFS = {}  # name -> GIF bytes, served at /devtest.gif?name=... for the Pixoo to fetch
_plays = [0]


def make_gif(frames, durations, loop=True):
    """A GIF with an exact palette (our frames use few colours, so no dithering). loop=False writes no loop block:
    a GIF that should play once."""
    pal = [f.quantize(colors=256, method=Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE) for f in frames]
    buf = io.BytesIO()
    extra = {'loop': 0} if loop else {}
    pal[0].save(buf, 'GIF', save_all=True, append_images=pal[1:], duration=durations, **extra)
    return buf.getvalue()


def gif_bytes(name='E5'):
    """The GIF for /devtest.gif: E5's (frames 0-4 at 100 ms, frame 5 held 1 s, 6-9 at 100 ms) unless named."""
    if name in GIFS:
        return GIFS[name]
    return make_gif([numbered(i, 10, 'E5 GIF') for i in range(10)], [100] * 5 + [1000] + [100] * 4)


def play_url(out, port, name, frames, durations, loop=True):
    """Have the Pixoo fetch and play this GIF from the console. A fresh address every time, in case it caches."""
    GIFS[name] = make_gif(frames, durations, loop)
    _plays[0] += 1
    url = f'http://{lan_ip(out.pixoo.ip_address)}:{port}/devtest.gif?name={name}&n={_plays[0]}'
    t = time.monotonic()
    answer = _post(out, {'Command': 'Device/PlayTFGif', 'FileType': 2, 'FileName': url}, timeout=30)
    return {'bytes': len(GIFS[name]), 'frames': len(frames), 'request_s': round(time.monotonic() - t, 2),
            'answer': answer.get('error_code', answer)}


def back_to_stills(out):
    """What E5 ended with: start the picture ids over so the next still is shown."""
    _post(out, {'Command': 'Draw/ResetHttpGifId'})
    out.pixoo._Pixoo__counter = 0


def card(out, text, sub=''):
    """A title still, after resetting ids so it shows even if a GIF is playing."""
    back_to_stills(out)
    out._push(title(text, sub))
    time.sleep(1.5)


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
    back_to_stills(out)
    return res


def e8(out, port=8064):
    """Handing back after a URL GIF (10 frames of 100 ms, looping every 1 s):
    A1-A3 a plain still (no reset) at 0.5 s (first loop), 0.95 s (as it wraps) and 3.5 s (after loops);
    B a still after ResetHttpGifId; C a play-once GIF: does it stop on its last frame?;
    D another URL GIF (a one-frame STILL D) as the hand-back, then a normal still AFTER D."""
    loop = [numbered(i, 10, 'E8 LOOP') for i in range(10)]
    res = {}
    for part, wait in (('A1', 0.5), ('A2', 0.95), ('A3', 3.5)):
        card(out, part, f'STILL AT {wait} S')
        res[part] = play_url(out, port, 'E8' + part, loop, [100] * 10)
        time.sleep(wait)
        t = time.monotonic()
        out._push(title('STILL', part))  # no reset: does it take?
        res[part]['still_push_s'] = round(time.monotonic() - t, 2)
        time.sleep(2.5)
    card(out, 'B', 'RESET+STILL')
    res['B'] = play_url(out, port, 'E8B', loop, [100] * 10)
    time.sleep(1.6)
    _post(out, {'Command': 'Draw/ResetHttpGifId'})
    out.pixoo._Pixoo__counter = 0
    out._push(title('STILL', 'B'))
    time.sleep(2.5)
    card(out, 'C', 'PLAY ONCE')
    res['C'] = play_url(out, port, 'E8C', [numbered(i, 10, 'E8 ONCE') for i in range(10)], [100] * 10, loop=False)
    time.sleep(4)  # stops on 9, goes blank, or loops?
    card(out, 'D', 'GIF HANDBACK')
    res['D'] = play_url(out, port, 'E8D', loop, [100] * 10)
    time.sleep(1.6)
    res['D2'] = play_url(out, port, 'E8D2', [title('STILL', 'D')], [1000])
    time.sleep(2)
    out._push(title('AFTER', 'D'))  # a normal still after a URL GIF, no reset
    time.sleep(2.5)
    return res


def e9(out, port=8064):
    """Size limits: 60, 120 and 240 frames at 50 ms (3, 6 and 12 s). Watch for a loading screen, the start, and
    whether every number up to the last shows."""
    res = {}
    for n in (60, 120, 240):
        card(out, f'{n} FR', 'E9 SIZE')
        res[n] = play_url(out, port, f'E9_{n}', [numbered(i, n, f'E9 {n}FR') for i in range(n)], [50] * n)
        time.sleep(n * 0.05 + 1.5)
    return res


def e10(out, port=8064):
    """Timing: frames 0-9 at 40 ms, 10-19 at 60 ms, 20 held 3 s, 21-25 at 100 ms, once round and a bit."""
    card(out, 'E10', 'TIMING')
    frames = [numbered(i, 26, 'E10') for i in range(26)]
    res = play_url(out, port, 'E10', frames, [40] * 10 + [60] * 10 + [3000] + [100] * 5)
    time.sleep(6.5)
    return res


def e11(out, port=8064):
    """Back to normal after a URL GIF: four stills a second apart, an uploaded 8-frame animation at 200 ms, then a
    still. Everything should show as before."""
    card(out, 'E11', 'NORMAL AFTER')
    res = {'gif': play_url(out, port, 'E11', [numbered(i, 10, 'E11 GIF') for i in range(10)], [100] * 10)}
    time.sleep(2)
    back_to_stills(out)
    for i in range(4):
        out._push(numbered(i, 4, 'E11 STILL'))
        time.sleep(1)
    res['upload_s'] = _timed(lambda: out.upload(clip(8, 'E11 ANIM'), 200))
    time.sleep(1.5)  # partway into its first loop
    out._push(title('LAST', 'E11'))
    time.sleep(2.5)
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
    'E8': ('Handing back after a GIF', 'Film all of it: parts A1-A3, B, C, D, each starts with a title.', e8),
    'E9': ('GIF size limits', 'Film all three: 60, 120 and 240 frames. Watch for a loading screen.', e9),
    'E10': ('GIF frame timing', 'Film from the E10 title: fast frames, then frame 20 held 3 s.', e10),
    'E11': ('Back to normal after a GIF', 'Film from the E11 title: stills, an animation, then LAST.', e11),
}
URL_TESTS = {'E5', 'E8', 'E9', 'E10', 'E11'}  # these need the console's address for the Pixoo to fetch from

BATCHES = {'ALL': ['E1', 'E2', 'E3', 'E4', 'E5', 'E7'],  # batch 1, filmed 2026-11-02
           'ALL2': ['E8', 'E9', 'E10', 'E11']}  # batch 2: GIFs from a web address


def run_all(out, port=8064, batch='ALL'):
    """A batch of filmed tests back to back, one video, with an END card at the finish."""
    entries = [run(n, out, port) for n in BATCHES[batch]]
    back_to_stills(out)
    out._push(title('END', 'STOP FILMING'))
    time.sleep(3)
    return entries


def run(name, out, port=8064):
    """Run one test on the Pixoo (the caller pauses the display) and record the result."""
    label, _, fn = TESTS[name]
    started = time.time()
    try:
        result = fn(out, port) if name in URL_TESTS else fn(out)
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


# ---------- 5a: overnight GIF-mode test (docs/todo.md) ----------

class GifTest:
    """While on, every slide picture goes to the Pixoo as a one-frame GIF it fetches from the console (PlayTFGif),
    at the display's normal rate, so a night shows whether the Pixoo can stay in GIF mode for good (option (b)).
    Both sides are logged to data/gif_test.jsonl: each command, and each fetch the Pixoo makes. A picture never
    fetched while no later one was is a miss; one passed over because a newer one came first is a skip.
    Turns itself off after 5 misses or errors in 10 minutes, after 3 failed health checks in a row, and at 9 AM."""
    LIMIT, WINDOW, MISS_AFTER, OFF_AT = 5, 600, 3.0, 9

    def __init__(self):
        self.on, self.reason, self.out, self.log = False, '', None, None
        self.reset()

    def reset(self):
        self.started = self.ended = None
        self.n, self.pending, self.newest = 0, {}, 0
        self.sent = self.fetched = self.skips = self.errors = self.health_fails = 0
        self.misses, self.recent_bad, self.latencies, self.gaps = [], [], [], []
        self.last_fetch = self.health_at = None
        self.store = {}  # n -> GIF bytes (the last 200)

    def start(self, path):
        self.reset()
        self.on, self.reason, self.started = True, '', time.time()
        self.log = open(path, 'a')
        self._write({'event': 'start'})
        log.info('GIF-mode test on')

    def stop(self, reason):
        if not self.on:
            return
        self.on, self.reason, self.ended = False, reason, time.time()
        self._write({'event': 'stop', 'reason': reason, **self.summary()})
        self.log.close()
        log.info('GIF-mode test off (%s): %s', reason, json.dumps(self.summary()))
        if self.out:
            self.out.last_bytes = None  # back to normal pictures from the next push

    def _write(self, entry):
        self.log.write(json.dumps({'t': round(time.time(), 3), **entry}) + '\n')
        self.log.flush()

    def push(self, out, img, port):
        """Send one picture as a GIF; called by Output.show instead of a normal push."""
        self.out = out
        self.n += 1
        n = self.n
        self.store[n] = make_gif([img], [1000])
        self.store.pop(n - 200, None)
        url = f'http://{lan_ip(out.pixoo.ip_address)}:{port}/live.gif?n={n}'
        t = time.monotonic()
        try:
            answer = requests.post(f'http://{out.pixoo.ip_address}/post', timeout=5,
                                   json={'Command': 'Device/PlayTFGif', 'FileType': 2, 'FileName': url}).json()
            err = answer.get('error_code')
        except requests.RequestException as e:
            err = str(e)
        took = round(time.monotonic() - t, 3)
        self.sent += 1
        self.pending[n] = time.time()
        if err not in (0, None):
            self.errors += 1
            self.recent_bad.append(time.time())
        self._write({'event': 'sent', 'n': n, 'request_s': took, 'error': err if err else None})

    def fetched_gif(self, n):
        """The Pixoo fetching picture n (from the console's /live.gif route): returns the GIF."""
        now = time.time()
        sent = self.pending.pop(n, None)
        if sent is not None:
            self.fetched += 1
            self.latencies.append(now - sent)
            if self.last_fetch:
                self.gaps.append(now - self.last_fetch)
            self.last_fetch, self.newest = now, max(self.newest, n)
            for older in [k for k in self.pending if k < n]:  # passed over for this newer one
                del self.pending[older]
                self.skips += 1
            if self.on:
                self._write({'event': 'fetched', 'n': n, 'latency_s': round(now - sent, 3)})
        return self.store.get(n)

    def check(self, now_local):
        """Called every tick: count misses, run the health check, and turn off when it should."""
        if not self.on:
            return
        now = time.time()
        for n, sent in list(self.pending.items()):
            if now - sent > self.MISS_AFTER and self.newest < n:
                del self.pending[n]
                self.misses.append(n)
                self.recent_bad.append(now)
                self._write({'event': 'miss', 'n': n})
        if self.out and (self.health_at is None or now - self.health_at >= 60):
            self.health_at = now
            try:
                ok = requests.post(f'http://{self.out.pixoo.ip_address}/post', timeout=5,
                                   json={'Command': 'Channel/GetAllConf'}).json().get('error_code') == 0
            except (requests.RequestException, ValueError):
                ok = False
            self.health_fails = 0 if ok else self.health_fails + 1
            self._write({'event': 'health', 'ok': ok})
        self.recent_bad = [t for t in self.recent_bad if now - t < self.WINDOW]
        if len(self.recent_bad) >= self.LIMIT:
            self.stop(f'{len(self.recent_bad)} misses or errors in 10 minutes')
        elif self.health_fails >= 3:
            self.stop('the Pixoo failed 3 health checks in a row')
        elif now_local.hour == self.OFF_AT and now - self.started > 3600:
            self.stop('9 AM')

    def summary(self):
        lat = sorted(self.latencies)
        pct = lambda p: round(lat[min(len(lat) - 1, int(p * len(lat)))], 3) if lat else None  # noqa: E731
        return {'on': self.on, 'reason': self.reason, 'started': self.started and time.strftime('%H:%M', time.localtime(self.started)),
                'hours': round(((self.ended or time.time()) - self.started) / 3600, 2) if self.started else 0,
                'sent': self.sent, 'fetched': self.fetched, 'skipped': self.skips, 'misses': len(self.misses),
                'errors': self.errors, 'fetch_s_p50': pct(.5), 'fetch_s_p90': pct(.9), 'fetch_s_p99': pct(.99),
                'fetch_s_max': round(lat[-1], 3) if lat else None, 'longest_gap_s': round(max(self.gaps), 1) if self.gaps else None}


GIF_TEST = GifTest()
