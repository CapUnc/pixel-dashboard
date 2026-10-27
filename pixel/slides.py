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


def _brighten(rgb):
    m = max(rgb) or 1
    return tuple(min(255, round(v * 200 / m)) for v in rgb) if m < 200 else rgb


def _usable(rgb):
    return max(rgb) - min(rgb) > 40 or _lum(rgb) > 0.5  # has a hue to brighten, or is already light (silver)


def team_color(colors):
    """Black is an LED turned off: brighten the team's main color, keeping its hue. Near-black or gray mains
    (Raiders, Texans navy) fall back to the alternate."""
    rgbs = [_rgb(c) for c in colors if c and len(c) == 6]
    pick = next((c for c in rgbs if _usable(c)), None)
    return _brighten(pick) if pick else WHITE


def team_colors(left, right):
    """Both teams' colors, using the right team's alternate when the two would look alike (DAL and PHI blues)."""
    lc, rc = team_color(left['colors']), team_color(right['colors'])
    if sum(abs(a - b) for a, b in zip(lc, rc)) < 120:
        alts = [_brighten(c) for c in map(_rgb, filter(None, right['colors'][1:])) if _usable(c)]
        if alts and sum(abs(a - b) for a, b in zip(lc, alts[0])) >= 120:
            rc = alts[0]
    return lc, rc


def period_label(game):
    p = game['period']
    q = f'Q{p}' if p <= 4 else ('OT' if p == 5 else f'{p - 4}OT')
    detail = game['detail'].upper()
    if detail.startswith('HALF'):
        return 'HALF'
    if detail.startswith('END'):
        return f'END {q}'
    return f"{q} {game['clock']}"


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


