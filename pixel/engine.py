"""Settings, scheduler, and frame output (simulator, real Pixoo, console live view)."""
import base64
import bisect
import io
import itertools
import json
import logging
import random
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import requests

from . import alerts, anim, emoji, extras, gif, fantasy, household, recorder, slides, spotify, timer
from .games import GAME_HOURS, LEAGUE_SHORT, SAMPLE_GAMES, SAMPLE_INFO, TEAMS, TIERS, GameFeed, info_refresh_due, league_teams, next_game
from .font import text_width
from .slides import DEFAULT_TIER, FINAL_HOURS, LIVE, MARGIN, SLIDES, W, blank, draw_scrolls, place, stale_frame

log = logging.getLogger(__name__)
TZ = ZoneInfo('America/Chicago')
DATA = Path(__file__).resolve().parent.parent / 'data'

DEFAULTS = {
    'seconds_per_slide': 30, 'live_share': 80, 'brightness': 70, 'display_on': True,
    'quiet_off': '01:00', 'quiet_on': '08:00', 'severe_wakes': True, 'late_game_stays_on': True,
    'big_beat': 25,  # percent over or under projection that counts as a big beat or miss (basketball)
    'photos': True, 'stocks': True, 'news': True, 'mn_history': True, 'spotify': True, 'agenda': False, 'christmas': True,  # features
    'fantasy': {'username': 'mjsather', 'leagues': [], 'nicknames': {}},  # changed only through actions
    'tiers': {},  # team key -> live, digest or off; changed only through actions
    'follows': [],  # teams added from the console (to do 41): {key, league, id, abbr, name, short, until, game}
    'my_stocks': [],  # tickers added from the console (to do 74): {symbol, name}; changed only through actions
}
RANGES = {'big_beat': (10, 100), 'seconds_per_slide': (30, 120), 'live_share': (50, 95), 'brightness': (0, 100)}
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
            if k not in DEFAULTS or k in ('fantasy', 'tiers', 'follows', 'my_stocks') or type(v) is not type(DEFAULTS[k]):
                raise ValueError(f'bad setting {k}')
            if k in RANGES:
                v = max(RANGES[k][0], min(RANGES[k][1], v))
            if k.startswith('quiet_') and isinstance(v, str) and not TIME_RE.match(v):
                raise ValueError(f'bad time {v}')
            clean[k] = v
        self.update(clean)
        self._save()

    def save_fantasy(self, fantasy_settings):
        self['fantasy'] = fantasy_settings
        self._save()

    def _save(self):
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(self, indent=2))


def follow_expired(f, games, now):
    """A "this week only" team is done once its game's final has been up as long as a Minnesota team's
    (FINAL_HOURS after it ended). Until the game is seen over, the end time worked out when it was added counts.
    games: every game feed's current data. now: seconds since 1970."""
    if not f.get('until'):
        return False  # the whole season
    game = next((g for g in games if g and g.get('id') == f.get('game')), None)
    if game and game.get('state') == 'in':
        return False  # running long
    if game and game.get('over') and game.get('ended_at'):
        return now > game['ended_at'] + FINAL_HOURS * 3600
    return now > f['until']


def in_quiet_hours(now, settings):
    off, on = settings['quiet_off'], settings['quiet_on']
    hm = now.strftime('%H:%M')
    return off <= hm < on if off <= on else hm >= off or hm < on


PHOTO_GAP = (3, 6)  # a photo after every 3 to 6 other slides
SPREAD = re.compile(r'message\d*$|clock(_\w+)?$')  # messages and clock faces, spaced through the pass
COOLDOWN = 4  # a slide (or group) shown in the last 4 waits for the end of the next shuffled pass


def together(name):
    """Slides that read as one go out back to back: stocks day and month, weather and forecast, a fantasy league's
    matchup, standings and recap, fantasy basketball's two."""
    if name in ('weather', 'forecast'):
        return 'weather'
    m = re.fullmatch(r'(stocks|hoops)(?:_month|_vs)?\d?|(?:fantasy|standings|recap)(\d)', name)
    return (m.group(1) or 'fantasy' + m.group(2)) if m else name


def live_label(key):
    """A live game's name for the console: Vikings, NFL final, Fantasy league 1."""
    return slides.DEFAULT_NAME.get(key) or {'hoops': 'Fantasy basketball', 'severe': 'Severe weather',
                                            'radar': 'Radar'}.get(key) or \
        re.sub(r'^fantasy(\d)_live$', lambda m: f'Fantasy league {int(m[1]) + 1}',
               re.sub(r'^champ_(\w+)$', lambda m: m[1].upper() + ' final', key))


