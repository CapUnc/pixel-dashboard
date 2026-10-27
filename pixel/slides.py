"""Slides. Each takes the render context and returns an image, or None when its data isn't there yet.
Slides draw on a W x H inner canvas that sits 2 pixels in from the display edges (see place()), so nothing
touches the border. The bottom 10 rows of the display belong to the ticker."""
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

from .feeds import sun_times
from .font import draw_centered, draw_right, draw_text, fit_scale, text_width

SIZE, CONTENT_H = 64, 54
MARGIN = 2
W, H = SIZE - 2 * MARGIN, CONTENT_H - 2 * MARGIN  # 60 x 50 inner canvas
WHITE, GRAY, DIM = (255, 255, 255), (160, 160, 160), (110, 110, 110)
TEAL, CORAL, BLUE = (47, 211, 176), (255, 122, 89), (90, 160, 255)
YELLOW, GREEN, RED = (255, 210, 74), (61, 190, 106), (255, 50, 50)
ASSETS = Path(__file__).resolve().parent.parent / 'assets' / 'approved'


def new():
    """A slide's inner canvas."""
    return Image.new('RGB', (W, H))


def blank():
    """A whole display frame, all LEDs off."""
    return Image.new('RGB', (SIZE, SIZE))


def place(inner):
    """Put a slide's inner canvas on the display, leaving the 2-pixel border dark."""
    frame = blank()
    frame.paste(inner, (MARGIN, MARGIN))
    return frame


@lru_cache(maxsize=None)
def asset(name):
    """Approved art from the asset factory, or None until it exists."""
    path = ASSETS / f'{name}.png'
    return Image.open(path).convert('RGB') if path.exists() else None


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


# ---------- Big clock ----------

def big_clock(ctx):
    img = new()
    hm, ampm = clock_text(ctx.now)
    s = fit_scale(hm, W, 4)
    draw_centered(img, 5, hm, WHITE, s)
    draw_centered(img, 31, ampm, GRAY)
    draw_centered(img, 41, ctx.now.strftime('%a %b %-d').upper(), TEAL)
    return img


# ---------- Weather now ----------

COND_LABEL = {
    'sunny': 'SUNNY', 'mostly_sunny': 'MOSTLY SUNNY', 'partly_cloudy': 'PARTLY CLOUDY', 'cloudy': 'CLOUDY',
    'fog': 'FOG', 'windy': 'WINDY', 'clear_night': 'CLEAR', 'partly_cloudy_night': 'PARTLY CLOUDY',
    'light_rain': 'RAIN', 'heavy_rain': 'HEAVY RAIN', 'thunderstorm': 'STORMS', 'light_snow': 'SNOW',
    'heavy_snow': 'HEAVY SNOW', 'sleet': 'SLEET', 'very_hot': 'HOT', 'very_cold': 'COLD',
}


def weather_now(ctx):
    w = ctx.feeds['weather'].data
    if not w:
        return None
    img = new()
    d = ImageDraw.Draw(img)
    temp = str(w['temp'])
    icon = asset(f"weather/{w['cond']}")
    if icon:
        paste(img, icon, (0, 0))
    s = fit_scale(temp, W - 20 if icon else W - 4, 3)
    x = W - 4 - text_width(temp, s) if icon else (W - 3 - text_width(temp, s)) // 2  # 3px left for the °
    draw_text(img, (x, 0), temp, WHITE, s)
    draw_text(img, (x + text_width(temp, s) + 1, 0), '°', WHITE)  # small degree mark beside big digits
    draw_text(img, (0, 17), COND_LABEL.get(w['cond'], ''), TEAL)

    draw_text(img, (0, 24), f"FEELS {w['feels']}°", WHITE)
    draw_text(img, (0, 31), f"WIND {w['wind_dir']} {w['wind_mph']}" if w['wind_mph'] else 'WIND CALM', WHITE)
    hl = f"H{w['high']} L{w['low']}" if w['high'] is not None else f"LOW {w['low']}"
    draw_text(img, (0, 38), hl, WHITE)
    if w['snow_in'] >= 0.5:
        draw_right(img, W - 1, 38, f"{w['snow_in']:g}IN", BLUE)
    elif w['pop'] >= 30:
        draw_right(img, W - 1, 38, f"{w['pop']}%", BLUE)

    rise, sset = ((t + timedelta(seconds=30)).astimezone(ctx.now.tzinfo) for t in sun_times(ctx.now.date()))
    up_arrow(d, 0, 45, YELLOW)
    draw_text(img, (6, 45), clock_text(rise)[0], GRAY)
    sx = W - text_width(clock_text(sset)[0])
    down_arrow(d, sx - 6, 45, CORAL)
    draw_text(img, (sx, 45), clock_text(sset)[0], GRAY)
    return img


