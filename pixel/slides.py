"""Slides. Each takes the render context and returns an image, or None when its data isn't there yet.
Slides draw on an inner canvas that sits 2 pixels in from the display edges (see place()), so nothing
touches the border: W x FULL_H, 60 x 60."""
import math
import random
import re
import time
import unicodedata
from datetime import date, datetime, timedelta
from functools import lru_cache

from PIL import Image, ImageDraw

from . import countdowns, emoji, household, icons, skol, timer
from .feeds import sun_times
from .fantasy import big_beat, short_name
from .games import CHAMPIONSHIPS, TEAMS, close_late, ordinal, team_active
from .logos import logo
from .font import draw_centered, draw_right, draw_text, fit_scale, text_width

SIZE, MARGIN = 64, 2
W = FULL_H = SIZE - 2 * MARGIN  # 60 x 60
WHITE, GRAY, DIM = (255, 255, 255), (160, 160, 160), (110, 110, 110)
CHARCOAL = (105, 105, 112)  # a black jersey: black is an LED turned off
TEAL, CORAL, BLUE = (47, 211, 176), (255, 122, 89), (90, 160, 255)
YELLOW, GREEN, RED = (255, 210, 74), (61, 190, 106), (255, 50, 50)
ORANGE = (255, 140, 30)


def new(height=FULL_H):
    """A slide's inner canvas, 60 x 60 unless a slide asks for less."""
    return Image.new('RGB', (W, height))


def blank():
    """A whole display frame, all LEDs off."""
    return Image.new('RGB', (SIZE, SIZE))


def place(inner):
    """Put a slide's inner canvas on the display, leaving the 2-pixel border dark."""
    frame = blank()
    frame.paste(inner, (MARGIN, MARGIN))
    return frame


def paste(img, art, xy):
    """Black is an LED turned off, so it's transparent."""
    mask = art.convert('L').point(lambda v: 255 if v else 0)
    img.paste(art, xy, mask)


def clock_text(t):
    return f'{t.hour % 12 or 12}:{t.minute:02d}', 'AM' if t.hour < 12 else 'PM'


def up_arrow(d, x, y, color):
    d.point([(x + 2, y)], color)
    d.line([(x + 1, y + 1), (x + 3, y + 1)], color)
    d.line([(x, y + 2), (x + 4, y + 2)], color)
    d.line([(x + 2, y + 3), (x + 2, y + 4)], color)


def down_arrow(d, x, y, color):
    d.line([(x + 2, y), (x + 2, y + 1)], color)
    d.line([(x, y + 2), (x + 4, y + 2)], color)
    d.line([(x + 1, y + 3), (x + 3, y + 3)], color)
    d.point([(x + 2, y + 4)], color)


SCROLL_SPEED, SCROLL_PAUSE, SCROLL_GAP = 8, 2.0, 12  # px per second, seconds still at the start, px between loops