class Scheduler:
    def __init__(self, slides=SLIDES, live=LIVE):
        self.slides = slides
        self.units = {}  # the rotation is shuffled each pass, groups kept together (see together())
        for n in slides:
            if n not in live and n != 'photo':
                self.units.setdefault(together(n), []).append(n)
        self.recent = []  # groups shown lately, newest last
        self.names = self._shuffled()
        self.live = [n for n in slides if n in live]
        games = {}
        for n in self.live:  # one game's slides (scoreboard, pitch tracker, line score, stats, final) share its turn
            key = 'hoops' if n.startswith('hoops') else re.sub(r'_(final_live|pitches|linescore|break)$', '', n)
            games.setdefault(key, []).append(n)  # fantasy basketball's live slides share one turn too
        self.live_games, self.live_keys = list(games.values()), list(games)
        self.live_had = {}  # live game -> whether it had a slide on its last turn (for the console's current mix)
        self.has = {}  # slide -> (had something when last drawn, when): for working out what's next
        self.soon, self.soon_until, self.soon_slot, self.soon_name = None, 0.0, None, None  # a console change to show
        self.live_g, self.live_in, self.live_slot, self.live_name = -1, {}, None, None
        self.breaks_seen = set()  # (break slide, break start): each break's summary gets one slot, then the rotation
        self.i, self.slot, self.cycle, self.since = 0, 0, 0, time.monotonic()
        self.pinned, self.forced = False, None
        self.photo_in, self.photo_turn = random.randint(*PHOTO_GAP), False

    def skip(self):
        """Next slot. Photos aren't a slot in the list: one drops in every few slides, at random spacing."""
        self.slot += 1
        self.since = time.monotonic()
        if not self.photo_turn and 'photo' in self.slides:
            self.photo_in -= 1
            if self.photo_in <= 0:
                self.photo_in, self.photo_turn = random.randint(*PHOTO_GAP), True
                return
        self.photo_turn = False
        self._advance()

    def _shuffled(self):
        """A fresh random order; whatever was on in the last COOLDOWN goes last, the most recent at the very end."""
        cool = list(dict.fromkeys(reversed(self.recent[-COOLDOWN:])))[::-1]
        rest = [k for k in self.units if k not in cool]
        random.shuffle(rest)
        spread = [k for k in rest if SPREAD.match(k)]  # several messages: spaced out through the pass, not in a run
        rest = [k for k in rest if k not in spread]
        step = len(rest) / max(1, len(spread))
        for j in reversed(range(len(spread))):
            rest.insert(min(len(rest), int(j * step + random.random() * max(0, step - 1))), spread[j])  # -1: never the next one's spot
        return [n for k in rest + cool for n in self.units[k]]

    def _advance(self):
        self.i = (self.i + 1) % len(self.names)
        if self.i == 0:  # a full pass through the rotation (digests show every other one)
            self.cycle += 1
            self.names = self._shuffled()

    def _shown(self, name):
        if not self.recent or self.recent[-1] != together(name):
            self.recent = self.recent[-COOLDOWN:] + [together(name)]

    def render(self, name, ctx):
        fn, feeds = self.slides[name]
        try:
            img = fn(ctx)
        except Exception:
            log.exception('slide %s failed', name)
            return None
        self.has[name] = (img is not None, time.monotonic())
        if img is None:
            return None
        bottom = MARGIN * 2 + img.height - 1  # stale frame wraps the slide's own area
        img = place(img)
        if any(ctx.feeds[f].stale for f in feeds):
            stale_frame(img, bottom)  # the warning frame is the one thing allowed on the border
        return img

    def _live_turn(self, ctx):
        """While a game is live, k of every k+1 slots go to live slides (80% share -> 4 of 5)."""
        share = ctx.settings['live_share'] / 100
        k = round(share / (1 - share))
        if self.slot % (k + 1) == k:
            return None
        if self.live_slot == self.slot and self.live_name:  # keep this slot's pick while it has something
            img = self.render(self.live_name, ctx)
            if img:
                return self.live_name, img
            self.since = time.monotonic()  # it went away mid-slot (the game into a break): a full slot for what's next
        self.live_slot, self.live_name = self.slot, None
        n = len(self.live_games)
        for j in range(1, n + 1):  # live games take equal turns: the next one after the last shown
            g = (self.live_g + j) % n
            names = self.live_games[g]
            start = self.live_in.get(g, -1) + 1
            for m in range(len(names)):  # within a game, its slides take turns
                i = (start + m) % len(names)
                seen = self._break_key(names[i], ctx)
                if seen in self.breaks_seen:
                    continue  # shown once this break: the break is the rotation's time
                img = self.render(names[i], ctx)
                if img:
                    self.live_g, self.live_in[g], self.live_name = g, i, names[i]
                    self.live_had[g] = True
                    if seen:
                        self.breaks_seen.add(seen)
                    return names[i], img
            self.live_had[g] = False
        return None

    def _has(self, name, ctx, unknown=True):
        """Whether a slide would show now: from when it was last drawn, or drawn now (on a copy of the context) if
        that was more than a minute ago. Off-season finals and the like then never show up in the look ahead."""
        seen = self.has.get(name)
        if ctx is not None and (seen is None or time.monotonic() - seen[1] > 60):
            self.render(name, SimpleNamespace(**{**vars(ctx), 'scrolls': [], 'intro': None}))
            seen = self.has.get(name)
        return seen[0] if seen else unknown

    def mix(self, settings, n=6, ctx=None):
        """What the rotation is doing, for the console (to do 42): each live game's share of the slots and the next
        n picks, worked out on copies so nothing is used up. A slide counts as having something if it did when last
        drawn (or was never tried). ponytail: after a photo the next gap is taken as 4, and the order after a full
        pass as the same again (both are random); good enough for a look ahead."""
        share = settings['live_share'] / 100
        k = round(share / (1 - share))
        active = [g for g in range(len(self.live_games)) if self.live_had.get(g)]
        live = 100 * k / (k + 1) if active else 0
        seen = {b for b, _ in self.breaks_seen}
        slot, i, photo_in, photo_turn = self.slot, self.i, self.photo_in, self.photo_turn
        live_g, live_in, names, out = self.live_g, dict(self.live_in), self.names, []
        while names and len(out) < n:
            slot += 1  # as skip()
            if not photo_turn and 'photo' in self.slides and (photo_in := photo_in - 1) <= 0:
                photo_in, photo_turn = sum(PHOTO_GAP) // 2, True
            else:
                photo_turn, i = False, (i + 1) % len(names)
            if active and slot % (k + 1) != k:  # as _live_turn()
                g = next(g for j in range(1, len(self.live_games) + 1)
                         if (g := (live_g + j) % len(self.live_games)) in active)
                game = self.live_games[g]
                start = live_in.get(g, -1) + 1
                m = next((m for m in range(len(game)) if self._has(game[(start + m) % len(game)], ctx, False)
                          and game[(start + m) % len(game)] not in seen), 0)
                live_g, live_in[g] = g, (start + m) % len(game)
                out.append({'name': game[live_in[g]], 'game': self.live_keys[g]})
                continue
            if photo_turn:
                if self._has('photo', ctx):
                    out.append({'name': 'photo', 'game': None})
                    continue
                photo_turn, i = False, (i + 1) % len(names)
            for _ in names:
                if self._has(names[i], ctx):
                    break
                i = (i + 1) % len(names)
            out.append({'name': names[i], 'game': None})
        return {'games': [{'key': self.live_keys[g], 'label': live_label(self.live_keys[g]), 'share': live / len(active)}
                          for g in active],
                'rotation': 100 - live, 'next': out,
                'seconds': settings['seconds_per_slide'], 'photo_gap': PHOTO_GAP,
                'pinned': self.pinned, 'forced': self.forced}

    def _break_key(self, name, ctx):
        if not name.endswith('_break'):
            return None
        feed = ctx.feeds.get(self.slides[name][1][0]) if self.slides[name][1] else None
        return name, ((feed.data or {}).get('break_since') if feed else None)

    def show_soon(self, name, wait=20):
        """A console change (a feature switched on, a calendar, a message added): its slide goes up at once for a
        full slot, so you see it took. Tried for `wait` seconds while its data loads; skipped if it has nothing."""
        if name in self.slides:
            self.soon, self.soon_until = name, time.monotonic() + wait

    def frame(self, ctx):
        """Returns (slide name, image), skipping slides that have nothing to show."""
        if self.forced:
            ctx.elapsed = time.monotonic() - self.since
            return self.forced, self.render(self.forced, ctx)
        if self.soon:
            if time.monotonic() > self.soon_until:
                self.soon = None
            elif self.render(self.soon, ctx):  # its own slot, starting now, ahead of live turns and the rotation
                self.slot, self.since = self.slot + 1, time.monotonic()
                self.soon_slot, self.soon_name, self.soon = self.slot, self.soon, None
        if not self.pinned and time.monotonic() - self.since >= ctx.settings['seconds_per_slide']:
            self.skip()
        ctx.elapsed = time.monotonic() - self.since  # long lists page through their slide time; text scrolls
        ctx.cycle, ctx.slot = self.cycle, self.slot
        if self.soon_slot == self.slot:
            img = self.render(self.soon_name, ctx)
            if img:
                self._shown(self.soon_name)
                return self.soon_name, img
        turn = self._live_turn(ctx)
        if turn:
            return turn
        if self.photo_turn:
            img = self.render('photo', ctx)
            if img:
                return 'photo', img
            self.photo_turn = False  # no photos (or switched off): carry on with the next slide
            self._advance()
        for _ in self.names:
            img = self.render(self.names[self.i], ctx)
            if img:
                self._shown(self.names[self.i])
                return self.names[self.i], img
            self._advance()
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