# ---------- Forecast ----------

def forecast(ctx):
    """Next 3 days: day name, icon, big high, low, and rain/snow chance when it matters."""
    w = ctx.feeds['weather'].data
    if not w:
        return None
    days = [d for d in w['days'] if d['high'] is not None][:3]  # after today's high has passed, start tomorrow
    img = new()
    for i, day in enumerate(days):
        cx = i * 20 + 10  # column center; 20px columns fit -15 at 2x
        today = day['date'] == ctx.now.date()
        name = day['date'].strftime('%a').upper()
        icon = asset(f"weather/{day['cond']}")
        y = 0 if icon else 5
        draw_text(img, (cx - text_width(name) // 2, y), name, TEAL if today else GRAY)
        if icon:
            paste(img, icon, (cx - 8, 6))
            y = 23
        else:
            y = 15
        hi = str(day['high'])
        draw_text(img, (cx - text_width(hi, 2) // 2, y), hi, WHITE, 2)
        if day['low'] is not None:
            lo = str(day['low'])
            draw_text(img, (cx - text_width(lo) // 2, y + 13), lo, BLUE)
        if day['pop'] >= 30:
            pop = f"{day['pop']}%"
            draw_text(img, (cx - text_width(pop) // 2, y + 21), pop, DIM)
    return img


# ---------- Live game, basketball ----------

def _rgb(hexstr):
    return tuple(int(hexstr[i:i + 2], 16) for i in (0, 2, 4))


def _lum(rgb):
    return (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255


def team_color(colors):
    """Black is an LED turned off: use the alternate when the main color is too dark, then brighten."""
    rgbs = [_rgb(c) for c in colors if c and len(c) == 6]
    if not rgbs:
        return WHITE
    pick = rgbs[0]
    if _lum(pick) < 0.3 and len(rgbs) > 1 and _lum(rgbs[1]) >= 0.3 and max(rgbs[1]) - min(rgbs[1]) > 40:
        pick = rgbs[1]  # a bright, non-gray alternate
    m = max(pick) or 1
    return tuple(min(255, round(v * 200 / m)) for v in pick) if m < 200 else pick


def period_label(game):
    p = game['period']
    q = f'Q{p}' if p <= 4 else ('OT' if p == 5 else f'{p - 4}OT')
    detail = game['detail'].upper()
    if detail.startswith('HALF'):
        return 'HALF'
    if detail.startswith('END'):
        return f'END {q}'
    return f"{q} {game['clock']}"


def live_basketball(feed_name, ours):
    def slide(ctx):
        game = ctx.feeds[feed_name].data
        if not game or game['state'] != 'in':
            return None
        us = next(t for t in game['teams'] if t['abbr'] == ours)
        them = next(t for t in game['teams'] if t['abbr'] != ours)
        us_c, them_c = team_color(us['colors']), team_color(them['colors'])
        img = new()
        d = ImageDraw.Draw(img)
        draw_text(img, (0, 0), us['abbr'], us_c)
        draw_right(img, W - 1, 0, them['abbr'], them_c)
        icon = asset('sport/basketball')
        if icon:
            paste(img, icon, ((W - 16) // 2, 0))
        y = 16 if icon else 8
        draw_text(img, (0, y), str(us['score']), WHITE, 3)
        draw_right(img, W - 1, y, str(them['score']), WHITE, 3)
        row = y + 19
        draw_centered(img, row, period_label(game), YELLOW)

        if game['home_win'] is not None:  # win-chance bar, our share from the left
            ours_win = game['home_win'] if us['home'] else 1 - game['home_win']
            pct = round(ours_win * 100)
            draw_text(img, (0, row), f'{pct}%', us_c)
            draw_right(img, W - 1, row, f'{100 - pct}%', them_c)
            split = round(W * ours_win)
            if split > 0:
                d.rectangle([0, row + 8, split - 1, row + 10], fill=us_c)
            if split < W:
                d.rectangle([split, row + 8, W - 1, row + 10], fill=them_c)
        return img
    return slide


SLIDES = {
    'clock': (big_clock, ()),
    'weather': (weather_now, ('weather',)),
    'forecast': (forecast, ('weather',)),
    'wolves': (live_basketball('wolves', 'MIN'), ('wolves',)),
}
LIVE = {'wolves'}  # live-game slides get the live share of screen time while they have something to show


def stale_frame(img):
    """Red frame and '!' badge: this slide's data stopped updating."""
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 63, CONTENT_H - 1], outline=RED)
    d.rectangle([58, 0, 63, 7], fill=RED)
    draw_text(img, (60, 1), '!', WHITE)
    return img