def live_game(feed_name):
    """Live game slide for football or basketball: big scores, clock, sport detail, win-chance bar."""
    def slide(ctx):
        game = ctx.feeds[feed_name].data
        if not game or game['state'] != 'in':
            return None
        left, right = game['left'], game['right']
        lc, rc = team_colors(left, right)
        img = new()
        d = ImageDraw.Draw(img)
        draw_text(img, (0, 0), left['abbr'], lc)
        draw_right(img, W - 1, 0, right['abbr'], rc)
        if game.get('possession'):
            ax = text_width(left['abbr']) + 2 if game['possession'] == 'left' else W - text_width(right['abbr']) - 6
            possession_arrow(d, ax, 0, YELLOW, game['possession'] == 'left')
        icon = asset(f"sport/{game['sport']}")
        if icon:
            paste(img, icon, ((W - 16) // 2, 7))
        draw_text(img, (0, 8), str(left['score']), WHITE, 3)
        draw_right(img, W - 1, 8, str(right['score']), WHITE, 3)

        row = 27
        draw_centered(img, row, period_label(game), YELLOW)
        if game['home_win'] is not None:
            left_win = game['home_win'] if left['home'] else 1 - game['home_win']
            pct = round(left_win * 100)
            wl, wr = lc, rc
            if not game.get('win_current', True):  # ESPN hasn't caught up with the latest points: dim it
                wl, wr = (tuple(v // 3 for v in c) for c in (lc, rc))
            draw_text(img, (0, row), f'{pct}%', wl)
            draw_right(img, W - 1, row, f'{100 - pct}%', wr)

        bar_y = row + 8
        if game['sport'] == 'football' and game.get('down'):
            down = f"{ORDINAL.get(game['down'], '')} {'GOAL' if game['goal'] else game['distance']}"
            draw_text(img, (0, row + 7), down, WHITE)
            draw_right(img, W - 1, row + 7, game['spot'], GRAY)
            field_strip(img, d, game, lc, rc, row + 14, flash=ctx.now.second % 2 == 0)
            bar_y = row + 21
        if game['home_win'] is not None:  # win-chance bar, left team's share from the left
            split = round(W * left_win)
            if split > 0:
                d.rectangle([0, bar_y, split - 1, bar_y + 1], fill=wl)
            if split < W:
                d.rectangle([split, bar_y, W - 1, bar_y + 1], fill=wr)
        return img
    return slide


# ---------- Fantasy football ----------

def _league(ctx, i):
    data = ctx.feeds['fantasy'].data
    return (data, data['leagues'][i]) if data and i < len(data['leagues']) else (None, None)


def _fit(text, width=W):
    while text and text_width(text) > width:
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


def fantasy_matchup(i, live):
    """Matt's matchup in one league: both scores, projected finals, players left, win chance.
    The live copy joins the live share while NFL games are on; the other runs in the normal rotation."""
    def slide(ctx):
        data, lg = _league(ctx, i)
        if not lg or not lg['mine'] or data['nfl_live'] != live:
            return None
        me, opp = lg['mine']
        img = new()
        d = ImageDraw.Draw(img)
        draw_centered(img, 0, _fit(lg['name'].upper()), GRAY)
        draw_text(img, (0, 7), lg['nick'][me['roster']], TEAL)
        draw_right(img, W - 1, 7, lg['nick'][opp['roster']], CORAL)
        a, b = _pts(me['points'], opp['points'])
        draw_text(img, (0, 14), a, WHITE, 2)
        draw_right(img, W - 1, 14, b, WHITE, 2)
        draw_text(img, (0, 27), f"{me['proj']:.0f}", TEAL)
        draw_centered(img, 27, 'PROJ', GRAY)
        draw_right(img, W - 1, 27, f"{opp['proj']:.0f}", CORAL)
        draw_text(img, (0, 34), str(me['left']), TEAL)
        draw_centered(img, 34, 'TO PLAY', GRAY)
        draw_right(img, W - 1, 34, str(opp['left']), CORAL)
        pct = round(me['win'] * 100)
        draw_text(img, (0, 41), f'{pct}%', TEAL)
        draw_centered(img, 41, 'WIN', GRAY)
        draw_right(img, W - 1, 41, f'{100 - pct}%', CORAL)
        split = round(W * me['win'])
        if split > 0:
            d.rectangle([0, 48, split - 1, 49], fill=TEAL)
        if split < W:
            d.rectangle([split, 48, W - 1, 49], fill=CORAL)
        return img
    return slide


def fantasy_league_matchups(i):
    """Every matchup in the league, two lines each; the projected winner is bright. Pages through long lists."""
    def slide(ctx):
        data, lg = _league(ctx, i)
        if not lg or not lg['pairs']:
            return None
        per_page = 3
        pages = [lg['pairs'][k:k + per_page] for k in range(0, len(lg['pairs']), per_page)]
        img = new()
        draw_text(img, (0, 0), f"WEEK {data['week']}", GRAY)
        draw_right(img, W - 1, 0, f'{_page(ctx, len(pages)) + 1}/{len(pages)}', DIM)
        y = 8
        for a, b in pages[_page(ctx, len(pages))]:
            for team, other in ((a, b), (b, a)):
                mine = lg['me'] in (a['roster'], b['roster'])
                ahead = team['proj'] >= other['proj']
                color = (TEAL if team['roster'] == lg['me'] else CORAL) if mine else WHITE
                if not ahead:
                    color = tuple(v // 2 for v in color)
                score = team['points'] if data['week_started'] else team['proj']
                draw_text(img, (0, y), lg['nick'][team['roster']], color)
                draw_right(img, W - 1, y, f'{score:.1f}', color)
                y += 6
            y += 3
        return img
    return slide


def fantasy_standings(i):
    """Standings with the playoff line; Matt's row is teal with points for and against underneath."""
    def slide(ctx):
        data, lg = _league(ctx, i)
        if not lg:
            return None
        rows = []
        for rank, t in enumerate(lg['standings'], 1):
            rows.append(('team', rank, t))
            if t['roster'] == lg['me']:
                rows.append(('pfpa', rank, t))
            if rank == lg['playoff_teams']:
                rows.append(('line', rank, t))
        per_page = 7
        pages = [rows[k:k + per_page] for k in range(0, len(rows), per_page)]
        img = new()
        d = ImageDraw.Draw(img)
        draw_text(img, (0, 0), 'STANDINGS', GRAY)
        draw_right(img, W - 1, 0, f'{_page(ctx, len(pages)) + 1}/{len(pages)}', DIM)
        y = 7
        for kind, rank, t in pages[_page(ctx, len(pages))]:
            mine = t['roster'] == lg['me']
            if kind == 'line':  # playoff cut
                for x in range(0, W, 2):
                    d.point((x, y + 1), DIM)
                y += 3
                continue
            if kind == 'pfpa':
                draw_text(img, (4, y), f"PF {t['pf']:.0f} PA {t['pa']:.0f}", GRAY)
            else:
                record = f"{t['wins']}-{t['losses']}" + (f"-{t['ties']}" if t['ties'] else '')
                draw_text(img, (0, y), f"{rank} {lg['nick'][t['roster']]}", TEAL if mine else WHITE)
                draw_right(img, W - 1, y, record, TEAL if mine else GRAY)
            y += 6
        return img
    return slide


def fantasy_recap(i):
    """Last week's result, top scorer, and points left on the bench. Shown until this week's games start."""
    def slide(ctx):
        data, lg = _league(ctx, i)
        if not lg or not lg['recap'] or data['week_started']:
            return None
        r = lg['recap']
        won = r['me'] > r['opp']
        img = new()
        draw_text(img, (0, 0), _fit(f"WEEK {data['week'] - 1} RECAP"), GRAY)
        draw_text(img, (0, 8), 'WON' if won else 'LOST' if r['me'] < r['opp'] else 'TIE',
                  GREEN if won else RED, 2)
        draw_text(img, (0, 21), f"{r['me']:.1f}", TEAL)
        draw_centered(img, 21, '-', GRAY)
        draw_right(img, W - 1, 21, f"{r['opp']:.1f}", CORAL)
        draw_text(img, (0, 29), _fit(r['top']), WHITE)
        draw_text(img, (0, 35), f"TOP {r['top_points']:.1f}", GRAY)
        draw_text(img, (0, 44), 'BENCH', GRAY)
        draw_right(img, W - 1, 44, f"+{r['bench']:.1f}", YELLOW)
        return img
    return slide


def lineup_warnings(ctx):
    """Starters who won't play (out, bye, empty slot) in any league, before kickoff."""
    data = ctx.feeds['fantasy'].data
    leagues = [lg for lg in (data or {}).get('leagues', []) if lg['warnings']]
    if not leagues:
        return None
    img = new()
    if ctx.now.second % 2 == 0:  # the header blinks for attention
        draw_text(img, (0, 0), 'LINEUP', YELLOW, 2)
    y = 13
    for lg in leagues:
        if y > H - 6:
            break
        draw_text(img, (0, y), _fit(lg['name'].upper()), GRAY)
        y += 6
        for w in lg['warnings']:
            if y > H - 6:
                break
            draw_text(img, (0, y), _fit(w), YELLOW)
            y += 6
    return img


TICKER_Y = CONTENT_H  # divider row; text sits 2 rows below


def draw_ticker(frame, text, offset):
    """Bottom strip: gray divider, then scrolling text, all inside the 2-pixel border.
    On the real Pixoo the text comes from its built-in scrolling text instead (see Output)."""
    d = ImageDraw.Draw(frame)
    d.line([(MARGIN, TICKER_Y), (SIZE - 1 - MARGIN, TICKER_Y)], fill=(90, 90, 90))
    if text:
        strip = Image.new('RGB', (W, 5))
        draw_text(strip, (W - offset, 0), text, WHITE)
        frame.paste(strip, (MARGIN, TICKER_Y + 2))
    return frame


SLIDES = {
    'clock': (big_clock, ()),
    'weather': (weather_now, ('weather',)),
    'forecast': (forecast, ('weather',)),
    'vikings': (live_game('vikings'), ('vikings',)),
    'wolves': (live_game('wolves'), ('wolves',)),
    'lineup': (lineup_warnings, ('fantasy',)),
}
for _i in range(3):  # up to three fantasy football leagues
    SLIDES[f'fantasy{_i}'] = (fantasy_matchup(_i, live=False), ('fantasy',))
    SLIDES[f'fantasy{_i}_live'] = (fantasy_matchup(_i, live=True), ('fantasy',))
    SLIDES[f'league{_i}'] = (fantasy_league_matchups(_i), ('fantasy',))
    SLIDES[f'standings{_i}'] = (fantasy_standings(_i), ('fantasy',))
    SLIDES[f'recap{_i}'] = (fantasy_recap(_i), ('fantasy',))
LIVE = {'vikings', 'wolves'} | {f'fantasy{_i}_live' for _i in range(3)}  # live-game slides get the live share of screen time while they have something to show


def stale_frame(img):
    """Red frame and '!' badge: this slide's data stopped updating."""
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 63, CONTENT_H - 1], outline=RED)
    d.rectangle([58, 0, 63, 7], fill=RED)
    draw_text(img, (60, 1), '!', WHITE)
    return img