START_DELAY = 0.2  # seconds the Pixoo takes to fetch and start an alert GIF (measured 0.1-0.4)
MOTION_EVERY = 5  # seconds between scrolling GIFs when only the picture under the text changes


def restart_process():
    """Start the service over in place, same command and settings: what a manual reset does. Under launchd the
    process keeps its id, so launchd just sees it carry on."""
    log.warning('restarting the display service')
    logging.shutdown()
    os.chdir(DATA.parent)
    os.execv(sys.executable, [sys.executable, '-m', 'pixel'])


PROBE = """import json, sys, urllib.request
r = urllib.request.urlopen(urllib.request.Request(f'http://{sys.argv[1]}/post', method='POST',
                                                  data=b'{"Command": "Draw/GetHttpGifId"}'), timeout=5)
sys.exit(0 if json.load(r).get('error_code') == 0 else 1)"""
HEAL_AFTER = 120  # seconds of failed pushes before checking whether it's the Pixoo or just this process
RESTART_AFTER = 600  # down this long, restart anyway (cheap, and a probe from a cut-off process can be cut off too)


def pixoo_answers(ip):
    """Asks the Pixoo from a brand-new process. macOS sometimes cuts a long-running process off from the local
    network ('No route to host') while everything else still reaches the Pixoo; only a restart fixes that."""
    try:
        return subprocess.run([sys.executable, '-I', '-c', PROBE, ip], capture_output=True, timeout=15).returncode == 0
    except subprocess.SubprocessError:
        return False


