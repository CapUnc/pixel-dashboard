"""Countdown art (to do 66): one look for every countdown, drawn on the 60 x 60 slide canvas.

- 2 to 30 days: a tear-off calendar page, the days left big and centred between the red band and DAYS. Under it
  what it is and the detail: BIRTHDAY / TURNS 4, ANNIVERSARY / 9 YEARS, or for Other the weekday and the date.
- 1 day: the page hops and shakes, over BIRTHDAY / TOMORROW! (Other: just TOMORROW!).
- The day: a birthday cake with a candle a year, two linked rings for an anniversary, fireworks with TODAY! for
  anything else (with its emoji in the middle when it has one).
The moving ones are N frames at MS each that loop seamlessly: every motion repeats a whole number of times."""
import math
from datetime import date
from functools import lru_cache

from PIL import Image, ImageDraw

from . import emoji
from .font import draw_centered, text_width
from .household import next_date, ordinal

W = 60
N, MS = 20, 100
WHITE, GRAY, DIM = (255, 255, 255), (160, 160, 160), (110, 110, 110)
TEAL, CORAL, BLUE = (47, 211, 176), (255, 122, 89), (90, 160, 255)
YELLOW, RED, ORANGE = (255, 210, 74), (255, 50, 50), (255, 140, 30)
PINK, GOLD, PAPER, INK = (255, 120, 190), (255, 200, 60), (235, 235, 235), (40, 40, 40)
TAU = 2 * math.pi


def when_of(c, today):
    """(the date it falls on next, the years it marks) for a countdown from the console."""
    born = date.fromisoformat(c['date'])
    when = next_date(born, today) if c['type'] in ('birthday', 'anniversary') else born
    return when, (when.year - born.year if when else 0)


def shown_name(name):
    return name.upper().replace(' AND ', ' + ')  # MATT + MADDIE, as on the mock-ups


def _fit(text, width=W):
    while text and text_width(text) > width:
        text = text[:-1]
    return text


def _lines(text, scale, width=W):
    lines, line = [], ''
    for word in text.split():
        trial = f'{line} {word}'.strip()
        if text_width(trial, scale) <= width:
            line = trial
        else:
            if line:
                lines.append(line)
            line = word
    return lines + ([line] if line else [])


def _page(img, month, days):
    """The calendar page, rows 8 to 46: the red band (8-15), 2 rows, the number (18-37), 2 rows, DAYS (40-44)."""
    d = ImageDraw.Draw(img)
    d.rectangle([12, 8, 47, 46], fill=PAPER)
    d.rectangle([12, 8, 47, 15], fill=RED)
    d.point([(x, 7) for x in (18, 29, 30, 41)], fill=GRAY)  # the rings it hangs from
    draw_centered(img, 9, month, WHITE)
    draw_centered(img, 18, str(days), INK, 4)
    draw_centered(img, 40, 'DAY' if days == 1 else 'DAYS', (90, 90, 90))


def _under(kind, when, years):
    """The two lines under the page: what it is, then the detail."""
    if kind == 'birthday':
        return ('BIRTHDAY', TEAL), (f'TURNS {years}', GRAY)
    if kind == 'anniversary':
        return ('ANNIVERSARY', PINK), (f'{years} YEARS', GRAY)
    return (when.strftime('%A').upper(), YELLOW), (when.strftime('%B %-d').upper(), GRAY)


def leading_up(name, kind, when, years, days):
    img = Image.new('RGB', (W, W))
    draw_centered(img, 0, _fit(name), WHITE)  # the slide scrolls a name too wide for this (marquee)
    _page(img, when.strftime('%b').upper(), days)
    (a, ca), (b, cb) = _under(kind, when, years)
    draw_centered(img, 48, a, ca)
    draw_centered(img, 54, b, cb)
    return img


def tomorrow(name, kind, when, t):
    """1 day to go: the page hops (2 pixels, so its rings clear the name) and shakes, two hops a loop."""
    img = Image.new('RGB', (W, W))
    draw_centered(img, 0, _fit(name), WHITE)
    page = Image.new('RGB', (W, W))
    _page(page, when.strftime('%b').upper(), 1)
    page = page.crop((10, 6, 50, 48))
    hop = round(-2 * abs(math.sin(t * 2 * TAU)))
    shake = (0, 1, 0, -1)[int(t * 16) % 4]
    img.paste(page, (10 + shake, 6 + hop))
    if kind in ('birthday', 'anniversary'):
        (a, ca), _ = _under(kind, when, 0)
        draw_centered(img, 48, a, ca)
        draw_centered(img, 54, 'TOMORROW!', YELLOW)
    else:  # the name on top already says what it is
        draw_centered(img, 51, 'TOMORROW!', YELLOW)
    return img