def marquee(img, ctx, xy, width, text, color, align='left'):
    """Text in the area starting at xy, `width` wide. If it fits it sits still (aligned left, right or center in
    the area); if not, it scrolls side to side inside the area (the engine animates it; see draw_scrolls).
    Contexts without scrolling show as much as fits."""
    tw = text_width(text)
    if tw <= width:
        x = xy[0] + {'left': 0, 'right': width - tw, 'center': (width - tw) // 2}[align]
        draw_text(img, (x, xy[1]), text, color)
        return
    scrolls = getattr(ctx, 'scrolls', None)
    if scrolls is None:
        draw_text(img, xy, _fit(text, width), color)
        return
    scrolls.append({'x': xy[0], 'y': xy[1], 'w': width, 'text': text, 'color': color})


def scroll_period(regions):
    """Seconds for one round of scrolling: still, then each text once round (the longest sets the beat)."""
    return SCROLL_PAUSE + max(text_width(r['text']) + SCROLL_GAP for r in regions) / SCROLL_SPEED


def draw_scrolls(frame, regions, t):
    """Animate scrolling regions (display coordinates) t seconds into the slide: still, then each text goes round
    once and waits at its start for the longest, and again."""
    if not regions:
        return frame
    t %= scroll_period(regions)
    for r in regions:
        cycle = text_width(r['text']) + SCROLL_GAP
        offset = min(cycle, int(max(0.0, t - SCROLL_PAUSE) * SCROLL_SPEED)) % cycle
        strip = Image.new('RGB', (r['w'], 5))
        draw_text(strip, (-offset, 0), r['text'], r['color'])
        draw_text(strip, (cycle - offset, 0), r['text'], r['color'])
        frame.paste(strip, (r['x'], r['y']))
    return frame


def scroll_loop(base, regions, t):
    """One round of scrolling as a looping GIF's frames and durations, a frame per pixel moved, starting t seconds
    into the slide so a resend carries on where the last left off. Long texts move 2 pixels a frame or more, so
    the loop stays within the 240 frames checked on the Pixoo."""
    step = 1
    while scroll_period(regions) * SCROLL_SPEED / step > 240:
        step += 1
    n = int(scroll_period(regions) * SCROLL_SPEED / step)
    frames = [draw_scrolls(base.copy(), regions, k * step / SCROLL_SPEED) for k in range(n)]
    k0 = int(t % scroll_period(regions) * SCROLL_SPEED / step) % n
    return frames[k0:] + frames[:k0], [1000 * step / SCROLL_SPEED] * n


# ---------- Big clock ----------

def big_clock(ctx):
    img = new()
    hm, ampm = clock_text(ctx.now)
    s = fit_scale(hm, W, 4)
    draw_centered(img, 8, hm, WHITE, s)
    draw_centered(img, 35, ampm, GRAY)
    draw_centered(img, 46, ctx.now.strftime('%a %b %-d').upper(), TEAL)
    return img


def skol_cheese(ctx):
    """Vikings-Packers day (to do 54): the Viking eats a wheel of cheese, over and over. Up from the morning to the
    final, and for the rest of the day after a Vikings win."""
    game = ctx.feeds['vikings'].data or {}
    if not game.get('start') or 'GB' not in (game['left']['abbr'], game['right']['abbr']):
        return None
    if datetime.fromisoformat(game['start'].replace('Z', '+00:00')).astimezone(ctx.now.tzinfo).date() != ctx.now.date():
        return None
    if game.get('over') and game['left']['score'] <= game['right']['score']:
        return None
    frames = skol.frames()
    ctx.intro = (('skol', getattr(ctx, 'slot', 0)), frames, skol.MS, True)  # True: it loops while the slide is up
    return frames[int(getattr(ctx, 'elapsed', 0) * 1000 / skol.MS) % len(frames)]  # the console's live view moves too


# ---------- More clock faces (to do 19) ----------
# Each is its own slide in the rotation, so the time comes up more often in a different look. A face can set
# ctx.intro = (key, frames, ms a frame): the board plays the frames once as a GIF when the key is new, then the still.

INTRO_MS = 60


def _intro(ctx, key, frames):
    ctx.intro = (key + (getattr(ctx, 'slot', 0),), frames, INTRO_MS)  # once per showing of the slide


def _shadowed(img, y, text, color, shadow, scale=3):
    x = (W - text_width(text, scale)) // 2
    draw_text(img, (x + 1, y + 1), text, shadow, scale)
    draw_text(img, (x, y), text, color, scale)


DISC_POLE = 42  # the basket's pole
DISC_HIT = 0.55  # how far into the flight the disc reaches the chains


# A flying disc seen a little from above, 11 x 4: the shine (s) on the top face (f), the rim (r), its underside (u)
DISC_ROWS = ('  ssfffff  ', 'fffffffffff', 'rrrrrrrrrrr', '  uuuuuuu  ')
DISC_INK = {'s': (255, 200, 225), 'f': (255, 95, 170), 'r': (200, 40, 115), 'u': (140, 25, 80)}


def _disc(d, x, y, spin=None):
    """The disc centred on x, y. In flight the stamp on its face goes round as it spins (spin counts frames)."""
    for j, row in enumerate(DISC_ROWS):
        for i, c in enumerate(row):
            if c != ' ':
                d.point((x - 5 + i, y - 2 + j), fill=DISC_INK[c])
    if spin is not None:
        d.point((x + (-3, 0, 3, 0)[spin % 4], y - 1), fill=(255, 235, 245))  # the stamp


def disc_scene(hm, ampm, t):
    """Disc golf, t 0..1: the disc flies in from the left on a fading arc, hits the chains (they swing), drops into
    the basket and settles. t = 1 is the still."""
    img = new()
    d = ImageDraw.Draw(img)
    for y in range(48):  # the sky
        d.line([(0, y), (W - 1, y)], fill=tuple(round(a + (b - a) * y / 47) for a, b in zip((40, 110, 190), (160, 205, 235))))
    d.rectangle([0, 48, W - 1, W - 1], fill=(60, 140, 50))
    bx = DISC_POLE
    swing = 0 if t < DISC_HIT else round(2 * math.cos((t - DISC_HIT) * 40) * (1 - (t - DISC_HIT) / (1 - DISC_HIT)))
    d.line([(bx, 21), (bx, W - 1)], fill=(170, 170, 185))  # the pole
    d.rectangle([bx - 12, 20, bx + 12, 23], fill=(245, 205, 40))  # the band on top
    d.line([(bx - 12, 23), (bx + 12, 23)], fill=(170, 130, 20))
    for k, x in enumerate(range(bx - 11, bx + 12, 2)):  # the chains, gathering toward the pole as they hang
        d.line([(x, 24), (bx + (x - bx) // 3 + (swing if k % 2 else -swing), 36)], fill=(205, 205, 215))
    d.rectangle([bx - 13, 37, bx + 13, 39], fill=(215, 175, 30))  # the basket's back rim
    if t < DISC_HIT:  # in flight, a trail of dots behind it
        path = lambda u: (-6 + (bx + 4) * u, 36 - 15 * math.sin(u * math.pi * 0.8) - 2 * u)  # noqa: E731
        u = t / DISC_HIT
        for k in range(1, 4):
            d.point(tuple(round(v) for v in path(max(0, u - k * 0.08))), (255, 255, 255))
        _disc(d, *(round(v) for v in path(u)), round(t * 23))
    else:  # in the chains, dropping into the tray, a little bounce, then at rest
        u = min(1, (t - DISC_HIT) / 0.25)
        _disc(d, bx - 2, round(31 + 8 * u ** 2 - (1 if 0.8 < t < 0.9 else 0)))
    d.rectangle([bx - 13, 39, bx + 13, 45], fill=(245, 205, 40))  # the tray, in front of the disc lying in it
    for x in range(bx - 11, bx + 12, 3):
        d.line([(x, 40), (x, 44)], fill=(200, 160, 25))
    d.line([(bx - 13, 45), (bx + 13, 45)], fill=(150, 115, 15))
    _shadowed(img, 3, hm, WHITE, (20, 50, 100))
    draw_text(img, (2, 52), ampm, WHITE)
    return img


@lru_cache(maxsize=2)
def disc_frames(hm, ampm):
    return [disc_scene(hm, ampm, k / 23) for k in range(24)]  # about 1.4 s


def disc_clock(ctx):
    """Disc golf: the time over a big basket, empty for the first half of the slide; then a disc flies into the
    chains and lands."""
    hm, ampm = clock_text(ctx.now)
    frames = disc_frames(hm, ampm)
    if getattr(ctx, 'elapsed', 0) < ctx.settings['seconds_per_slide'] / 2:
        return frames[0]  # the empty basket: the disc isn't thrown yet
    _intro(ctx, ('disc',), frames)
    return frames[-1]


FLIP_CARDS = ((1, 27), (32, 58))  # the hour card and the minutes card: x from, to
FLIP_TOP, FLIP_HINGE, FLIP_BOTTOM = 5, 20, 35


def flip_face(t, date_text):
    """The flip clock showing time t: dark split cards with white digits, AM/PM and the date under."""
    img = new()
    d = ImageDraw.Draw(img)
    hm, ampm = clock_text(t)
    for (x0, x1), text in zip(FLIP_CARDS, hm.split(':')):
        d.rectangle([x0, FLIP_TOP, x1, FLIP_BOTTOM], fill=(45, 45, 52))
        d.rectangle([x0, FLIP_TOP, x1, FLIP_HINGE - 1], fill=(58, 58, 66))  # the top flap, a shade lighter
        draw_text(img, ((x0 + x1 + 1 - text_width(text, 3)) // 2, 13), text, (245, 245, 245), 3)
        d.line([(x0, FLIP_HINGE), (x1, FLIP_HINGE)], fill=(10, 10, 12))  # the split
    draw_centered(img, 41, ampm, (255, 150, 60))
    draw_centered(img, 50, date_text, (180, 180, 190))
    return img


def flip_between(old, new_, k):
    """A card turning over, k 0..1: the old top flap folds down over the hinge, squashing and darkening as it
    turns, then the new bottom flap comes down into place. Only the cards whose digits change turn."""
    img = new_.copy()
    for x0, x1 in FLIP_CARDS:
        card = (x0, FLIP_TOP, x1 + 1, FLIP_BOTTOM + 1)
        if old.crop(card).tobytes() == new_.crop(card).tobytes():
            continue
        img.paste(old.crop((x0, FLIP_HINGE, x1 + 1, FLIP_BOTTOM + 1)), (x0, FLIP_HINGE))  # the old bottom, for now
        if k < 0.5:  # the old top, still folding down
            u = 1 - k / 0.5
            h = max(1, round((FLIP_HINGE - FLIP_TOP) * u))
            flap = old.crop((x0, FLIP_TOP, x1 + 1, FLIP_HINGE)).resize((x1 - x0 + 1, h), Image.NEAREST)
            img.paste(Image.eval(flap, lambda v: int(v * (0.6 + 0.4 * u))), (x0, FLIP_HINGE - h))
        else:  # the new bottom coming down over the old
            u = (k - 0.5) / 0.5
            h = max(1, round((FLIP_BOTTOM + 1 - FLIP_HINGE) * u))
            flap = new_.crop((x0, FLIP_HINGE, x1 + 1, FLIP_BOTTOM + 1)).resize((x1 - x0 + 1, h), Image.NEAREST)
            img.paste(Image.eval(flap, lambda v: int(v * (0.6 + 0.4 * u))), (x0, FLIP_HINGE))
    return img


@lru_cache(maxsize=2)
def flip_frames(minute):
    """The minute before, a beat, the flip (8 frames, about half a second), then this minute. minute: a datetime."""
    date_text = minute.strftime('%a %b %-d').upper()
    old, now = flip_face(minute - timedelta(minutes=1), date_text), flip_face(minute, date_text)
    return [old] * 3 + [flip_between(old, now, k / 7) for k in range(8)]


def flip_clock(ctx):
    """A flip clock: the cards turn over when the slide comes up, and again each time the minute changes."""
    minute = ctx.now.replace(second=0, microsecond=0)
    frames = flip_frames(minute)
    _intro(ctx, ('flip', minute), frames)
    return frames[-1]


BOOK_L, BOOK_R = (6, 16, 29, 50), (30, 16, 53, 50)  # the open book's pages, the spine between them
BOOK_PAPER, BOOK_EDGE, BOOK_INK = (235, 205, 150), (170, 130, 80), (140, 80, 40)


def book_page(left, text, sub=''):
    """One page: CH. and the hour on the left, PG. and the minutes on the right; text '' is a blank page."""
    box = BOOK_L if left else BOOK_R
    w, h = box[2] - box[0] + 1, box[3] - box[1] + 1
    p = Image.new('RGB', (w, h), BOOK_PAPER)
    d = ImageDraw.Draw(p)
    gutter = w - 1 if left else 0
    for k in range(3):  # the shade into the spine
        d.line([(abs(gutter - k), 0), (abs(gutter - k), h - 1)], fill=_mix(BOOK_PAPER, BOOK_EDGE, (3 - k) / 4))
    d.line([(0 if left else w - 1, 0), (0 if left else w - 1, h - 1)], fill=BOOK_EDGE)
    if text:
        mid = lambda s, scale: (w - text_width(s, scale)) // 2  # noqa: E731
        draw_text(p, (mid('CH.' if left else 'PG.', 1), 3), 'CH.' if left else 'PG.', BOOK_INK)
        d.line([(5, 10), (w - 6, 10)], fill=_mix(BOOK_PAPER, BOOK_EDGE, 0.6))
        draw_text(p, (mid(text, 3), 13), text, (60, 30, 20), 3)
        if sub:
            draw_text(p, (mid(sub, 1), 30), sub, BOOK_INK)
        else:
            for y in (30, 33):  # lines of story
                d.line([(4, y), (w - 5, y)], fill=_mix(BOOK_PAPER, BOOK_EDGE, 0.35))
    return p


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def book_scene(old, now, t, flame=0):
    """The book on a night table under the moon, a candle beside it. t 0..1 turns the right page over the spine:
    its front (the old minutes) narrows to the spine, then its back (the new hour) opens over the left page."""
    img = new()
    d = ImageDraw.Draw(img)
    for y in range(38):
        d.line([(0, y), (W - 1, y)], fill=_mix((8, 10, 30), (25, 25, 50), y / 37))
    d.rectangle([0, 38, W - 1, W - 1], fill=(60, 35, 25))  # the table
    for xy in ((6, 3), (18, 7), (48, 2), (38, 9), (56, 11)):
        d.point(xy, fill=(200, 200, 230))  # stars out the window
    d.ellipse([40, 1, 48, 9], fill=(240, 235, 200))
    d.ellipse([43, 0, 50, 7], fill=(15, 15, 38))  # the moon, a crescent
    d.rectangle([4, 14, 55, 53], fill=(30, 70, 60))  # the cover
    d.rectangle([0, 42, 3, 54], fill=(240, 235, 215))  # the candle
    d.ellipse([flame // 2, 36, 3 + flame // 2, 41], fill=(255, 170, 40))
    d.point((1 + flame // 2, 38), fill=(255, 240, 160))
    (oh, om), ampm = old[0].split(':'), old[1]
    (nh, nm), new_ampm = now[0].split(':'), now[1]
    if t <= 0:
        nh, nm, new_ampm = oh, om, ampm
    img.paste(book_page(True, oh if t < 1 else nh, ampm if t < 1 else new_ampm), BOOK_L[:2])
    img.paste(book_page(False, nm), BOOK_R[:2])
    if 0 < t < 1:
        c, h = math.cos(math.pi * t), BOOK_R[3] - BOOK_R[1] + 1
        w, lift = max(1, round(abs(c) * (BOOK_R[2] - BOOK_R[0] + 1))), round(3 * math.sin(math.pi * t))
        readable = abs(c) > 0.6  # nearly edge-on, the digits would scramble, so the page shows blank
        if c > 0:
            p = book_page(False, om if readable else '').resize((w, h), Image.NEAREST)
            d.rectangle([BOOK_R[0] + w, BOOK_R[1], min(BOOK_R[2], BOOK_R[0] + w + 2), BOOK_R[3]],
                        fill=_mix(BOOK_PAPER, (0, 0, 0), 0.25))  # its shadow on the next page
            x = BOOK_R[0]
        else:
            p = book_page(True, nh if readable else '', new_ampm).resize((w, h), Image.NEAREST)
            x = BOOK_R[0] - w
        p = Image.blend(p, Image.new('RGB', p.size), 0.35 * (1 - abs(c)))  # darker as it stands up
        img.paste(p, (x, BOOK_R[1] - lift))
    return img


@lru_cache(maxsize=2)
def book_frames(minute):
    """The minute before, a beat, the page turn (8 frames), then this minute. minute: a datetime."""
    old, now = clock_text(minute - timedelta(minutes=1)), clock_text(minute)
    return ([book_scene(old, now, 0, f) for f in (0, 1, 0)] +
            [book_scene(old, now, k / 9, (0, 1, 0, -1)[k % 4]) for k in range(1, 9)] + [book_scene(old, now, 1)])


def book_clock(ctx):
    """A storybook by candlelight: CH. hour on the left page, PG. minutes on the right. The page turns when the
    slide comes up, and again each time the minute changes."""
    minute = ctx.now.replace(second=0, microsecond=0)
    frames = book_frames(minute)
    _intro(ctx, ('book', minute), frames)
    return frames[-1]


# ---------- Weather now ----------

COND_LABEL = {
    'sunny': 'SUNNY', 'mostly_sunny': 'MOSTLY SUNNY', 'partly_cloudy': 'PARTLY CLOUDY', 'cloudy': 'CLOUDY',
    'fog': 'FOG', 'windy': 'WINDY', 'clear_night': 'CLEAR', 'partly_cloudy_night': 'PARTLY CLOUDY',
    'light_rain': 'RAIN', 'heavy_rain': 'HEAVY RAIN', 'thunderstorm': 'STORMS', 'light_snow': 'SNOW',
    'heavy_snow': 'HEAVY SNOW', 'sleet': 'SLEET', 'very_hot': 'HOT', 'very_cold': 'COLD',
}


PRECIP = {'light_rain': 'rain', 'heavy_rain': 'rain', 'thunderstorm': 'rain', 'light_snow': 'snow',
          'heavy_snow': 'snow', 'sleet': 'sleet', 'windy': 'wind'}


def weather_motion(d, cond, t):
    """Falling rain or snow, or wind streaks, drawn dim behind the text (the spec: precipitation is code-drawn).
    ponytail: the simulator animates every tick; the Pixoo gets one frame a second until slides can push
    multi-frame loops (phase 4 animation engine)."""
    kind = PRECIP.get(cond)
    heavy = cond.startswith('heavy')
    if kind in ('rain', 'sleet'):
        for k in range(26 if heavy else 16):
            x = (k * 37 + int(t * 6)) % W
            y = (k * 23 + int(t * 34)) % (FULL_H + 4) - 2
            d.line([(x, y), (x - 1, y + 2)], fill=(40, 75, 150))
    if kind in ('snow', 'sleet'):
        for k in range(28 if heavy else 18):
            x = (k * 41 + round(2 * math.sin(t * 1.5 + k))) % W
            y = (k * 17 + int(t * (7 + k % 3))) % FULL_H
            d.point((x, y), fill=(120, 120, 135))
    if kind == 'wind':
        for k in range(7):
            y = 4 + k * 8
            x = (k * 29 + int(t * 28)) % (W + 12) - 6
            d.line([(x, y), (x + 5, y)], fill=(80, 80, 80))
    if cond == 'thunderstorm' and int(t * 4) % 23 == 0:  # an occasional lightning flicker
        d.rectangle([0, 0, W - 1, 1], fill=(120, 110, 40))


def weather_now(ctx):
    w = ctx.feeds['weather'].data
    if not w:
        return None
    img = new()
    d = ImageDraw.Draw(img)
    weather_motion(d, w['cond'], ctx.now.timestamp())
    temp = str(w['temp'])
    icon = icons.weather(w['cond'])
    if icon:
        paste(img, icon, (0, 0))
    s = fit_scale(temp, W - 20 if icon else W - 4, 3)
    x = W - 4 - text_width(temp, s) if icon else (W - 3 - text_width(temp, s)) // 2  # 3px left for the °
    draw_text(img, (x, 0), temp, WHITE, s)
    draw_text(img, (x + text_width(temp, s) + 1, 0), '°', WHITE)  # small degree mark beside big digits
    draw_text(img, (0, 18), COND_LABEL.get(w['cond'], ''), TEAL)

    draw_text(img, (0, 26), f"FEELS {w['feels']}°", WHITE)
    draw_text(img, (0, 34), f"WIND {w['wind_dir']} {w['wind_mph']}" if w['wind_mph'] else 'WIND CALM', WHITE)
    hl = f"H{w['high']} L{w['low']}" if w['high'] is not None else f"LOW {w['low']}"
    draw_text(img, (0, 42), hl, WHITE)
    if w['snow_in'] >= 0.5:
        draw_right(img, W - 1, 42, f"{w['snow_in']:g}IN", BLUE)
    elif w['pop'] >= 30:
        draw_right(img, W - 1, 42, f"{w['pop']}%", BLUE)

    rise, sset = ((t + timedelta(seconds=30)).astimezone(ctx.now.tzinfo) for t in sun_times(ctx.now.date()))
    up_arrow(d, 0, 51, YELLOW)
    draw_text(img, (6, 51), clock_text(rise)[0], GRAY)
    sx = W - text_width(clock_text(sset)[0])
    down_arrow(d, sx - 6, 51, CORAL)
    draw_text(img, (sx, 51), clock_text(sset)[0], GRAY)
    return img


# ---------- Forecast ----------

def forecast(ctx):
    """Next 3 days: day name, icon, big high, low, and the chance of rain or snow, always: the number (blue from 30%,
    dim under) and a 16-pixel bar under it (to do 79), so the bottom is never empty."""
    w = ctx.feeds['weather'].data
    if not w:
        return None
    days = [d for d in w['days'] if d['high'] is not None][:3]  # after today's high has passed, start tomorrow
    img = new()
    for i, day in enumerate(days):
        cx = i * 20 + 10  # column center; 20px columns fit -15 at 2x
        today = day['date'] == ctx.now.date()
        name = day['date'].strftime('%a').upper()
        icon = icons.weather(day['cond'])
        y = 1 if icon else 8
        draw_text(img, (cx - text_width(name) // 2, y), name, TEAL if today else GRAY)
        if icon:
            paste(img, icon, (cx - 8, 8))
            y = 27
        else:
            y = 19
        hi = str(day['high'])
        draw_text(img, (cx - text_width(hi, 2) // 2, y), hi, WHITE, 2)
        if day['low'] is not None:
            lo = str(day['low'])
            draw_text(img, (cx - text_width(lo) // 2, y + 13), lo, BLUE)
        pop = f"{day['pop']}%"  # the exact number, as the forecast gives it (Matt, 2026-11-18)
        draw_text(img, (cx - text_width(pop) // 2, 48), pop, BLUE if day['pop'] >= 30 else DIM)
        d = ImageDraw.Draw(img)
        d.rectangle([cx - 8, 55, cx + 7, 56], fill=(40, 40, 52))
        if day['pop']:
            d.rectangle([cx - 8, 55, cx - 8 + max(1, round(16 * day['pop'] / 100)) - 1, 56], fill=BLUE)
    return img


# ---------- Live game, basketball ----------

def _rgb(hexstr):
    return tuple(int(hexstr[i:i + 2], 16) for i in (0, 2, 4))


def _lum(rgb):
    return (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255


def _brighten(rgb):
    m = max(rgb) or 1
    r, g, b = tuple(min(255, round(v * 200 / m)) for v in rgb) if m < 200 else rgb
    if b == max(r, g, b) and r < 0.4 * b and g < 0.45 * b:  # deep navy reads as violet on the LEDs (Rams 003594
        g = round(0.45 * b)  # next to gold looked like Vikings purple): a little green keeps it blue
    return r, g, b


def _usable(rgb):
    return max(rgb) - min(rgb) > 40 or _lum(rgb) > 0.5  # has a hue to brighten, or is already light (silver)


def team_color(colors):
    """Black is an LED turned off: brighten the team's main color, keeping its hue. Near-black or gray mains
    (Raiders, Texans navy) fall back to the alternate."""
    rgbs = [_rgb(c) for c in colors if c and len(c) == 6]
    pick = next((c for c in rgbs if _usable(c)), None)
    return _brighten(pick) if pick else WHITE


def team_colors(left, right):
    """Both teams' colors. The left team (in alerts, the one that made the play) always keeps its own; the right
    team uses the first of its main color, its alternate, then white (an away jersey) that stands apart from it,
    or whichever is most different when none does (DAL and PHI blues, LAC and LAR). Two colourless teams need a
    bigger gap (white and silver read as one team on the LEDs: Nets and Spurs), with charcoal, a black jersey that
    still lights up, as the last choice."""
    lc = team_color(left['colors'])
    far = lambda c: sum(abs(a - b) for a, b in zip(lc, c))  # noqa: E731
    grey = lambda c: max(c) - min(c) <= 40  # noqa: E731
    options = [team_color(right['colors'])] + \
        [_brighten(c) for c in map(_rgb, (c for c in right['colors'][1:] if c and len(c) == 6)) if _usable(c)] + \
        [WHITE, CHARCOAL]
    return lc, next((c for c in options if far(c) >= (240 if grey(lc) and grey(c) else 120)), max(options, key=far))


ORDINAL = {1: '1ST', 2: '2ND', 3: '3RD', 4: '4TH'}


def field_strip(img, d, game, left_c, right_c, y, flash):
    """Mini field: end zones in team colors, blue line of scrimmage, yellow first-down line.
    The end zone being attacked flashes red in the red zone."""
    zone, field = 5, W - 10  # 50px of field: 1px = 2 yards
    attacking_right = game['possession'] == 'left'
    lz = RED if game['red_zone'] and not attacking_right and flash else left_c
    rz = RED if game['red_zone'] and attacking_right and flash else right_c
    d.rectangle([0, y, zone - 1, y + 4], fill=lz)
    d.rectangle([W - zone, y, W - 1, y + 4], fill=rz)
    d.rectangle([zone, y + 2, W - zone - 1, y + 2], fill=GRAY)  # the field itself, a thin line
    x = lambda yards: zone + min(field - 1, max(0, round(yards * field / 100)))
    if not game['goal'] and game['distance']:
        first = game['ball'] + (game['distance'] if attacking_right else -game['distance'])
        d.rectangle([x(first), y, x(first), y + 4], fill=YELLOW)
    d.rectangle([x(game['ball']), y, x(game['ball']), y + 4], fill=BLUE)


def possession_arrow(d, x, y, color, pointing_left):
    """Small triangle pointing at the team with the ball."""
    for i in range(3):
        col = x + (i if pointing_left else 2 - i)
        d.line([(col, y + 2 - i), (col, y + 2 + i)], color)


LOGO_SIZE = {'football': 18, 'basketball': 20, 'hockey': 20, 'soccer': 20, 'baseball': 18}  # leaves room for details


def team_mark(img, team, league, size, x, y, color):
    """The team's logo, or its letters (vertically centered in the logo's space) until a logo is available."""
    art = logo(team, league, size)
    if art:
        paste(img, art, (x, y))
    else:
        tx = x if x == 0 else W - text_width(team['abbr'])
        draw_text(img, (tx, y + (size - 5) // 2), team['abbr'], color)


def centered_lines(img, text, y_mid, width, color):
    """Text centered between the logos; splits onto two lines when one doesn't fit."""
    lines = [text] if text_width(text) <= width else text.split(' ', 1)
    y = y_mid - (len(lines) * 6 - 1) // 2
    for line in lines:
        draw_centered(img, y, line, color)
        y += 6


def win_row(img, d, y, left_win, lc, rc, current):
    """59% [======bar======] 41%  (dimmed while ESPN hasn't caught up with the latest points)."""
    if not current:
        lc, rc = (tuple(v // 3 for v in c) for c in (lc, rc))
    pct = round(left_win * 100)
    draw_text(img, (0, y), f'{pct}%', lc)
    draw_right(img, W - 1, y, f'{100 - pct}%', rc)
    x0, x1 = 17, W - 18
    split = x0 + round((x1 - x0 + 1) * left_win)
    if split > x0:
        d.rectangle([x0, y + 1, split - 1, y + 3], fill=lc)
    if split <= x1:
        d.rectangle([split, y + 1, x1, y + 3], fill=rc)


def diamond(d, cx, cy, filled, color, r=2):
    """A base: a small rotated square, solid when a runner is on it."""
    pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    d.polygon(pts, fill=color if filled else None, outline=color if filled else DIM)


def bases_outs(d, cx, y, game, r=3):
    """Base diamond (runners in yellow, bases r pixels from center to tip) with three out dots under it."""
    first, second, third = game.get('bases') or [False] * 3
    diamond(d, cx, y + r, second, YELLOW, r)
    diamond(d, cx + r + 2, y + 2 * r + 2, first, YELLOW, r)
    diamond(d, cx - r - 2, y + 2 * r + 2, third, YELLOW, r)
    x0, oy = cx - (3 * r + 1) // 2, y + 3 * r + 4
    for i in range(3):
        x = x0 + i * (r + 1)
        d.rectangle([x, oy, x + r - 2, oy + r - 2], fill=RED if i < game.get('outs', 0) else DIM)


# ---------- Penalty shootouts (to do 34) ----------

SO_MARKS = {  # a goal, a miss, one still to come; 7 px on the slide, 5 px on cards and the recap
    7: {True: ['..###..', '.#####.', '#######', '#######', '#######', '.#####.', '..###..'],
        False: ['#.....#', '##...##', '.##.##.', '..###..', '.##.##.', '##...##', '#.....#'],
        None: ['..###..', '.#...#.', '#.....#', '#.....#', '#.....#', '.#...#.', '..###..']},
    5: {True: ['.###.', '#####', '#####', '#####', '.###.'], False: ['#...#', '.#.#.', '..#..', '.#.#.', '#...#'],
        None: ['.###.', '#...#', '#...#', '#...#', '.###.']}}
SO_COLOR = {True: GREEN, False: RED, None: (70, 70, 80)}


def so_window(so):
    """The rounds shown: the first 5 (3 in the NHL), or the last 5 in sudden death. Same for both teams."""
    shown = max(so['rounds'], len(so['left']), len(so['right']))
    return max(0, shown - 5), shown


def so_marks(img, x, y, results, window, size=7):
    """One team's kicks as marks, a pixel apart."""
    d = ImageDraw.Draw(img)
    for i, r in enumerate(range(*window)):
        mark = results[r] if r < len(results) else None
        for dy, row in enumerate(SO_MARKS[size][mark]):
            for dx, ch in enumerate(row):
                if ch == '#':
                    d.point((x + i * (size + 1) + dx, y + dy), SO_COLOR[mark])


def shootout_slide(game):
    """While a shootout is on (the mock-up, 2026-11-09): each team's kicks as marks with its count on the right,
    and who's next along the bottom; at the end, who won."""
    so, left, right = game['shootout'], game['left'], game['right']
    lc, rc = team_colors(left, right)
    img = new()
    ImageDraw.Draw(img).rectangle([0, 0, W - 1, 10], fill=(45, 35, 10))
    draw_centered(img, 3, 'SHOOTOUT', YELLOW)
    window = so_window(so)
    for y, side, team, c in ((13, 'left', left, lc), (32, 'right', right, rc)):
        draw_text(img, (1, y), team['abbr'], c)
        draw_right(img, W - 2, y, str(sum(so[side])), WHITE, 2)
        so_marks(img, 1, y + 7, so[side], window)
    win = 'left' if game.get('over') and so['score'][0] > so['score'][1] else \
        'right' if game.get('over') and so['score'][1] > so['score'][0] else None
    line = f"{game[win]['abbr']} WINS {max(so['score'])}-{min(so['score'])}" if win else \
        f"{game[so['next']]['abbr']} TO SHOOT" if so['next'] else ''
    draw_centered(img, 53, line, GRAY)
    return img


def live_game(feed_name):
    """Live game: logos in the top corners with the clock between, big scores, sport detail, win chance."""
    def slide(ctx):
        game = ctx.feeds[feed_name].data
        if (not game or game['state'] != 'in' or game.get('over') or game.get('break')
                or not shows_live(ctx, feed_name, game)):
            return None  # in a break the game steps aside (after its break summary) until play resumes
        if game.get('shootout'):
            return shootout_slide(game)  # the shootout takes the game's live turns
        left, right = game['left'], game['right']
        lc, rc = team_colors(left, right)
        size = LOGO_SIZE.get(game['sport'], 16)
        img = new()
        d = ImageDraw.Draw(img)
        team_mark(img, left, game.get('league', 'team'), size, 0, 0, lc)
        team_mark(img, right, game.get('league', 'team'), size, W - size, 0, rc)
        centered_lines(img, game['label'], size // 2, W - 2 * size - 4, YELLOW)

        top = size + 1
        ls, rs = str(left['score']), str(right['score'])
        stat = game.get('stats') or []  # the stat label that sits between the scores: SHOTS (hockey, soccer) or PTS/REB/AST
        need = max([text_width(c['label']) for c in game.get('leaders') or []] +
                   [text_width('SHOTS') for label, *_ in stat if label == 'SHOTS' and game['sport'] in ('hockey', 'soccer')] + [0])
        nx = (W - need) // 2  # the label is centred, so each score must stay clear of its own side of it
        for sc in (3, 2):  # big scores; one size smaller (and centred lower) when three digits leave no room for the label
            lw, rw = text_width(ls, sc), text_width(rs, sc)
            lx = max(0, size // 2 - lw // 2)  # each score centred under its logo, as far as it fits
            rx = min(W - rw, W - size // 2 - rw // 2)
            if not need or (lx + lw < nx and rx > nx + need):
                break
        sy = top + (0 if sc == 3 else 3)
        draw_text(img, (lx, sy), ls, WHITE, sc)
        draw_text(img, (rx, sy), rs, WHITE, sc)
        if game.get('possession') == 'left':
            possession_arrow(d, lx + lw + 2, top + 5, YELLOW, True)
        elif game.get('possession') == 'right':
            possession_arrow(d, rx - 6, top + 5, YELLOW, False)

        row = top + 17
        if game['sport'] == 'football' and game.get('down'):
            down = f"{ORDINAL.get(game['down'], '')} {'GOAL' if game['goal'] else game['distance']}"
            stale = game.get('down_stale')  # ESPN sent no down for now: the last one stays, dim (to do 82)
            draw_text(img, (0, row), down, DIM if stale else WHITE)
            draw_right(img, W - 1, row, game['spot'], DIM if stale else GRAY)
            field_strip(img, d, game, lc, rc, row + 8, flash=ctx.now.second % 2 == 0 and not stale)
            if stale:
                box = (0, row + 8, W, row + 13)
                img.paste(img.crop(box).point(lambda v: v // 2), box)
        elif game['sport'] == 'baseball' and game['label'].startswith(('MID', 'END')) and game.get('due_up'):
            # between innings: who's due up for the team coming to bat (the home team after MID, away after END)
            home = 'left' if left['home'] else 'right'
            side = home if game['label'].startswith('MID') else {'left': 'right', 'right': 'left'}[home]
            draw_centered(img, top + 2, 'DUE', GRAY)
            draw_centered(img, top + 8, 'UP', GRAY)
            for n, name in enumerate(game['due_up'][:3]):
                draw_centered(img, row - 1 + n * 6, name, lc if side == 'left' else rc)
            return img  # the names fill the win row's place
        elif game['sport'] == 'baseball':
            bases_outs(d, W // 2, top, game)
            bat, pitch = (lc, rc) if game.get('batting') == 'left' else (rc, lc)
            count = f"{game.get('balls', 0)}-{game.get('strikes', 0)}"
            draw_right(img, W - 1, row - 1, count, WHITE)
            marquee(img, ctx, (0, row - 1), W - text_width(count) - 3, game.get('batter', ''), bat)
            draw_text(img, (0, row + 5), 'P', GRAY)
            marquee(img, ctx, (6, row + 7), W - 6, game.get('pitcher', ''), pitch)
        elif game['sport'] == 'hockey':
            stats = {label: (a, b) for label, a, b in game.get('stats') or []}
            if 'SHOTS' in stats:  # shots between the big scores
                draw_centered(img, top + 2, 'SHOTS', GRAY)
                draw_centered(img, top + 8, '-'.join(stats['SHOTS']), WHITE)
            y, rows = row, [k for k in ('PP', 'FACEOFFS') if k in stats]  # the rest are on the stats slide
            if game.get('power_play'):  # the band takes the stat rows; the last goal stays below it
                pp = game['power_play']
                c = lc if pp['side'] == 'left' else rc
                team = left if pp['side'] == 'left' else right
                d.rectangle([0, y, W - 1, y + 6], fill=tuple(v // 2 for v in c))
                draw_centered(img, y + 1, f"{team['abbr']} PP {pp['time']}".strip(), WHITE)
                y, rows = y + 9, rows[:1]
            for label in rows:
                draw_text(img, (0, y), stats[label][0], lc)
                draw_right(img, W - 1, y, stats[label][1], rc)
                draw_centered(img, y, label, GRAY)
                y += 7
            if game.get('last_goal'):  # who scored last, in his team's colour, and in which period
                g = game['last_goal']
                draw_right(img, W - 1, y, g['minute'], GRAY)
                marquee(img, ctx, (0, y), W - text_width(g['minute']) - 3, g['name'], lc if g['side'] == 'left' else rc)
        elif game['sport'] == 'soccer':  # like hockey: shots between the scores, then possession, on target, last goal
            stats = {label: (a, b) for label, a, b in game.get('stats') or []}
            if 'SHOTS' in stats:
                draw_centered(img, top + 2, 'SHOTS', GRAY)
                draw_centered(img, top + 8, '-'.join(stats['SHOTS']), WHITE)
            y = row
            for label in ('POSS', 'ON TARGET'):
                if label in stats:
                    a, b = stats[label]
                    draw_text(img, (0, y), a + ('%' if label == 'POSS' else ''), lc)
                    draw_right(img, W - 1, y, b + ('%' if label == 'POSS' else ''), rc)
                    draw_centered(img, y, label, GRAY)
                    y += 7
            if game.get('last_goal'):
                g = game['last_goal']
                draw_right(img, W - 1, y, g['minute'], GRAY)
                marquee(img, ctx, (0, y), W - text_width(g['minute']) - 3, g['name'], lc if g['side'] == 'left' else rc)
        elif game['sport'] == 'basketball' and game.get('leaders'):  # each team's leader: points, rebounds, assists
            cat = game['leaders'][_page(ctx, len(game['leaders']))]
            draw_centered(img, top + 5, cat['label'], GRAY)  # between the big scores, like hockey's SHOTS
            for y, side, c in ((row, left, lc), (row + 7, right, rc)):
                name, number = cat['teams'].get(side['abbr'], ('', ''))
                if name:
                    draw_right(img, W - 1, y, number, WHITE)
                    marquee(img, ctx, (0, y), W - text_width(number) - 3, name, c)
        if game['home_win'] is not None:
            left_win = game['home_win'] if left['home'] else 1 - game['home_win']
            win_row(img, d, FULL_H - 5, left_win, lc, rc, game.get('win_current', True))  # always the bottom row
        return img
    return slide


# ---------- Line score (baseball) ----------

def linescore(feed_name):
    """Between innings: R H E LOB for both teams; under it, in turn: runs by inning (the current inning's number in yellow), each
    team's pitcher now, and each team's best hitter tonight."""
    def slide(ctx):
        game = ctx.feeds[feed_name].data
        if (not game or game['state'] != 'in' or game.get('over') or game['sport'] != 'baseball'
                or not shows_live(ctx, feed_name, game) or not game.get('line')
                or not game['label'].startswith(('MID', 'END'))):  # between innings; in play it's the scoreboard
            return None
        left, right = game['left'], game['right']
        lc, rc = team_colors(left, right)
        img = new()
        d = ImageDraw.Draw(img)
        draw_centered(img, 0, game['label'], YELLOW)
        draw_text(img, (0, 15), left['abbr'], lc)
        draw_text(img, (0, 22), right['abbr'], rc)
        for label, key, x in (('R', 'runs', 23), ('H', 'hits', 32), ('E', 'errors', 41), ('LOB', 'leftOnBase', W - 1)):
            draw_right(img, x, 8, label, GRAY)
            draw_right(img, x, 15, str(game['line']['left'].get(key, 0)), WHITE)
            draw_right(img, x, 22, str(game['line']['right'].get(key, 0)), WHITE)
        d.line([(0, 28), (W - 1, 28)], fill=DIM)
        # the bottom half takes turns: runs by inning, pitchers now, best hitters tonight
        box = game.get('box') or {}
        pages = ['innings'] + [k for k in ('pitcher', 'hitter') if all(k in box.get(s, {}) for s in ('left', 'right'))]
        page = pages[_page(ctx, len(pages))]
        if page != 'innings':
            draw_centered(img, 30, 'PITCHING' if page == 'pitcher' else 'HITTING', GRAY)
            for y, side, c in ((36, 'left', lc), (48, 'right', rc)):
                name, line = box[side][page]
                marquee(img, ctx, (0, y), W, name, c)
                draw_text(img, (0, y + 6), line, WHITE)
            return img
        innings = game.get('innings') or []
        extras = len(innings) > 9  # two-digit innings need wider columns: show the last six
        first = max(0, len(innings) - (6 if extras else 9))
        for c, runs in enumerate(innings[first:]):
            cx = 5 + c * 10 if extras else 4 + c * 6
            num = str(first + c + 1)
            draw_text(img, (cx - text_width(num) // 2, 33), num, YELLOW if first + c == len(innings) - 1 else GRAY)
            for y, r in zip((40, 47), runs):
                if r is not None:
                    draw_text(img, (cx - text_width(str(r)) // 2, y), str(r), WHITE if r else GRAY)
        return img
    return slide


# ---------- Pitch tracker (baseball) ----------

PITCH_COLOR = {'ball': GREEN, 'strike': RED, 'play': WHITE}


def pitch_tracker(feed_name):
    """Every pitch of the at-bat on a strike zone (strikes red, balls green, newest blinking), with the inning,
    count, runners, outs, last pitch type and speed, and the batter's average."""
    def slide(ctx):
        game = ctx.feeds[feed_name].data
        if (not game or game['state'] != 'in' or game.get('over') or game['sport'] != 'baseball'
                or not shows_live(ctx, feed_name, game) or not game.get('pitches')
                or game['label'].startswith(('MID', 'END'))):  # between innings it would be the last at-bat
            return None
        left, right = game['left'], game['right']
        lc, rc = team_colors(left, right)
        img = new()
        d = ImageDraw.Draw(img)
        draw_text(img, (0, 0), f"{left['abbr']} {left['score']}", lc)
        draw_right(img, W - 1, 0, f"{right['abbr']} {right['score']}", rc)
        draw_right(img, W - 1, 8, game['label'], YELLOW)

        # strike zone: 9 px per foot, plate centered at x=13, heights 0.5 to 4.5 ft mapped to y=44..8
        px = lambda feet: 13 + round(feet * 9)
        pz = lambda feet: 44 - round((feet - 0.5) * 9)
        last = game['pitches'][-1]
        d.rectangle([px(-0.71), pz(last['top']), px(0.71), pz(last['bottom'])], outline=GRAY)
        for n, p in enumerate(game['pitches']):
            kind = 'play' if p['call'] in ('X', 'D', 'E') else 'strike' if p['strike'] else 'ball'
            newest = n == len(game['pitches']) - 1
            if newest and ctx.now.second % 2:
                continue  # the newest pitch blinks
            x, y = px(p['x']), pz(p['z'])
            d.rectangle([x - 1, y - 1, x + 1, y + 1] if newest else [x, y, x + 1, y + 1], fill=PITCH_COLOR[kind])

        draw_right(img, W - 1, 16, f"{game.get('balls', 0)}-{game.get('strikes', 0)}", WHITE, 2)
        bases_outs(d, 49, 37, game, 4)  # big bases bottom right, outs under them

        # bottom left, under the zone: batter, then his average and the last pitch
        batter_c = lc if game.get('batting') == 'left' else rc
        marquee(img, ctx, (0, 47), 37, game.get('batter', ''), batter_c)
        draw_text(img, (0, 53), (game.get('batter_avg') or '').lstrip('0'), GRAY)
        speed = f" {last['speed']:.0f}" if last.get('speed') else ''
        draw_right(img, 36, 53, f"{last['type']}{speed}", WHITE)
        return img
    return slide


# ---------- Team dashboard (live tier) and digest (digest tier) ----------

def game_when(iso, now, with_day=True):
    t = datetime.fromisoformat(iso.replace('Z', '+00:00')).astimezone(now.tzinfo)
    if t.hour == 0 and t.minute == 0 or (t - now).days > 6:  # time not set yet, or far off: give the date
        return t.strftime('%-m/%-d')
    day = 'TODAY' if t.date() == now.date() else t.strftime('%a').upper()
    return f'{day} {clock_short(t)}' if with_day else clock_short(t)


def _same_game(u, game):
    """Is this schedule row the game the feed is following? By id, else by start time."""
    if u.get('id') and game.get('id'):
        return u['id'] == game['id']
    return bool(game.get('start')) and _when(u['date']) == _when(game['start'])


def upcoming_now(info, game):
    """The team's upcoming games as (row, live), with the one its game feed is following marked live while it's on
    and dropped once it's over. The schedule only refreshes every 3 hours, so it can lag behind (to dos 20, 21)."""
    return [(u, game.get('state') == 'in' and _same_game(u, game)) for u in info['upcoming']
            if not (game.get('state') == 'post' and _same_game(u, game))]


def calendar_games(info, game):
    """Every game of a team for the 3-day calendar as (row, kind): 'pre', 'live' or 'post' (to do 75). A game stays
    after it starts and after it ends: its result comes from the game feed at the final, then from the team's
    results once the schedule has refreshed. A 'post' row has `us`, `them`, `won`, `tie` when the score is known."""
    rows = []
    for u in info['upcoming']:
        if game.get('state') == 'post' and _same_game(u, game):
            ours = next((t for t in (game.get('left'), game.get('right')) if t and t.get('abbr') == info.get('abbr')), None)
            other = next((t for t in (game.get('left'), game.get('right')) if t and t is not ours), None)
            if ours and other:
                us, them = int(ours['score']), int(other['score'])
                u = dict(u, us=us, them=them, won=us > them, tie=us == them)
            rows.append((u, 'post'))
        else:
            rows.append((u, 'live' if game.get('state') == 'in' and _same_game(u, game) else 'pre'))
    seen = {r['id'] for r, _ in rows if r.get('id')}
    rows += [(r, 'post') for r in info.get('results', []) if r.get('id') not in seen]
    return rows


def _when(iso):
    return datetime.fromisoformat(iso.replace('Z', '+00:00'))


def result_line(r):
    mark = 'T' if r['tie'] else 'W' if r['won'] else 'L'
    return mark, f"{r['us']}-{r['them']} {'VS' if r['home'] else '@'} {r['opp']}"


def team_page(key):
    """Live-tier teams get a dashboard (record, standings, last result, next game and TV, upcoming);
    digest teams get a digest (record, standings, last 3 results, next game) every other rotation.
    Players in their league's top 5 of a stat take turns with the standings lines."""
    def slide(ctx):
        info = ctx.feeds[f'info_{key}'].data
        game = ctx.feeds[key].data or {}
        t = tier(ctx, key)
        if not info or t == 'off' or not game.get('in_season', True) or not team_active(info, ctx.now):
            return None
        if t == 'digest' and getattr(ctx, 'cycle', 0) % 2:
            return None  # digests show every other cycle
        team = {'abbr': info['abbr'] or key.upper(), 'logo': info['logo'], 'colors': info['color']}
        c = team_color(info['color'])
        img = new()
        team_mark(img, team, LEAGUE_FOLDER.get(key, 'team'), 20, 0, 0, c)
        draw_text(img, (23, 1), _fit(SHORT_NAME[key], W - 23), c)
        if text_width(info['record'], 2) <= W - 23:
            draw_text(img, (23, 9), info['record'], WHITE, 2)
        else:  # three 2-digit numbers (a soccer W-L-D) don't fit big beside the logo
            draw_text(img, (23, 12), info['record'], WHITE)
        flags = info.get('flags') or []
        turn = ctx.now.second // 5 % (len(flags) + 1)  # every 5 s the standings lines give way to a top-5 flag
        if turn:
            name, stat = flags[turn - 1]
            draw_text(img, (0, 23), _fit(name), GREEN)
            draw_text(img, (0, 30), _fit(stat), WHITE)
        else:
            for y, line in zip((23, 30), info['standing']):  # division place, then league place; never scrolls
                draw_text(img, (0, y), _fit(line), GRAY)
        y = 38
        for r in info['results'][:1 if t == 'live' else 2]:
            mark, rest = result_line(r)
            draw_text(img, (0, y), mark, GREEN if mark == 'W' else RED if mark == 'L' else GRAY)
            draw_text(img, (6, y), _fit(rest, W - 6), WHITE)
            y += 7
        upcoming = upcoming_now(info, game)
        if upcoming:  # just the next game: when (or PLAYING NOW) and who on one line, the TV channel under it
            u, live = upcoming[0]
            who = f"{'VS' if u['home'] else '@'} {u['opp']}"
            if live:  # too wide for one line: PLAYING NOW, then who and the TV channel
                draw_text(img, (0, y), 'PLAYING NOW', YELLOW)
                if y + 7 <= FULL_H - 5:
                    draw_text(img, (0, y + 7), _fit(f"{who} {u['tv'].upper()}".strip()), GRAY)
            else:
                draw_text(img, (0, y), _fit(f"{game_when(u['date'], ctx.now)} {who}"), YELLOW)
                if u['tv'] and y + 7 <= FULL_H - 5:
                    draw_text(img, (0, y + 7), _fit(u['tv'].upper()), GRAY)
        return img
    return slide


# ---------- Event calendar: the next 7 days of games ----------

def event_calendar(ctx):
    """The next 3 days as columns: day name on top, then each game as a big logo, start time and opponent.
    (Household events join in phase 5.)"""
    days = [(ctx.now + timedelta(days=n)).date() for n in range(3)]
    by_day = {d: [] for d in days}
    for t in TEAMS:
        info, game = ctx.feeds[f'info_{t.key}'].data, ctx.feeds[t.key].data or {}
        if not info or tier(ctx, t.key) == 'off' or not game.get('in_season', True):
            continue
        for u, kind in calendar_games(info, game):  # a game stays in its day while it's on and after it's over
            when = _when(u['date']).astimezone(ctx.now.tzinfo)
            if when.date() in by_day and (kind != 'pre' or when >= ctx.now - timedelta(hours=3)):
                by_day[when.date()].append((when, t, info, u, kind))
    if not any(by_day.values()):
        return None
    img = new()
    for i, day in enumerate(days):
        cx = i * 20 + 10
        name = day.strftime('%a').upper()
        draw_text(img, (cx - text_width(name) // 2, 0), name, TEAL if day == ctx.now.date() else GRAY)
        games = sorted(by_day[day], key=lambda g: g[0])
        if not games:
            draw_text(img, (cx - 1, 27), '-', DIM)
            continue
        size = 16 if len(games) == 1 else 12  # one game gets a bigger logo
        y = 7
        for when, t, info, u, kind in games[:2]:
            team_mark(img, {'abbr': info['abbr'] or '', 'logo': info['logo']}, LEAGUE_FOLDER.get(t.key, 'team'), size,
                      cx - size // 2, y, team_color(info['color']))
            y += size + 1
            if kind == 'post':  # the result in place of the time: W 112-108 when it fits the column, else W or L
                mark = 'T' if u.get('tie') else 'W' if u.get('won') else 'L'
                hhmm = f"{mark} {u['us']}-{u['them']}" if 'us' in u else 'FINAL'
                if text_width(hhmm) > 20:
                    hhmm = mark if 'us' in u else hhmm
                color = (YELLOW if u.get('tie') else GREEN if u.get('won') else RED) if 'us' in u else GRAY
            else:
                hhmm = 'NOW' if kind == 'live' else \
                    clock_short(when).replace('NOON', '12PM').replace('M', '') if (when.hour, when.minute) != (0, 0) else ''
                color = YELLOW if kind == 'live' else WHITE
            draw_text(img, (cx - text_width(hhmm) // 2, y), hhmm, color)
            opp = f"{'' if u['home'] else '@'}{u['opp']}"
            opp = _fit(opp, 20)
            draw_text(img, (cx - text_width(opp) // 2, y + 7), opp, GRAY)
            y += 15
        if len(games) > 2:
            draw_text(img, (cx - 4, 55), f'+{len(games) - 2}', DIM)
    return img


# ---------- Tiers ----------

DEFAULT_TIER = {t.key: t.tier for t in TEAMS}
DEFAULT_NAME = {t.key: t.name for t in TEAMS}
SHORT_NAME = {t.key: t.short or t.name.upper() for t in TEAMS}
LEAGUE_FOLDER = {t.key: {'usa.1': 'mls', 'college-football': 'ncf'}.get(t.league.split('/')[-1], t.league.split('/')[-1])
                 for t in TEAMS}


def tier(ctx, key):
    return ctx.settings.get('tiers', {}).get(key) or DEFAULT_TIER.get(key, 'live')


def shows_live(ctx, key, game):
    """Live tier, every championship, and digest teams in the playoffs or a close game late."""
    if key.startswith('champ_'):
        return True
    t = tier(ctx, key)
    return t == 'live' or (t == 'digest' and (game.get('postseason') or (game.get('left') and close_late(game))))


# ---------- Final summary ----------

FINAL_LIVE_MINUTES, FINAL_HOURS = 15, 4


def summary_card(ctx, game, status):
    """Logos, the score in the middle (leader bright), the status (FINAL, HALF, END Q1) and the stat leaders taking
    turns; for a playoff game, first which game it was and the series."""
    left, right = game['left'], game['right']
    lc, rc = team_colors(left, right)
    size = 26  # big logos; the status moves down beside the stat name
    img = new()
    team_mark(img, left, game.get('league', 'team'), size, 0, 0, lc)
    team_mark(img, right, game.get('league', 'team'), size, W - size, 0, rc)
    lw, rw = (WHITE, GRAY) if left['score'] > right['score'] else (GRAY, WHITE) if right['score'] > left['score'] \
        else (WHITE, WHITE)
    ls, rs = str(left['score']), str(right['score'])
    so = (game.get('shootout') or {}) if game.get('over') else {}
    scale = 3 if max(len(ls), len(rs)) <= 2 and not so.get('kicks') else 2  # three-digit scores drop a size
    sy = 26 if so.get('kicks') else 27  # with a shootout, its score goes small under the game's
    cx = W // 2  # the score sits in the middle, a dash between: 3 - 2
    draw_right(img, cx - 4, sy, ls, lw, scale)
    ImageDraw.Draw(img).rectangle([cx - 2, sy + 2 * scale, cx + 1, sy + 2 * scale + 1], fill=GRAY)
    draw_text(img, (cx + 4, sy), rs, rw, scale)
    if so.get('kicks'):
        draw_centered(img, 37, f"{so['score'][0]}-{so['score'][1]}", YELLOW)
    draw_text(img, (0, 43), status, YELLOW)
    cats = game.get('leaders') or []
    if game.get('note') or game.get('series'):  # first turn: which game it was, and the series after it
        cats = [{'event': True}] + cats
    page = cats[_page(ctx, len(cats))] if cats else None
    if page and page.get('event'):
        for y, line in ((49, game.get('note')), (55, game.get('series'))):
            if line:
                marquee(img, ctx, (0, y), W, line, WHITE if y == 49 else GRAY, 'center')
    elif page and 'shootout' in page:  # the shootout's marks, each team's count on the right
        label_x = text_width(status) + 4
        marquee(img, ctx, (label_x, 43), W - label_x, page['label'], GRAY, 'right')
        so = page['shootout']
        window = so_window(so)
        for y, side, team, c in ((49, 'left', left, lc), (55, 'right', right, rc)):
            draw_text(img, (0, y), team['abbr'], c)
            so_marks(img, 18, y, so[side], window, 5)
            draw_right(img, W - 1, y, str(sum(so[side])), WHITE)
    elif page and 'rows' in page:  # soccer's goals, two a page: the scorer in his team's colour, the minute right
        label_x = text_width(status) + 4
        marquee(img, ctx, (label_x, 43), W - label_x, page['label'], GRAY, 'right')
        for y, (name, minute, abbr) in zip((49, 55), page['rows']):
            draw_right(img, W - 1, y, minute, WHITE)
            marquee(img, ctx, (0, y), W - text_width(minute) - 3, name, lc if abbr == left['abbr'] else rc)
    elif page:  # stat leaders take turns: points, rebounds, assists; passing, rushing, receiving...
        label_x = text_width(status) + 4
        marquee(img, ctx, (label_x, 43), W - label_x, page['label'], GRAY, 'right')
        for y, team, c in ((49, left, lc), (55, right, rc)):
            name, number = page['teams'].get(team['abbr'], ('', ''))
            if name:
                draw_right(img, W - 1, y, number, WHITE)
                marquee(img, ctx, (0, y), W - text_width(number) - 3, name, c)
    return img


def final_summary(feed_name, live):
    """The moment a game ends: logos, final score (winner bright), each team's top performer.
    It joins the regular rotation when the game ends and stays a few hours (the live slide is gone by then)."""
    def slide(ctx):
        game = ctx.feeds[feed_name].data
        if not game or not game.get('over') or not shows_live(ctx, feed_name, game):
            return None
        age = (time.time() - game.get('ended_at', time.time())) / 60
        if (age < FINAL_LIVE_MINUTES) != live or age > FINAL_HOURS * 60:
            return None
        return summary_card(ctx, game, game['final'])
    return slide


BREAK_SUMMARY_SECONDS = 150  # a break noticed later than this gets no summary (the scheduler shows it one slot)


def break_summary(feed_name):
    """At the start of a break (halftime, end of a quarter or period): where the game stands. Hockey and soccer get
    the team stats side by side, football and basketball the stat leaders. The scheduler shows it for one slot,
    then the game steps out of the live share until play resumes."""
    def slide(ctx):
        game = ctx.feeds[feed_name].data
        if (not game or not game.get('break') or not shows_live(ctx, feed_name, game)
                or time.time() - game.get('break_since', 0) > BREAK_SUMMARY_SECONDS):
            return None
        if not game.get('stats'):
            return summary_card(ctx, game, game['label'])
        left, right = game['left'], game['right']
        lc, rc = team_colors(left, right)
        img = new()
        team_mark(img, left, game.get('league', 'team'), 16, 0, 0, lc)
        team_mark(img, right, game.get('league', 'team'), 16, W - 16, 0, rc)
        draw_centered(img, 2, game['label'], YELLOW)
        draw_centered(img, 9, f"{left['score']}-{right['score']}", WHITE)
        for n, (label, a, b) in enumerate(game['stats'][:7]):
            y = 18 + n * 6
            draw_text(img, (0, y), a, lc)
            draw_right(img, W - 1, y, b, rc)
            draw_centered(img, y, label, GRAY)
        return img
    return slide


# ---------- Game preview (game day, before it starts) ----------

PREVIEW_LOGO = 24


def clock_short(t):
    if (t.hour, t.minute) == (12, 0):
        return 'NOON'
    h = t.hour % 12 or 12
    return f"{h}{'' if t.minute == 0 else f':{t.minute:02d}'}{'AM' if t.hour < 12 else 'PM'}"


def game_preview(feed_name):
    """Before a game day's kickoff: both logos, records (or the series), start time and TV channel. Playoff and
    title games are named on top."""
    def slide(ctx):
        game = ctx.feeds[feed_name].data
        if not game or game['state'] != 'pre' or not game.get('start') or not shows_live(ctx, feed_name, game):
            return None
        start = datetime.fromisoformat(game['start'].replace('Z', '+00:00')).astimezone(ctx.now.tzinfo)
        if start.date() != ctx.now.date():
            return None
        left, right = game['left'], game['right']
        lc, rc = team_colors(left, right)
        img = new()
        top = 7 if game.get('note') else 2  # a playoff or title game names itself on top: WORLD SERIES G7
        if game.get('note'):
            marquee(img, ctx, (0, 0), W, game['note'], WHITE, 'center')
        for team, x, c in ((left, 0, lc), (right, W - PREVIEW_LOGO, rc)):
            art = logo(team, game.get('league', 'team'), PREVIEW_LOGO)
            cx = x + PREVIEW_LOGO // 2
            if art:
                paste(img, art, (x, top))
                draw_text(img, (cx - text_width(team['abbr']) // 2, top + 27), team['abbr'], c)
            else:
                draw_text(img, (cx - text_width(team['abbr'], 2) // 2, top + 9), team['abbr'], c, 2)
            if team['record'] and not game.get('series'):
                draw_text(img, (cx - text_width(team['record']) // 2, top + 34), team['record'], GRAY)
        if game.get('series'):  # in a series, where it stands matters more than the season records
            draw_centered(img, top + 34, game['series'], GRAY)
        draw_centered(img, top + 9, '@' if right['home'] else 'VS', GRAY)  # our team is on the left: MIN @ DET, MIN VS GS
        when = f"{start.strftime('%a').upper()} {clock_short(start)}"
        tv = game['tv'].upper()
        if text_width(f'{when}  {tv}') <= W:
            draw_centered(img, 49, f'{when}  {tv}' if tv else when, YELLOW)
        else:
            draw_centered(img, 47, when, YELLOW)
            marquee(img, ctx, (0, 54), W, tv, YELLOW, 'center')
        return img
    return slide


# ---------- Fantasy football ----------

def _league(ctx, i):
    data = ctx.feeds['fantasy'].data
    return (data, data['leagues'][i]) if data and i < len(data['leagues']) else (None, None)


def _fit(text, width=W, scale=1):
    while text and text_width(text, scale) > width:
        text = text[:-1]
    return text


def _pts(a, b):
    """Both scores at 2x with one decimal, or whole numbers when two decimals won't fit side by side."""
    sa, sb = f'{a:.1f}', f'{b:.1f}'
    if text_width(sa, 2) + text_width(sb, 2) > W - 10:  # keep a clear gap between the two
        sa, sb = f'{a:.0f}', f'{b:.0f}'
    return sa, sb


def _page(ctx, n_pages):
    """Which page of a long list to show: pages split the slide's time evenly."""
    per = ctx.settings['seconds_per_slide'] / max(1, n_pages)
    return min(n_pages - 1, int(getattr(ctx, 'elapsed', 0) // per))


def _league_title(lg):
    name = lg['name'].upper()
    return name if text_width(name) <= W else short_name(lg['name'], W)


def fantasy_result(ctx, lg, me, opp):
    """Matchup decided: who won, the score, and Matt's top scorer. Same look as the weekly recap."""
    won = me['points'] > opp['points']
    img = new()
    draw_centered(img, 1, _league_title(lg), GRAY)
    draw_centered(img, 10, 'WON' if won else 'LOST' if me['points'] < opp['points'] else 'TIE', GREEN if won else RED, 2)
    draw_text(img, (0, 25), f"{me['points']:.1f}", TEAL)
    draw_right(img, W - 1, 25, f"{opp['points']:.1f}", CORAL)
    draw_text(img, (0, 32), lg['nick'][me['roster']], TEAL)
    draw_right(img, W - 1, 32, lg['nick'][opp['roster']], CORAL)
    top = max(me.get('starters') or [], key=lambda p: p['points'], default=None)
    if top:
        draw_text(img, (0, 44), _fit(top['name']), WHITE)
        draw_text(img, (0, 51), f"TOP {top['points']:.1f}", GRAY)
    return img


def _matchup_preview(lg, me, opp):
    """Before the week's first kickoff: each team's record, projected points, average per week, and the
    win chance. Nothing about players left to play: they all are."""
    img = new()
    d = ImageDraw.Draw(img)
    table = {t['roster']: t for t in lg['standings']}

    def record(roster):
        t = table.get(roster, {'wins': 0, 'losses': 0, 'ties': 0, 'pf': 0})
        games = t['wins'] + t['losses'] + t['ties']
        wl = f"{t['wins']}-{t['losses']}" + (f"-{t['ties']}" if t['ties'] else '')
        return wl, t['pf'] / games if games else 0

    (mwl, mavg), (owl, oavg) = record(me['roster']), record(opp['roster'])
    draw_centered(img, 1, _league_title(lg), GRAY)
    draw_text(img, (0, 9), lg['nick'][me['roster']], TEAL)
    draw_right(img, W - 1, 9, lg['nick'][opp['roster']], CORAL)
    draw_text(img, (0, 17), mwl, WHITE)
    draw_right(img, W - 1, 17, owl, WHITE)
    draw_centered(img, 28, 'PROJ', GRAY)
    draw_text(img, (0, 25), f"{me['proj']:.0f}", TEAL, 2)
    draw_right(img, W - 1, 25, f"{opp['proj']:.0f}", CORAL, 2)
    draw_centered(img, 39, 'AVG', GRAY)
    draw_text(img, (0, 39), f'{mavg:.0f}', TEAL)
    draw_right(img, W - 1, 39, f'{oavg:.0f}', CORAL)
    pct = round(me['win'] * 100)
    draw_text(img, (0, 47), f'{pct}%', TEAL)
    draw_centered(img, 47, 'WIN', GRAY)
    draw_right(img, W - 1, 47, f'{100 - pct}%', CORAL)
    split = round(W * me['win'])
    if split > 0:
        d.rectangle([0, 55, split - 1, 56], fill=TEAL)
    if split < W:
        d.rectangle([split, 55, W - 1, 56], fill=CORAL)
    return img


def fantasy_matchup(i, live):
    """Matt's matchup in one league: both scores, projected finals, players left, win chance.
    The live copy joins the live share while NFL games are on. Once the matchup is over (neither side has a starter
    left, held over two polls: fantasy.settled_over) it leaves the live share and the result screen joins the
    normal rotation, even while other games are on."""
    def slide(ctx):
        data, lg = _league(ctx, i)
        if not lg or not lg['mine']:
            return None
        me, opp = lg['mine']
        if lg.get('over'):
            return None if live else fantasy_result(ctx, lg, me, opp)
        if data['nfl_live'] != live:
            return None
        if not live and not data['week_started']:
            return _matchup_preview(lg, me, opp)
        name_y, nick_y, pts_y, proj_y, left_y, win_y, bar_y = 1, 9, 18, 32, 40, 48, 56
        img = new()
        d = ImageDraw.Draw(img)
        draw_centered(img, name_y, _league_title(lg), GRAY)
        draw_text(img, (0, nick_y), lg['nick'][me['roster']], TEAL)
        draw_right(img, W - 1, nick_y, lg['nick'][opp['roster']], CORAL)
        a, b = _pts(me['points'], opp['points'])
        draw_text(img, (0, pts_y), a, WHITE, 2)
        draw_right(img, W - 1, pts_y, b, WHITE, 2)
        draw_text(img, (0, proj_y), f"{me['proj']:.0f}", TEAL)
        draw_centered(img, proj_y, 'PROJ', GRAY)
        draw_right(img, W - 1, proj_y, f"{opp['proj']:.0f}", CORAL)
        draw_text(img, (0, left_y), str(me['left']), TEAL)
        draw_centered(img, left_y, 'TO PLAY', GRAY)
        draw_right(img, W - 1, left_y, str(opp['left']), CORAL)
        pct = min(99, max(1, round(me['win'] * 100)))  # 100% only means over, and then this screen isn't shown
        draw_text(img, (0, win_y), f'{pct}%', TEAL)
        draw_centered(img, win_y, 'WIN', GRAY)
        draw_right(img, W - 1, win_y, f'{100 - pct}%', CORAL)
        split = round(W * me['win'])
        if split > 0:
            d.rectangle([0, bar_y, split - 1, bar_y + 1], fill=TEAL)
        if split < W:
            d.rectangle([split, bar_y, W - 1, bar_y + 1], fill=CORAL)
        return img
    return slide


ROW = 6
LIST_ROWS = (FULL_H - 13) // ROW  # rows that fit under a list's two-line header: 7


def list_slide(ctx, title, subtitle, rows, upward=False, step=ROW):
    """A pinned two-line header (league name, then what the list is) over a list that scrolls down one row a
    second after a 3-second pause, then holds at the bottom (upward: from the bottom up, holding at the top). rows: [(height, draw(img, y))]. subtitle None: one line.
    step: the rows' height, so the list scrolls a whole row at a time."""
    img = new()
    draw_centered(img, 0, title, GRAY)
    if callable(subtitle):
        subtitle(img, 6)
    elif subtitle:
        draw_centered(img, 6, subtitle, DIM)
    top = 13 if subtitle else 7
    total = sum(h for h, _ in rows)
    sheet = Image.new('RGB', (W, max(total + step, 1)))
    y = 0
    for h, draw in rows:
        draw(sheet, y)
        y += h
    extra = -(-(total - (FULL_H - top)) // step) * step  # whole rows, so the top row is never cut
    offset = 0
    if extra > 0:
        speed = max(step, extra / max(1, ctx.settings['seconds_per_slide'] - 6))  # always reaches the bottom
        offset = min(extra, int(max(0.0, getattr(ctx, 'elapsed', 0) - 3) * speed) // step * step)
        if upward:  # starts at the bottom and climbs to the top (standings end on first place)
            offset = extra - offset
    img.paste(sheet.crop((0, offset, W, offset + FULL_H - top)), (0, top))
    return img


def fantasy_standings(i):
    """Standings with the playoff line; Matt's row in teal, this week's opponent's in red (none without a
    matchup: a playoff bye, the season over). Only on days without NFL games."""
    def slide(ctx):
        data, lg = _league(ctx, i)
        if not lg or data.get('game_today'):
            return None
        rows = []
        opp = lg['mine'][1]['roster'] if lg['mine'] else None
        for rank, t in enumerate(lg['standings'], 1):
            mark = TEAL if t['roster'] == lg['me'] else RED if t['roster'] == opp else None
            record = f"{t['wins']}-{t['losses']}" + (f"-{t['ties']}" if t['ties'] else '')
            def draw(img, y, rank=rank, t=t, mark=mark, record=record):
                draw_text(img, (0, y), f"{rank} {lg['nick'][t['roster']]}", mark or WHITE)
                draw_right(img, W - 1, y, record, mark or GRAY)
            rows.append((ROW, draw))
            if rank == lg['playoff_teams']:  # playoff cut
                rows.append((3, lambda img, y: [ImageDraw.Draw(img).point((x, y), DIM) for x in range(0, W, 2)]))
        return list_slide(ctx, _league_title(lg), 'STANDINGS', rows, upward=True)  # Matt, 2026-11-14
    return slide


def fantasy_recap(i):
    """Last week's result, his top 3 scorers, his record and where his score ranked in the league that week.
    Tuesday only: the week ends with Monday night's game and Sleeper finalizes it overnight, so that's its first
    24 hours."""
    def slide(ctx):
        data, lg = _league(ctx, i)
        if not lg or not lg['recap'] or data['week_started'] or ctx.now.weekday() != 1:
            return None
        r = lg['recap']
        won = r['me'] > r['opp']
        img = new()
        marquee(img, ctx, (0, 1), W, f"WEEK {data['week'] - 1} RECAP", GRAY)
        draw_text(img, (0, 10), 'WON' if won else 'LOST' if r['me'] < r['opp'] else 'TIE',
                  GREEN if won else RED, 2)
        draw_text(img, (0, 25), f"{r['me']:.1f}", TEAL)
        draw_centered(img, 25, '-', GRAY)
        draw_right(img, W - 1, 25, f"{r['opp']:.1f}", CORAL)
        for y, (name, pts) in zip((34, 40, 46), r['top']):
            pts = f'{pts:.1f}'
            marquee(img, ctx, (0, y), W - text_width(pts) - 2, name, WHITE)
            draw_right(img, W - 1, y, pts, GRAY)
        t = next((t for t in lg['standings'] if t['roster'] == lg['me']), None)
        if t:
            draw_text(img, (0, 53), f"{t['wins']}-{t['losses']}" + (f"-{t['ties']}" if t['ties'] else ''), WHITE)
        draw_right(img, W - 1, 53, f"{ordinal(r['rank'])} OF {r['teams']}", YELLOW)
        return img
    return slide


def hoops_warnings(ctx):
    """Basketball: starters ruled out of today's game who have nothing counted yet this week. Under Lock-In a
    locked starter keeps his points and an unlocked one keeps his latest game, so sitting out only costs points
    when he has neither. Bench and IR players never matter."""
    data = ctx.feeds['hoops'].data
    return [{'name': lg['name'], 'warnings': [f"{r['name']} OUT" for r in lg['players']
                                              if r.get('starter', True) and r['out'] and r['state'] == 'pre'
                                              and not r.get('counted')]}
            for lg in (data or {}).get('leagues', [])]


def lineup_warnings(ctx):
    """Starters who won't play (out, bye, empty slot) in any league, before kickoff."""
    data = ctx.feeds['fantasy'].data
    leagues = [lg for lg in (data or {}).get('leagues', []) + hoops_warnings(ctx) if lg['warnings']]
    if not leagues:
        return None
    img = new()
    if ctx.now.second % 2 == 0:  # the header blinks for attention
        draw_text(img, (0, 0), 'LINEUP', YELLOW, 2)
    y = 13
    for lg in leagues:
        if y > FULL_H - 6:
            break
        marquee(img, ctx, (0, y), W, lg['name'].upper(), GRAY)
        y += 6
        for w in lg['warnings']:
            if y > FULL_H - 6:
                break
            marquee(img, ctx, (0, y), W, w, YELLOW)
            y += 6
    return img


# ---------- Fantasy basketball (points league with lock-in) ----------

def beat_arrow(d, x, y, beat):
    """Up or down against projection; two side by side for a big beat or miss. Takes 11 pixels."""
    if not beat:
        return
    arrow, color = (up_arrow, GREEN) if beat > 0 else (down_arrow, RED)
    arrow(d, x + 6, y, color)
    if abs(beat) == 2:
        arrow(d, x, y, color)


def _hoops(ctx, i):
    data = ctx.feeds['hoops'].data
    return data['leagues'][i] if data and i < len(data['leagues']) else None


def _hoops_value(r, mine=True):
    """What a player row shows: OUT before the game, the projection (dim) before tip-off, then points: white while
    his game is on, and once it's final in his name's colour, teal for Matt's players, coral for his opponent's."""
    if r['out'] and r['state'] == 'pre':
        return 'OUT', RED
    if r['pts'] is None:
        return f"{r['proj']:.0f}", DIM
    return f"{r['pts']:.0f}", (TEAL if mine else CORAL) if r['state'] == 'post' else None


def _pre_tip_order(rc):
    """Before tip-off (to do 93): highest projection first, players ruled OUT after everyone playing."""
    return rc[0]['out'], -rc[0]['proj']


TONIGHT_ROW = ROW + 2  # the name, a gap, the game bar, a gap
BAR_TRACK, BAR_DONE = (30, 30, 34), (80, 80, 85)


def game_bar(img, y, r):
    """A line under a player's name that fills as his game goes: yellow while it's on, grey once it's over, only
    the dark track before tip-off (to do 62)."""
    d = ImageDraw.Draw(img)
    d.line([0, y, W - 1, y], fill=BAR_TRACK)
    if r['state'] == 'post':
        d.line([0, y, W - 1, y], fill=BAR_DONE)
    elif r['state'] == 'in':
        d.line([0, y, round((W - 1) * max(r['played'], 0.03)), y], fill=YELLOW)


def hoops_matchup(i):
    """Tonight, head to head: both teams' starters with a game today in one list, Matt's in teal and his opponent's
    in coral. Those who've played or are playing come first, most points first; those still to tip off follow,
    highest projection first, anyone ruled OUT at the end (to do 93). Under each name a bar shows how far his game
    has gone (to do 62). No totals: each side has a different number on tonight. Long lists scroll."""
    def slide(ctx):
        lg = _hoops(ctx, i)
        if not lg or not (lg['players'] or lg.get('opp_players')):
            return None
        both = [(r, TEAL) for r in lg['players'] if r.get('starter', True)] + [(r, CORAL) for r in lg.get('opp_players', [])]
        played = sorted([rc for rc in both if rc[0]['state'] in ('in', 'post')], key=lambda rc: -(rc[0]['pts'] or 0))
        later = sorted([rc for rc in both if rc[0]['state'] not in ('in', 'post')], key=_pre_tip_order)
        rows = []
        for r, c in played + later:
            def draw(img, y, r=r, c=c):
                value, color = _hoops_value(r, c == TEAL)
                draw_right(img, W - 1, y, value, color or WHITE)
                draw_text(img, (0, y), _fit(r['name'], W - 4 - text_width(value)), c)
                game_bar(img, y + ROW, r)
            rows.append((TONIGHT_ROW, draw))
        return list_slide(ctx, 'TONIGHT', None, rows, step=TONIGHT_ROW)
    return slide


def hoops_versus(i):
    """The week's matchup: Sleeper's running totals so far (locked games, plus each unlocked starter's latest game),
    each team's record and average a week, and the margin."""
    def slide(ctx):
        lg = _hoops(ctx, i)
        if not lg or 'my_record' not in lg:
            return None
        img = new()
        draw_text(img, (0, 0), lg['nick'][lg['me']], TEAL)
        draw_right(img, W - 1, 0, lg['nick'].get(lg['opp'], 'OPP'), CORAL)
        draw_text(img, (0, 7), f"{lg['my_pts']:.0f}", WHITE, 2)
        draw_right(img, W - 1, 7, f"{lg['opp_pts']:.0f}", WHITE, 2)
        draw_centered(img, 20, 'SO FAR', DIM)
        draw_text(img, (0, 29), lg['my_record'], WHITE)
        draw_centered(img, 29, 'RECORD', GRAY)
        draw_right(img, W - 1, 29, lg['opp_record'], WHITE)
        a, b = round(lg['my_avg']), round(lg['opp_avg'])
        draw_text(img, (0, 37), str(a), GREEN if a > b else WHITE)
        draw_centered(img, 37, 'AVG', GRAY)
        draw_right(img, W - 1, 37, str(b), GREEN if b > a else WHITE)
        margin = lg['my_pts'] - lg['opp_pts']  # no TONIGHT row (to do 22): the sides have different numbers on
        draw_centered(img, 48, f"{'UP' if margin >= 0 else 'DOWN'} {abs(margin):.0f}", TEAL if margin >= 0 else CORAL, 2)
        return img
    return slide


def _hoops_spotlight(ctx, title, title_color, fill, r, lines):
    """One player, big: a coloured title bar, the name, points at 3x with a double arrow, then detail lines."""
    img = new()
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W - 1, 12], fill=fill)
    if ctx.now.second % 2 == 0:  # the title blinks for attention
        draw_centered(img, 2, title, title_color, 2)
    draw_centered(img, 15, _fit(r['name']), WHITE)
    draw_centered(img, 22, f"{r['pts']:.0f}", YELLOW, 3)
    beat_arrow(d, W - 12, 28, 2)
    for y, (left, right, lc, rc) in zip((41, 48), lines):
        draw_text(img, (0, y), left, lc)
        draw_right(img, W - 1, y, right, rc)
    draw_centered(img, 55, games_left(r['left']), DIM)
    return img


def games_left(n):
    """His games this week after tonight's."""
    return 'LAST GAME' if n == 0 else f"{n} GAME{'S' if n != 1 else ''} LEFT"


def _hoops_picks(ctx, state):
    data = ctx.feeds['hoops'].data
    pct = ctx.settings['big_beat'] / 100
    return [r for lg in (data or {}).get('leagues', []) for r in lg['players']
            if r['state'] == state and r.get('starter', True) and big_beat(r, pct) == 2
            and (state != 'in' or (r['pts'] or 0) >= HOT_MIN)]


HOT_MIN = 15  # fantasy points a player needs before he can be HOT, however good his pace


def _hoops_live(ctx):
    """One of Matt's basketball players is in a game right now."""
    data = ctx.feeds['hoops'].data
    return any(r['state'] == 'in' for lg in (data or {}).get('leagues', []) for r in lg['players'])


def hoops_when(fn, live):
    """The same slide in the live share while one of Matt's players is playing, in the rotation the rest of the time."""
    return lambda ctx: fn(ctx) if _hoops_live(ctx) == live else None


HOT_SHOW, HOT_REST = 180, 1800  # seconds a player stays up as HOT once he qualifies, then before he can again
_hot = {}  # player id -> when he last started showing as HOT


def _hot_now(picks, now=None):
    """The HOT players to show right now: each gets a few minutes, then rests half an hour even if he stays hot."""
    now = now if now is not None else time.time()
    out = []
    for r in picks:
        since = _hot.get(r['id'])
        if since is None or now - since > HOT_SHOW + HOT_REST:
            _hot[r['id']] = since = now
        if now - since <= HOT_SHOW:
            out.append(r)
    return out


def hoops_hot(ctx):
    """An open player well ahead of his projected pace mid-game; several take turns."""
    picks = _hot_now(_hoops_picks(ctx, 'in'))
    if not picks:
        return None
    r = picks[_page(ctx, len(picks))]
    return _hoops_spotlight(ctx, 'HOT', YELLOW, (90, 50, 0), r, [
        (f"PACE {r['pts'] / max(r['played'], 0.05):.0f}", f"PROJ {r['proj']:.0f}", WHITE, GRAY),
        ('OPEN', r.get('clock', ''), YELLOW, GRAY)])


def hoops_lock(ctx):
    """A finished game well over projection: suggest locking it in."""
    picks = _hot_now([dict(r, id=f"lock:{r['id']}") for r in _hoops_picks(ctx, 'post')])  # same few-minutes-then-rest
    # rhythm as HOT: Sleeper doesn't say whether he's already locked, so don't keep asking
    if not picks:
        return None
    r = picks[_page(ctx, len(picks))]
    return _hoops_spotlight(ctx, 'LOCK?', BLUE, (0, 30, 90), r, [
        ('FINAL', f"PROJ {r['proj']:.0f}", WHITE, GRAY), (f"+{r['pts'] - r['proj']:.0f} OVER", '', GREEN, GRAY)])


# ---------- Household (phase 5) ----------

def icon(img, kind, x, y, color=None):
    """Small 7x7 code-drawn icons: heart, cake, star, cart, card."""
    d = ImageDraw.Draw(img)
    if kind == 'heart':
        c = color or RED
        d.point([(x + 1, y), (x + 2, y), (x + 4, y), (x + 5, y)], fill=c)
        d.rectangle([x, y + 1, x + 6, y + 2], fill=c)
        d.rectangle([x + 1, y + 3, x + 5, y + 3], fill=c)
        d.rectangle([x + 2, y + 4, x + 4, y + 4], fill=c)
        d.point((x + 3, y + 5), fill=c)
    elif kind == 'cake':
        d.point([(x + 1, y), (x + 3, y), (x + 5, y)], fill=YELLOW)
        d.point([(x + 1, y + 1), (x + 3, y + 1), (x + 5, y + 1)], fill=WHITE)
        d.rectangle([x, y + 2, x + 6, y + 6], fill=color or CORAL)
        d.line([(x, y + 4), (x + 6, y + 4)], fill=WHITE)
    elif kind == 'cart':
        c = color or TEAL
        d.line([(x, y), (x + 1, y), (x + 2, y + 4), (x + 6, y + 4), (x + 6, y + 1), (x + 2, y + 1)], fill=c)
        d.point([(x + 2, y + 6), (x + 5, y + 6)], fill=c)
    else:  # star
        c = color or YELLOW
        d.line([(x + 3, y), (x + 3, y + 6)], fill=c)
        d.line([(x, y + 3), (x + 6, y + 3)], fill=c)
        d.point([(x + 1, y + 1), (x + 5, y + 1), (x + 1, y + 5), (x + 5, y + 5)], fill=c)


def wrap(text, width=W, scale=1):
    """Words into lines that fit; a word too long for a line is cut."""
    lines, line = [], ''
    for word in text.upper().split():
        trial = f'{line} {word}'.strip()
        if text_width(trial, scale) <= width:
            line = trial
        else:
            if line:
                lines.append(line)
            line = _fit(word, width, scale)
    return lines + ([line] if line else [])


def _store(ctx):
    return getattr(ctx, 'household', None)


def _nws(ctx, major):
    """Active NWS alerts of one kind: major (Extreme or Severe, e.g. warnings) or minor (advisories,
    statements). Muted major alerts drop out."""
    data = ctx.feeds['nws_alerts'].data if 'nws_alerts' in ctx.feeds else None
    return [a for a in data or [] if household.is_major(a) == major and a['id'] not in getattr(ctx, 'muted', set())]


def _weather_alert(ctx, active, flashing):
    """The banner, then the alert in big letters (the kind on top, WARNING / WATCH / ADVISORY under it in its
    colour), its details, and how long it has left."""
    a = active[int(getattr(ctx, 'elapsed', 0) // 10) % len(active)]
    img = new()
    d = ImageDraw.Draw(img)
    color = RED if flashing else YELLOW
    if flashing and int(time.monotonic() * 2) % 2 == 0:
        d.rectangle([0, 0, W - 1, 12], fill=color)
        draw_centered(img, 4, 'WEATHER ALERT', (0, 0, 0))
    else:
        d.rectangle([0, 0, W - 1, 12], outline=color)
        draw_centered(img, 4, 'WEATHER ALERT', color)
    words = a['event'].upper().split()
    kind, level = ' '.join(words[:-1]) or words[-1], words[-1] if len(words) > 1 else ''
    level_color = RED if level == 'WARNING' else ORANGE if level == 'WATCH' else YELLOW
    y = 16
    if text_width(kind, 2) <= W:  # TORNADO / WATCH, two big lines
        draw_centered(img, y, kind, WHITE, 2)
        y += 13
    else:  # SEVERE THUNDERSTORM: small lines, then the big level
        for line in wrap(kind)[:2]:
            draw_centered(img, y, line, WHITE)
            y += 7
        y += 1
    if level:
        draw_centered(img, y, level, level_color, fit_scale(level, W, 2))
        y += 13
    y += 1
    for line in a['details'][:2]:
        marquee(img, ctx, (0, y), W, line, YELLOW, 'center')
        y += 7
    if a.get('ends') and y <= FULL_H - 5:
        left = int((datetime.fromisoformat(a['ends']) - ctx.now).total_seconds() // 60)
        if left > 0:
            draw_centered(img, FULL_H - 5, f"ENDS IN {left // 60}H {left % 60:02d}M" if left >= 60 else
                          f'ENDS IN {left} MIN', GRAY)
    if len(active) > 1:
        draw_text(img, (0, FULL_H - 5), f'{active.index(a) + 1}/{len(active)}', DIM)
    return img


def severe_weather(ctx):
    """Warnings take over: flashing red banner, the alert, its details."""
    active = _nws(ctx, major=True)
    return _weather_alert(ctx, active, flashing=True) if active else None


def weather_advisory(ctx):
    """Watches and advisories get a calm page in the normal rotation: no takeover."""
    active = _nws(ctx, major=False)
    return _weather_alert(ctx, active, flashing=False) if active else None


def radar(ctx):
    """During a warning: the radar loop takes its share of the screen with the alert."""
    return _radar(ctx) if _nws(ctx, major=True) else None


def radar_watch(ctx):
    """During a severe watch with no warning: the radar loop in the normal rotation."""
    data = ctx.feeds['nws_alerts'].data if 'nws_alerts' in ctx.feeds else None
    watch = any(household.is_watch(a) and household.wants_radar(a) for a in data or [])
    return _radar(ctx) if watch and not _nws(ctx, major=True) else None


def _radar(ctx):
    """The last hour of radar up to NOW, then the next hour of the HRRR model's forecast (times in orange, FCST),
    looping; Shakopee is the blinking white dot in the middle."""
    data = ctx.feeds['radar'].data
    if not data or not data['frames']:
        return None
    frames = data['frames']
    now_k = data.get('future_from', len(frames)) - 1  # the newest real frame
    order = list(range(now_k + 1)) + [now_k] * 3 + list(range(now_k + 1, len(frames))) + [len(frames) - 1] * 2
    k = order[int(getattr(ctx, 'elapsed', 0) * 2) % len(order)]  # half a second a frame; hold on NOW and the end
    img = new()
    img.paste(frames[k].resize((W, FULL_H)), (0, 0))
    d = ImageDraw.Draw(img)
    if int(time.monotonic() * 2) % 2 == 0:
        d.rectangle([W // 2 - 1, FULL_H // 2 - 1, W // 2, FULL_H // 2], fill=WHITE)
    d.rectangle([0, 0, text_width('RADAR') + 1, 6], fill=(0, 0, 0))  # labels stay readable over the echoes
    draw_text(img, (0, 0), 'RADAR', GRAY)
    times = data.get('times') or []
    if k < len(times):  # each frame's time, bottom left, and NOW on the newest; dots show where in the loop
        t = datetime.fromisoformat(times[k].replace('Z', '+00:00')).astimezone(ctx.now.tzinfo)
        stamp = f"{t.hour % 12 or 12}:{t.minute:02d}{'A' if t.hour < 12 else 'P'}"
        future = k > now_k
        d.rectangle([0, FULL_H - 7, text_width(stamp) + 1, FULL_H - 1], fill=(0, 0, 0))
        draw_text(img, (0, FULL_H - 6), stamp, ORANGE if future else WHITE)
        tag = 'FCST' if future else 'NOW' if k == now_k else ''
        if tag:  # NOW on the newest real frame; FCST on the model's forecast after it
            d.rectangle([W - text_width(tag) - 2, FULL_H - 7, W - 1, FULL_H - 1], fill=(0, 0, 0))
            draw_right(img, W - 1, FULL_H - 6, tag, ORANGE if future else YELLOW)
        for n in range(len(frames)):
            x = W - 2 - (len(frames) - n) * 3
            d.point((x, 1), WHITE if n == k else ORANGE if n > now_k else DIM)
    return img


def reminder(ctx):
    """Matt's repeating reminders (to do 94), all day on their days, in the message look. Several on one day take
    turns through the slide's time."""
    store = _store(ctx)
    todays = household.reminders_on(store, ctx.now.date()) if store else []
    if not todays:
        return None
    r = todays[_page(ctx, len(todays))]
    text, typed = emoji.split(r['text'])
    return message_card(text, r.get('picture') or typed)


MESSAGE_SLOTS = 5


def message(slot):
    """Messages Matt sent from the console, until each expires (no timer shown). Each has its own slot in the
    rotation, so several are shuffled in apart from each other; past MESSAGE_SLOTS, a slot's messages take turns."""
    return lambda ctx: _message(ctx, slot)


def _message(ctx, slot):
    store = _store(ctx)
    msgs = (household.live_messages(store, ctx.now) if store else [])[slot::MESSAGE_SLOTS]
    if not msgs:
        return None
    m = msgs[int(getattr(ctx, 'elapsed', 0) // 10) % len(msgs)]
    text, typed = emoji.split(m['text'])
    pic = emoji.OLD.get(m.get('picture') or '', m.get('picture') or '')
    return message_card(text, '' if pic == 'none' else pic or typed)


def message_card(text, pic):
    """A message (to do 67): the emoji as big as fits (up to 40 pixels) over the words, the two centred together
    as one block. Big letters when the words fit in two lines of them, small ones otherwise. The emoji is centred
    by the middle of its colour (emoji.centre_x)."""
    img = new()
    lines = wrap(text, W, 2)
    scale = 2 if lines and len(lines) <= 2 and all(text_width(l, 2) <= W for l in lines) else 1
    if scale == 1:
        lines = wrap(text)
    step = 11 if scale == 2 else 6
    lines = lines[:(FULL_H + 1) // step]
    th = len(lines) * step - 1 if lines else -3  # no words: no gap under the emoji either
    room = FULL_H - th - 5
    art = emoji.picture(pic, min(40, room)) if room >= 10 else None
    y = (FULL_H - ((art.height + 3) if art else 0) - th) // 2
    if art:
        paste(img, art, (emoji.centre_x(art, W), y))
        y += art.height + 3
    for line in lines:
        draw_centered(img, y, line, WHITE, scale)
        y += step
    return img


def countdown(ctx):
    """Birthdays, anniversaries and other dates within 30 days, then a celebration on the day (to do 66; the art is
    in pixel/countdowns.py). Several take turns, 10 seconds each. Christmas has its own slide."""
    store = _store(ctx)
    today = ctx.now.date()
    entries = []
    for c in (store or {}).get('countdowns', []):
        when, years = countdowns.when_of(c, today)
        if when and 0 <= (when - today).days <= 30:
            entries.append(((when - today).days, c['name'], c, when, years))
    if not entries:
        return None
    days, name, c, when, years = sorted(entries, key=lambda e: e[:2])[int(getattr(ctx, 'elapsed', 0) // 10) % len(entries)]
    frames = countdowns.frames(name, c['type'], when, years, days, c.get('picture', ''))
    if len(frames) > 1:  # 1 day to go, and the day: a loop
        ctx.intro = (('countdown', c['id'], days, getattr(ctx, 'slot', 0)), list(frames), countdowns.MS, True)
        return frames[int(getattr(ctx, 'elapsed', 0) * 1000 / countdowns.MS) % len(frames)]
    img = frames[0].copy()
    shown = countdowns.shown_name(name)
    if text_width(shown) > W:  # too wide for the top line: it scrolls
        ImageDraw.Draw(img).rectangle([0, 0, W - 1, 5], fill=(0, 0, 0))
        marquee(img, ctx, (0, 0), W, shown, WHITE)
    return img


def christmas(ctx):
    """Christmas (to do 91), its own slide with its own switch: from 25 days out (Nov 30) the scene fills in a little
    each day; on Christmas Day a loop. The console's preview can force any day (ctx.preview_days)."""
    if not _on(ctx, 'christmas'):
        return None
    today = ctx.now.date()
    days = getattr(ctx, 'preview_days', None)
    if days is None:
        days = (date(today.year, 12, 25) - today).days
    if not 0 <= days <= 25:
        return None
    if days:
        return countdowns.christmas_countdown(days)
    frames = countdowns.christmas_day_frames()
    ctx.intro = (('christmas', getattr(ctx, 'slot', 0)), list(frames), countdowns.MS, True)
    return frames[int(getattr(ctx, 'elapsed', 0) * 1000 / countdowns.MS) % len(frames)]


def holiday(ctx):
    """Day-of holidays. The Fourth of July gets a waving flag and heavy fireworks."""
    name = household.holiday_today(ctx.now.date())
    if not name or (name == 'CHRISTMAS' and _on(ctx, 'christmas')):  # the Christmas slide has the day (to do 91)
        return None
    img = new()
    d = ImageDraw.Draw(img)
    t = time.monotonic()
    if name == 'FOURTH OF JULY':
        for row in range(7):
            for x in range(28):
                y = 6 + row * 2 + round(math.sin(t * 4 + x / 4))
                d.line([(16 + x, y), (16 + x, y + 1)], fill=RED if row % 2 == 0 else WHITE)
        d.rectangle([16, 6, 27, 13], fill=BLUE)
        for k in range(6):
            cx, cy = (8, 30, 52, 18, 42, 30)[k], (8, 4, 8, 24, 24, 26)[k]
            r = (t * 8 + k * 3) % 10
            for a in range(8):
                d.point((cx + r * math.cos(a * math.pi / 4), cy + r * math.sin(a * math.pi / 4)),
                        [RED, WHITE, BLUE][k % 3])
    else:
        for k in range(24):
            d.point(((k * 41) % W, (k * 17 + int(t * 15)) % 30), [YELLOW, TEAL, CORAL, WHITE, GREEN][k % 5])
    words = wrap(name)
    y = 38 if len(words) == 1 else 34
    if name != 'MEMORIAL DAY':
        draw_centered(img, y - 9, 'HAPPY', TEAL)
    for i, l in enumerate(words[:3]):
        draw_centered(img, y + i * 8, l, YELLOW)
    return img


def new_years_eve(ctx):
    """From 11:50 PM on December 31: minutes and seconds, giant popping numbers for the last 10, then HAPPY NEW
    YEAR with fireworks and confetti at midnight, for two minutes. Timed from the clock a little early
    (EARLY) so Wi-Fi delay doesn't make it late."""
    now = ctx.now + timedelta(seconds=EARLY)
    midnight = datetime(now.year + (now.month == 12), 1, 1, tzinfo=now.tzinfo)
    left = (midnight - now).total_seconds()
    since = (now - datetime(now.year, 1, 1, tzinfo=now.tzinfo)).total_seconds()
    img = new()
    if 0 < left <= 600:
        secs = math.ceil(left)
        if secs <= 10:
            pop = left - int(left)  # each number starts big and settles
            draw_centered(img, 8, str(secs), YELLOW if secs > 3 else RED, 6 if pop > 0.7 else 5)
        else:
            draw_centered(img, 6, 'NEW YEAR IN', GRAY)
            draw_centered(img, 22, f'{secs // 60}:{secs % 60:02d}', WHITE, 3)
        return img
    if now.month == 1 and now.day == 1 and since < 120:
        d = ImageDraw.Draw(img)
        t = since
        for k in range(3):
            cx, cy, r = (12, 30, 48)[k], (12, 8, 12)[k], (t * 9 + k * 4) % 12
            for a in range(10):
                d.point((cx + r * math.cos(a * math.pi / 5), cy + r * math.sin(a * math.pi / 5)), [YELLOW, TEAL, CORAL][k])
        for k in range(30):
            d.point(((k * 37) % W, (k * 13 + int(t * 25)) % FULL_H), [YELLOW, TEAL, CORAL, WHITE][k % 4])
        draw_centered(img, 24, 'HAPPY', WHITE, 2)
        draw_centered(img, 36, 'NEW YEAR', YELLOW)
        draw_centered(img, 44, str(now.year), TEAL, 2)
        return img
    return None


EARLY = 0.3  # seconds: frames are timed this far ahead to cover the trip to the Pixoo


def timer_slide(ctx):
    """The console's timer (to do 92, drawn in pixel/timer.py). The engine shows it full time when it stays on
    screen, and always for the last 30 seconds and the minute of ALL DONE!; otherwise it takes turns in the rotation.
    It goes to the board as GIFs, one for each 5 seconds (the sand falling in the last 5 minutes), then ALL DONE!
    as one looping GIF."""
    t = getattr(ctx, 'timer', None)
    p = timer.phase(t, ctx.now)
    if not p:
        return None
    if p == 'done':
        fs = timer.done_frames()
        ctx.intro = (('timer_done', t['end']), list(fs), timer.DONE_MS, True)
        return fs[int(time.monotonic() * 1000 / timer.DONE_MS) % len(fs)]
    chunk, fs = timer.loop(timer.left(t, ctx.now), min(timer.LAST, round(t['total'])))
    ctx.intro = (('timer', t['end'], chunk, getattr(ctx, 'slot', 0)), fs, timer.MS, True)  # a GIF every 5 seconds
    return fs[0]


SHORT_WORDS = {'APPOINTMENT': 'APPT', 'DOCTOR': 'DR', "DOCTOR'S": 'DR', 'PRACTICE': 'PRAC'}  # question 57's rules
FILLER = {'THE'}  # not WITH: PHOTOS WITH SANTA reads badly as PHOTOS SANTA


def short_title(title):
    """A calendar title cut down by simple rules (question 57: no AI): no emoji, nothing in brackets, not the place
    after a dash, short forms for long words, no filler words."""
    t = re.sub(r'\(.*?\)|\[.*?\]', '', title)
    t = re.split(r'\s[–—-]\s', t)[0]
    words = [SHORT_WORDS.get(w, w) for w in _plain(t).split() if w not in FILLER]
    return ' '.join(words) or _plain(title)


AGENDA_DAYS, AGENDA_TOP = 5, 20  # Matt: 5 days, not 7; the list starts under the strip


def agenda(ctx):
    """This week (to do 56): a strip of the next 5 days with a dot for each event, today in teal; one day is lit at
    a time with its events under the strip (the time in yellow, the title on up to two lines). Days with nothing on
    are skipped, and a day with more than fits takes two turns; the slide's time is split between them. Events come
    from the subscribed calendars, plus Matt's reminders (in green, with their emoji) and countdowns. Has its own switch, off for now."""
    if not _on(ctx, 'agenda'):
        return None
    store = _store(ctx)
    today = ctx.now.date()
    end = today + timedelta(days=AGENDA_DAYS)
    rows = []  # (day, all-day first, start, time text, title, icon, a reminder's emoji)
    events = (ctx.feeds['subscribed'].data or {}).get('events', []) if 'subscribed' in ctx.feeds else []
    for e in events:
        when = datetime.fromisoformat(e['start'])
        if today <= when.date() < end:
            hhmm = '' if e['all_day'] else clock_short(when).replace('NOON', '12PM').replace('M', '')
            rows.append((when.date(), not e['all_day'], when.timetz().isoformat(), hhmm, short_title(e['title']), None, None))
    if store is not None:
        for i in range(AGENDA_DAYS):
            day = today + timedelta(days=i)
            for r in household.reminders_on(store, day):
                text, typed = emoji.split(r['text'])
                rows.append((day, False, '', '', text.upper(), 'remind', r.get('picture') or typed))
        for c in store['countdowns']:
            when, _ = countdowns.when_of(c, today)
            if when and today <= when < end:
                rows.append((when, False, '', '', c['name'].upper(), {'birthday': 'cake', 'anniversary': 'heart'}.get(c['type'], 'star'), None))
    if not rows:
        return None
    rows.sort(key=lambda r: r[:3])
    steps = []  # (day, its events on this turn): a day too full for the list takes two turns or more
    for day in sorted({r[0] for r in rows}):
        todays = [r for r in rows if r[0] == day]
        tx = max([text_width(r[3]) for r in todays] + [7]) + 3  # the titles' column, past the widest time or icon
        page, y = [], AGENDA_TOP
        for r in todays:
            h = 6 * len(wrap(r[4], W - tx)[:2]) + 2
            if page and y + h - 2 > FULL_H:
                steps.append((day, page, tx))
                page, y = [], AGENDA_TOP
            page.append(r)
            y += h
        steps.append((day, page, tx))
    day, page, tx = steps[_page(ctx, len(steps))]
    img = new()
    d = ImageDraw.Draw(img)
    for i in range(AGENDA_DAYS):
        dd = today + timedelta(days=i)
        x = 4 + i * 11
        if dd == day:
            d.rectangle([x - 2, 0, x + 4, 15], fill=(25, 60, 55))
        draw_text(img, (x, 1), dd.strftime('%a')[0], TEAL if dd == day else WHITE if i == 0 else GRAY)
        for k, r in enumerate([r for r in rows if r[0] == dd][:4]):
            d.point((x + (k % 2) * 2, 8 + (k // 2) * 2), fill=GREEN if r[5] == 'remind' else YELLOW)
    d.line([(0, 17), (W - 1, 17)], fill=(40, 40, 52))
    y = AGENDA_TOP
    for _, _, _, hhmm, title, kind, pic in page:
        lines = wrap(title, W - tx)[:2]
        art = emoji.picture(pic, 7) if kind == 'remind' else None
        if art:
            paste(img, art, (0, y - 1))
        elif kind and kind != 'remind':
            icon(img, kind, 0, y - 1)
        elif hhmm:
            draw_text(img, (0, y), hhmm, YELLOW)
        for k, line in enumerate(lines):
            draw_text(img, (tx, y + k * 6), line, GREEN if kind == 'remind' else WHITE)
        y += 6 * len(lines) + 2
    return img


# ---------- Extras (phase 6) ----------

def _on(ctx, feature):
    return ctx.settings.get(feature, True)


def _plain(text):
    """Song titles and artists in the display font: accents dropped, & as +, capitals."""
    return unicodedata.normalize('NFKD', text.replace('&', '+')).encode('ascii', 'ignore').decode().upper()


def now_playing(ctx):
    """While music plays on Matt's Spotify: the album cover, the song, the artist and how far in it is."""
    s = ctx.feeds['spotify'].data if 'spotify' in ctx.feeds else None
    if not s or not s['is_playing'] or not _on(ctx, 'spotify'):
        return None
    img = new()
    d = ImageDraw.Draw(img)
    if s['art']:
        img.paste(s['art'], ((W - s['art'].width) // 2, 0))
    marquee(img, ctx, (0, 39), W, _plain(s['title']), WHITE, 'center')
    marquee(img, ctx, (0, 46), W, _plain(s['artist']), TEAL, 'center')
    if s['duration_ms']:
        pos = min(s['duration_ms'], s['progress_ms'] + (time.time() - s['fetched_at']) * 1000)
        d.rectangle([0, 55, W - 1, 56], fill=(40, 40, 40))
        d.rectangle([0, 55, round((W - 1) * pos / s['duration_ms']), 56], fill=GREEN)
    return img


def photo(ctx):
    """A random photo from the folder, cropped to faces, filling the screen. A new one each time it comes up
    (the scheduler drops one in every few slides)."""
    data = ctx.feeds['photos'].data if 'photos' in ctx.feeds else None
    if not data or not _on(ctx, 'photos'):
        return None
    pick = random.Random(getattr(ctx, 'slot', 0)).choice(data)  # steady for its whole turn, different next time
    return pick['image'].copy()


def sparkline(img, box, prices, prev, color):
    """Prices as a line, with the close before them as a dotted line."""
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    if len(prices) < 2:
        return
    lo, hi = min(prices + [prev]), max(prices + [prev])
    span = (hi - lo) or 1
    y_of = lambda v: y1 - (v - lo) / span * (y1 - y0)
    for x in range(x0, x1 + 1, 2):
        d.point((x, y_of(prev)), DIM)
    step = (len(prices) - 1) / (x1 - x0)
    d.line([(x0 + i, y_of(prices[min(len(prices) - 1, round(i * step))])) for i in range(x1 - x0 + 1)], fill=color)


def stocks(month):
    """S&P 500 and VTI, then Matt's own: value, percent change (green up, red down) and a sparkline, for today or the last month."""
    def slide(ctx):
        data = ctx.feeds['stocks'].data if 'stocks' in ctx.feeds else None
        if not data or not _on(ctx, 'stocks') or (month and not data[0].get('month')):
            return None
        traded = data[0].get('last_trade')
        if not month and traded and datetime.fromtimestamp(traded, ctx.now.tzinfo).date() != ctx.now.date():
            return None  # no trading yet today: a weekend, a holiday, or before the open (to do 24)
        img = new()
        draw_centered(img, 0, '1 MONTH' if month else 'TODAY', GRAY)
        pages = [data[i:i + 2] for i in range(0, len(data), 2)]  # two to a page; Matt's own take turns (to do 74)
        for i, st in enumerate(pages[_page(ctx, len(pages)) if len(pages) > 1 else 0]):
            y = 7 + i * 27
            span = st['month'] if month else st
            color = GREEN if span['change'] >= 0 else RED
            draw_text(img, (0, y), st['name'], GRAY)
            draw_right(img, W - 1, y, f"{'+' if span['change'] >= 0 else ''}{span['change']:.2f}%", color)
            draw_text(img, (0, y + 7), f"{st['price']:.0f}" if st['price'] >= 1000 else f"{st['price']:.2f}", WHITE, 2)
            sparkline(img, (0, y + 18, W - 1, y + 25), span['prices'], span['prev'], color)
        return img
    return slide


def news(ctx):
    """One picked headline wrapped across a few lines, with its source and age; they take turns."""
    data = ctx.feeds['news'].data if 'news' in ctx.feeds else None
    if not data or not _on(ctx, 'news'):
        return None
    item = data[int(getattr(ctx, 'elapsed', 0) // 10 + getattr(ctx, 'cycle', 0)) % len(data)]
    img = new()
    draw_text(img, (0, 0), _fit(item['source']), TEAL if item['kind'] == 'local' else YELLOW if item['kind'] == 'sports' else BLUE)
    lines = wrap(item['title'])
    for i, line in enumerate(lines[:7]):
        draw_text(img, (0, 8 + i * 7), line, WHITE)
    mins = max(0, int((ctx.now.timestamp() - item['time']) // 60))
    age = f'{mins} MIN AGO' if mins < 60 else f'{mins // 60} HR AGO'
    draw_right(img, W - 1, FULL_H - 5, age, DIM)
    return img


def mn_history(ctx):
    """This day in Minnesota history: the date, the year, and a short entry. Skipped on days with nothing good."""
    data = ctx.feeds['history'].data if 'history' in ctx.feeds else None
    if not data or not data.get('pick') or data['date'] != ctx.now.date().isoformat() or not _on(ctx, 'mn_history'):
        return None
    img = new()
    draw_centered(img, 0, 'MN HISTORY', TEAL)
    draw_centered(img, 7, f"{ctx.now.strftime('%b %-d').upper()}, {data['pick']['year']}", YELLOW)
    for i, line in enumerate(wrap(data['pick']['text'])[:6]):
        draw_centered(img, 16 + i * 7, line, WHITE)
    return img


SLIDES = {
    'clock': (big_clock, ()),
    'clock_disc': (disc_clock, ()),
    'clock_flip': (flip_clock, ()),
    'clock_book': (book_clock, ()),
    'weather': (weather_now, ('weather',)),
    'forecast': (forecast, ('weather',)),
    'lineup': (lineup_warnings, ('fantasy', 'hoops')),
    'hoops_lock': (hoops_when(hoops_lock, False), ('hoops',)),
    'hoops_lock_live': (hoops_when(hoops_lock, True), ('hoops',)),
    'hoops_hot': (hoops_hot, ('hoops',)),
    'severe': (severe_weather, ('nws_alerts',)),
    'advisory': (weather_advisory, ('nws_alerts',)),
    'radar': (radar, ('radar',)),
    'radar_watch': (radar_watch, ('radar',)),
    'nye': (new_years_eve, ()),
    'timer': (timer_slide, ()),
    'reminder': (reminder, ()),
    'message': (message(0), ()),
    'countdown': (countdown, ()),
    'skol_cheese': (skol_cheese, ('vikings',)),
    'holiday': (holiday, ()),
    'christmas': (christmas, ()),
    'agenda': (agenda, ('subscribed',)),
    'photo': (photo, ('photos',)),
    'spotify': (now_playing, ('spotify',)),
    'stocks': (stocks(False), ('stocks',)),
    'stocks_month': (stocks(True), ('stocks',)),
    'news': (news, ('news',)),
    'mn_history': (mn_history, ('history',)),
}
def preview(q, now):
    """A slide drawn from what's in a console form, before it's saved. q: the form as a dict, with kind."""
    kind = q.get('kind')
    if kind == 'message':
        text, typed = emoji.split(q.get('text', ''))
        return message_card(text, q.get('picture') or typed)
    if kind == 'countdown':  # the look at a given number of days to go, from the countdown form
        c = {'name': q.get('name') or 'NAME', 'type': q.get('type', 'other'), 'date': q['date']}
        when, years = countdowns.when_of(c, now.date())
        frames = countdowns.frames(c['name'], c['type'], when or date.fromisoformat(c['date']), years,
                                   max(0, min(30, int(q.get('days', 12)))), q.get('picture', ''))
        return frames[len(frames) // 3]  # a moment mid-hop, mid-confetti
    if kind == 'christmas':  # a day of the Christmas scene, from Settings
        days = max(0, min(25, int(q.get('days', 12))))
        return countdowns.christmas_countdown(days) if days else countdowns.christmas_day_frames()[8]
    raise ValueError('no such preview')


for _i in range(1, MESSAGE_SLOTS):
    SLIDES[f'message{_i}'] = (message(_i), ())
for _i in range(3):  # up to three fantasy football leagues
    SLIDES[f'fantasy{_i}'] = (fantasy_matchup(_i, live=False), ('fantasy',))
    SLIDES[f'fantasy{_i}_live'] = (fantasy_matchup(_i, live=True), ('fantasy',))
    SLIDES[f'standings{_i}'] = (fantasy_standings(_i), ('fantasy',))
    SLIDES[f'recap{_i}'] = (fantasy_recap(_i), ('fantasy',))
for _name, _fn in (('hoops0', hoops_matchup(0)), ('hoops_vs0', hoops_versus(0))):  # the spec's one basketball league
    SLIDES[_name] = (hoops_when(_fn, False), ('hoops',))
    SLIDES[f'{_name}_live'] = (hoops_when(_fn, True), ('hoops',))
GAME_FEEDS = [t.key for t in TEAMS] + [f'champ_{c[0]}' for c in CHAMPIONSHIPS]
for _k in GAME_FEEDS:
    SLIDES[_k] = (live_game(_k), (_k,))
    SLIDES[f'{_k}_preview'] = (game_preview(_k), (_k,))
    SLIDES[f'{_k}_final_live'] = (final_summary(_k, live=True), (_k,))
    SLIDES[f'{_k}_final'] = (final_summary(_k, live=False), (_k,))
    SLIDES[f'{_k}_break'] = (break_summary(_k), (_k,))
SLIDES['calendar'] = (event_calendar, tuple(f'info_{t.key}' for t in TEAMS))
for _t in TEAMS:
    SLIDES[f'{_t.key}_team'] = (team_page(_t.key), (f'info_{_t.key}',))
for _k in [t.key for t in TEAMS if t.sport == 'baseball'] + ['champ_mlb']:
    SLIDES[f'{_k}_pitches'] = (pitch_tracker(_k), (_k,))
    SLIDES[f'{_k}_linescore'] = (linescore(_k), (_k,))
# a just-ended final is a regular rotation slide: with nothing else live it would otherwise fill 9 slides in 10
LIVE = set(GAME_FEEDS) | {f'fantasy{_i}_live' for _i in range(3)} | {k for k in SLIDES if k.endswith(('_pitches', '_linescore', '_break'))} | \
    {'hoops0_live', 'hoops_vs0_live', 'hoops_hot', 'hoops_lock_live'} | \
    {'severe', 'radar'}  # severe weather takes the live share while an alert is on  # slides that get the live share of screen time


def stale_frame(img, bottom=SIZE - 1):
    """Red frame and '!' badge: this slide's data stopped updating. Hugs the slide's own area."""
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 63, bottom], outline=RED)
    d.rectangle([58, 0, 63, 7], fill=RED)
    draw_text(img, (60, 1), '!', WHITE)
    return img
