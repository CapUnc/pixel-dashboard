"""Settings, scheduler, and frame output (simulator, real Pixoo, console live view)."""
import io
import json
import logging
import re
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import requests

from .feeds import SAMPLE_GAMES
from .slides import LIVE, SLIDES, blank, place, stale_frame

log = logging.getLogger(__name__)
TZ = ZoneInfo('America/Chicago')
DATA = Path(__file__).resolve().parent.parent / 'data'

DEFAULTS = {
    'seconds_per_slide': 30, 'live_share': 90, 'brightness': 70, 'display_on': True,
    'quiet_off': '01:00', 'quiet_on': '08:00', 'severe_wakes': True, 'late_game_stays_on': True,
}
RANGES = {'seconds_per_slide': (30, 120), 'live_share': (50, 95), 'brightness': (0, 100)}
TIME_RE = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')


class Settings(dict):
    def __init__(self, path=DATA / 'settings.json'):
        self.path = path
        saved = json.loads(path.read_text()) if path.exists() else {}
        super().__init__({**DEFAULTS, **{k: v for k, v in saved.items() if k in DEFAULTS}})
        for k, (lo, hi) in RANGES.items():  # older saved values may be outside today's limits
            self[k] = max(lo, min(hi, self[k]))

    def update_from(self, changes):
        """Apply untrusted changes from the console: known keys, right types, in range."""
        clean = {}
        for k, v in changes.items():
            if k not in DEFAULTS or type(v) is not type(DEFAULTS[k]):
                raise ValueError(f'bad setting {k}')
            if k in RANGES:
                v = max(RANGES[k][0], min(RANGES[k][1], v))
            if k.startswith('quiet_') and isinstance(v, str) and not TIME_RE.match(v):
                raise ValueError(f'bad time {v}')
            clean[k] = v
        self.update(clean)
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(self, indent=2))


def in_quiet_hours(now, settings):
    off, on = settings['quiet_off'], settings['quiet_on']
    hm = now.strftime('%H:%M')
    return off <= hm < on if off <= on else hm >= off or hm < on


class Scheduler:
    def __init__(self, slides=SLIDES, live=LIVE):
        self.slides = slides
        self.names = [n for n in slides if n not in live]
        self.live = [n for n in slides if n in live]
        self.i, self.slot, self.since = 0, 0, time.monotonic()
        self.pinned, self.forced = False, None

    def skip(self):
        self.slot += 1
        self.i = (self.i + 1) % len(self.names)
        self.since = time.monotonic()

    def render(self, name, ctx):
        fn, feeds = self.slides[name]
        try:
            img = fn(ctx)
        except Exception:
            log.exception('slide %s failed', name)
            return None
        if img is None:
            return None
        img = place(img)
        if any(ctx.feeds[f].stale for f in feeds):
            stale_frame(img)  # the warning frame is the one thing allowed on the border
        return img

    def _live_turn(self, ctx):
        """While a game is live, k of every k+1 slots go to live slides (90% share -> 9 of 10)."""
        share = ctx.settings['live_share'] / 100
        k = round(share / (1 - share))
        if self.slot % (k + 1) == k:
            return None
        for j in range(len(self.live)):  # several live games take turns
            name = self.live[(self.slot + j) % len(self.live)]
            img = self.render(name, ctx)
            if img:
                return name, img
        return None

    def frame(self, ctx):
        """Returns (slide name, image), skipping slides that have nothing to show."""
        if self.forced:
            return self.forced, self.render(self.forced, ctx)
        if not self.pinned and time.monotonic() - self.since >= ctx.settings['seconds_per_slide']:
            self.skip()
        turn = self._live_turn(ctx)
        if turn:
            return turn
        for _ in self.names:
            img = self.render(self.names[self.i], ctx)
            if img:
                return self.names[self.i], img
            self.i = (self.i + 1) % len(self.names)
        return None, None


class _TimeoutRequests:
    """The pixoo library sets no timeout, so a device that drops off Wi-Fi would freeze the loop."""
    exceptions = requests.exceptions

    @staticmethod
    def post(*a, **k):
        return requests.post(*a, timeout=5, **k)

    @staticmethod
    def get(*a, **k):
        return requests.get(*a, timeout=5, **k)