class Output:
    """Simulator window when PIXOO_IP is unset; the real device when it is. Nothing else changes."""

    def __init__(self, ip=None):
        import pixoo.objects.pixoo as pixoo_module
        from pixoo import Pixoo, SimulatorConfiguration
        pixoo_module.requests = _TimeoutRequests
        self.simulated = not ip
        while True:  # the library asks the Pixoo for its picture id on the way in, so it has to be there
            try:
                self.pixoo = Pixoo(ip or '127.0.0.1', simulated=self.simulated,
                                   simulation_config=SimulatorConfiguration(6))
                break
            except requests.RequestException as e:
                log.warning('pixoo not answering at start-up, trying again in 30 s: %s', e)
                time.sleep(30)
        self.last_bytes = self.last_push = None
        self.brightness = self.screen_on = None
        self.retry_at = 0.0
        self.down_since, self.error = None, ''  # when pushes started failing, and why (for the console)
        self.probed_at = self.synced_at = 0.0
        self.port = 8064  # the console's, for GIFs the Pixoo fetches; set by main
        self.still_until = 0.0  # until then pictures go as plain stills (after the Pixoo refused a GIF)
        self.motion_key, self.motion_at = None, 0.0  # the scrolling GIF last sent, and when
        self.intro_key, self.intro_until = None, 0.0  # the slide intro last played, and when it ends

    def show(self, view, screen_on, brightness, motion=None, intro=None):
        """view: the whole frame, scrolling text drawn in. The Pixoo's own text is no use here: its
        smallest font is about twice the height of ours, so moving text goes out as frames like everything else.
        motion: (slide, regions, seconds in) while text scrolls; then the scrolling goes as one looping GIF, a
        frame per pixel, sent again only when it changes (to do 13). Without it (or in stills mode) the picture
        goes up to 4 times a second. intro: (key, frames, ms a frame) a slide plays once when its key is new (a
        clock face's motion); the still goes up as it ends, as after an alert."""
        if not self.simulated and time.monotonic() < self.retry_at:
            return  # the Pixoo was unreachable (unplugged, off Wi-Fi): wait before trying again
        try:
            if screen_on != self.screen_on:
                self.pixoo.set_screen(screen_on)
                self.screen_on = screen_on
            if brightness != self.brightness:
                self.pixoo.set_brightness(brightness)
                self.brightness = brightness
            raw = view.tobytes()
            if self.simulated:  # push every tick so the Tk window stays responsive
                self._push(view if screen_on else blank())
            elif intro and intro[0] != self.intro_key and time.monotonic() >= self.still_until:
                if time.monotonic() - (self.last_push or 0) >= 0.25:  # not over an alert
                    self._push_intro(*intro)
            elif time.monotonic() < self.intro_until or (intro and intro[3:] and intro[0] == self.intro_key):
                pass  # the intro is playing: its last frame is the still. A looping one stays up while its slide does
            elif motion and time.monotonic() >= self.still_until:
                if time.monotonic() - (self.last_push or 0) >= 0.25:  # not over an alert
                    self._push_motion(*motion)
            elif raw != self.last_bytes and time.monotonic() - (self.last_push or 0) >= 0.25:
                self.motion_key = None
                if time.monotonic() >= self.still_until and self._push_gif(view):
                    pass  # every picture as a GIF the Pixoo fetches: it never leaves GIF mode, so no HOT flash
                else:
                    self._sync_id()
                    self._push(view)
                self.last_bytes, self.last_push = raw, time.monotonic()
            if self.down_since:
                log.info('pixoo back after %.0f s', time.time() - self.down_since)
                self.down_since, self.error = None, ''
        except requests.RequestException as e:
            log.warning('pixoo push failed, trying again in 30 s: %s', e)
            self.screen_on = self.brightness = self.last_bytes = None  # resend all on reconnect
            self.motion_key = None
            self.synced_at = 0.0  # and check the picture id first
            self.retry_at = time.monotonic() + 30
            why = re.search(r'\[Errno \d+\] ([^"\')]+)|(timed out)|(reset by peer)', str(e))
            self.down_since, self.error = self.down_since or time.time(), next(filter(None, why.groups())) if why else type(e).__name__
            self._heal()

    def _heal(self):
        """Failing for a while: if a fresh process can reach the Pixoo, this one is cut off, so restart."""
        if time.time() - self.down_since < HEAL_AFTER or time.monotonic() - self.probed_at < HEAL_AFTER:
            return
        self.probed_at = time.monotonic()
        if pixoo_answers(self.pixoo.ip_address):
            log.warning('pixoo answers a fresh process but not this one (%s)', self.error)
            restart_process()
        if time.time() - self.down_since >= RESTART_AFTER:
            log.warning('pixoo not answering for %.0f min (%s)', (time.time() - self.down_since) / 60, self.error)
            restart_process()
        log.info('pixoo not answering a fresh process either: off or off the network, still trying')

    def _sync_id(self):
        """Once a minute, line our picture id up with the Pixoo's. It only shows a picture whose id is newer than
        the last, so if its id ever gets ahead of ours it ignores every picture and the board looks frozen."""
        if time.monotonic() - self.synced_at < 60:
            return
        self.synced_at = time.monotonic()
        theirs = requests.post(f'http://{self.pixoo.ip_address}/post', json={'Command': 'Draw/GetHttpGifId'},
                               timeout=5).json().get('PicId')
        ours = self.pixoo._Pixoo__counter
        if isinstance(theirs, int) and theirs not in (ours, ours + 1):  # it reports the next id: one ahead is in step
            log.info('pixoo picture id was %s, ours %s: lined up', theirs, ours)
            self.pixoo._Pixoo__counter = theirs

    def upload(self, frames, pic_speed):
        """Send frames to the Pixoo as one animation, PicSpeed as given; returns its picture id.
        The Pixoo only replaces what it shows with a picture whose id is newer, so the animation takes the next id
        from the pixoo library's own counter and leaves the counter there. (It used to reset and use id 1: every
        picture after an alert then flashed for an instant and the animation kept looping.)
        All frames go in one request: about 0.14 s a frame against 0.23 s one request each (measured), so the
        Pixoo's loading screen is up for less time."""
        url = f'http://{self.pixoo.ip_address}/post'
        pid = self.pixoo._Pixoo__counter + 1
        if pid >= 32:  # the library resets at 32 too
            requests.post(url, json={'Command': 'Draw/ResetHttpGifId'}, timeout=5)
            pid = 1
        self.pixoo._Pixoo__counter = pid
        requests.post(url, timeout=30, json={'Command': 'Draw/CommandList', 'CommandList': [
            {'Command': 'Draw/SendHttpGif', 'PicNum': len(frames), 'PicWidth': 64, 'PicOffset': i, 'PicID': pid,
             'PicSpeed': pic_speed, 'PicData': base64.b64encode(f.convert('RGB').tobytes()).decode()}
            for i, f in enumerate(frames)]})
        return pid

    def play(self, frames, durations, hand_back, label=''):
        """An alert: one GIF the Pixoo fetches from the console and plays itself, with no loading screen and each
        frame's own timing (docs/device-notes.md). Returns when it started (monotonic), or None in the simulator or
        when the Pixoo refused it; then its last frame, the card, goes out as a still so you still see who scored.
        The engine hands back at start + hand_back by sending the slide, which always takes over a fetched GIF."""
        if self.simulated or not frames:
            return None
        try:
            started = time.monotonic()
            data = gif.make(frames, durations)
            n = gif.play(self.pixoo.ip_address, self.port, data)
            start = time.monotonic() + START_DELAY
            self.last_bytes, self.last_push = None, start + hand_back / 1000 - 0.25  # nothing on top meanwhile
            self.intro_key = None  # a looping slide under the alert starts its loop again afterwards
            log.info('alert %s: GIF %d, %d frames, %d bytes, sent in %.2f s, hand back in %.1f s',
                     label or '?', n, len(frames), len(data), time.monotonic() - started, hand_back / 1000)
            return start
        except requests.RequestException as e:
            log.warning('pixoo alert GIF failed, showing its card instead: %s', e)
            try:
                self._push(frames[-1])
            except requests.RequestException:
                pass
            return None

    def cut(self):
        """An alert was cut off: the next picture goes up at once instead of waiting for its hand-back."""
        self.last_bytes = self.last_push = self.intro_key = None

    def _push_gif(self, img):
        """A picture as a one-frame GIF the Pixoo fetches (to do 11). The Pixoo then never leaves GIF mode, so its HOT
        flash only ever shows once, at start-up. Measured overnight: 3,215 of 3,216 fetched, typically in 0.06 s.
        If it refuses one, pictures go as plain stills for 10 minutes (False); a dropped connection is raised, as
        for any push."""
        try:
            gif.play(self.pixoo.ip_address, self.port, gif.make([img], [1000]))
            return True
        except gif.Refused as e:
            log.warning('pixoo refused a GIF, sending plain pictures for 10 minutes: %s', e)
            self.still_until = time.monotonic() + 600
            return False

    def _push_motion(self, base, regions, t):
        """Scrolling text as one looping GIF. Sent again when the text changes, or at most every 5 s when only
        the picture under it does (a song's progress bar), so the scroll isn't restarted every second."""
        key = (base.tobytes(), repr(regions))
        if key == self.motion_key or (self.motion_key and key[1] == self.motion_key[1]
                                      and time.monotonic() - self.motion_at < MOTION_EVERY):
            return
        frames, durations = slides.scroll_loop(base, regions, t)
        try:
            gif.play(self.pixoo.ip_address, self.port, gif.make(frames, durations))
        except gif.Refused as e:
            log.warning('pixoo refused a GIF, sending plain pictures for 10 minutes: %s', e)
            self.still_until = time.monotonic() + 600
            return
        self.motion_key, self.motion_at = key, time.monotonic()
        self.last_bytes, self.last_push = None, time.monotonic()

    def _push_intro(self, key, frames, ms, loop=False):
        """A slide's intro as a GIF played once: its last frame held a second past the end (the Pixoo loops every
        GIF), then the still goes up, which takes over a fetched GIF."""
        started = time.monotonic()
        try:
            # a looping intro (to do 54) is the bare frames: the Pixoo loops every GIF by itself
            data = gif.make(frames, [ms] * len(frames)) if loop else gif.make(frames + frames[-1:], [ms] * len(frames) + [1000])
            n = gif.play(self.pixoo.ip_address, self.port, data)
            log.info('intro %s: GIF %d, %d frames, %d bytes, sent in %.2f s', key[0], n, len(frames), len(data),
                     time.monotonic() - started)
        except gif.Refused as e:
            log.warning('pixoo refused a GIF, sending plain pictures for 10 minutes: %s', e)
            self.still_until = time.monotonic() + 600
            return
        self.intro_key, self.intro_until = key, 0.0 if loop else time.monotonic() + START_DELAY + ms * len(frames) / 1000
        self.motion_key, self.last_bytes, self.last_push = None, None, time.monotonic()

    def _push(self, img):
        self.pixoo.draw_image(img)
        self.pixoo.push()