def _confetti(d, t, n, top, bottom):
    for k in range(n):
        x = (k * 37 + round(4 * math.sin(t * TAU + k))) % W
        y = top + (k * 23 + int(t * (bottom - top))) % (bottom - top)
        d.point((x, y), fill=[YELLOW, TEAL, CORAL, WHITE, PINK][k % 5])


def _cake(d, x, y, candles, t, w=28):
    """A two-layer cake on a plate, a candle a year (up to 8), the flames flickering."""
    d.rectangle([x, y + 10, x + w - 1, y + 21], fill=CORAL)
    d.rectangle([x + 3, y + 4, x + w - 4, y + 10], fill=PINK)
    d.line([(x + 3, y + 4), (x + w - 4, y + 4)], fill=WHITE)  # icing
    d.point([(k, y + 5) for k in range(x + 3, x + w - 3, 3)], fill=WHITE)
    d.line([(x, y + 10), (x + w - 1, y + 10)], fill=WHITE)
    d.point([(k, y + 11) for k in range(x, x + w, 3)], fill=WHITE)
    d.line([(x, y + 15), (x + w - 1, y + 15)], fill=YELLOW)
    d.line([(x - 2, y + 22), (x + w + 1, y + 22)], fill=GRAY)  # the plate
    n, span = min(candles, 8), w - 10
    for i in range(n):
        cx = x + 5 + (round(i * span / (n - 1)) if n > 1 else span // 2)
        d.line([(cx, y), (cx, y + 3)], fill=[TEAL, YELLOW, WHITE, BLUE][i % 4])
        d.point((cx, y - 1), fill=YELLOW)
        if (i + int(t * 12)) % 3:
            d.point((cx, y - 2), fill=ORANGE)


def _big_name(img, name, y):
    """The name in big letters when it fits, else small."""
    if text_width(name, 2) <= W:
        draw_centered(img, y, name, WHITE, 2)
    else:
        draw_centered(img, y + 2, _fit(name), WHITE)


def birthday_day(name, years, t):
    img = Image.new('RGB', (W, W))
    d = ImageDraw.Draw(img)
    _confetti(d, t, 14, 0, 40)
    draw_centered(img, 1, f'HAPPY {ordinal(years)}', TEAL)
    draw_centered(img, 8, 'BIRTHDAY', TEAL)
    _cake(d, 16, 19, years, t)
    _big_name(img, name, 46)
    return img


def _heart(d, cx, top, r, color):
    d.ellipse([cx - 2 * r, top, cx, top + 2 * r], fill=color)
    d.ellipse([cx, top, cx + 2 * r, top + 2 * r], fill=color)
    d.polygon([(cx - 2 * r, top + r + 1), (cx + 2 * r, top + r + 1), (cx, top + 4 * r - 1)], fill=color)


def anniversary_day(name, years, t):
    """Two linked gold rings with a diamond, small hearts floating up the sides."""
    img = Image.new('RGB', (W, W))
    d = ImageDraw.Draw(img)
    for k in range(6):
        y = 44 - ((t * 28 + k * 9) % 28)
        x = (3, 56, 6, 53, 2, 57)[k] + round(math.sin(t * TAU + k))
        _heart(d, x, round(y), 1, (PINK, RED)[k % 2])
    draw_centered(img, 1, f'HAPPY {ordinal(years)}', PINK)
    draw_centered(img, 8, 'ANNIVERSARY', PINK)
    for cx in (22, 38):
        d.ellipse([cx - 11, 20, cx + 11, 42], outline=GOLD, width=2)
    d.arc([27, 20, 49, 42], 145, 215, fill=GOLD, width=2)  # the right ring passes over the left one
    d.polygon([(20, 16), (24, 16), (25, 18), (22, 20), (19, 18)], fill=(190, 235, 255))  # the diamond
    sp = int(t * 8) % 4
    d.point([(14 + sp * 2, 24), (45 - sp, 38), (26, 16 + sp % 2)], fill=WHITE)
    draw_centered(img, 48, _fit(name), WHITE)
    return img


def _fireworks(d, t, bursts):
    for k, (cx, cy, col) in enumerate(bursts):
        r = (t * 12 + k * 4) % 12
        for a in range(10):
            d.point((cx + r * math.cos(a * math.pi / 5), cy + r * math.sin(a * math.pi / 5)), fill=col)


def other_day(name, pic, t):
    """Fireworks, the name and TODAY!; with an emoji, the emoji in the middle and the fireworks around it."""
    img = Image.new('RGB', (W, W))
    d = ImageDraw.Draw(img)
    art = emoji.picture(pic, 30) if pic else None
    if art:
        _fireworks(d, t, ((9, 22, YELLOW), (51, 26, TEAL), (10, 44, CORAL), (50, 46, PINK)))
        draw_centered(img, 1, _fit(name), WHITE)
        img.paste(art, (emoji.centre_x(art, W), 8 + (34 - art.height) // 2),
                  art.convert('L').point(lambda v: 255 if v else 0))
        draw_centered(img, 47, 'TODAY!', YELLOW, 2)
        return img
    _fireworks(d, t, ((12, 12, YELLOW), (30, 8, TEAL), (48, 12, CORAL)))
    _confetti(d, t, 12, 24, 60)
    lines = _lines(name, 2)
    if len(lines) <= 2 and all(text_width(l, 2) <= W for l in lines):
        y = 24 if len(lines) == 1 else 19
        for line in lines:
            draw_centered(img, y, line, WHITE, 2)
            y += 12
    else:
        lines = _lines(name, 1)[:3]
        y = 30 - 3 * len(lines)
        for line in lines:
            draw_centered(img, y, _fit(line), WHITE)
            y += 6
    draw_centered(img, y + 2, 'TODAY!', YELLOW, 2)
    return img


@lru_cache(maxsize=32)
def frames(name, kind, when, years, days, pic=''):
    """The countdown's pictures for `days` to go: one still, or N looping frames (1 day, and the day)."""
    name = shown_name(name)
    if days >= 2:
        return (leading_up(name, kind, when, years, days),)
    if days == 1:
        return tuple(tomorrow(name, kind, when, k / N) for k in range(N))
    draw = {'birthday': lambda t: birthday_day(name, years, t),
            'anniversary': lambda t: anniversary_day(name, years, t)}.get(kind, lambda t: other_day(name, pic, t))
    return tuple(draw(k / N) for k in range(N))


# ---------- Christmas (to do 91): its own slide, the scene filling in over 25 days ----------
# A bare snowy night 25 days out; the tree grows in a layer a day, gains two lights a day from 20 days, its star
# from 8 days, and presents pile up from 14 days, so the day before is the full tree with presents all over.
# Christmas Day: the tree twinkling, presents of every shape and size raining down behind it.

XMAS_N = 30  # Christmas Day's loop: 3 seconds, the falling presents land back where they started
GREEN, BROWN, SNOW = (30, 150, 60), (140, 80, 30), (200, 210, 230)
PURPLE, CYAN = (150, 80, 220), (60, 200, 220)

LIGHTS = [(17, 31), (42, 31), (23, 31), (36, 27), (30, 28), (20, 28), (39, 31), (26, 30), (33, 31), (25, 26),
          (34, 21), (38, 22), (22, 20), (28, 19), (21, 25), (37, 25), (28, 24), (31, 22), (25, 13), (31, 13),
          (35, 15), (24, 17), (36, 19), (29, 11), (27, 7), (33, 8), (32, 5), (30, 3), (19, 30), (41, 30)]  # from the tree's top
GIFTS = [  # x, bottom y, width, height, box, ribbon, in the order they arrive: a back row on the snow line, a front
    # row in the snow, then two stacked on top. No two overlap.
    (20, 52, 7, 5, RED, YELLOW), (34, 52, 7, 5, BLUE, WHITE), (27, 58, 8, 5, GREEN, RED),
    (13, 52, 6, 4, PINK, WHITE), (42, 52, 6, 4, YELLOW, RED), (9, 58, 9, 4, PURPLE, YELLOW),
    (44, 58, 8, 5, RED, WHITE), (4, 52, 8, 6, CYAN, RED), (49, 52, 8, 7, GREEN, YELLOW),
    (20, 58, 5, 6, BLUE, YELLOW), (37, 58, 5, 4, PINK, WHITE), (1, 58, 6, 5, YELLOW, BLUE),
    (54, 58, 5, 6, PURPLE, WHITE), (5, 46, 5, 4, RED, WHITE), (50, 45, 5, 4, BLUE, YELLOW),
]
FALLING = [(6, 5, RED, YELLOW), (4, 7, BLUE, WHITE), (8, 4, GREEN, RED), (5, 5, PINK, WHITE), (3, 3, YELLOW, RED),
           (7, 6, PURPLE, YELLOW), (4, 4, CYAN, RED), (9, 5, CORAL, WHITE), (5, 8, GREEN, YELLOW)]


def _tree(d, top, layers, lights, star, t=0.0, blink=False):
    for k, (w, y) in enumerate(((5, top + 3), (9, top + 10), (13, top + 18), (17, top + 27))):
        if 4 - k <= layers - 1:  # grows from the bottom layer up
            d.polygon([(30, y - 6 - k), (30 - w, y + 5), (30 + w, y + 5)], fill=GREEN)
    if layers:
        d.rectangle([28, top + 33, 32, top + 37], fill=BROWN)
    for k, (x, y) in enumerate(LIGHTS[:lights]):
        on = not blink or (k + int(t * 6)) % 3
        d.point((x, top + y), fill=[RED, YELLOW, BLUE, WHITE, PINK][k % 5] if on else (0, 60, 20))
    if star:
        d.point([(30, top - 4), (29, top - 3), (30, top - 3), (31, top - 3), (28, top - 2), (32, top - 2),
                 (30, top - 2), (29, top - 1), (31, top - 1)], fill=YELLOW if not blink or int(t * 4) % 2 else WHITE)


def _gift(d, x, bottom, w, h, box, ribbon):
    y = bottom - h + 1
    d.rectangle([x, y, x + w - 1, bottom], fill=box)
    d.line([(x + w // 2, y), (x + w // 2, bottom)], fill=ribbon)
    d.line([(x, y + h // 2), (x + w - 1, y + h // 2)], fill=ribbon)
    d.point([(x + w // 2 - 1, y - 1), (x + w // 2 + 1, y - 1)], fill=ribbon)


def xmas_stage(days):
    """How far along the scene is at `days` to go: (tree layers, lights, star, presents)."""
    return (min(4, max(0, 25 - days)), min(30, max(0, (21 - days) * 2)), days <= 8,
            min(len(GIFTS), max(0, (15 - days) + (15 - days) // 3)))


@lru_cache(maxsize=32)
def christmas_countdown(days):
    img = Image.new('RGB', (W, W))
    d = ImageDraw.Draw(img)
    d.point([((k * 29) % W, 8 + (k * 13) % 30) for k in range(14)], fill=(70, 70, 100))  # stars in the night sky
    d.rectangle([0, 52, W - 1, 59], fill=SNOW)
    layers, lights, star, gifts = xmas_stage(days)
    _tree(d, 14, layers, lights, star)
    for g in GIFTS[:gifts]:
        _gift(d, *g)
    draw_centered(img, 0, '1 DAY' if days == 1 else f'{days} DAYS', YELLOW)
    return img


def christmas_day(t):
    img = Image.new('RGB', (W, W))
    d = ImageDraw.Draw(img)
    for k in range(14):  # presents raining down behind the tree, each falling 75 rows (or 150) a loop
        w, h, box, ribbon = FALLING[k % len(FALLING)]
        y = round((k * 19 + t * 75 * (1 + k % 2)) % 75) - 12
        _gift(d, (k * 17 + 3) % (W - w), y + h, w, h, box, ribbon)
    d.rectangle([0, 0, W - 1, 11], fill=(0, 0, 0))  # clear sky behind the words
    d.rectangle([0, 52, W - 1, 59], fill=SNOW)
    _tree(d, 17, 4, 30, True, t, blink=True)  # 3 rows lower than the countdown's, under two lines of words
    for g in GIFTS:
        _gift(d, *g)
    draw_centered(img, 0, 'MERRY', RED)
    draw_centered(img, 6, 'CHRISTMAS', (60, 200, 90))  # MERRY CHRISTMAS is 62 pixels on one line
    return img


@lru_cache(maxsize=1)
def christmas_day_frames():
    return tuple(christmas_day(k / XMAS_N) for k in range(XMAS_N))
