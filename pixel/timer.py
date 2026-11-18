"""The timer (to do 92): set from the console, held in memory only, so a restart clears it.
Until the last 5 minutes the board shows TIMER and the time left; then a sand timer that runs out with it.
The last 30 seconds and a minute of ALL DONE! take over the board, whatever else is on (an alert included)."""
import math
from datetime import timedelta
from functools import lru_cache

from PIL import Image, ImageDraw

from .font import draw_centered, text_width

MAX_MINUTES = 179  # under 3 hours
LAST, TAKEOVER, DONE = 300, 30, 60  # seconds: the sand timer, the takeover, the done animation
HOLD = TAKEOVER + 20  # no alert starts this close to the takeover, so none is still playing when it comes
EARLY = 0.3  # seconds: frames are timed this far ahead to cover the trip to the Pixoo
MS = 100  # a frame of the sand's stream and of the done animation
W = 60

TEAL, ORANGE, RED, WHITE = (47, 211, 176), (255, 140, 30), (255, 50, 50), (255, 255, 255)
BLUE, YELLOW, CORAL = (70, 150, 255), (255, 210, 74), (255, 122, 89)


# ---------- the rules ----------

def start(now, minutes=None, until=None, stay=True):
    """A new timer: {'end', 'total' (seconds), 'stay'}. Either `minutes` from now, or `until` a clock time
    ('HH:MM', today, or tomorrow when it has passed). Whole minutes, under 3 hours."""
    if until:
        try:
            h, m = (int(v) for v in str(until).split(':'))
            end = now.replace(hour=h, minute=m, second=0, microsecond=0)
        except ValueError:
            raise ValueError('pick a time') from None
        if end <= now:
            end += timedelta(days=1)
        if end - now >= timedelta(hours=3):  # 3:00 PM at 12:00:30 is 2:59:30, so it's allowed
            raise ValueError('the timer can run up to 2 hours 59 minutes')
    else:
        try:
            minutes = int(minutes)
        except (TypeError, ValueError):
            raise ValueError('pick how long') from None
        if not 1 <= minutes <= MAX_MINUTES:
            raise ValueError('the timer can run from 1 minute to 2 hours 59 minutes')
        end = now + timedelta(minutes=minutes)
    return {'end': end, 'total': (end - now).total_seconds(), 'stay': bool(stay)}


def left(timer, now):
    return (timer['end'] - now).total_seconds() - EARLY


def phase(timer, now):
    """'run', 'takeover' (the last 30 seconds), 'done' (the minute after), or None when it's over."""
    if not timer:
        return None
    s = left(timer, now)
    return 'run' if s > TAKEOVER else 'takeover' if s > 0 else 'done' if s > -DONE else None


def takes_screen(timer, now):
    p = phase(timer, now)
    return p in ('takeover', 'done') or (p == 'run' and timer['stay'])


def holds_alerts(timer, now):
    """No new alert from just before the takeover until the done animation ends. They wait in the queue."""
    return bool(timer) and left(timer, now) <= HOLD and phase(timer, now) is not None


# ---------- the pictures ----------