class Output:
    """Simulator window when PIXOO_IP is unset; the real device when it is. Nothing else changes."""

    def __init__(self, ip=None):
        import pixoo.objects.pixoo as pixoo_module
        from pixoo import Pixoo, SimulatorConfiguration
        pixoo_module.requests = _TimeoutRequests
        self.simulated = not ip
        self.pixoo = Pixoo(ip or '127.0.0.1', simulated=self.simulated,
                           simulation_config=SimulatorConfiguration(6))
        self.last_bytes = self.last_push = None
        self.brightness = self.screen_on = None

    def show(self, img, screen_on, brightness):
        try:
            if screen_on != self.screen_on:
                self.pixoo.set_screen(screen_on)
                self.screen_on = screen_on
            if brightness != self.brightness:
                self.pixoo.set_brightness(brightness)
                self.brightness = brightness
            raw = img.tobytes()
            if self.simulated:  # push every tick so the Tk window stays responsive
                self._push(img if screen_on else blank())
            elif raw != self.last_bytes and time.monotonic() - (self.last_push or 0) >= 1:
                self._push(img)
                self.last_bytes, self.last_push = raw, time.monotonic()
        except requests.RequestException as e:
            log.warning('pixoo push failed: %s', e)
            self.screen_on = self.brightness = self.last_bytes = None  # resend everything on reconnect

    def _push(self, img):
        self.pixoo.draw_image(img)
        self.pixoo.push()


class Engine:
    def __init__(self, feeds, settings):
        self.feeds, self.settings = feeds, settings
        self.scheduler = Scheduler()
        self.time_offset = timedelta()  # test mode: pretend it's another time
        self.slide, self.frame, self.quiet = None, blank(), False
        self.lock = threading.Lock()
        self._png = None

    def now(self):
        return datetime.now(TZ) + self.time_offset

    def tick(self):
        with self.lock:
            now = self.now()
            ctx = SimpleNamespace(now=now, feeds=self.feeds, settings=self.settings)
            # ponytail: plain quiet window; severe-weather wake and late-game hold arrive with phases 2 and 5
            self.quiet = in_quiet_hours(now, self.settings) and not self.scheduler.forced
            if self.quiet:
                self.slide, img = None, blank()
            else:
                self.slide, img = self.scheduler.frame(ctx)
                img = img or blank()
            if img.tobytes() != self.frame.tobytes():
                self.frame, self._png = img, None
            return self.frame

    @property
    def screen_on(self):
        return self.settings['display_on'] and not self.quiet

    def png(self):
        if self._png is None:
            buf = io.BytesIO()
            self.frame.save(buf, 'PNG')
            self._png = buf.getvalue()
        return self._png

    def state(self):
        s = self.scheduler
        return {
            'slide': self.slide, 'pinned': s.pinned, 'forced': s.forced, 'quiet': self.quiet,
            'slides': list(s.slides), 'settings': dict(self.settings),
            'now': self.now().isoformat(timespec='seconds'),
            'time_offset': self.time_offset.total_seconds(),
            'samples': any(f.test_data is not None for f in self.feeds.values()),
            'feeds': [{'name': f.name, 'last_ok': f.last_ok, 'stale': f.stale, 'error': f.error}
                      for f in self.feeds.values()],
        }

    def action(self, body):
        do, s = body.get('do'), self.scheduler
        with self.lock:
            if do == 'pin':
                s.pinned = True
            elif do == 'unpin':
                s.pinned = False
            elif do == 'skip':
                s.forced = None
                s.skip()
            elif do == 'show' and body.get('slide') in s.slides:
                s.forced = body['slide']
            elif do == 'rotate':
                s.forced = None
            elif do == 'set_time':
                target = datetime.fromisoformat(body['time']).replace(tzinfo=TZ)
                self.time_offset = target - datetime.now(TZ)
            elif do == 'clear_time':
                self.time_offset = timedelta()
            elif do == 'sample_games':
                for name, game in SAMPLE_GAMES.items():
                    self.feeds[name].test_data = game
            elif do == 'clear_samples':
                for f in self.feeds.values():
                    f.test_data = None
            else:
                raise ValueError(f'unknown action {do}')