class Engine:
    def __init__(self, feeds, settings, store=None):
        self.feeds, self.settings = feeds, settings
        self.store = store if store is not None else household.Store()
        self.muted = set()  # severe weather alerts muted from the console, until they end
        self.severe_shown = {}  # alert id -> when its overlay last played
        self.scheduler = Scheduler()
        self.time_offset = timedelta()  # test mode: pretend it's another time
        self.slide, self.view, self.quiet = None, blank(), False
        self.lock = threading.Lock()
        self._png = None
        self._replay = None  # (feed name, recording) while test mode replays a game
        self.queue, self.overlay, self.animation = [], None, None  # alerts waiting, playing, new for the device
        self.motion = None  # (slide, scrolling regions, seconds in) while text scrolls: the Pixoo plays it as a GIF
        self.intro = None  # (key, frames, ms a frame) a slide plays once when it comes up (a clock face's motion)
        self.fantasy_sides = {}  # league id -> ('ahead' or 'behind', win chance) when last clear of 50%
        self.snooze_until = None
        self.preview_days = None  # a Christmas day picked in the console's preview, while that slide is forced
        self._info_done = set()  # (game id, seconds after the final) marks when a team's info was refreshed
        self.timer = None  # the console's timer (to do 92), in memory only: {'end', 'total', 'stay'}
        self.cut = False  # an alert was cut off (by the timer): the main loop lets the next picture straight on
    def now(self):
        return datetime.now(TZ) + self.time_offset

    def tick(self):
        with self.lock:
            now = self.now()
            s = self.scheduler
            if self.preview_days is not None and time.monotonic() - s.since >= self.settings['seconds_per_slide']:
                self.preview_days = None  # the Christmas preview's one turn is over: back to the rotation
                if s.forced == 'christmas':
                    s.forced = None
            ctx = SimpleNamespace(now=now, feeds=self.feeds, settings=self.settings, scrolls=[], elapsed=0.0,
                                  household=self.store, muted=self.muted, intro=None, timer=self.timer,
                                  preview_days=self.preview_days if self.scheduler.forced == 'christmas' else None)
            self.last_ctx = ctx
            if not timer.phase(self.timer, now):
                self.timer = ctx.timer = None  # over: the console's form is back
            self.quiet = in_quiet_hours(now, self.settings) and not self.scheduler.forced and not self.stay_on()
            nye = slides.new_years_eve(ctx) if not self.scheduler.forced else None
            if self.quiet:
                self.slide, img = None, blank()
            elif timer.takes_screen(self.timer, now):  # staying on screen, or its last 30 seconds and ALL DONE!
                self.slide, img = 'timer', place(slides.timer_slide(ctx))
            elif nye:  # New Year's Eve takes the whole screen from 11:50 PM
                self.slide, img = 'nye', place(nye)
            else:
                self.slide, img = self.scheduler.frame(ctx)
                img = img or blank()
            self.take_alerts()
            self.expire_follows()
            self.refresh_info_after_finals()
            self.fantasy_flips()
            self.severe_overlay()
            if self.overlay and timer.phase(self.timer, now) in ('takeover', 'done'):
                self.overlay, self.cut = None, True  # the timer wins over an alert (a win screen runs a minute)
            img = self.play_alert(img)
            scrolls = [] if self.quiet else [dict(r, x=r['x'] + MARGIN, y=r['y'] + MARGIN) for r in ctx.scrolls]
            view = img.copy()
            draw_scrolls(view, scrolls, ctx.elapsed)
            self.motion = (img, scrolls, ctx.elapsed) if scrolls and not self.overlay else None
            intro = ctx.intro if not self.overlay and not self.quiet else None
            self.intro = (intro[0], [place(f) for f in intro[1]], *intro[2:]) if intro else None
            if view.tobytes() != self.view.tobytes():
                self.view, self._png = view, None
            return self.view

    FEATURE_SLIDES = {'agenda': 'agenda', 'photos': 'photo', 'stocks': 'stocks', 'news': 'news', 'spotify': 'spotify',
                      'mn_history': 'mn_history', 'christmas': 'christmas'}

    def settings_changed(self, changes):
        """A feature switched on in the console goes up on the board at once, so you see it took (the rest of the
        settings are read live every tick)."""
        for k, v in changes.items():
            if v is True and k in self.FEATURE_SLIDES:
                self.scheduler.show_soon(self.FEATURE_SLIDES[k])

    def refresh_info_after_finals(self):
        """A team's record and last result change when its game ends, so fetch its schedule again then (to do 55)."""
        for key, feed in self.feeds.items():
            if isinstance(feed, GameFeed) and f'info_{key}' in self.feeds and info_refresh_due(feed.data, self._info_done, time.time()):
                log.info('%s is final: refreshing its record', key)
                self.feeds[f'info_{key}'].refresh()

    def expire_follows(self):
        """Once a minute: unfollow a "this week only" team whose game is done, and restart to drop its feeds."""
        if time.monotonic() - getattr(self, '_follows_checked', -60) < 60:
            return
        self._follows_checked = time.monotonic()
        games = [f.data for f in self.feeds.values() if isinstance(f, GameFeed)]
        done = [f for f in self.settings['follows'] if follow_expired(f, games, time.time())]
        if done:
            log.info('this week only, done: %s', ', '.join(f['name'] for f in done))
            self.unfollow({f['key'] for f in done})

    def unfollow(self, keys):
        self.settings['follows'] = [f for f in self.settings['follows'] if f['key'] not in keys]
        self.settings['tiers'] = {k: v for k, v in self.settings['tiers'].items() if k not in keys}
        self.settings._save()
        threading.Timer(0.5, restart_process).start()  # feeds and slides are set up at start-up

    def severe_active(self):
        return [a for a in self.feeds['nws_alerts'].data or [] if household.is_major(a) and a['id'] not in self.muted] \
            if 'nws_alerts' in self.feeds else []

    def stay_on(self):
        """Quiet hours give way to a running timer, severe weather, and a live-tier team's game still going."""
        if self.timer or self.settings['severe_wakes'] and self.severe_active():
            return True
        return self.settings['late_game_stays_on'] and any(
            (self.feeds[t.key].data or {}).get('state') == 'in' and self.settings['tiers'].get(t.key, t.tier) == 'live'
            for t in TEAMS)

    def severe_overlay(self):
        """Severe weather is priority 1: a flashing banner over the dimmed slide when an alert starts, and again
        every 5 minutes until it ends or is muted."""
        now = time.time()
        self.muted &= {a['id'] for a in self.feeds['nws_alerts'].data or []} if 'nws_alerts' in self.feeds else set()
        for a in self.severe_active():
            if now - self.severe_shown.get(a['id'], 0) >= 300 and not any(q[2]['kind'] == 'severe' for q in self.queue):
                self.severe_shown[a['id']] = now
                self.queue.insert(0, (1, now, {'kind': 'severe', 'label': 'WEATHER', 'sub': a['event'].upper(),
                                               'details': a['details'], 'test': True}))  # ignores snooze

    # ---------- Alerts ----------

    def fantasy_tag(self, a):
        """'mine' when the play involves Matt's fantasy starter, 'opp' for his opponent's, else None.
        Red zone trips count when the team with the ball has one of their starters (named on the alert)."""
        if a['sport'] != 'football':
            return None
        data = self.feeds['fantasy'].data or {}
        text = (a.get('player', '') + ' ' + a.get('text', '')).upper()
        for whose, k in (('mine', 0), ('opp', 1)):
            for lg in data.get('leagues', []):
                for p in (lg['mine'][k]['starters'] if lg.get('mine') else []):
                    if a['kind'] == 'red_zone':
                        if p.get('team') == a['team']['abbr']:
                            a['player'] = p['name']
                            return whose
                    elif p['name'] and p['name'] in text:
                        if a.get('play') == 'Pass Reception' and p['name'] != a.get('player'):  # his QB threw it
                            a['sub'] = f"{a.get('yards', '')} YD PASS"
                        a['player'] = p['name']
                        return whose
        return None

    def fantasy_flips(self):
        """While NFL games are on, an alert when Matt's projected winner changes in a league: his win chance goes
        from 49% or less to 51% or more, or back. In between counts as no change, so a coin flip can't flicker."""
        data = self.feeds['fantasy'].data if 'fantasy' in self.feeds else None
        for lg in (data or {}).get('leagues', []):
            if not lg.get('mine') or lg.get('over'):  # over: no more lead changes
                continue
            me, opp = lg['mine']
            win = me['win']
            side = 'ahead' if win >= 0.51 else 'behind' if win <= 0.49 else None
            was = self.fantasy_sides.get(lg['id'])
            if side and was and side != was[0] and data.get('nfl_live'):
                nick = lg.get('nick', {})
                self.queue.append((2, time.time(), alerts.fantasy_flip(
                    lg['name'].upper(), nick.get(me['roster'], 'ME'), nick.get(opp['roster'], 'OPP'), was[1], win)))
            if side:
                self.fantasy_sides[lg['id']] = (side, win)

    def take_alerts(self):
        """Collect new alerts from the game feeds and sort them by the spec's priorities:
        2 Matt's fantasy players and Minnesota games (animations); everything else (his opponent's players
        included) is dropped, now there's no ticker."""
        now = time.time()
        for key, f in self.feeds.items():
            if not getattr(f, 'alerts', None):  # the game feeds, and the fantasy feed of other NFL games
                continue
            found, f.alerts = f.alerts, []
            added = next((t for t in TEAMS if t.key == key and t.added), None)
            for a in found:
                if added and self.settings['tiers'].get(key, 'live') != 'live':
                    a['mn'] = False  # an added team's alerts only while it's set to Live (Matt's fantasy plays still count)
                a['fantasy'] = self.fantasy_tag(a)
                if a.get('fantasy_only') and (a['fantasy'] != 'mine' or a['kind'] == 'extra_point'):
                    continue  # from a game watched only for Matt's fantasy players (the kick after his TD isn't his)
                if a['kind'] == 'red_zone' and a['fantasy'] != 'mine':
                    continue  # red zone alerts are for Matt's players
                if a.get('mn') or a['fantasy'] == 'mine':
                    self.queue.append((2, now, a))
        self.queue = [q for q in self.queue if now - q[1] < 180 or q[2].get('test')]  # old news isn't news
        self.queue.sort(key=lambda q: (q[0], q[1]))

    def play_alert(self, img):
        """Start the next alert over the dimmed slide, or show the current frame of the one playing."""
        snoozed = self.snooze_until and self.now() < self.snooze_until
        if self.overlay and self.overlay['alert']['kind'] == 'win' and any(  # a new alert ends the win screen early
                q[2].get('test') or not snoozed for q in self.queue):
            self.overlay = None
        if not self.overlay and self.queue and not self.quiet and not timer.holds_alerts(self.timer, self.now()):
            pick = next((q for q in self.queue if q[2].get('test') or not snoozed), None)
            if pick:
                self.queue.remove(pick)
                frames, durations, hand_back = anim.steps(pick[2], img)
                self.overlay = {'frames': frames, 'ends': list(itertools.accumulate(durations)),
                                'start': time.monotonic(), 'hand_back': hand_back, 'alert': pick[2]}
                self.animation = (frames, durations, hand_back)  # the main loop sends it to the Pixoo as one GIF
        if self.overlay:  # the console (and the simulator) show the frame the Pixoo is on, by each one's duration
            ms = (time.monotonic() - self.overlay['start']) * 1000
            if ms < self.overlay['hand_back']:
                self.slide = f"alert: {self.overlay['alert']['kind']}"
                return self.overlay['frames'][bisect.bisect(self.overlay['ends'], ms % self.overlay['ends'][-1])]  # loops, like the Pixoo
            self.overlay = None
        return img

    @property
    def screen_on(self):
        return self.settings['display_on'] and not self.quiet

    def png(self):
        if self._png is None:
            buf = io.BytesIO()
            self.view.save(buf, 'PNG')
            self._png = buf.getvalue()
        return self._png

    def preview(self, query):
        """The console's preview of a message, countdown or Christmas day before it's saved, as a PNG."""
        buf = io.BytesIO()
        place(slides.preview(query, self.now())).save(buf, 'PNG')
        return buf.getvalue()

    def state(self):
        s = self.scheduler
        with self.lock:
            mix = s.mix(self.settings, ctx=getattr(self, 'last_ctx', None))
            game = lambda b: (self.feeds[b[:-6]].data or {}) if b[:-6] in self.feeds else {}
            mix['breaks'] = [live_label(b[:-6]) for b, since in s.breaks_seen  # games in a break whose summary showed
                             if game(b).get('break') and game(b).get('break_since') == since]
        return {
            'mix': mix,
            'slide': self.slide, 'pinned': s.pinned, 'forced': s.forced, 'quiet': self.quiet,
            'slides': list(s.slides), 'settings': dict(self.settings),
            'now': self.now().isoformat(timespec='seconds'),
            'time_offset': self.time_offset.total_seconds(),
            'samples': any(f.test_data is not None for f in self.feeds.values()),
            'spotify': {'configured': spotify.configured(), 'connected': spotify.connected()},
            'news': [{k: n.get(k, '') for k in ('title', 'source', 'link')} for n in (self.feeds['news'].data or [])] if 'news' in self.feeds else [],
            'stocks': [{k: x[k] for k in ('name', 'price', 'change')} for x in (self.feeds['stocks'].data or [])] if 'stocks' in self.feeds else [],
            'fantasy': self.fantasy_state(),
            'hoops': [{'id': lg['id'], 'name': lg['name']} for lg in (self.feeds['hoops'].data or {}).get('leagues', [])],
            'leagues': [{'league': l, 'name': {'ncf': 'College football'}.get(k, k.upper())}
                        for l, k in LEAGUE_SHORT.items() if any(t.league == l for t in TEAMS)],
            'teams': [{'key': t.key, 'name': t.name, 'sport': t.sport, 'league': t.league, 'added': t.added,
                       'week': next((bool(f.get('until')) for f in self.settings['follows'] if f['key'] == t.key), False),
                       'tier': self.settings['tiers'].get(t.key, t.tier),
                       'in_season': (self.feeds[t.key].data or {}).get('in_season', True)} for t in TEAMS],
            'replay': self._replay and {'file': self._replay[1], 'speed': self._replay[2]},
            'alert_samples': [{'name': n, 'sport': 'fantasy' if a['kind'] == 'fantasy_flip' else a['sport']}
                              for n, a in alerts.SAMPLES.items()], 'queued_alerts': len(self.queue),
            'severe': [dict(a, muted=a['id'] in self.muted, major=household.is_major(a))
                       for a in (self.feeds['nws_alerts'].data or [])]
            if 'nws_alerts' in self.feeds else [],
            'household': {'messages': household.live_messages(self.store, self.now()),
                          'countdowns': self.store['countdowns'], 'reminders': self.store['reminders'],
                          'grocery': self.store['grocery'],
                          'calendars': [{'name': n, 'on': bool(self.store['calendars'].get(n))} for n in
                                        ((self.feeds['calendar'].data or {}).get('calendars') or [])]
                          if 'calendar' in self.feeds else [],
                          'subscriptions': [{'id': c['id'], 'name': c['name'], 'on': c['on'],  # never the link
                                             'error': ((self.feeds['subscribed'].data or {}).get('errors') or {}).get(c['id'])
                                             if 'subscribed' in self.feeds else None}
                                            for c in self.store['subscriptions']],
                          'calendar_configured': bool((self.feeds['calendar'].data or {}).get('configured'))
                          if 'calendar' in self.feeds else False},
            'timer': timer.state(self.timer, self.now()),
            'snooze_until': self.snooze_until.isoformat(timespec='minutes') if self.snooze_until and
            self.snooze_until > self.now() else None,
            'feeds': [{'name': f.name, 'last_ok': f.last_ok, 'stale': f.stale, 'error': f.error}
                      for f in self.feeds.values()],
            'pixoo': {'down_since': getattr(getattr(self, 'output', None), 'down_since', None),
                      'error': getattr(getattr(self, 'output', None), 'error', '')},
        }

    def action(self, body):
        do, s = body.get('do'), self.scheduler
        if do == 'restart':  # the console's Restart: answer first, then start over
            threading.Timer(0.5, restart_process).start()
            return
        if do == 'follow_add':  # network first, outside the lock
            league = body.get('league')
            team = next((t for t in league_teams(league) if t['id'] == str(body.get('id'))), None)
            if not team:
                raise ValueError('pick a team')
            key = f"{LEAGUE_SHORT[league]}_{re.sub(r'[^a-z0-9]', '', team['abbr'].lower())}"
            if key in DEFAULT_TIER or any(t.league == league and t.espn_id == team['id'] for t in TEAMS):
                raise ValueError(f"{team['name']} are already followed")
            f = {'key': key, 'league': league, 'id': team['id'], 'abbr': team['abbr'], 'name': team['name'],
                 'short': team['name'].upper() if len(team['name']) <= 8 else team['abbr'], 'until': None}
            if body.get('length') == 'week':  # just the next game: the end time until the game itself says
                f['game'], start = next_game(league, team['id'])
                if body.get('game'):  # picked from the Live games list: that game, which is on now (to do 64)
                    f['game'], start = str(body['game']), time.time()
                f['until'] = start + (GAME_HOURS.get(league.split('/')[0], 3) + FINAL_HOURS) * 3600
            with self.lock:
                self.settings['follows'] = self.settings['follows'] + [f]
                self.settings['tiers'] = {**self.settings['tiers'], key: 'live'}  # an added team starts as Live
                self.settings._save()
            threading.Timer(0.5, restart_process).start()
            return
        if do == 'stock_add':  # network first, outside the lock
            symbol = extras.clean_symbol(body.get('symbol'))
            mine = self.settings['my_stocks']
            if symbol in [x for x, _ in extras.STOCKS] + [m['symbol'] for m in mine]:
                raise ValueError(f'{symbol} is already on the board')
            if len(mine) >= extras.MY_STOCKS_MAX:
                raise ValueError(f'up to {extras.MY_STOCKS_MAX} of your own: remove one first')
            extras.check_symbol(symbol)
            with self.lock:
                self.settings['my_stocks'] = self.settings['my_stocks'] + [{'symbol': symbol, 'name': symbol.lstrip('^')[:8]}]
                self.settings._save()
            self.feeds['stocks'].refresh()
            return
        if do == 'stock_remove':
            with self.lock:
                self.settings['my_stocks'] = [m for m in self.settings['my_stocks'] if m['symbol'] != body.get('symbol')]
                self.settings._save()
            self.feeds['stocks'].refresh()
            return
        if do == 'follow_remove':
            with self.lock:
                if not any(f['key'] == body.get('team') for f in self.settings['follows']):
                    raise ValueError('only added teams can be removed')
                self.unfollow({body['team']})
            return
        if do == 'find_leagues':  # network first, outside the lock, so the display keeps ticking
            username = str(body.get('username', '')).strip()
            if not re.fullmatch(r'[A-Za-z0-9_]{2,40}', username):
                raise ValueError('enter a Sleeper username')
            leagues = fantasy.find_leagues(username)
            with self.lock:
                self.settings.save_fantasy(dict(self.settings['fantasy'], username=username, leagues=leagues))
            self.feeds['fantasy'].refresh()
            return
        with self.lock:
            if do == 'pin':
                s.pinned = True
            elif do == 'unpin':
                s.pinned = False
            elif do == 'skip':
                s.forced = None
                s.skip()
            elif do == 'show' and body.get('slide') in s.slides:
                s.forced, s.since = body['slide'], time.monotonic()
                days = body.get('days')  # the Christmas preview: that day of the scene, for one turn (to do 91)
                self.preview_days = max(0, min(25, int(days))) if days is not None else None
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
                self.feeds['fantasy'].test_data = fantasy.SAMPLE
                self.feeds['hoops'].test_data = fantasy.HOOPS_SAMPLE
                for key, sample in (('photos', extras.sample_photos()), ('stocks', extras.SAMPLE_STOCKS),
                                    ('news', extras.SAMPLE_NEWS),
                                    ('history', dict(extras.SAMPLE_HISTORY, date=self.now().date().isoformat()))):
                    if key in self.feeds:
                        self.feeds[key].test_data = sample
                if 'nws_alerts' in self.feeds:
                    self.feeds['nws_alerts'].test_data = household.SAMPLE_ALERTS
                    self.feeds['radar'].test_data = household.sample_radar()
                for name, info in SAMPLE_INFO.items():
                    self.feeds[f'info_{name}'].test_data = info
            elif do == 'clear_samples':
                self._replay = None
                for f in self.feeds.values():
                    f.test_data = None
            elif do == 'set_tier':
                if body.get('team') not in DEFAULT_TIER or body.get('tier') not in TIERS:
                    raise ValueError('pick live, digest or off for a followed team')
                self.settings['tiers'] = {**self.settings['tiers'], body['team']: body['tier']}
                self.settings._save()
            elif do == 'pick_team':
                fs = self.settings['fantasy']
                league = next(lg for lg in fs['leagues'] if lg['id'] == body.get('league'))
                if str(body.get('roster')) not in league['teams']:
                    raise ValueError('no such team')
                league['roster'] = int(body['roster'])
                self.settings.save_fantasy(fs)
                self.feeds['fantasy'].refresh()
            elif do == 'nickname':
                fs = self.settings['fantasy']
                league = next(lg for lg in fs['leagues'] if lg['id'] == body.get('league'))
                roster, nick = str(body.get('roster')), str(body.get('nick', '')).upper().strip()
                if roster not in league['teams'] or not re.fullmatch(r'[A-Z0-9]{0,6}', nick):
                    raise ValueError('nicknames are up to 6 letters or numbers')
                names = fs.setdefault('nicknames', {}).setdefault(league['id'], {})
                if nick:
                    names[roster] = nick
                else:
                    names.pop(roster, None)  # blank goes back to the automatic nickname
                self.settings.save_fantasy(fs)
                self.feeds['fantasy'].refresh()
            elif do == 'mute_severe':
                self.muted |= {a['id'] for a in self.feeds['nws_alerts'].data or [] if household.is_major(a)}
            elif do == 'unmute_severe':
                self.muted.clear()
            elif do == 'message_add':
                text = str(body.get('text', '')).strip()[:200]
                hours = float(body.get('hours') or 0)
                picture = str(body.get('picture') or '').strip()  # one emoji, or none (to do 67)
                if not text or not 0 < hours <= 24 * 60:
                    raise ValueError('a message needs text and how long to keep it')
                if not emoji.valid(picture):
                    raise ValueError('the picture has to be one emoji')
                s.show_soon('message')
                self.store['messages'].append({'id': f'{time.time():.0f}', 'text': text, 'picture': picture,
                                               'expires': (self.now() + timedelta(hours=hours)).isoformat()})
                self.store.save()
            elif do == 'message_delete':
                self.store['messages'] = [m for m in self.store['messages'] if m['id'] != body.get('id')]
                self.store.save()
            elif do == 'countdown_add':
                name, kind = str(body.get('name', '')).strip()[:40], body.get('type')
                if not name or kind not in ('birthday', 'anniversary', 'other'):
                    raise ValueError('a countdown needs a name and a type')
                when = datetime.fromisoformat(str(body.get('date'))).date()  # raises on a bad date
                picture = str(body.get('picture') or '').strip() if kind == 'other' else ''  # for the day (to do 66)
                if not emoji.valid(picture):
                    raise ValueError('the picture has to be one emoji')
                s.show_soon('countdown')
                self.store['countdowns'].append({'id': f'{time.time():.0f}', 'name': name, 'type': kind,
                                                 'date': when.isoformat(), 'picture': picture})
                self.store.save()
            elif do == 'countdown_delete':
                self.store['countdowns'] = [c for c in self.store['countdowns'] if c['id'] != body.get('id')]
                self.store.save()
            elif do == 'reminder_save':  # a new reminder, or an edit when it has an id (to do 94)
                r = household.clean_reminder(body)
                if not emoji.valid(r['picture']):
                    raise ValueError('the picture has to be one emoji')
                rid = body.get('id') or f'{time.time():.0f}'
                self.store['reminders'] = [x for x in self.store['reminders'] if x['id'] != rid] + [{'id': rid, **r}]
                self.store.save()
                s.show_soon('reminder')
            elif do == 'reminder_delete':
                self.store['reminders'] = [r for r in self.store['reminders'] if r['id'] != body.get('id')]
                self.store.save()
            elif do == 'photo_crop':  # from the console: the crop for one photo, or None for the automatic one
                extras.save_crop(str(body.get('name')), body.get('crop'))
                if 'photos' in self.feeds:
                    self.feeds['photos'].refresh()
            elif do == 'photo_remove':
                extras.remove_photo(str(body.get('name')))
                if 'photos' in self.feeds:
                    self.feeds['photos'].refresh()
            elif do == 'calendar_toggle':
                self.store['calendars'][str(body.get('name'))] = bool(body.get('on'))
                self.store.save()
                self.feeds['calendar'].refresh()
            elif do == 'cal_subscribe':
                name = str(body.get('name', '')).strip()[:40]
                if not name:
                    raise ValueError('give the calendar a name')
                self.store['subscriptions'].append({'id': f'{time.time():.0f}', 'name': name, 'on': True,
                                                    'url': household.subscription_url(body.get('url'))})
                self.store.save()
                self.feeds['subscribed'].refresh()
                s.show_soon('agenda', wait=60)  # once the new calendar has loaded (needs This week on)
            elif do in ('cal_unsubscribe', 'cal_sub_toggle'):
                subs = self.store['subscriptions']
                if do == 'cal_unsubscribe':
                    self.store['subscriptions'] = [c for c in subs if c['id'] != body.get('id')]
                else:
                    next(c for c in subs if c['id'] == body.get('id'))['on'] = bool(body.get('on'))
                self.store.save()
                self.feeds['subscribed'].refresh()
            elif do == 'play_alert':
                if body.get('name') not in alerts.SAMPLES:
                    raise ValueError('no such alert')
                self.queue.append((2, time.time(), dict(alerts.SAMPLES[body['name']], test=True)))
            elif do == 'timer_start':  # from Settings: minutes from now, or until a clock time (to do 92)
                self.timer = timer.start(self.now(), body.get('minutes'), body.get('until'), body.get('stay', True))
                if not self.timer['stay']:
                    s.show_soon('timer')  # its turn now, so you see it started
            elif do == 'timer_stop':
                self.timer = None
            elif do == 'snooze':
                minutes = body.get('minutes')
                if minutes == 'until8':
                    now = self.now()
                    until = now.replace(hour=8, minute=0, second=0, microsecond=0)
                    self.snooze_until = until if until > now else until + timedelta(days=1)
                elif minutes in (30, 60):
                    self.snooze_until = self.now() + timedelta(minutes=minutes)
                else:
                    self.snooze_until = None
            elif do == 'replay':
                self.start_replay(body['file'], float(body.get('speed', 10)))
            else:
                raise ValueError(f'unknown action {do}')

    def fantasy_state(self):
        """Leagues for the Teams tab: every team with its automatic nickname and any override."""
        fs = self.settings['fantasy']
        return {'username': fs.get('username', ''), 'leagues': [
            {'id': lg['id'], 'name': lg['name'], 'sport': lg['sport'], 'roster': lg.get('roster'),
             'teams': [{'roster': r, 'name': name, 'auto': fantasy.nicknames(lg['teams'])[r],
                        'nick': fs.get('nicknames', {}).get(lg['id'], {}).get(r, '')}
                       for r, name in sorted(lg['teams'].items(), key=lambda t: int(t[0]))]}
            for lg in fs.get('leagues', [])]}

    def recordings(self):
        return sorted((str(p.relative_to(recorder.RECORDINGS)) for p in recorder.RECORDINGS.glob('*/*.jsonl.gz')),
                      reverse=True)

    def start_replay(self, file, speed):
        """Play a recorded game back through its feed's parser at `speed` times real time."""
        path = (recorder.RECORDINGS / file).resolve()
        if not path.is_relative_to(recorder.RECORDINGS.resolve()) or not path.exists():
            raise ValueError('no such recording')
        feed = next((f for f in self.feeds.values() if isinstance(f, GameFeed) and f.folder == path.parent.name), None)
        if not feed or not 1 <= speed <= 120:
            raise ValueError('cannot replay that')
        polls = recorder.read(path)
        token = self._replay = (feed.name, file, speed)

        def run():
            start, t0 = time.monotonic(), polls[0]['t']
            for poll in polls:
                wait = (poll['t'] - t0) / speed - (time.monotonic() - start)
                if wait > 0:
                    time.sleep(wait)
                if self._replay is not token:
                    return
                feed.test_data = feed.parse(poll['raw'])
            log.info('replay of %s finished', file)

        threading.Thread(target=run, name='replay', daemon=True).start()