def digits(s):
    """M:SS under an hour, H:MM:SS above."""
    h, m = divmod(s // 60, 60)
    return f'{h}:{m:02d}:{s % 60:02d}' if h else f'{m}:{s % 60:02d}'


WOOD, WOOD_LIGHT, WOOD_DARK = (150, 95, 45), (215, 160, 90), (85, 50, 20)
GLASS, GLASS_EDGE = (50, 85, 130), (150, 195, 240)
SAND, SAND_LIGHT, SAND_SHADE = (235, 205, 135), (255, 245, 210), (185, 150, 85)
CX, TOP, HALF, BULB = 29, 14, 12, 16  # centre column, top of the top cap, the bulbs' half width, a bulb's height


def bulb_half(r):
    """The glass's half width r rows from the neck: round shoulders, narrowing to the neck."""
    return 1 + round((HALF - 1) * math.sin(min(1, r / BULB) * math.pi / 2) ** 0.8)


def cap(d, y):
    """A wooden end: a light stripe along it, dark below."""
    d.rectangle([CX - HALF - 4, y, CX + HALF + 4, y + 3], fill=WOOD)
    d.line([(CX - HALF - 3, y + 1), (CX + HALF + 3, y + 1)], fill=WOOD_LIGHT)
    d.line([(CX - HALF - 4, y + 3), (CX + HALF + 4, y + 3)], fill=WOOD_DARK)


def sand_timer(img, frac, t):
    """After Matt's reference picture: the top bulb's sand runs down into a heap in the bottom bulb. frac is how
    much is left (1 full, 0 empty). Sand is counted in pixels, so the heap grows by what the top loses.
    t (seconds) moves the falling stream."""
    d = ImageDraw.Draw(img)
    top_y = TOP + 4  # the first glass row
    neck = top_y + BULB
    bot_y = neck + BULB  # the last glass row
    rows = {y: bulb_half(abs(neck - y)) for y in range(top_y, bot_y + 1)}
    for y, w in rows.items():  # the glass
        d.line([(CX - w, y), (CX + w, y)], fill=GLASS)
        d.point((CX - w, y), GLASS_EDGE)
        d.point((CX + w, y), GLASS_EDGE)
    inner = {y: w - 1 for y, w in rows.items()}
    upper = [y for y in rows if y < neck]
    total = sum(2 * inner[y] + 1 for y in upper)
    sand = round(total * frac)
    top_sand = {}
    for y in sorted(upper, reverse=True):  # the top bulb fills from the neck up
        if sand <= 0:
            break
        top_sand[y] = min(2 * inner[y] + 1, sand)
        sand -= top_sand[y]
    for y, n in top_sand.items():  # a full row, or a part row with a dip in the middle where it drains
        w = inner[y]
        if n == 2 * w + 1:
            d.line([(CX - w, y), (CX + w, y)], fill=SAND)
        else:
            k = n // 2
            if k:
                d.line([(CX - w, y), (CX - w + k - 1, y)], fill=SAND)
            d.line([(CX + w - (n - k) + 1, y), (CX + w, y)], fill=SAND)
    heap = total - sum(top_sand.values())
    pile_top = bot_y + 1
    for y in sorted((y for y in rows if y > neck), reverse=True):  # bottom up: full rows, the last one centred
        if heap <= 0:
            break
        n = min(2 * inner[y] + 1, heap)
        heap -= n
        d.line([(CX - n // 2, y), (CX - n // 2 + n - 1, y)], fill=SAND)
        pile_top = y
    for y in list(top_sand) + list(range(pile_top, bot_y + 1)):  # shade the right side, light the left
        row = [x for x in range(CX - HALF, CX + HALF + 1) if img.getpixel((x, y)) == SAND]
        if len(row) > 3:
            d.point((row[-1], y), SAND_SHADE)
            d.point((row[1], y), SAND_LIGHT)
    if 0 < frac < 1:  # the falling stream
        d.point((CX, neck), SAND)
        for y in range(neck + 1, pile_top):
            if (y - int(t * 15)) % 3:
                d.point((CX, y), SAND)
    cap(d, TOP)
    cap(d, bot_y + 1)


@lru_cache(maxsize=16)
def frames(secs, sand=LAST):
    """The picture with `secs` seconds left. Before the last 5 minutes, one still: TIMER and the time left.
    Then a second's loop of the sand timer, its stream falling; the numbers orange, and red for the last 30.
    `sand` is how long the sand timer runs: 5 minutes, or the whole timer when it's shorter, so it starts full."""
    img = Image.new('RGB', (W, W))
    text = digits(secs)
    if secs > LAST:
        draw_centered(img, 10, 'TIMER', TEAL, 2)
        scale = 4 if text_width(text, 4) <= 56 else 3
        draw_centered(img, 28 if scale == 4 else 30, text, WHITE, scale)
        return (img,)
    draw_centered(img, 2, text, RED if secs <= TAKEOVER else ORANGE, 2)
    out = []
    for i in range(1000 // MS):
        f = img.copy()
        sand_timer(f, min(1, secs / sand), i * MS / 1000)
        out.append(f)
    return tuple(out)


CHUNK = 5  # seconds: the board gets a new GIF every 5 seconds, not every second (fewer pushes, fewer drop-outs)


def loop(now_left, sand=LAST):
    """The GIF for the next CHUNK seconds and one more (so a late push never shows an old number), each second
    10 frames at MS, starting part-way into the current second. Returns (chunk number, frames): a new chunk number
    means a new GIF."""
    secs = math.ceil(now_left)
    out = []
    for s in range(secs, max(-1, secs - CHUNK - 1), -1):
        fs = frames(s, sand)
        out += list(fs) * (1000 // MS // len(fs))  # a still second is its picture 10 times
    return (secs - 1) // CHUNK, out[round((secs - now_left) * 1000 / MS):]


BELL = ['.....OO.....', '....OYYO....', '...OYYYYO...', '..OYYWYYYO..', '..OYWYYYYO..', '..OYWYYYYO..',
        '..OYYYYYYO..', '..OYYYYYYO..', '.OYYYYYYYYO.', '.OYYYYYYYYO.', 'OYYYYYYYYYYO', 'OOOOOOOOOOOO']


DONE_MS, DONE_LOOP = 50, 3  # the done animation: 50 ms frames (20 a second), a 3-second loop
PIVOT = (29, 3)  # where the bell hangs from


def _bell(angle, clapper):
    """The bell at twice size, turned `angle` degrees about its top; the clapper swings on its own, lagging behind."""
    layer = Image.new('RGBA', (W, W))
    d = ImageDraw.Draw(layer)
    pal = {'O': (200, 130, 20), 'Y': YELLOW, 'W': WHITE}
    for y, row in enumerate(BELL):
        for x, c in enumerate(row):
            if c != '.':
                d.rectangle([18 + x * 2, 4 + y * 2, 19 + x * 2, 5 + y * 2], fill=pal[c])
    layer = layer.rotate(angle, Image.NEAREST, center=PIVOT)
    a = math.radians(clapper)
    cx, cy = PIVOT[0] + 26 * math.sin(a), PIVOT[1] + 26 * math.cos(a)  # 26 px below the pivot: just out of the mouth
    ImageDraw.Draw(layer).rectangle([round(cx) - 1, round(cy) - 1, round(cx) + 1, round(cy) + 1], fill=WHITE)
    return layer


def _done(i):
    """Frame i of the loop. Every motion fits a whole number of times into the loop, so it never jumps back."""
    t = i * DONE_MS / 1000  # seconds into the loop
    p = t / DONE_LOOP  # 0..1 through the loop
    img = Image.new('RGB', (W, W))
    d = ImageDraw.Draw(img)
    for k in range(30):  # confetti: each piece falls 1 or 2 screens a loop, swaying, and tumbles (flat, then on end)
        x = (k * 23 + round(2 * math.sin(2 * math.pi * p * (1 + k % 3) + k))) % W
        y = (k * 17 + int(W * p * (1 + k % 2))) % W
        c = [YELLOW, TEAL, CORAL, BLUE, WHITE][k % 5]
        d.line([(x, y), (x + 1, y) if (i + k) // 4 % 2 else (x, y + 1)], fill=c)
    swing = math.sin(2 * math.pi * t)  # one swing each way a second
    bell = _bell(18 * swing, 30 * math.sin(2 * math.pi * t - 0.7))
    img.paste(bell, (0, 0), bell)
    if abs(swing) > 0.8:  # the ring: little marks on the side it's swung to
        sx = 29 + (17 if swing < 0 else -17)
        step = 1 if swing < 0 else -1
        for j in range(2):
            d.line([(sx + step * 3 * j, 16 - j), (sx + step * 3 * j, 20 + j)], fill=YELLOW)
    word = YELLOW if (t * 2) % 1 < 0.5 else WHITE
    draw_centered(img, 38, 'ALL', word, 2)
    draw_centered(img, 49, 'DONE!', word, 2)
    return img


@lru_cache(maxsize=1)
def done_frames():
    """ALL DONE!: a bell swinging and ringing, confetti tumbling down, the words flashing. A 3-second loop of
    50 ms frames, played for a minute."""
    return tuple(_done(i) for i in range(DONE_LOOP * 1000 // DONE_MS))


def state(timer, now):
    """For the console: when it ends, how long is left, and whether it stays on screen."""
    if phase(timer, now) not in ('run', 'takeover'):
        return None
    return {'end': timer['end'].isoformat(timespec='seconds'), 'left': max(0, math.ceil(left(timer, now))),
            'stay': timer['stay']}

