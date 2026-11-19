"""Self-check: uv run python check.py"""
from datetime import date, datetime, timedelta

from PIL import Image, ImageDraw
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from pixel.engine import Scheduler, in_quiet_hours
from pixel.feeds import _days, condition, sun_times
from pixel.font import GLYPHS, text_width
from pixel.slides import new

TZ = ZoneInfo('America/Chicago')

# Font: spec widths, and 16 characters fit across at 1x
assert [len(GLYPHS[c][0]) for c in 'MWNQ.'] == [5, 5, 4, 4, 1]
assert all(len(rows) == 5 and len(set(map(len, rows))) == 1 for rows in GLYPHS.values())
assert text_width('A' * 16) == 63

# Large digits are hand-drawn: every glyph is a full rectangle of the right height, and the clock fits
from pixel.font import BIG
for h, big in BIG.items():
    for c, rows in big.items():
        assert len(rows) == h and len(set(map(len, rows))) == 1, (h, c)
assert text_width('12:45', 4) <= 60 and text_width('-15', 2) <= 18  # forecast columns keep a gap
assert 2 * text_width('118', 3) <= 60 - 10  # two 3-digit scores keep a clear gap

# Sunrise/sunset for Shakopee on Oct 26 (USNO: 7:44 AM and 6:11 PM CDT)
rise, sset = (t.astimezone(TZ) for t in sun_times(date(2026, 10, 26)))
assert abs((rise.hour * 60 + rise.minute) - (7 * 60 + 44)) <= 2, rise
assert abs((sset.hour * 60 + sset.minute) - (18 * 60 + 11)) <= 2, sset

# NWS icon mapping
assert condition('https://api.weather.gov/icons/land/night/rain,100/rain,80?size=medium') == 'light_rain'
assert condition('https://api.weather.gov/icons/land/night/sct?size=medium') == 'partly_cloudy_night'
assert condition('https://api.weather.gov/icons/land/day/snow,90', 'Heavy Snow') == 'heavy_snow'

# Forecast periods collapse to per-day highs and lows, starting tonight
p = lambda t, day, temp: {'startTime': t, 'isDaytime': day, 'temperature': temp, 'icon': '', 'shortForecast': ''}
days = _days([p('2026-10-26T18:00:00-05:00', False, 42), p('2026-10-27T06:00:00-05:00', True, 61),
              p('2026-10-27T18:00:00-05:00', False, 48)])
assert [(d['high'], d['low']) for d in days] == [(None, 42), (61, 48)]

# Quiet hours across midnight
at = lambda h, m: datetime(2026, 10, 26, h, m, tzinfo=TZ)
cfg = {'quiet_off': '01:00', 'quiet_on': '08:00'}
assert in_quiet_hours(at(1, 0), cfg) and in_quiet_hours(at(7, 59), cfg) and not in_quiet_hours(at(8, 0), cfg)
assert in_quiet_hours(at(0, 30), {'quiet_off': '23:00', 'quiet_on': '07:00'})

# Photos drop in every few slides at random spacing, never twice running, and never in the list itself
sched = Scheduler({'a': (lambda c: new(), ()), 'b': (lambda c: new(), ()), 'photo': (lambda c: new(), ())}, live=set())
ctx0 = SimpleNamespace(settings={'seconds_per_slide': 30, 'live_share': 90}, feeds={})
shown = []
for _ in range(60):
    shown.append(sched.frame(ctx0)[0])
    sched.skip()
at = [i for i, n in enumerate(shown) if n == 'photo']
gaps = [j - i - 1 for i, j in zip(at, at[1:])]
assert 'photo' not in sched.names and gaps and all(3 <= g <= 6 for g in gaps), shown
sched = Scheduler({'a': (lambda c: new(), ()), 'b': (lambda c: new(), ()), 'photo': (lambda c: None, ())}, live=set())
shown = []
for _ in range(20):
    shown.append(sched.frame(ctx0)[0])
    sched.skip()
assert 'photo' not in shown and all(x != y for x, y in zip(shown, shown[1:])), shown  # no photos: no repeats

# Scheduler skips slides with no data and honors pin
feeds = {'w': SimpleNamespace(stale=False)}
sched = Scheduler({'a': (lambda c: new(), ()), 'empty': (lambda c: None, ('w',)), 'b': (lambda c: new(), ())}, live=set())
ctx = SimpleNamespace(feeds=feeds, settings={'seconds_per_slide': 12, 'live_share': 90})
first = sched.frame(ctx)[0]
sched.skip()
second = sched.frame(ctx)[0]
assert {first, second} == {'a', 'b'}
sched.pinned = True
sched.since -= 60
assert sched.frame(ctx)[0] == second

on = lambda c: new()

# Shuffled rotation: groups stay back to back, and nothing comes back within the cooldown
from pixel.engine import COOLDOWN, together
assert together('stocks_month') == together('stocks') and together('recap1') == together('fantasy1') != together('recap2')
names = ['stocks', 'stocks_month', 'weather', 'forecast'] + [f'x{i}' for i in range(8)]
sched = Scheduler({n: (on, ()) for n in names}, live=set())
shown = []
for _ in range(300):
    shown.append(sched.frame(ctx)[0])
    sched.skip()
for i, n in enumerate(shown[:-1]):
    if n in ('stocks', 'weather'):
        assert shown[i + 1] == {'stocks': 'stocks_month', 'weather': 'forecast'}[n], shown
units = [together(n) for i, n in enumerate(shown) if i == 0 or together(n) != together(shown[i - 1])]
assert all(u not in units[i + 1:i + 1 + COOLDOWN] for i, u in enumerate(units)), units
assert len(set(tuple(shown[i:i + 14]) for i in range(0, 280, 14))) > 1  # not the same order every pass
sched = Scheduler({n: (on, ()) for n in ['message', 'message1', 'message2'] + [f'x{i}' for i in range(12)]}, live=set())
for _ in range(20):
    order = sched._shuffled()
    at = [i for i, n in enumerate(order) if n.startswith('message')]
    assert len(at) == 3 and min(b - a for a, b in zip(at, at[1:])) >= 2, order  # messages never back to back

# Live share: with a game on, 9 of every 10 slots are live at 90%; with no game, rotation is normal
game = {'on': True}
sched = Scheduler({'live': (lambda c: new() if game['on'] else None, ()), 'a': (lambda c: new(), ())}, live={'live'})
shown = []
for _ in range(20):
    shown.append(sched.frame(ctx)[0])
    sched.skip()
assert shown.count('live') == 18 and shown.count('a') == 2, shown
game['on'] = False
assert sched.frame(ctx)[0] == 'a'

# Two live games split the live share evenly; one game's two slides (scoreboard, pitch tracker) split its half
on = lambda c: new()
sched = Scheduler({'wild': (on, ()), 'champ_mlb': (on, ()), 'champ_mlb_final_live': (lambda c: None, ()),
                   'champ_mlb_pitches': (on, ()), 'a': (on, ())},
                  live={'wild', 'champ_mlb', 'champ_mlb_final_live', 'champ_mlb_pitches'})
shown = []
for _ in range(40):
    shown.append(sched.frame(ctx)[0])
    sched.skip()
assert (shown.count('wild'), shown.count('champ_mlb'), shown.count('champ_mlb_pitches')) == (18, 9, 9), shown

# A break in play: the summary gets one slot, then the rotation has the board until play resumes (or the next break)
brk = SimpleNamespace(data={'break_since': 1.0}, stale=False)
play = {'on': True}
sched = Scheduler({'wild': (lambda c: new() if play['on'] else None, ('wild',)),
                   'wild_break': (lambda c: None if play['on'] else new(), ('wild',)), 'a': (on, ()), 'b': (on, ())},
                  live={'wild', 'wild_break'})
bctx = SimpleNamespace(feeds={'wild': brk}, settings=ctx.settings)
assert sched.frame(bctx)[0] == 'wild'
play['on'] = False
assert sched.frame(bctx)[0] == 'wild_break'  # mid-slot, and it gets the full slot
shown = []
for _ in range(6):
    sched.skip()
    shown.append(sched.frame(bctx)[0])
assert 'wild_break' not in shown and 'wild' not in shown, shown
brk.data = {'break_since': 2.0}  # the next break gets its own summary
shown = []
for _ in range(3):
    sched.skip()
    shown.append(sched.frame(bctx)[0])
assert shown.count('wild_break') == 1, shown

# Team colors: dark main colors are swapped for a bright alternate or brightened
from pixel.slides import team_color
from pixel.games import clock_label
from pixel.slides import team_colors
assert team_color(['4f2683', 'ffc62f']) == (121, 58, 200)  # Vikings purple stays purple, brightened
assert team_color(['000000', 'a5acaf'])[0] > 150 and team_color(['021018', 'eb0028'])[0] >= 200  # LV silver, HOU red
assert max(team_color(['0c2340', '000000'])) >= 200  # navy with black alternate -> brightened
dal, phi = {'colors': ['002a5c', 'b0b7bc']}, {'colors': ['06424d', '000000']}
lc, rc = team_colors(dal, phi)
assert sum(abs(a - b) for a, b in zip(lc, rc)) >= 120 or rc == team_color(phi['colors'])  # look-alikes split if possible
from pixel.slides import CHARCOAL  # Nets and Spurs, white and silver, read as one team: one wears the black jersey
assert team_colors({'colors': ['000000', 'ffffff']}, {'colors': ['000000', 'c4ced4']})[1] == CHARCOAL
assert team_colors({'colors': ['000000', 'c4ced4']}, {'colors': ['000000', 'ffffff']})[1] == CHARCOAL
assert clock_label('basketball', 3, '4:12', '4:12 - 3rd') == 'Q3 4:12'
assert clock_label('basketball', 2, '0.0', 'Halftime') == 'HALF'
assert clock_label('basketball', 6, '1:02', '1:02 - 2OT') == '2OT 1:02'
assert clock_label('hockey', 2, '12:41', '12:41 - 2nd') == 'P2 12:41' and clock_label('hockey', 3, '0:00', 'End of 3rd') == 'END P3'
assert clock_label('hockey', 5, '0:00', 'Final/SO') == 'SO' and clock_label('baseball', 7, '', 'Top 7th') == 'TOP 7'
assert clock_label('baseball', 7, '', 'Bot 7th') == 'BOT 7' and clock_label('soccer', 2, "67'", "67'") == "67'"
assert clock_label('soccer', 1, "45'", 'Halftime') == 'HT'

# Every slide leaves a dark 2-pixel border, even with wide values (3-digit scores, -15 lows, 12:45)
from pixel.games import SAMPLE_GAMES
from pixel.slides import SLIDES, place
from pixel.fantasy import SAMPLE as fantasy_sample
wide_day = {'high': -15, 'low': -28, 'cond': 'very_cold', 'pop': 100}
weather = {'temp': -22, 'feels': -40, 'wind_mph': 25, 'wind_dir': 'NW', 'cond': 'heavy_snow', 'high': -15,
           'low': -28, 'pop': 100, 'snow_in': 12.5,
           'days': [dict(wide_day, date=date(2026, 1, d)) for d in (14, 15, 16)]}
from pixel.slides import GAME_FEEDS
wide = lambda g, n: dict(g, left=dict(g['left'], score=n), right=dict(g['right'], score=n))
games = {k: SimpleNamespace(data=None) for k in GAME_FEEDS}
games.update({k: SimpleNamespace(data=wide(g, 118 if g['sport'] == 'basketball' else 48)) for k, g in SAMPLE_GAMES.items()})
games['vikings'].data.update(red_zone=True, goal=True)
from pixel.games import SAMPLE_INFO, TEAMS
games.update({f'info_{t.key}': SimpleNamespace(data=SAMPLE_INFO.get(t.key)) for t in TEAMS})
from pixel.fantasy import HOOPS_SAMPLE
from pathlib import Path
from pixel import household as H
from pixel import extras as X
store = H.Store(Path('/nonexistent/household.json'))
store.update(messages=[{'id': '1', 'text': 'Dinner at 6, pizza night!', 'picture': 'heart', 'expires': '2099-01-01T00:00:00-06:00'}],
             countdowns=[{'id': '1', 'name': 'Emma', 'type': 'birthday', 'date': '2021-11-05'}])
ctx = SimpleNamespace(household=store, muted=set(), now=datetime(2026, 10, 26, 12, 45, tzinfo=TZ),
                      settings={'seconds_per_slide': 30, 'tiers': {}, 'big_beat': 25},
                      feeds={'weather': SimpleNamespace(data=weather), 'fantasy': SimpleNamespace(data=fantasy_sample),
                             'hoops': SimpleNamespace(data=HOOPS_SAMPLE),
                             'nws_alerts': SimpleNamespace(data=H.SAMPLE_ALERTS), 'radar': SimpleNamespace(data=H.sample_radar()),
                             'subscribed': SimpleNamespace(data={'events': [{'title': 'Dentist', 'start': '2026-10-27T15:30:00-05:00', 'all_day': False}]}),
                             'photos': SimpleNamespace(data=X.sample_photos()), 'stocks': SimpleNamespace(data=X.SAMPLE_STOCKS),
                             'news': SimpleNamespace(data=X.SAMPLE_NEWS),
                             'history': SimpleNamespace(data=dict(X.SAMPLE_HISTORY, date='2026-10-26')),
                             **games})
for name, (fn, _) in SLIDES.items():
    inner = fn(ctx)
    if inner is None:  # slides that only show in another state (live vs not, before the week starts)
        continue
    img = place(inner)
    border = [img.getpixel((x, y)) for x in range(64) for y in range(64) if min(x, y, 63 - x, 63 - y) < 2]
    assert all(p == (0, 0, 0) for p in border), name

# Fantasy football: a matchup is over once neither side has a starter left, held over two polls either way;
# over, it leaves the live share and the result shows in the rotation even while NFL games are on
import copy
from pixel.fantasy import settled_over
_k = ('test', 9)
assert [settled_over(_k, x) for x in (True, True, False, True, False, False)] == [False, True, True, True, True, False]
decided = copy.deepcopy(fantasy_sample)
me, opp = decided['leagues'][0]['mine']
me['win'], opp['win'] = 0.996, 0.004  # a big lead with players left: still live (it shows 99%, not 100%)
ctx.feeds['fantasy'] = SimpleNamespace(data=decided)
assert SLIDES['fantasy0_live'][0](ctx) and not SLIDES['fantasy0'][0](ctx)
decided['leagues'][0]['over'] = True  # nobody left on either side, two polls running
assert not SLIDES['fantasy0_live'][0](ctx) and SLIDES['fantasy0'][0](ctx)  # games still on: result anyway
decided['nfl_live'] = False
assert not SLIDES['fantasy0_live'][0](ctx) and SLIDES['fantasy0'][0](ctx)
ctx.feeds['fantasy'] = SimpleNamespace(data=fantasy_sample)

# Fantasy standings: Matt's row teal, this week's opponent's red, none red without a matchup;
# the preview shows each side's record without the league place
from pixel.slides import TEAL as _T, RED as _RD, _matchup_preview, text_width as _tw
_fd = copy.deepcopy(fantasy_sample)
_fd['game_today'] = False
ctx.feeds['fantasy'] = SimpleNamespace(data=_fd)
_row = lambda img, y: {img.getpixel((x, yy)) for x in range(60) for yy in range(y, y + 5)}
_el, ctx.elapsed = getattr(ctx, 'elapsed', 0), 29  # standings end at the top (they climb from the bottom)
_img = SLIDES['standings1'][0](ctx)  # league 1: Matt is roster 1, playing roster 2, rows 1 and 2 at y 13 and 19
ctx.elapsed = _el
assert _T in _row(_img, 13) and _RD in _row(_img, 19) and _RD not in _row(_img, 25)
_fd['leagues'][1]['mine'] = None
assert _RD not in _row(SLIDES['standings1'][0](ctx), 19)
_lg = fantasy_sample['leagues'][0]
_img = _matchup_preview(_lg, *_lg['mine'])
_lit = [x for x in range(60) for y in range(17, 22) if _img.getpixel((x, y)) != (0, 0, 0)]
_o = next(t for t in _lg['standings'] if t['roster'] == _lg['mine'][1]['roster'])
assert max(_lit) - min(x for x in _lit if x > 30) + 1 == _tw(f"{_o['wins']}-{_o['losses']}")
ctx.feeds['fantasy'] = SimpleNamespace(data=fantasy_sample)

# Tonight (fantasy basketball): points white while playing; once final in the name's colour (to do 62)
from pixel.slides import _hoops_value, GREEN as _G, RED as _R, TEAL as _TL, CORAL as _CL
_hv = lambda mine=True, **k: _hoops_value(dict({'out': False, 'state': 'post', 'pts': 30.0, 'proj': 25.0, 'played': 1.0}, **k), mine)[1]
assert (_hv(), _hv(False), _hv(pts=20.0), _hv(state='in', played=0.5)) == (_TL, _CL, _TL, None)  # final: whose, not projection
assert _hoops_value({'out': False, 'state': 'pre', 'pts': None, 'proj': 31.0})[1] not in (_TL, _G)  # before tip-off: dim projection
# ...and it shows only the top players that fit on one screen, never scrolling
from pixel.slides import LIST_ROWS, SLIDES as _SL
assert LIST_ROWS == 7

# Win chance: newest play by sequence (ESPN's list can be out of order), dropped when the feed lags the scoreboard
from pixel.games import current_win_prob
play = lambda i, seq, per, clk, home=118, away=121: {'id': i, 'sequenceNumber': str(seq), 'period': {'number': per},
                                                    'clock': {'displayValue': clk}, 'homeScore': home, 'awayScore': away}
summary = {'plays': [play('a', 1, 4, '0.0'), play('b', 3, 5, '3:20'), play('c', 2, 5, '5:00')],
           'winprobability': [{'playId': 'a', 'homeWinPercentage': .5}, {'playId': 'b', 'homeWinPercentage': .76},
                              {'playId': 'c', 'homeWinPercentage': .999}]}
assert current_win_prob(summary, 5, '3:14', 118, 121) == (.76, True)  # newest play, not the last list entry
assert current_win_prob(summary, 5, '3:14', 120, 121) == (.76, False)  # free throws since: shown, marked not current
stuck = {'plays': summary['plays'][:1] + [play('c', 2, 5, '5:00')], 'winprobability': summary['winprobability']}
assert current_win_prob(stuck, 5, '3:14', 118, 121) is None  # OT plays stuck at 5:00 while the real clock says 3:14

# Football situation: ball position from the left team's goal line, either side of midfield
from pixel.games import football_situation
L, R = {'id': '16', 'abbr': 'MIN'}, {'id': '9', 'abbr': 'GB'}
sit = {'possession': '16', 'down': 2, 'distance': 7, 'possessionText': 'GB 34', 'shortDownDistanceText': '2nd & 7'}
assert football_situation(sit, L, R) == {'possession': 'left', 'down': 2, 'distance': 7, 'goal': False,
                                         'spot': 'GB 34', 'ball': 66, 'red_zone': False}
sit = dict(sit, possession='9', possessionText='GB 20', shortDownDistanceText='3rd & Goal', isRedZone=True)
assert football_situation(sit, L, R)['ball'] == 80 and football_situation(sit, L, R)['goal']
assert football_situation(dict(sit, possessionText='MIN 8'), L, R)['ball'] == 8
assert football_situation({'possession': '16'}, L, R) == {'possession': 'left', 'down': None}  # kickoff, no down yet
assert football_situation({'possession': '16', 'down': 1, 'distance': 10}, L, R)['down'] is None  # halftime leftovers

# Fantasy: nicknames drop filler and number duplicates; win chance is symmetric
from pixel.fantasy import nicknames, win_chance, player_name
assert nicknames({1: 'The Mayor', 2: 'To Infinity and Bijan', 3: 'Mayor of Flavortown', 4: 'Rootin Tootin'}) == \
    {1: 'MAYOR1', 2: 'BIJAN', 3: 'MAYOR2', 4: 'TOOTIN'}
from pixel.fantasy import short_name, SHORT_WIDTH
for team, want in [('I Can\u2019t Drive 55', 'DRIVE'), ('HoLottaDubs', 'LOTTA'), ('Mayor McSucks', 'MAYOR'),
                   ('Millos1026', 'MILLOS'), ('Mexico City Conquistadors', 'MEXICO')]:
    assert short_name(team) == want and text_width(want) <= SHORT_WIDTH, (team, short_name(team))
assert player_name({'first_name': 'Harold', 'last_name': 'Fannin Jr.', 'position': 'TE'}) == 'H.FANNIN'
a, b = {'proj': 110, 'sd': 10}, {'proj': 100, 'sd': 10}
assert abs(win_chance(a, b) + win_chance(b, a) - 1) < 1e-9 and win_chance(a, b) > 0.7
assert win_chance({'proj': 90, 'sd': 0}, {'proj': 80, 'sd': 0}) == 1.0  # all games over: it's decided
# Recap: his top 3 starters, best first (empty slots skipped), and his score's place among every team that week
from pixel.fantasy import recap
_m = [{'roster_id': r, 'matchup_id': (r + 1) // 2, 'points': p, 'starters': ['a', 'b', '0', 'c', 'd'] if r == 1 else [],
       'players_points': {'a': 5, 'b': 20, 'c': 12, 'd': 30}} for r, p in [(1, 90), (2, 80), (3, 120), (4, 95)]]
_rc = recap(_m, 1, {'d': {'first_name': 'Dee', 'last_name': 'Jones'}})
assert [p for _, p in _rc['top']] == [30, 20, 12] and _rc['top'][0][0] == 'D.JONES'
assert (_rc['rank'], _rc['teams'], _rc['opp_roster']) == (3, 4, 2)

# Game over only when ESPN says Final; then the summary replaces the live slide right away
from pixel.games import parse_game
def ev(state, period, clock, a, b, detail=''):
    team = lambda abbr, score, home: {'id': abbr, 'homeAway': 'home' if home else 'away', 'score': str(score),
                                      'team': {'abbreviation': abbr}}
    return {'event': {'id': '1', 'uid': 's:40~l:46~e:1', 'date': '2026-10-26T23:00Z',
                      'status': {'period': period, 'displayClock': clock, 'type': {'state': state, 'shortDetail': detail}},
                      'competitions': [{'competitors': [team('CLE', a, True), team('MIN', b, False)]}]}}
assert not parse_game(ev('in', 5, '0.0', 127, 125, 'End of OT'), 'MIN', 'basketball')['over']
assert parse_game(ev('post', 5, '0.0', 127, 125, 'Final/OT'), 'MIN', 'basketball')['final'] == 'FINAL OT'
assert parse_game(ev('post', 4, '0:00', 20, 17, 'Final'), 'MIN', 'football')['final'] == 'FINAL'
from pixel.slides import final_summary, live_game
over = dict(parse_game(ev('post', 5, '0.0', 127, 125, 'Final/OT'), 'MIN', 'basketball'), ended_at=__import__('time').time())
c = SimpleNamespace(now=datetime(2026, 10, 26, 21, 0, tzinfo=TZ), settings={}, feeds={'g': SimpleNamespace(data=over)})
assert live_game('g')(c) is None and final_summary('g', live=True)(c) and final_summary('g', live=False)(c) is None

# Tiers: digest teams show live only in the playoffs or a close game late; championships always
from pixel.slides import shows_live
from pixel.games import close_late
st = lambda tiers: SimpleNamespace(settings={'tiers': tiers})
wild = SAMPLE_GAMES['wild']  # P3, up 3-2; tested as if it were the Lynx' digest-tier game
assert close_late(wild) and shows_live(st({}), 'lynx', wild)
assert not close_late(dict(wild, clock='19:52'))  # hockey: only the last 5 minutes of the third count
blowout = dict(wild, left=dict(wild['left'], score=6))
assert not shows_live(st({}), 'lynx', blowout) and shows_live(st({'lynx': 'live'}), 'lynx', blowout)
assert shows_live(st({}), 'lynx', dict(blowout, postseason=True)) and not shows_live(st({'vikings': 'off'}), 'vikings', blowout)
assert shows_live(st({}), 'wild', blowout)  # the Wild are Live now
assert shows_live(st({}), 'champ_mlb', blowout)
assert close_late(dict(SAMPLE_GAMES['mnufc'], period=2, clock="78'")) and not close_late(SAMPLE_GAMES['mnufc'] | {'clock': "67'"})

# Logos: the crisp method never leaves holes where the smooth one has color (black outlines can't punch gaps)
from pixel.logos import shrink
logo_src = Image.new('RGBA', (100, 100))
from PIL import ImageDraw as _D
_d = _D.Draw(logo_src)
_d.rectangle([10, 10, 90, 90], fill=(255, 200, 40, 255))
for x in range(14, 90, 9):
    _d.line([(x, 10), (x, 90)], fill=(0, 0, 0, 255), width=3)  # dense black outlines inside the shape
smooth, crisp = shrink(logo_src, 26, 'average'), shrink(logo_src, 26, 'majority')
lit = lambda im: {(x, y) for y in range(26) for x in range(26) if im.getpixel((x, y)) != (0, 0, 0)}
assert lit(smooth) <= lit(crisp)

# Logos: a thin one-color outer stroke (the Vikings' white edge) comes out as a solid ring, not dim gaps
ringed = Image.new('RGBA', (300, 300))
_d = _D.Draw(ringed)
_d.ellipse([0, 0, 299, 299], fill=(255, 255, 255, 255))
_d.ellipse([4, 4, 295, 295], fill=(0, 0, 0, 255))  # black line inside the thin white stroke
_d.ellipse([16, 16, 283, 283], fill=(40, 90, 200, 255))
small = shrink(ringed, 26, 'average')
rows = [[x for x in range(26) if (x, y) in lit(small)] for y in range(26)]
edge = [(r[0], y) for y, r in enumerate(rows) if r] + [(r[-1], y) for y, r in enumerate(rows) if r]
assert edge and all(small.getpixel(p) == (255, 255, 255) for p in edge)

# Fantasy basketball: league scoring with double-double bonus; beats against projection (pace while live)
from pixel.fantasy import big_beat, hoops_points
scoring = {'pts': 1, 'reb': 1.2, 'ast': 1.5, 'stl': 3, 'blk': 3, 'to': -1, 'dd': 3, 'td': 3}
assert round(hoops_points({'pts': 29, 'reb': 10, 'stl': 1, 'tpm': 3}, scoring), 1) == 47.0  # 29 + 12 + 3 + dd 3
row = {'pts': 20.0, 'proj': 30.0, 'state': 'in', 'played': 0.5}
assert big_beat(row, .25) == 2 and big_beat(dict(row, pts=17.0), .25) == 1 and big_beat(dict(row, state='post'), .25) == -2 and big_beat(dict(row, pts=None), .25) == 0

# Top-5 flags: only this team's players, labels spelled out, the duplicate NBA points list dropped, ties as T4TH,
# lower-is-better lists (GAA) the right way round, and nobody past 5th
import pixel.games as G
lead = lambda team, name, value: {'team': {'id': team}, 'athlete': {'lastName': name}, 'value': value}
fake = {'leaders': {'categories': [
    {'displayName': 'Goals', 'abbreviation': 'G', 'leaders': [lead('30', 'Kaprizov', 13), lead('9', 'Other', 9)]},
    {'displayName': 'Points Per Game', 'abbreviation': 'PTS', 'leaders': []},
    {'displayName': 'Points', 'abbreviation': 'PTS', 'leaders': [lead('30', 'Twice', 20)]},
    {'displayName': 'Assists', 'abbreviation': 'A', 'leaders': [lead('9', 'A', 12), lead('9', 'B', 11), lead('9', 'C', 10),
                                                                lead('9', 'D', 9), lead('30', 'Hughes', 9), lead('30', 'Sixth', 8)]},
    {'displayName': 'Goals Against Average', 'abbreviation': 'GAA', 'leaders': [lead('9', 'A', 1.3), lead('30', 'Wallstedt', 1.9)]},
    {'displayName': 'Penalty Minutes', 'abbreviation': 'PIM', 'leaders': [lead('30', 'Goon', 40)]}]}}
import dataclasses
real_get, G._get = G._get, lambda url: fake
assert G.top5_flags(dataclasses.replace(next(t for t in G.TEAMS if t.key == 'wild'), league='hockey/espn-only')) == [
    ('KAPRIZOV', '1ST IN GOALS'), ('HUGHES', 'T4TH IN ASSISTS'), ('WALLSTEDT', '2ND IN GAA')]  # ESPN's lists (NFL, NDSU)
G._get = real_get
# NBA and NHL leaders come from the leagues' own lists (to do 25). NBA.com's list holds only qualified players; the
# percentages also need the NBA's minimum makes for the games so far (FG 300 over 82 games: 36.6 after 10)
_nba = lambda name, team, gp, **st: dict(dict.fromkeys(['PTS', 'REB', 'AST', 'STL', 'BLK', 'FG3M', 'FGM', 'FG_PCT', 'FG3_PCT',
                                                         'FTM', 'FT_PCT'], 0), PLAYER=name, TEAM=team, GP=gp, **st)
_rows = [_nba('Rudy Gobert', 'MIN', 10, REB=12.0, FGM=5.0, FG_PCT=.70), _nba('Jaren Jackson Jr.', 'MIN', 10, BLK=3.0),
         _nba('Big Man', 'OKC', 10, REB=13.0), _nba('Few Shots', 'LAL', 10, FG_PCT=.80, FGM=3.0)] + \
        [_nba(f'X Y{k}', 'BOS', 10, PTS=20, REB=6, AST=8, STL=2, BLK=2, FG3M=3, FGM=5, FG_PCT=.5, FG3_PCT=.4, FTM=3, FT_PCT=.9)
         for k in range(6)]
assert G.nba_leader_flags(_rows, 'MIN') == [('GOBERT', '2ND IN REB'), ('JACKSON', '1ST IN BLK'), ('GOBERT', '1ST IN FG%')]
assert ('GOBERT', '1ST IN FG%') not in G.nba_leader_flags(_rows, 'MIN', percentages=False)  # the WNBA: none
_nhl = lambda name, team, v: {'lastName': {'default': name}, 'teamAbbrev': team, 'value': v}
assert G.nhl_leader_flags({'goals': [_nhl('Kaprizov', 'MIN', 9), _nhl('A', 'NSH', 9)], 'points': [_nhl('B', 'X', 20)] * 5 +
                           [_nhl('Kaprizov', 'MIN', 12)]},
                          {'goalsAgainstAverage': [_nhl('A', 'OTT', 1.3), _nhl('Wallstedt', 'MIN', 1.99)]}, 'MIN') == [
    ('KAPRIZOV', 'T1ST IN GOALS'), ('WALLSTEDT', '2ND IN GAA')]
assert G.rank_label([-5, -3, -3], -3) == 'T2ND' and G.rank_label([-5, -3], -5) == '1ST'
assert G.event_label('World Series - Game 7') == 'WORLD SERIES G7' and G.event_label('Big Ten Championship') == 'BIG TEN TITLE'
assert G.series_label('LAD win series 4-3') == 'LAD WINS 4-3' and G.series_label('Series tied 2-2') == 'SERIES TIED 2-2'

# College football: a followed team's conference title game and its division's national title come from ESPN
real_div, G.college_division = G.college_division, lambda espn_id: ('Mountain West', True)
title = lambda key: next(c for c in G.CHAMPIONSHIPS if c[0] == key)[3]()
assert title('ndsuconf') == r'Mountain\ West Championship' and title('ndsutitle') == G.FCS_TITLE
G.college_division = lambda espn_id: ('Big Ten', False)
assert 'Playoff' in title('ndsutitle')
G.college_division = real_div

# Alerts: every row of the spec's alert table plays, 40 frames or fewer per segment, nothing on the border
from pixel import anim
from pixel.alerts import SAMPLES
from pixel.slides import blank
for name, sample in SAMPLES.items():
    steps = anim.frames_for(sample)
    assert steps, name
    runs = [1]
    for _, t in steps[1:]:
        runs.append(1 if t == 0 else runs[-1] + 1)  # each segment starts again at t = 0
    assert max(runs) <= (anim.WIN_FRAMES if sample['kind'] == 'win' else anim.SEG), name  # the win screen is one 80-frame loop
    for img in anim.frames(sample, blank())[::7]:
        assert all(img.getpixel((x, y)) == (0, 0, 0) for x in range(64) for y in range(64)
                   if min(x, y, 63 - x, 63 - y) < 2), name

# Alert detection: a recorded NFL game gives each play once, the try after a touchdown, and the win
from pathlib import Path
rec = Path('data/recordings/nfl/2026-10-26-DAL-at-PHI.jsonl.gz')
if rec.exists():
    from pixel.recorder import read
    feed = G.GameFeed('t', 'football/nfl', 'football', ours='DAL')
    for poll in read(rec):
        feed.parse(poll['raw'])
    kinds = [a['kind'] for a in feed.alerts]
    assert kinds.count('td_pass') == 2 and 'two_point' in kinds and kinds[-1] == 'win', kinds

# Turnovers (to do 27): fumble animation only for a fumble; downs and a muffed punt get the plain card
from pixel import alerts as _A
_g = _A._sample_game('football')
_to = lambda kind, text: [(a['kind'], a['sub'], a['team']['abbr'])
                          for a in _A.football({'type': {'text': kind}, 'text': text, 'isTurnover': True,
                                                'start': {'team': {'id': '2'}}}, _g, None)]
assert _to('Pass Interception Return', 'X pass INTERCEPTED by H.Smith at 50') == [('big_play', 'INTERCEPTION', 'MIN')]
assert _to('Fumble Recovery (Opponent)', 'X FUMBLES, RECOVERED by MIN-B.Cashman') == [('big_play', 'FUMBLE', 'MIN')]
assert _to('Punt', 'P punts 40 yards. A.Returner MUFFS catch, RECOVERED by GB-X') == [('turnover', 'MUFFED PUNT', 'GB')]
assert _to('Turnover on Downs', 'J.Love pass incomplete') == [('turnover', 'ON DOWNS', 'MIN')]
assert _to('Rush', 'J.Love up the middle') == [('turnover', '', 'MIN')]

# A failed 2-point try (to do 38): Detroit's at the Vikings game, Nov 1, plays the NO GOOD card for DET
rec = Path('data/recordings/nfl/2026-11-01-MIN-at-DET.jsonl.gz')
if rec.exists():
    from pixel.recorder import read
    feed = G.GameFeed('t', 'football/nfl', 'football', ours='MIN')
    for poll in read(rec):
        feed.parse(poll['raw'])
    fails = [a['team']['abbr'] for a in feed.alerts if a['kind'] == 'two_point_fail']
    assert fails == ['DET'] and 'two_point' in [a['kind'] for a in feed.alerts], fails

# Wild vs Lightning (Nov 7, to do 36): Foligno's 'Misconduct' plays nothing; Boldy's overtime penalty, never renamed
# from the placeholder, plays a plain PENALTY after 2 minutes; the overtime goal has no OVERTIME tag
rec = Path('data/recordings/nhl/2026-11-07-TB-at-MIN.jsonl.gz')
if rec.exists():
    from pixel.recorder import read
    _clock = [0]
    _A.time, _keep = SimpleNamespace(time=lambda: _clock[0]), _A.time
    feed = G.GameFeed('t', 'hockey/nhl', 'hockey', ours='MIN')
    for poll in read(rec):
        _clock[0] = poll['t']
        feed.parse(poll['raw'])
    _A.time = _keep
    pens = [(a['sub'], a['player']) for a in feed.alerts if a['kind'] == 'penalty']
    assert 'MISCONDUCT' not in [p[0] for p in pens] and pens[-1] == ('', 'M.BOLDY'), pens
    assert not any(a.get('tag') == 'OVERTIME' for a in feed.alerts)

# Wolves dunks (Nov 2 vs MIL): all three made ones, two of them relabelled from a layup and a tip shot minutes
# later; none for the blocked one or Milwaukee's miss; the gap skips the rest rather than saving them
rec = Path('data/recordings/nba/2026-11-02-MIL-at-MIN.jsonl.gz')
if rec.exists():
    from pixel import alerts as _A
    from pixel.recorder import read
    for _gap, _want in ((_A.DUNK_GAP, ['ALLEY-OOP', 'SLAM DUNK', 'SLAM DUNK']), (3 * 3600, ['ALLEY-OOP'])):
        _A.DUNK_GAP, _keep = _gap, _A.DUNK_GAP
        feed = G.GameFeed('t', 'basketball/nba', 'basketball', ours='MIN')
        for poll in read(rec):
            feed.parse(poll['raw'])
        _A.DUNK_GAP = _keep
        dunks = [a for a in feed.alerts if a['kind'] == 'dunk']
        assert [a['label'] for a in dunks] == _want, dunks
        assert dunks[0]['alley'] and dunks[0]['player'] == 'R.GOBERT'

# Wild at Flyers (Nov 3): ESPN posts each penalty first as 'Penalty Shot Infraction', then renames it. No penalty
# shot alerts; each minor fires once, under its real name (the misconduct gives no power play, so no alert)
rec = Path('data/recordings/nhl/2026-11-03-MIN-at-PHI.jsonl.gz')
if rec.exists():
    from pixel.recorder import read
    feed = G.GameFeed('t', 'hockey/nhl', 'hockey', ours='MIN')
    for poll in read(rec):
        feed.parse(poll['raw'])
    pens = [a['sub'] for a in feed.alerts if a['kind'] == 'penalty']
    assert not any(a['kind'].startswith('ps_') for a in feed.alerts), feed.alerts
    assert pens == ['HOOKING', 'HOOKING', 'CROSS CHECKING', 'HOLDING', 'HOLDING', 'CROSS CHECKING'], pens

# Household: reminders, countdown wording, holidays, New Year's Eve
from datetime import date as _date
# Reminders (to do 94): Apple's repeat rules, checked by the days they land on
_rm = lambda **k: H.clean_reminder({'text': 'Garbage pickup tomorrow', 'start': '2026-11-01', **k})
_on = lambda r, y, m: [d for d in range(1, 32) if (_date(y, m, 1) + timedelta(days=d - 1)).month == m
                       and H.reminder_on(r, _date(y, m, d))]
assert _on(_rm(unit='week', days=[6]), 2026, 11) == [1, 8, 15, 22, 29]  # Matt's garbage one: every Sunday
assert _on(_rm(unit='week', days=[6, 0], every=2), 2026, 11) == [1, 2, 15, 16, 29, 30]  # weeks start on Sunday
assert _on(_rm(unit='month', mode='each', dates=[1, 15]), 2026, 12) == [1, 15]
assert _on(_rm(unit='month', mode='each', dates=[31]), 2026, 11) == []  # no 31st in November: skipped
assert _on(_rm(unit='month', mode='on', nth=2, weekday=1), 2026, 11) == [10]  # the second Tuesday
assert _on(_rm(unit='month', mode='on', nth=-1, weekday=4), 2026, 11) == [27]  # the last Friday
assert _on(_rm(unit='month', mode='on', nth=-2, weekday=4), 2026, 11) == [20]  # next to last
assert _on(_rm(unit='month', mode='on', nth=5, weekday=0), 2026, 11) == [30] and \
    _on(_rm(unit='month', mode='on', nth=5, weekday=0), 2026, 12) == []  # a fifth Monday only when there is one
_r2 = _rm(unit='month', mode='each', dates=[1], every=2)
assert [m for m in range(1, 13) if H.reminder_on(_r2, _date(2027, m, 1))] == [1, 3, 5, 7, 9, 11]  # every 2 months
_ru = _rm(unit='week', days=[6], until='2026-11-15')
assert _on(_ru, 2026, 11) == [1, 8, 15] and not H.reminder_on(_rm(unit='week', days=[5]), _date(2026, 10, 31))
for _bad in ({'unit': 'week', 'days': []}, {'unit': 'month', 'mode': 'each', 'dates': []}, {'unit': 'day'},
             {'unit': 'week', 'days': [6], 'until': '2026-10-01'}, {'unit': 'month', 'mode': 'on', 'nth': 6}, {'text': ' '}):
    try:
        _rm(**_bad)
        raise AssertionError(_bad)
    except ValueError:
        pass
from pixel import slides as SL
_rs = {'countdowns': [], 'reminders': [dict(_rm(unit='week', days=[6], picture='🗑️'), id='1')]}
_rx = lambda d, el=0: SimpleNamespace(now=datetime(2026, 11, d, 9, tzinfo=TZ), household=_rs, elapsed=el,
                                      settings={'seconds_per_slide': 30})
assert SL.reminder(_rx(22)) is not None and SL.reminder(_rx(23)) is None  # all day Sunday, not Monday
assert SL.agenda(SimpleNamespace(**{**vars(_rx(18)), 'feeds': {}, 'settings': {'agenda': True, 'seconds_per_slide': 30}})) is not None
assert H.countdown_text({'type': 'birthday', 'date': '2021-11-15'}, _date(2026, 10, 27)) == (19, 'TURNS 5')
assert H.countdown_text({'type': 'anniversary', 'date': '2005-11-01'}, _date(2026, 10, 27))[1] == '21ST ANNIVERSARY'
assert H.countdown_text({'type': 'anniversary', 'date': '2015-11-01'}, _date(2026, 10, 27))[1] == '11TH ANNIVERSARY'
# Forecast (to do 79): the chance always shows, as the number and a bar, even at 0%
_fd = [{'date': _date(2026, 11, 18) + timedelta(days=i), 'high': 60, 'low': 40, 'cond': 'cloudy', 'pop': p}
       for i, p in enumerate((0, 47, 100))]
from pixel import slides as SL
_fc = SL.forecast(SimpleNamespace(now=datetime(2026, 11, 18, 8, tzinfo=TZ), feeds={'weather': SimpleNamespace(data={'days': _fd})}))
assert _fc.getpixel((2, 55)) != (0, 0, 0) and _fc.getpixel((50, 55)) == SL.BLUE and _fc.getpixel((57, 55)) == SL.BLUE
assert _fc.getpixel((2, 55)) != SL.BLUE  # 0%: the empty track only
# Countdowns (to do 66): a still page from 2 to 30 days, a loop at 1 day and on the day; Christmas isn't one any more
from pixel import countdowns as CD
_cdc = {'id': '1', 'name': 'Lizzie', 'type': 'birthday', 'date': '2023-02-03'}
assert CD.when_of(_cdc, _date(2027, 1, 22)) == (_date(2027, 2, 3), 4)
assert len(CD.frames('Lizzie', 'birthday', _date(2027, 2, 3), 4, 12)) == 1
assert len(CD.frames('Lizzie', 'birthday', _date(2027, 2, 3), 4, 1)) == CD.N == len(CD.frames('X', 'other', _date(2027, 2, 3), 0, 0, '🏖️'))
assert CD.shown_name('Matt and Maddie') == 'MATT + MADDIE'
_cs = H.Store(Path('/nonexistent/household.json'))
_cs.update(countdowns=[_cdc])
_cx = lambda d: SimpleNamespace(household=_cs, now=datetime(*d, 9, tzinfo=TZ), elapsed=0, slot=0, scrolls=[], intro=None)
assert SL.countdown(_cx((2026, 12, 10))) is None  # Christmas has its own slide now (to do 91)
_c1 = _cx((2027, 2, 2))
assert SL.countdown(_c1) is not None and _c1.intro[3:] == (True,)  # 1 day: a looping GIF
_c12 = _cx((2027, 1, 22))
assert SL.countdown(_c12) is not None and _c12.intro is None  # 12 days: a still
assert SL.preview({'kind': 'countdown', 'name': 'Trip', 'type': 'other', 'date': '2027-03-06', 'days': '0'}, datetime(2026, 11, 18)).getbbox()
# Christmas (to do 91): its own slide and switch, from 25 days out; it has the day, not the holiday slide
_xc = lambda d, **k: SimpleNamespace(now=datetime(*d, 9, tzinfo=TZ), settings=dict({'christmas': True}, **k), elapsed=0, slot=0, intro=None)
assert SL.christmas(_xc((2026, 11, 29))) is None and SL.christmas(_xc((2026, 11, 30))) is not None
assert SL.christmas(_xc((2026, 12, 18), christmas=False)) is None
_xd = _xc((2026, 12, 25))
assert SL.christmas(_xd) is not None and _xd.intro[3:] == (True,) and len(_xd.intro[1]) == CD.XMAS_N
assert SL.holiday(_xc((2026, 12, 25))) is None and SL.holiday(_xc((2026, 12, 25), christmas=False)) is not None
assert CD.xmas_stage(25) == (0, 0, False, 0) and CD.xmas_stage(1) == (4, 30, True, len(CD.GIFTS))
_xp = SimpleNamespace(**{**vars(_xc((2026, 7, 1))), 'preview_days': 12})  # the console's preview, any time of year
assert SL.christmas(_xp) is not None
# This week (to do 56): titles shortened by rules; 5 days; days with nothing skipped; a full day takes two turns
assert SL.short_title('Photos with Santa – Eden Prairie Center 🍼🎒') == 'PHOTOS WITH SANTA'
assert SL.short_title('Cirque Musica (3 PM) 🎮') == 'CIRQUE MUSICA' and SL.short_title('Doctor appointment') == 'DR APPT'
_ev = lambda d, h, t: {'start': datetime(2026, 11, d, h or 0, tzinfo=TZ).isoformat(), 'all_day': h is None, 'title': t}
_wk = {'subscribed': SimpleNamespace(data={'events': [_ev(18, 9, 'Donuts'), _ev(21, None, 'Dog show'), _ev(22, 10, 'Market'),
       _ev(22, 15, 'Cirque Musica Holiday Wonderland'), _ev(22, 18, 'Chaska Firemens Park Tree Lighting'),
       _ev(22, 19, 'Cirque Musica Holiday Wonderland evening'), _ev(24, 9, 'Day six: not shown')]})}
_wc = lambda el: SimpleNamespace(now=datetime(2026, 11, 18, 8, tzinfo=TZ), feeds=_wk, household=None, elapsed=el,
                                 settings={'agenda': True, 'seconds_per_slide': 30})
_lit = lambda img: [i for i in range(5) if img.getpixel((4 + i * 11 - 2, 15)) == (25, 60, 55)]
assert [_lit(SL.agenda(_wc(el)))[0] for el in (0, 8, 16, 23)] == [0, 3, 4, 4]  # Wed, Sat, Sun, Sun again (7.5 s each)
# Messages with emoji (to do 67): an emoji in the text becomes the picture; only one emoji is a valid picture;
# lopsided emoji are centred by the middle of their colour; the picture and the words stay inside the screen
from pixel import emoji as EM
from pixel.slides import message_card
assert EM.split('Dinner at 6! 🍕') == ('Dinner at 6!', '🍕') and EM.split('Hi 👍🏽 there 🎉')[1] == '👍🏽'
assert EM.valid('') and EM.valid('🍕') and EM.valid('❤️') and not EM.valid('🍕🎂') and not EM.valid('pizza')
_pz = EM.picture('🍕', 30)
assert _pz is not None and EM.centre_x(_pz, 60) < (60 - _pz.width) // 2  # the slice's weight is right of its box
for _t in ('LIZZIE', 'I love Maddie more than life itself', '', 'a much longer message ' * 6):
    assert message_card(_t, '❤️').getbbox() is not None
assert H.holidays(2026)['THANKSGIVING'] == _date(2026, 11, 26) and H.easter(2027) == _date(2027, 3, 28)
assert H.holidays(2026)['MEMORIAL DAY'] == _date(2026, 5, 25) and H.holidays(2026)["MOTHER'S DAY"] == _date(2026, 5, 10)
from pixel.slides import new_years_eve
nye = lambda h, m, s: new_years_eve(SimpleNamespace(now=datetime(2026, 12, 31, h, m, s, tzinfo=TZ)))
assert nye(23, 49, 0) is None and nye(23, 50, 0) is not None and nye(23, 59, 55) is not None
assert new_years_eve(SimpleNamespace(now=datetime(2027, 1, 1, 0, 1, 0, tzinfo=TZ))) is not None
assert new_years_eve(SimpleNamespace(now=datetime(2027, 1, 1, 0, 5, 0, tzinfo=TZ))) is None
# The timer (to do 92): whole minutes from now, or until a clock time (tomorrow once it's passed), under 3 hours;
# the last 30 seconds and a minute of ALL DONE! take the screen and hold alerts back; then it's gone
from pixel import timer as _T
import pixel.slides as _S
from pixel.engine import Engine as _E
_n0 = datetime(2026, 11, 18, 15, 0, 20, tzinfo=TZ)
_t = _T.start(_n0, minutes=20)
assert _t['end'] == _n0 + timedelta(minutes=20) and _t['total'] == 1200 and _t['stay']
assert _T.start(_n0, until='15:45')['end'] == datetime(2026, 11, 18, 15, 45, tzinfo=TZ)
assert _T.start(_n0, until='17:59', stay=False)['total'] == 2 * 3600 + 58 * 60 + 40
assert _T.start(datetime(2026, 11, 18, 23, 30, tzinfo=TZ), until='00:10')['end'] == datetime(2026, 11, 19, 0, 10, tzinfo=TZ)
for _bad in ({'minutes': 180}, {'minutes': 0}, {'minutes': None}, {'until': '18:01'}, {'until': '15:00'}, {'until': 'soon'}):
    try:
        _T.start(_n0, **_bad)
        raise AssertionError(_bad)
    except ValueError:
        pass
_at = lambda secs: _t['end'] - timedelta(seconds=secs)  # noqa: E731
assert [_T.phase(_t, _at(x)) for x in (600, 31, 29, 1, -1, -59, -61)] == ['run', 'run', 'takeover', 'takeover', 'done', 'done', None]
assert _T.phase(None, _n0) is None and not _T.holds_alerts(None, _n0)
_tt = dict(_t, stay=False)  # taking turns: the screen only for the last 30 seconds and ALL DONE!
assert not _T.takes_screen(_tt, _at(600)) and _T.takes_screen(_tt, _at(20)) and _T.takes_screen(_tt, _at(-30))
assert _T.takes_screen(_t, _at(600)) and not _T.takes_screen(_t, _at(-61))
assert not _T.holds_alerts(_t, _at(60)) and _T.holds_alerts(_t, _at(40)) and _T.holds_alerts(_t, _at(-30))
assert not _T.holds_alerts(_t, _at(-61))
assert len(_T.frames(600)) == 1 and len(_T.frames(300)) == len(_T.frames(5)) == 10  # the sand timer for the last 5 minutes
_sand = lambda secs: sum(1 for f in [_T.frames(secs)[0]] for x in range(60) for y in range(18, 34)  # noqa: E731
                         if f.getpixel((x, y)) in (_T.SAND, _T.SAND_LIGHT, _T.SAND_SHADE))
assert _sand(300) > _sand(150) > _sand(1) and _sand(1) < 3  # the top bulb empties with the time
assert _sand(300) == sum(1 for f in [_T.frames(60, 60)[0]] for x in range(60) for y in range(18, 34)
           if f.getpixel((x, y)) in (_T.SAND, _T.SAND_LIGHT, _T.SAND_SHADE))  # a 1-minute timer starts full
_tc = SimpleNamespace(now=_at(20), timer=_t, intro=None)
assert _S.timer_slide(_tc) is not None and _tc.intro[3] and len(_tc.intro[1]) == 57  # 5 seconds and 1 more, 10 a second, from 0.3 s in (EARLY)
assert _T.loop(20.0)[0] == _T.loop(16.0)[0] != _T.loop(15.0)[0] and len(_T.loop(19.6)[1]) == 56  # starts 0.4 s in
assert len(_T.loop(2.0)[1]) == 30  # the last chunk ends at 0:00
_tc = SimpleNamespace(now=_at(-10), timer=_t, intro=None)
assert _S.timer_slide(_tc) is not None and _tc.intro[0][0] == 'timer_done'
assert _tc.intro[2] == _T.DONE_MS == 50 and len(_tc.intro[1]) == 60  # ALL DONE!: a 3-second loop, 20 frames a second
assert len({f.tobytes() for f in _T.done_frames()}) == 60  # every frame moves (no repeats that read as slow motion)
assert _T._done(60).tobytes() == _T.done_frames()[0].tobytes()  # it loops without a jump
assert _S.timer_slide(SimpleNamespace(now=_at(-61), timer=_t, intro=None)) is None
assert _S.timer_slide(SimpleNamespace(now=_n0, timer=None, intro=None)) is None
_et = _E({}, SimpleNamespace(__getitem__=lambda s, k: None))
_et.action({'do': 'timer_start', 'minutes': 5, 'stay': False})
assert _et.timer['total'] == 300 and _et.stay_on() and _et.scheduler.soon == 'timer'  # it wakes quiet hours
assert _T.state(_et.timer, _et.now())['left'] in (299, 300)
_et.action({'do': 'timer_stop'})
assert _et.timer is None
motion = {'event': 'Tornado Warning', 'description': '', 'ends': '2026-05-01T17:45:00-05:00',
          'parameters': {'eventMotionDescription': ['...storm...235DEG...25KT...44.7,-93.6']}}
assert [H.is_major(a) for a in H.SAMPLE_ALERTS] == [True, True, False]  # frost advisory: just a page
assert H.alert_details(motion, datetime.fromisoformat('2026-05-01T17:20:00-05:00')) == ['ENDS IN 25 MIN', 'MOVING NE 29 MPH']

# A final first seen after a restart is as old as the game, not brand new (it would take over the screen again)
import time as _t
from pixel.games import estimated_end
assert _t.time() - estimated_end({'start': '2026-10-25T17:00Z', 'sport': 'football'}) > 4 * 3600
assert estimated_end({'start': '2099-01-01T00:00Z', 'sport': 'hockey'}) <= _t.time()

# Photo crops from the console: a square inside the photo whatever the numbers say
from PIL import Image as _I
from pixel.extras import apply_crop
_p = _I.new('RGB', (200, 100))
assert apply_crop(_p, {'x': 0.5, 'y': 0.5, 's': 1.0}).size == (100, 100)
assert apply_crop(_p, {'x': 1.0, 'y': 0.0, 's': 0.5}).getbbox() is None and apply_crop(_p, {'x': 1.0, 'y': 0.0, 's': 0.5}).size == (50, 50)
# Fantasy basketball moves to the live share while one of Matt's players is in a game
from pixel import fantasy as _fz
from pixel.slides import SLIDES as _SL
_c = SimpleNamespace(feeds={'hoops': SimpleNamespace(data=_fz.HOOPS_SAMPLE)}, settings={'big_beat': 40, 'seconds_per_slide': 30},
                     now=datetime(2026, 1, 5, 20, 0, 0), elapsed=0, scrolls=[], cycle=0)
assert _SL['hoops0_live'][0](_c) is not None and _SL['hoops0'][0](_c) is None
# Breaks: the summary takes the game's live turn for its first minutes, then the game steps aside
import time as _tm
import pixel.slides as _S
_g = dict(SAMPLE_GAMES['vikings'], label='HALF', leaders=[], **{'break': True, 'break_since': _tm.time()})
_bc = SimpleNamespace(now=datetime(2026, 11, 1, 14, 0), elapsed=0, scrolls=[], cycle=0, feeds={'vikings': SimpleNamespace(data=_g)},
                      settings={'tiers': {}, 'seconds_per_slide': 30})
assert _S.live_game('vikings')(_bc) is None and _S.break_summary('vikings')(_bc) is not None
_g['break_since'] -= 600
assert _S.break_summary('vikings')(_bc) is None
# Fantasy odds flip: an alert when the win chance crosses 50% while NFL games are on, nothing inside 49-51%
from pixel.engine import Engine as _E
_lg = lambda w: {'nfl_live': True, 'leagues': [{'id': 'L', 'name': 'Empire', 'nick': {1: 'ME', 2: 'YOU'},
                                                'mine': ({'roster': 1, 'win': w}, {'roster': 2, 'win': 1 - w})}]}
_fz2 = SimpleNamespace(data=_lg(0.45))
_e = _E({'fantasy': _fz2}, SimpleNamespace(__getitem__=lambda s, k: None))
for _w in (0.45, 0.50, 0.47, 0.53):
    _fz2.data = _lg(_w)
    _e.fantasy_flips()
assert [q[2]['label'] for q in _e.queue] == ['FAVORED!'], _e.queue
# Plays from NFL games watched only for fantasy: Matt's player gets through, anyone else is dropped
_ff = SimpleNamespace(data={'leagues': [{'id': 'L', 'mine': ({'starters': [{'name': 'J.CHASE', 'team': 'CIN'}]}, {'starters': []})}]})
_src = SimpleNamespace(alerts=[{'kind': 'td_pass', 'sport': 'football', 'player': 'J.CHASE', 'text': '', 'team': {'abbr': 'CIN'}, 'fantasy_only': True},
                               {'kind': 'td_rush', 'sport': 'football', 'player': 'N.HARRIS', 'text': '', 'team': {'abbr': 'PIT'}, 'fantasy_only': True}])
_e2 = _E({'fantasy': _ff, 'fantasy_games': _src}, SimpleNamespace(__getitem__=lambda s, k: None))
_e2.take_alerts()
assert [q[2]['player'] for q in _e2.queue] == ['J.CHASE']
# A tornado watch (NWS calls it Extreme) is a calm page with the radar in the rotation; a warning takes over
from pixel import household as _H
_watch = {'id': 'w1', 'event': 'Tornado Watch', 'severity': 'Extreme', 'ends': None, 'details': []}
_warn = dict(_watch, id='w2', event='Tornado Warning')
assert not _H.is_major(_watch) and _H.is_major(_warn) and _H.wants_radar(_watch)
_wc = SimpleNamespace(now=datetime(2026, 10, 28, 17, 0), elapsed=0, scrolls=[], muted=set(), settings={},
                      feeds={'nws_alerts': SimpleNamespace(data=[_watch]), 'radar': SimpleNamespace(data=_H.sample_radar())})
assert _S.severe_weather(_wc) is None and _S.weather_advisory(_wc) is not None
assert _S.radar(_wc) is None and _S.radar_watch(_wc) is not None
_wc.feeds['nws_alerts'].data = [_watch, _warn]
assert _S.severe_weather(_wc) is not None and _S.radar(_wc) is not None and _S.radar_watch(_wc) is None
# Now playing: only while music plays; accents and & come out in the display font
import time as _t2
from PIL import Image as _Im
_song = {'title': 'Café & Me', 'artist': 'Beyoncé', 'is_playing': True, 'art': _Im.new('RGB', (36, 36), (200, 0, 0)),
         'progress_ms': 60000, 'duration_ms': 180000, 'fetched_at': _t2.time()}
_sc = SimpleNamespace(feeds={'spotify': SimpleNamespace(data=_song)}, settings={'spotify': True}, scrolls=[], elapsed=0)
assert _S.now_playing(_sc) is not None and _S._plain('Café & Me') == 'CAFE + ME'
_song['is_playing'] = False
assert _S.now_playing(_sc) is None
# Every alert fits the Pixoo at every other frame at most (it keeps ~60 frames; past that it loses the ending)
for _n, _a in SAMPLES.items():
    assert len(anim.frames_for(_a)) <= 120, (_n, len(anim.frames_for(_a)))

# Basketball's replays (to do 47): the dunk, the rebound, the assist. Each small player matches the close-up he cuts
# to; the alley-oop dunk is the assist without the passer pointing at the end; and the lob ends in the cutter's two
# hands, in the air and short of the rim (it used to fly straight to the basket).
_kit = lambda look: dict(anim.bk_kit((1, 2, 3), (4, 5, 6), look))  # noqa: E731
assert _kit('dunker')['T'] == (4, 5, 6) and _kit('dunker')['H'] is None  # a headband
assert _kit('center')['A'] == (4, 5, 6) and _kit('center')['T'] == _kit('center')['h']  # a wristband, no headband
assert _kit('guard')['H'] == _kit('guard')['h'] == _kit('guard')['T']  # big hair, no headband
assert _kit('them')['S'] != _kit('dunker')['S']
_ast, _oop = anim.frames_for(SAMPLES['10 assists']), anim.frames_for(SAMPLES['Alley-oop'])
assert len(_ast) - len(anim.count_up(SAMPLES['10 assists'])) - len(_oop) == anim.POINT >= 20, (len(_ast), len(_oop))  # held on the passer
_im = Image.new('RGB', (64, 64))
_oop[12 + 4 + 6 + 1 + 4 + 5][0](_im, 0)  # the catch: the last picture of the lob
_ball = [(x, y) for x in range(64) for y in range(64) if _im.getpixel((x, y)) == (235, 115, 35)]
assert _ball and max(x for x, _ in _ball) < anim.BK_RIM_X0 and max(y for _, y in _ball) < anim.BK_RIM_Y, _ball
assert len(anim.cut(lambda img, i: None, 3, (1, 2))) == 4  # a picture held twice is slow motion

# Hockey's replays (to do 48): the goal and the penalty shot. A shootout attempt is the penalty shot's first 40
# frames, so the result must be on screen inside them: the goal and the save are the same until the deke, and differ
# by frame 39. The home crowd hops only when its own man won the duel.
def _draw(step):
    im = Image.new('RGB', (64, 64))
    step[0](im, step[1])
    return im.tobytes()
_pss = anim.frames_for(SAMPLES['Penalty shot save'])
_psg = anim.penalty_shot(SAMPLES['Penalty shot save'], True)  # the same two teams, scoring instead
assert all(_draw(_psg[k]) == _draw(_pss[k]) for k in range(12)) and _draw(_psg[39]) != _draw(_pss[39])
assert len(anim.frames_for(SAMPLES['Shootout goal (hockey)'])) == len(anim.frames_for(SAMPLES['Shootout save (hockey)'])) == 40
assert _draw(anim.frames_for(SAMPLES['Shootout save (hockey)'])[39]) == _draw(_pss[39])
assert anim.hk_duel(SAMPLES['Penalty shot goal'], True)[4] and anim.hk_duel(SAMPLES['Penalty shot save'], False)[4]
assert not anim.hk_duel(SAMPLES['Penalty shot save'], True)[4]  # the visitors scoring: the building stays quiet
assert len(anim.frames_for(SAMPLES['Empty-net goal'])) == len(anim.frames_for(SAMPLES['Hockey goal']))
_en = Image.new('RGB', (64, 64))
anim.frames_for(SAMPLES['Empty-net goal'])[8 + 4 + 3 + 9][0](_en, 0)  # the last slow picture: the puck at the goal line
_puck = [y for x in range(64) for y in range(64) if _en.getpixel((x, y)) == (34, 34, 42)]
assert _puck and min(_puck) > 40, _puck  # an empty-netter slides in along the ice, it doesn't go top corner
# Football's replays (to do 49): each pair hides its ending. With the same two teams, the rushing touchdown and the
# fumble are the same pictures up to the BOOM, the receiving touchdown and the interception up to the catch's flash.
from pixel import football as _fb
def _pic(step):
    im = Image.new('RGB', (64, 64))
    step[0](im, step[1])
    return im.tobytes()
_flip = lambda a: {**a, 'team': a['other'], 'other': a['team']}  # a turnover's alert belongs to the defence
for _name, _play, _shared in (('Rushing TD', _fb.run_replay, 16), ('Receiving TD', _fb.pass_replay, 30)):
    _td, _to = _play(SAMPLES[_name], False), _play(_flip(SAMPLES[_name]), True)
    assert len(_td) == len(_to) and all(_pic(x) == _pic(y) for x, y in zip(_td[:_shared], _to[:_shared])), _name
    assert _pic(_td[_shared + 2]) != _pic(_to[_shared + 2]), _name  # and then they part
assert len(anim.frames_for(SAMPLES['Fumble'])) == 53 and len(anim.frames_for(SAMPLES['Interception'])) == 57
_six, _int = anim.frames_for(SAMPLES['Pick six']), _fb.pass_replay(SAMPLES['Pick six'], True)
assert all(_pic(x) == _pic(y) for x, y in zip(_six[:36], _int[:36])) and len(_six) > len(_int)  # the interception, then the return (to do 52)
assert anim.card_alert(SAMPLES['Receiving TD'])['label'] == 'TOUCHDOWN' and 'td_pass' in anim.CARD_AFTER
# HOT: not off one early basket
from pixel.fantasy import big_beat as _bb
_row = {'pts': 2.0, 'proj': 40.0, 'played': 0.05, 'state': 'in'}
assert _bb(_row, 0.25) == 0 and _bb(dict(_row, pts=25.0, played=0.4), 0.25) == 2
# HOT: a few minutes up, then a rest, even if he stays hot
_S._hot.clear()
_r = [{'id': 'curry'}]
assert _S._hot_now(_r, 0) == _r and _S._hot_now(_r, 100) == _r and _S._hot_now(_r, 400) == []
assert _S._hot_now(_r, 181 + 1800 + 1) == _r
# The team's live game (to dos 20, 21): PLAYING NOW / NOW while it's on, gone once it's over, matched by id or start
from pixel.slides import upcoming_now, event_calendar
_inf = {'upcoming': [{'id': '7', 'date': '2026-11-10T01:00Z', 'opp': 'DAL', 'home': True, 'tv': ''},
                     {'id': '8', 'date': '2026-11-12T01:00Z', 'opp': 'LAL', 'home': False, 'tv': ''}]}
assert [l for _, l in upcoming_now(_inf, {'id': '7', 'state': 'in'})] == [True, False]
assert [u['opp'] for u, _ in upcoming_now(_inf, {'id': '7', 'state': 'post'})] == ['LAL']
assert [l for _, l in upcoming_now(_inf, {'id': '7', 'state': 'pre'})] == [False, False]
assert upcoming_now({'upcoming': [{'date': '2026-11-10T01:00Z'}]}, {'id': 'x', 'start': '2026-11-10T01:00:00Z', 'state': 'in'})[0][1]
_late = datetime(2026, 11, 9, 23, 30, tzinfo=TZ)  # 4 1/2 hours after a 7 PM start: overtime and a long delay
_cal = lambda state: event_calendar(SimpleNamespace(now=_late, settings={'tiers': {k.key: 'off' for k in TEAMS} | {'wolves': 'live'}},
    feeds={'info_wolves': SimpleNamespace(data=SAMPLE_INFO['wild'] | {'upcoming': [dict(_inf['upcoming'][0], date='2026-11-10T00:00Z')]}),
           'wolves': SimpleNamespace(data={'id': '7', 'state': state})} | {k: SimpleNamespace(data=None) for k in
           [f'info_{t.key}' for t in TEAMS if t.key != 'wolves'] + [t.key for t in TEAMS if t.key != 'wolves']}))
assert _cal('in') is not None and _cal('post') is not None  # a finished game stays in its day (to do 75)
from pixel.slides import calendar_games
_fin = {'id': '7', 'state': 'post', 'left': {'abbr': 'DAL', 'score': 108}, 'right': {'abbr': 'MIN', 'score': 112}}
_rows = calendar_games(dict(_inf, abbr='MIN'), _fin)  # the final from the game feed, before the schedule refreshes
assert [(k, u.get('won'), u.get('us'), u.get('them')) for u, k in _rows] == [('post', True, 112, 108), ('pre', None, None, None)]
assert [k for _, k in calendar_games(dict(_inf, abbr='MIN'), {'id': '7', 'state': 'in'})] == ['live', 'pre']
_res = {'id': '6', 'date': '2026-11-08T01:00Z', 'opp': 'SAS', 'home': True, 'us': 90, 'them': 99, 'won': False, 'tie': False}
assert [k for _, k in calendar_games(dict(_inf, abbr='MIN', results=[_res]), {})] == ['pre', 'pre', 'post']  # later from results
assert [u['id'] for u, k in calendar_games(dict(_inf, abbr='MIN', results=[dict(_res, id='7')]), _fin) if k == 'post'] == ['7']  # no double
# A final asks for a fresh team record now and again 10 minutes later, once each (to do 55)
from pixel.games import info_refresh_due
_gd, _done = {'id': '7', 'over': True, 'ended_at': 1000.0}, set()
assert not info_refresh_due({'id': '7', 'over': False, 'ended_at': 1000.0}, _done, 1100.0) and not info_refresh_due(None, _done, 1100.0)
assert info_refresh_due(_gd, _done, 1000.0) and not info_refresh_due(_gd, _done, 1300.0)
assert info_refresh_due(_gd, _done, 1700.0) and not info_refresh_due(_gd, _done, 1800.0)
assert not info_refresh_due(dict(_gd, id='8', ended_at=0.0), set(), 100000.0)  # an old final after a restart: no refresh
# Football: when ESPN sends no down, the last one stays dim for a few minutes, unless the drive is over (to do 82)
from pixel.games import keep_down
_fb = lambda **k: dict({'id': 'g', 'sport': 'football', 'state': 'in', 'left': {'score': 7}, 'right': {'score': 0}, 'possession': 'left',
                        'down': None}, **k)
_d1 = _fb(down=2, distance=7, goal=False, spot='GB 34', ball=66, red_zone=False)
keep_down(None, _d1, None, 1000.0)
assert _d1['down_at'] == 1000.0 and 'down_stale' not in _d1
_d2 = _fb()
keep_down(_d1, _d2, {'text': 'timeout', 'type': {'text': 'Official Timeout'}}, 1100.0)
assert _d2['down'] == 2 and _d2['spot'] == 'GB 34' and _d2['down_stale'] and _d2['down_at'] == 1000.0
_d3 = _fb()
keep_down(_d2, _d3, None, 1200.0)  # still blank: carried on again
assert _d3['down_stale']
for _why, _g, _lp in (('too long', _fb(), None), ('score', _fb(left={'score': 10}), None), ('ball changed', _fb(possession='right'), None),
                      ('punt', _fb(), {'type': {'text': 'Punt'}}), ('kickoff', _fb(), {'text': 'J.Smith kicks off'}),
                      ('break', _fb(**{'break': True}), None)):
    keep_down(_d1, _g, _lp, 1000.0 + (300 if _why == 'too long' else 60))
    assert not _g.get('down'), _why
_img = _SL['vikings'][0](SimpleNamespace(now=datetime(2026, 11, 15, 13, 0, tzinfo=TZ), settings={'seconds_per_slide': 30}, elapsed=0,
                                         scrolls=[], cycle=0, slot=0, feeds={'vikings': SimpleNamespace(data=dict(
                                             G.SAMPLE_GAMES['vikings'], down_stale=True))}))
assert _img.crop((0, 38, 60, 52)).getbbox()  # the strip is still drawn, dim
# Fantasy TONIGHT list (to do 62): under each name a bar shows how far his game has gone (yellow while on, grey once
# final, only the dark track before tip-off); players still to tip off come last; a long list scrolls a row at a time
from pixel.slides import TONIGHT_ROW, YELLOW as _YL, BAR_DONE, BAR_TRACK
_h8 = copy.deepcopy(HOOPS_SAMPLE)
_l8 = _h8['leagues'][0]
for _n, _r in enumerate(_l8['players'] + _l8['opp_players']):
    _r.update(state='post', pts=40.0 - _n, played=1.0, starter=True)
_l8['players'][0].update(state='in', pts=50.0, played=0.5)  # top row: half his game played
_l8['players'][1].update(state='pre', pts=None, played=0.0, proj=99.0)  # biggest projection, but still to play: last
_t8x = lambda t: _SL['hoops0_live'][0](SimpleNamespace(feeds={'hoops': SimpleNamespace(data=_h8)},
                                                  settings={'big_beat': 40, 'seconds_per_slide': 30}, elapsed=t, scrolls=[], cycle=0))
_t8 = _t8x(0)
assert TONIGHT_ROW == 8 and not _t8.crop((0, 5, 60, 7)).getbbox()  # gap under the title
assert _t8.getpixel((0, 7 + 6)) == _YL and _t8.getpixel((29, 7 + 6)) == _YL and _t8.getpixel((40, 7 + 6)) == BAR_TRACK
assert _t8.getpixel((59, 7 + 8 + 6)) == BAR_DONE  # a finished game: the full bar in grey
assert not _t8.crop((0, 7 + 5, 60, 7 + 6)).getbbox() and not _t8.crop((0, 7 + 7, 60, 7 + 8)).getbbox()  # gaps round the bar
_end = _t8x(30)  # scrolled to the end: the player still to play is last, his bar only the track
_lastbar = max(y for y in range(60) if _end.getpixel((0, y)) != (0, 0, 0))
assert {_end.getpixel((x, _lastbar)) for x in (0, 30, 59)} == {BAR_TRACK} and _end.tobytes() != _t8.tobytes()
assert _end.getpixel((0, _lastbar - 6)) == _TL  # his name, in teal, sits over it
# Fantasy TONIGHT before tip-off (to do 93): highest projection first, a player ruled OUT after everyone playing
from pixel.slides import _pre_tip_order
_h9 = copy.deepcopy(HOOPS_SAMPLE)['leagues'][0]
_h9['players'][0]['out'] = True  # EDWARDS, proj 41.0: OUT sinks below the lowest projection
_o9 = [r['name'] for r, _c in sorted([(r, 0) for r in _h9['players'] + _h9['opp_players']], key=_pre_tip_order)]
assert _o9 == ['JOKIC', 'TATUM', 'BRUNSON', 'FLAGG', 'MOBLEY', 'GOBERT', 'LARSSON', 'EDWARDS', 'MORANT'], _o9
# HOT player (to do 23): games left counts only the games after tonight's; technicals and flagrants cost points
from pixel.slides import games_left
from pixel.fantasy import fouls
assert [games_left(n) for n in (2, 1, 0)] == ['2 GAMES LEFT', '1 GAME LEFT', 'LAST GAME']
_fp = [{'type': {'text': 'Technical Foul'}, 'participants': [{'athlete': {'id': '1'}}]},
       {'type': {'text': 'Double Technical Foul'}, 'participants': [{'athlete': {'id': '1'}}, {'athlete': {'id': '2'}}]},
       {'type': {'text': 'Flagrant Foul Type 2'}, 'participants': [{'athlete': {'id': '2'}}]},
       {'type': {'text': 'Flopping Technical'}, 'participants': [{'athlete': {'id': '3'}}]},
       {'type': {'text': 'Defensive 3-Seconds Technical'}, 'participants': [{'athlete': {'id': '3'}}]},
       {'type': {'text': 'Technical Free Throw'}, 'participants': [{'athlete': {'id': '3'}}]}]
for _k, _p in enumerate(_fp):
    _p.update(period={'number': 2}, clock={'displayValue': f'9:{_k}0'})
_fp.append(dict(_fp[0], type={'text': 'Technical Foul'}, clock={'displayValue': '9:10'}))  # the double logged again
assert fouls(_fp) == {'1': {'tf': 2, 'ff': 0}, '2': {'tf': 1, 'ff': 1}}, fouls(_fp)
assert hoops_points({'pts': 20, 'tf': 2, 'ff': 1}, {'pts': 1, 'tf': -2, 'ff': -2}) == 14
# Stocks (to do 24): no TODAY slide unless the market has traded today; the month shows regardless
_sx = [dict(st, last_trade=datetime(2026, 11, 6, 15, 0, tzinfo=TZ).timestamp()) for st in X.SAMPLE_STOCKS]  # a Friday
_sc2 = lambda d: SimpleNamespace(now=d, settings={'stocks': True}, feeds={'stocks': SimpleNamespace(data=_sx)})
assert _SL['stocks'][0](_sc2(datetime(2026, 11, 8, 12, 0, tzinfo=TZ))) is None  # Sunday
assert _SL['stocks_month'][0](_sc2(datetime(2026, 11, 8, 12, 0, tzinfo=TZ))) is not None
assert _SL['stocks'][0](_sc2(datetime(2026, 11, 6, 16, 0, tzinfo=TZ))) is not None  # Friday after the close
# This week (to do 26): its own switch, off by default
from pixel.engine import DEFAULTS
assert DEFAULTS['agenda'] is False and _SL['agenda'][0](SimpleNamespace(settings={'agenda': False}, feeds={})) is None
print('ok')

# Basketball lineup warnings: only a starter ruled out who has nothing counted yet this week
from pixel.slides import hoops_warnings
_row = lambda name, **k: dict({'name': name, 'state': 'pre', 'out': True, 'starter': True, 'counted': False}, **k)
_hw = SimpleNamespace(feeds={'hoops': SimpleNamespace(data={'leagues': [{'name': 'LUTHER', 'players': [
    _row('LOCKED', counted=True),  # locked Monday: his points stay whatever happens
    _row('SHARPE', starter=False),  # on IR (or the bench): doesn't matter
    _row('CURRY')]}]})})  # a starter, out, nothing counted yet: this one costs points
assert hoops_warnings(_hw)[0]['warnings'] == ['CURRY OUT'], hoops_warnings(_hw)

# New alerts (group 5): every sample turns into one GIF; redesigned ones stay in budget (D4) and hand back
# before the GIF ends, so the Pixoo's loop never shows the start again
from pixel import gif as _gif
# One palette for the whole GIF: the Pixoo reads only the first frame's, so a frame with its own palette (a local colour
# table) plays in the wrong colours on the board, though browsers show it right
def _local_tables(d):
    i, out = 13 + (3 << (d[10] & 7) + 1 if d[10] & 0x80 else 0), []
    while d[i] != 0x3B:
        if d[i] == 0x2C:  # an image: 10-byte descriptor, its own table if flagged, then the code size
            out.append(bool(d[i + 9] & 0x80))
            i += 11 + (3 << (d[i + 9] & 7) + 1 if d[i + 9] & 0x80 else 0)
        else:
            i += 2  # an extension: intro and label
        while d[i]:  # data sub-blocks
            i += d[i] + 1
        i += 1
    return out


for _n, _a in SAMPLES.items():
    _fr, _ms, _hb = anim.steps(_a, blank())
    assert len(_fr) == len(_ms) and (_hb < sum(_ms) or _a['kind'] == 'win'), _n  # the win screen loops past its hand-back on purpose
    _data = _gif.make(_fr, _ms)
    assert len(_local_tables(_data)) > 1 and not any(_local_tables(_data)), _n  # every alert: one palette
    if anim.recipe(_a):
        assert len(_fr) <= 120 and len(_data) <= 45_000, (_n, len(_fr), len(_data))  # 45 KB starts in about 1 s

# A 3-second hold stays three 1-second frames (the Pixoo cuts any frame at about 1 s; Pillow would fold them into one)
import io as _io
_held = Image.open(_io.BytesIO(_gif.make([blank(), Image.new('RGB', (64, 64), (200, 0, 0))], [3000, 100])))
assert _held.n_frames == 4 and _held.info['duration'] == 1000
_fr, _ms, _ = anim.steps(SAMPLES['Basketball win'], blank())  # a full palette (the logo) still has room to mark them
_held = Image.open(_io.BytesIO(_gif.make(_fr, _ms)))
assert all((_held.seek(_i), _held.info['duration'])[1] <= 1000 for _i in range(_held.n_frames))

# Kick result labels fit the screen: "52 YD FIELD GOAL" splits into FIELD GOAL / 52 YARDS
assert anim.kick_label('52 YD FIELD GOAL') == ('FIELD GOAL', '52 YARDS')
assert all(text_width(part) <= 58 for part in anim.kick_label('52 YD FIELD GOAL'))


# Scrolling text goes as one looping GIF (to do 13): a frame per pixel, still at the start, picking up where it was
from pixel import engine as _eng, slides as _sl
_regions = [{'x': 2, 'y': 40, 'w': 60, 'text': 'A VERY LONG SONG TITLE THAT SCROLLS', 'color': (255, 255, 255)},
            {'x': 2, 'y': 47, 'w': 60, 'text': 'SHORTER ARTIST NAME HERE', 'color': (0, 200, 200)}]
_period = _sl.scroll_period(_regions)
_frames, _ms = _sl.scroll_loop(blank(), _regions, 0)
assert len(_frames) == round(_period * _sl.SCROLL_SPEED) and sum(_ms) == _period * 1000
assert _frames[0].tobytes() == _frames[1].tobytes()  # the pause
assert _frames[0].tobytes() == _sl.draw_scrolls(blank(), _regions, _period).tobytes()  # comes round to the start
_later, _ = _sl.scroll_loop(blank(), _regions, 5.0)
assert _later[0].tobytes() == _sl.draw_scrolls(blank(), _regions, 5.0).tobytes()
_long = [dict(_regions[0], text='X' * 200)]
assert len(_sl.scroll_loop(blank(), _long, 0)[0]) <= 240
_out = object.__new__(_eng.Output)
_out.pixoo, _out.port, _out.still_until = SimpleNamespace(ip_address='0.0.0.0'), 8064, 0.0
_out.motion_key, _out.motion_at, _sent = None, 0.0, []
_play = _eng.gif.play
_eng.gif.play = lambda ip, port, data: _sent.append(data)
_out._push_motion(blank(), _regions, 0)
_out._push_motion(blank(), _regions, 0.5)  # nothing changed: no resend
_bar = blank()
_bar.putpixel((10, 60), (0, 255, 0))
_out._push_motion(_bar, _regions, 1.0)  # only the picture under the text: waits out MOTION_EVERY
assert len(_sent) == 1
_out._push_motion(_bar, _regions[:1], 1.5)  # the text changed: at once
assert len(_sent) == 2
_eng.gif.play = _play

# The console serves the GIFs the Pixoo fetches (a local named `gif` once shadowed the module: every fetch failed)
import urllib.request as _url
from pixel import web as _web
_gif.STORE[999] = b'GIF89a-test'
_web.serve(SimpleNamespace(), 18064)
assert _url.urlopen('http://127.0.0.1:18064/alert.gif?n=999', timeout=5).read() == b'GIF89a-test'

# Clock faces (to do 19): each its own slide, an intro that ends on the still, clocks spaced through the pass
_c = SimpleNamespace(now=datetime(2026, 11, 3, 12, 59, tzinfo=TZ), intro=None, slot=3, elapsed=5,
                     settings={'seconds_per_slide': 30})
from pixel import engine as _eng, slides as _sl
_empty = _sl.disc_clock(_c)
assert _c.intro is None  # the disc waits for the slide's halfway point, over an empty basket
_c.elapsed = 15
for _fn in (_sl.disc_clock, _sl.flip_clock, _sl.book_clock):
    _still = _fn(_c)
    assert _c.intro[1][-1].tobytes() == _still.tobytes() and _c.intro[1][0].tobytes() != _still.tobytes(), _fn
    assert not any(_local_tables(_gif.make(_c.intro[1], [_c.intro[2]] * len(_c.intro[1])))), _fn  # one palette
assert _c.intro[0][-1] == 3  # once per showing
assert _empty.tobytes() == _sl.disc_frames('12:59', 'PM')[0].tobytes()
# The Viking eats the cheese (to do 54): only on a Vikings-Packers day, a loop that joins, dropped after a loss
from pixel import skol as _skol
_vg = lambda **kw: SimpleNamespace(data={'start': '2026-11-15T18:00Z', 'over': False, 'left': {'abbr': 'MIN', 'score': 0},
                                         'right': {'abbr': 'GB', 'score': 0}, **kw})
_k = SimpleNamespace(now=datetime(2026, 11, 15, 9, 0, tzinfo=TZ), intro=None, slot=7, elapsed=0, feeds={'vikings': _vg()})
assert _sl.skol_cheese(_k).tobytes() == _skol.frames()[0].tobytes() and _k.intro[3] is True and _k.intro[0] == ('skol', 7)
assert len(_skol.frames()) == 36 and not any(_local_tables(_gif.make(_k.intro[1], [_k.intro[2]] * 36)))  # one palette
assert _skol.frame(35).getpixel((47, 40)) == _skol.frame(0).getpixel((47, 40)) == _skol.BG  # the wheel is gone: the loop joins
_k.feeds['vikings'] = _vg(right={'abbr': 'CHI', 'score': 0})
assert _sl.skol_cheese(_k) is None  # not the Packers
_k.feeds['vikings'] = _vg(start='2026-11-16T18:00Z')
assert _sl.skol_cheese(_k) is None  # not today
_k.feeds['vikings'] = _vg(over=True, left={'abbr': 'MIN', 'score': 17}, right={'abbr': 'GB', 'score': 20})
assert _sl.skol_cheese(_k) is None  # lost: it comes down
_k.feeds['vikings'] = _vg(over=True, left={'abbr': 'MIN', 'score': 24}, right={'abbr': 'GB', 'score': 20})
assert _sl.skol_cheese(_k) is not None  # won: it stays up for the day
_k.feeds['vikings'] = SimpleNamespace(data=None)
assert _sl.skol_cheese(_k) is None

_c2 = SimpleNamespace(now=datetime(2026, 11, 3, 13, 0, tzinfo=TZ), intro=None, slot=3, elapsed=15,
                      settings={'seconds_per_slide': 30})
_sl.flip_clock(_c2)
assert _c2.intro[0] != _c.intro[0]  # a new minute flips again
_sl.book_clock(_c2)
assert _c2.intro[0][:2] == ('book', _c2.now) and _c2.intro[1][0].tobytes() != _c2.intro[1][5].tobytes()  # 12:59 -> 1:00 turns
for _ in range(500):  # random: enough passes that two side by side would show up
    _names = _eng.Scheduler()._shuffled()
    _at = [i for i, n in enumerate(_names) if n.startswith('clock')]
    assert len(_at) == 4 and all(b - a > 1 for a, b in zip(_at, _at[1:])), _names
# The team's live game (to dos 20, 21): PLAYING NOW / NOW while it's on, gone once it's over, matched by id or start
from pixel.slides import upcoming_now, event_calendar
_inf = {'upcoming': [{'id': '7', 'date': '2026-11-10T01:00Z', 'opp': 'DAL', 'home': True, 'tv': ''},
                     {'id': '8', 'date': '2026-11-12T01:00Z', 'opp': 'LAL', 'home': False, 'tv': ''}]}
assert [l for _, l in upcoming_now(_inf, {'id': '7', 'state': 'in'})] == [True, False]
assert [u['opp'] for u, _ in upcoming_now(_inf, {'id': '7', 'state': 'post'})] == ['LAL']
assert [l for _, l in upcoming_now(_inf, {'id': '7', 'state': 'pre'})] == [False, False]
assert upcoming_now({'upcoming': [{'date': '2026-11-10T01:00Z'}]}, {'id': 'x', 'start': '2026-11-10T01:00:00Z', 'state': 'in'})[0][1]
_late = datetime(2026, 11, 9, 23, 30, tzinfo=TZ)  # 4 1/2 hours after a 7 PM start: overtime and a long delay
_cal = lambda state: event_calendar(SimpleNamespace(now=_late, settings={'tiers': {k.key: 'off' for k in TEAMS} | {'wolves': 'live'}},
    feeds={'info_wolves': SimpleNamespace(data=SAMPLE_INFO['wild'] | {'upcoming': [dict(_inf['upcoming'][0], date='2026-11-10T00:00Z')]}),
           'wolves': SimpleNamespace(data={'id': '7', 'state': state})} | {k: SimpleNamespace(data=None) for k in
           [f'info_{t.key}' for t in TEAMS if t.key != 'wolves'] + [t.key for t in TEAMS if t.key != 'wolves']}))
assert _cal('in') is not None and _cal('post') is not None
# HOT player (to do 23): games left counts only the games after tonight's; technicals and flagrants cost points
from pixel.slides import games_left
from pixel.fantasy import fouls
assert [games_left(n) for n in (2, 1, 0)] == ['2 GAMES LEFT', '1 GAME LEFT', 'LAST GAME']
_fp = [{'type': {'text': 'Technical Foul'}, 'participants': [{'athlete': {'id': '1'}}]},
       {'type': {'text': 'Double Technical Foul'}, 'participants': [{'athlete': {'id': '1'}}, {'athlete': {'id': '2'}}]},
       {'type': {'text': 'Flagrant Foul Type 2'}, 'participants': [{'athlete': {'id': '2'}}]},
       {'type': {'text': 'Flopping Technical'}, 'participants': [{'athlete': {'id': '3'}}]},
       {'type': {'text': 'Defensive 3-Seconds Technical'}, 'participants': [{'athlete': {'id': '3'}}]},
       {'type': {'text': 'Technical Free Throw'}, 'participants': [{'athlete': {'id': '3'}}]}]
for _k, _p in enumerate(_fp):
    _p.update(period={'number': 2}, clock={'displayValue': f'9:{_k}0'})
_fp.append(dict(_fp[0], type={'text': 'Technical Foul'}, clock={'displayValue': '9:10'}))  # the double logged again
assert fouls(_fp) == {'1': {'tf': 2, 'ff': 0}, '2': {'tf': 1, 'ff': 1}}, fouls(_fp)
assert hoops_points({'pts': 20, 'tf': 2, 'ff': 1}, {'pts': 1, 'tf': -2, 'ff': -2}) == 14
# Stocks (to do 24): no TODAY slide unless the market has traded today; the month shows regardless
_sx = [dict(st, last_trade=datetime(2026, 11, 6, 15, 0, tzinfo=TZ).timestamp()) for st in X.SAMPLE_STOCKS]  # a Friday
_sc2 = lambda d: SimpleNamespace(now=d, settings={'stocks': True}, feeds={'stocks': SimpleNamespace(data=_sx)})
assert _SL['stocks'][0](_sc2(datetime(2026, 11, 8, 12, 0, tzinfo=TZ))) is None  # Sunday
assert _SL['stocks_month'][0](_sc2(datetime(2026, 11, 8, 12, 0, tzinfo=TZ))) is not None
assert _SL['stocks'][0](_sc2(datetime(2026, 11, 6, 16, 0, tzinfo=TZ))) is not None  # Friday after the close
# This week (to do 26): its own switch, off by default
from pixel.engine import DEFAULTS
assert DEFAULTS['agenda'] is False and _SL['agenda'][0](SimpleNamespace(settings={'agenda': False}, feeds={})) is None
print('ok')

# Names fit everywhere (to do 28), the new end card (29), soccer names, own goals and cards (30)
from pixel.font import fit_name
from pixel.alerts import short_name
assert fit_name('J.DAVIS', 58) == [('J.DAVIS', 2)] and fit_name('N.TRIANTIS', 58) == [('TRIANTIS', 2)]
assert fit_name('S.GILGEOUS-ALEXANDER', 58) == [('GILGEOUS-', 1), ('ALEXANDER', 1)]
assert fit_name('EXTRA POINT', 58)[0][0] == 'EXTRA POINT'
assert text_width(fit_name('A.VERYLONGSURNAMEOVERFLOWING', 58, (1,), 1)[0][0]) <= 58
assert short_name('Nectarios Triantis') == 'N.TRIANTIS' and short_name('Tomás Chancalay') == 'T.CHANCALAY'
assert short_name('S.Barkley') == 'S.BARKLEY' and short_name('A. Edwards') == 'A.EDWARDS' and short_name('A.St. Brown') == 'A.ST. BROWN'
for _n, _a in SAMPLES.items():
    if not anim.recipe(_a):
        continue
    for _who in ('S.GILGEOUS-ALEXANDER', 'N.TRIANTIS', 'T.CHANCALAY'):
        _c = anim.card_alert(dict(_a, player=_who, left=dict(_a['left'], score=112), right=dict(_a['right'], score=108)))
        for _v in range(2):
            _img = blank().copy()
            anim.alert_card(_c, _v)(_img, 0)
            assert all(_img.getpixel((x, y)) == (0, 0, 0) for x in range(64) for y in range(64)
                       if min(x, y, 63 - x, 63 - y) < 2), (_n, _who)
_rec = Path('data/recordings/usa.1/2026-11-07-SJ-at-MIN.jsonl.gz')
if _rec.exists():
    _feed = G.GameFeed('t', 'soccer/usa.1', 'soccer', ours='MIN')
    for _poll in read(_rec):
        _feed.parse(_poll['raw'])
    _got = {(a['kind'], a.get('player')) for a in _feed.alerts}
    assert {('own_goal', 'A.GUNN'), ('goal_soccer', 'T.CHANCALAY'), ('goal_soccer', 'N.TRIANTIS'),
            ('yellow_card', 'P.JUDD')} <= _got, _got
    assert all(anim.recipe(a) for a in _feed.alerts if a['kind'] in ('yellow_card', 'red_card'))

# Follow more teams (to do 41): added teams load from the settings, the championship feed skips every followed
# team's game, and a "this week only" team drops off FINAL_HOURS after its game ends
import json as _json
import tempfile as _tf
from pixel import games as _G
from pixel.engine import follow_expired
_f = {'key': 'nfl_chi', 'league': 'football/nfl', 'id': '3', 'abbr': 'CHI', 'name': 'Bears', 'short': 'BEARS', 'until': None}
_t = _G.follow_team(_f)
assert (_t.key, _t.sport, _t.espn_id, _t.added, _t.tier) == ('nfl_chi', 'football', '3', True, 'live')
assert _G.follow_team(dict(_f, league='football/college-football')).query == 'groups=80|groups=81'
with _tf.TemporaryDirectory() as _d:
    _p = Path(_d) / 's.json'
    _p.write_text(_json.dumps({'follows': [_f, dict(_f, key='nfl_min2', id='16'), dict(_f, league='curling/x')]}))
    assert [t.key for t in _G.load_follows(_p)] == ['nfl_chi']  # the Vikings already followed, unknown league dropped
    assert _G.load_follows(Path(_d) / 'missing.json') == []
_ev = lambda *abbrs, note='Super Bowl LXI': {'competitions': [{'notes': [{'headline': note}],
                                                               'competitors': [{'team': {'abbreviation': a}} for a in abbrs]}]}
_pick = _G.championship_pick('Super Bowl', {'MIN', 'GB'})
assert _pick(_ev('KC', 'BUF')) and not _pick(_ev('MIN', 'KC')) and not _pick(_ev('KC', 'GB'))
_wk = dict(_f, game='g1', until=1000)
assert not follow_expired(_f, [], 10 ** 12)  # the whole season never expires
assert not follow_expired(_wk, [], 999) and follow_expired(_wk, [], 1001)
assert not follow_expired(_wk, [{'id': 'g1', 'state': 'in'}], 10 ** 9)  # running long
_over = {'id': 'g1', 'state': 'post', 'over': True, 'ended_at': 5000}
assert not follow_expired(_wk, [_over], 5000 + 4 * 3600 - 1) and follow_expired(_wk, [_over], 5000 + 4 * 3600 + 1)

# The current mix (to do 42): the look ahead follows the live share and uses nothing up
_on = lambda c: new()
_sched = Scheduler({'a': (_on, ()), 'b': (_on, ()), 'c': (_on, ()), 'g': (_on, ()), 'g_final_live': (lambda c: None, ())},
                   live={'g', 'g_final_live'})
_cfg = {'live_share': 80, 'seconds_per_slide': 30}
_m = _sched.mix(_cfg)
assert _m['games'] == [] and _m['rotation'] == 100 and len(_m['next']) == 6 and not any(n['game'] for n in _m['next'])
_ctx = SimpleNamespace(settings=_cfg, feeds={}, now=None)
_sched.frame(_ctx)  # the game had a slide on its turn
_before = (_sched.slot, _sched.i, dict(_sched.live_in))
_m = _sched.mix(_cfg)
assert _m['games'][0]['key'] == 'g' and round(_m['games'][0]['share']) == 80 and round(_m['rotation']) == 20
assert [n['game'] for n in _m['next']].count('g') >= 4 and all(n['name'] != 'g_final_live' for n in _m['next'])
assert (_sched.slot, _sched.i, dict(_sched.live_in)) == _before

# Alert samples grouped by sport (to do 43): every sample lands in one of the console's groups
from pixel.alerts import SAMPLES as _S
assert all(('fantasy' if a['kind'] == 'fantasy_flip' else a['sport']) in
           ('football', 'hockey', 'soccer', 'baseball', 'basketball', 'fantasy') for a in _S.values())

# Live scores with three digits leave room for the stat label (to do 84)
from pixel import games as _G
from pixel.slides import GRAY as _GRAY, WHITE as _WHITE, text_width as _tw
for _name, _sc in (('wolves', (106, 113)), ('wolves', (99, 99)), ('wolves', (101, 99)), ('wolves', (95, 104)),
                    ('wolves', (120, 95)), ('wild', (10, 11))):  # one three-digit score alone must not touch the label (to do 86)
    _g = __import__('copy').deepcopy(_G.SAMPLE_GAMES[_name])
    _g['left']['score'], _g['right']['score'] = _sc
    _cx = SimpleNamespace(now=datetime(2026, 10, 26, 21, 0, tzinfo=TZ), settings={'seconds_per_slide': 30}, elapsed=0, cycle=0, slot=0, scrolls=[],
                          feeds={'g': SimpleNamespace(data=_g)})
    _im = live_game('g')(_cx)
    _lab = _g['leaders'][0]['label'] if _name == 'wolves' else 'SHOTS'
    _ly = 26 if _name == 'wolves' else 23  # the label's top row: the logos are 20 tall, so the score band starts at row 21
    _cols = [x for x in range(60) if any(_im.getpixel((x, y)) == _GRAY for y in range(_ly, _ly + 5))]
    assert _cols, _name  # label drawn in gray; the scores are white, so a gray column is label only
    _wide = _tw(_lab)
    assert _cols[-1] - _cols[0] + 1 <= _wide + 1, (_name, _sc, _cols)
    # no white (score) pixel sits in the label's columns
    assert not any(_im.getpixel((x, y)) == _WHITE for x in range(_cols[0] - 1, _cols[-1] + 2) for y in range(_ly, _ly + 5)), (_name, _sc)

# Live games list (to do 64): only games on now, away team first, a team already followed is marked
from pixel.games import live_from_scoreboard
_cp = lambda tid, abbr, ha, score: {'homeAway': ha, 'score': score, 'team': {'id': tid, 'abbreviation': abbr, 'displayName': abbr + ' Full',
                                                                          'shortDisplayName': abbr.title()}}
_ev = lambda eid, state, comps: {'id': eid, 'competitions': [{'status': {'type': {'state': state, 'shortDetail': 'Q3 4:12'}},
                                                              'competitors': comps}]}
_live = live_from_scoreboard('basketball/nba', {'events': [
    _ev('1', 'in', [_cp('5', 'CLE', 'home', '87'), _cp('16', 'MIN', 'away', '91')]),
    _ev('2', 'post', [_cp('1', 'ATL', 'home', '90'), _cp('2', 'BOS', 'away', '99')]),
    _ev('3', 'pre', [_cp('3', 'NO', 'home', '0'), _cp('4', 'CHI', 'away', '0')])]})
assert [g['game'] for g in _live] == ['1'] and [t['abbr'] for t in _live[0]['teams']] == ['MIN', 'CLE'] and _live[0]['league_name'] == 'NBA'
assert [t['followed'] for t in _live[0]['teams']] == [True, False]  # the Timberwolves are followed (id 16)

# Headlines keep their article link, and only a web link (to do 63)
import requests as _rq
from pixel import extras as _X
_rss = lambda link: (f'<rss><channel><item><title>Big news</title><link>{link}</link>'
                     f'<pubDate>{__import__("email.utils").utils.formatdate()}</pubDate></item></channel></rss>').encode()
_get_keep, _feeds_keep = _rq.get, _X.NEWS_FEEDS
try:
    _X.NEWS_FEEDS = [('A', 'local', 'x')]
    for _link, _want in (('https://example.com/a', 'https://example.com/a'), ('javascript:alert(1)', '')):
        _rq.get = lambda *a, _link=_link, **k: SimpleNamespace(content=_rss(_link), raise_for_status=lambda: None)
        assert [h['link'] for h in _X.fetch_headlines()] == [_want], _link
finally:
    _rq.get, _X.NEWS_FEEDS = _get_keep, _feeds_keep

# Own stocks (to do 74): symbols cleaned, checked against Yahoo, their fetches survive a bad one, and they take turns two to a page
from pixel import extras as _X
assert _X.clean_symbol(' brk-b ') == 'BRK-B' and _X.clean_symbol('^dji') == '^DJI'
for _bad in ('', 'a b', 'AAPL;DROP', 'WAYTOOLONGSYMBOLX'):
    try:
        _X.clean_symbol(_bad)
        raise AssertionError(_bad)
    except ValueError:
        pass
_chart_keep = _X._chart
def _fake_chart(symbol, span, interval):
    if symbol == 'NOPE':
        raise RuntimeError('404')
    return ({'regularMarketPrice': 10.0, 'currentTradingPeriod': {}, 'regularMarketTime': 1}, {'prices': [9.0, 10.0], 'prev': 9.0, 'change': 11.1})
try:
    _X._chart = _fake_chart
    _names = [x['name'] for x in _X.fetch_stocks([{'symbol': 'AAPL', 'name': 'AAPL'}, {'symbol': 'NOPE', 'name': 'NOPE'}])]
    assert _names == ['S+P 500', 'VTI', 'AAPL'], _names  # a bad one of his is left out, not fatal
    _X.check_symbol('AAPL')
    try:
        _X.check_symbol('NOPE')
        raise AssertionError('made-up symbol accepted')
    except ValueError as _e:
        assert 'NOPE' in str(_e)
finally:
    _X._chart = _chart_keep
_five = [dict(st, name=f'S{i}') for i, st in enumerate(_X.SAMPLE_STOCKS * 2)] + [dict(_X.SAMPLE_STOCKS[0], name='S4')]
_pg = lambda t: _SL['stocks_month'][0](SimpleNamespace(now=datetime(2026, 11, 6, 16, 0, tzinfo=TZ), elapsed=t, settings={'stocks': True, 'seconds_per_slide': 30},
                                                      feeds={'stocks': SimpleNamespace(data=_five)}))
assert len({_pg(0).tobytes(), _pg(11).tobytes(), _pg(25).tobytes()}) == 3  # three pages, two to a page
assert not _pg(25).crop((0, 34, 60, 60)).getbbox()  # the last page has one stock; the second row is empty

# Add photos (to do 44): names cleaned, only real pictures saved, never over another; HEIC opens
import io as _io
from pixel import extras as _X
assert _X.clean_photo_name('../../etc/My Photo!.JPG') == 'My-Photo.jpg' and _X.clean_photo_name('IMG_1.HEIC') == 'IMG_1.heic'
for _bad in ('notes.txt', 'noext'):
    try:
        _X.clean_photo_name(_bad)
        raise AssertionError(_bad)
    except ValueError:
        pass
_keep = _X.PHOTOS
with _tf.TemporaryDirectory() as _d:
    _X.PHOTOS = Path(_d)
    try:
        _buf = _io.BytesIO()
        Image.new('RGB', (8, 8), (200, 10, 10)).save(_buf, 'PNG')
        assert _X.save_upload('a.png', _buf.getvalue()) == 'a.png' and _X.save_upload('a.png', _buf.getvalue()) == 'a-2.png'
        try:
            _X.save_upload('b.jpg', b'not a picture')
            raise AssertionError('saved junk')
        except ValueError:
            pass
        _X.remove_photo('a-2.png')
        assert _X.photo_names() == ['a.png']
        _keep_crops = _X.CROPS  # removing a cropped photo (to do 80): no error, photo and crop both gone
        _X.CROPS = Path(_d) / 'crops.json'
        try:
            _X.save_crop('a.png', {'x': .1, 'y': .1, 's': .5})
            _X.remove_photo('a.png')
            assert _X.photo_names() == [] and 'a.png' not in _X.load_crops()
        finally:
            _X.CROPS = _keep_crops
        _buf = _io.BytesIO()
        Image.new('RGB', (8, 8)).save(_buf, 'PNG')
        _X.save_upload('a.png', _buf.getvalue())
        _t = Image.open(_io.BytesIO(_X.photo_thumb('a.png', 4)))  # small pictures for the Manage grid (to do 69)
        assert max(_t.size) == 4 and _X.photo_thumb('a.png', 4) is _X.photo_thumb('a.png', 4)  # cached per file
        try:
            _X.photo_thumb('../x.png', 4)
            raise AssertionError('thumb of a path outside the folder')
        except ValueError:
            pass
        _buf = _io.BytesIO()
        Image.new('RGB', (8, 8)).save(_buf, 'HEIF')  # pillow-heif reads and writes HEIC
        assert _X.save_upload('c.heic', _buf.getvalue()) == 'c.heic' and _X.open_photo('c.heic').size == (8, 8)
    finally:
        _X.PHOTOS = _keep

# Subscribed calendars (to do 45): webcal links, and repeating events expanded in Central time
from pixel import household as _H
assert _H.subscription_url(' webcal://calendar.google.com/x/basic.ics') == 'https://calendar.google.com/x/basic.ics'
for _bad in ('http://x.com/a.ics', 'file:///etc/passwd', 'calendar'):
    try:
        _H.subscription_url(_bad)
        raise AssertionError(_bad)
    except ValueError:
        pass
_ics = b"""BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:1\r\nSUMMARY:Soccer practice\r\nDTSTART:20261102T230000Z\r
DTEND:20261103T000000Z\r\nRRULE:FREQ=WEEKLY;COUNT=4\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nUID:2\r\nSUMMARY:Day off\r
DTSTART;VALUE=DATE:20261111\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"""
_got = _H.ics_between(_ics, datetime(2026, 11, 9, tzinfo=TZ), datetime(2026, 11, 17, tzinfo=TZ))
assert [(e['title'], e['start'], e['all_day']) for e in sorted(_got, key=lambda e: e['start'])] == [
    ('Soccer practice', '2026-11-09T17:00:00-06:00', False), ('Day off', '2026-11-11T00:00:00-06:00', True),
    ('Soccer practice', '2026-11-16T17:00:00-06:00', False)], _got

# One win screen for every sport (to do 39): a seamless loop held a minute, a sample per sport
for _sp in ('Football', 'Hockey', 'Soccer', 'Baseball', 'Basketball'):
    _a = SAMPLES[f'{_sp} win']
    _fr, _ms, _hb = anim.steps(_a, blank())
    assert len(_fr) == anim.WIN_FRAMES and _hb == 60_000 and set(_ms) == {anim.FRAME_MS}, _sp
    _fn = anim.win(_a)[0][0]
    _i0, _i1 = blank().copy(), blank().copy()
    _fn(_i0, 0.0)
    _fn(_i1, 1.0)
    assert _i0.tobytes() == _i1.tobytes(), _sp  # the frame after the last is the first: no jump when it loops

# Soccer recap (to do 31): goals two a page in order, own goals under the team they counted for, then shots and saves
_ev = {'competitions': [{'competitors': [{'team': {'id': '1', 'abbreviation': 'MIN'}}, {'team': {'id': '2', 'abbreviation': 'SJ'}}],
       'details': [{'scoringPlay': True, 'clock': {'displayValue': "45'"}, 'team': {'id': '2'}, 'athletesInvolved': [{'displayName': 'Preston Judd'}]},
                   {'scoringPlay': False, 'yellowCard': True, 'team': {'id': '1'}, 'athletesInvolved': [{'displayName': 'X Y'}]},
                   {'scoringPlay': True, 'ownGoal': True, 'clock': {'displayValue': "82'"}, 'team': {'id': '1'}, 'athletesInvolved': [{'displayName': 'Angus Gunn'}]},
                   {'scoringPlay': True, 'clock': {'displayValue': "90'+4'"}, 'team': {'id': '1'}, 'athletesInvolved': [{'displayName': 'Tomás Chancalay'}]}]}]}
_sum = {'leaders': [{'team': {'abbreviation': a}, 'leaders': [
    {'name': n, 'displayName': d, 'leaders': [{'displayValue': '3', 'athlete': {'shortName': 'A. B'}}]}
    for n, d in (('totalShots', 'Total Shots'), ('accuratePasses', 'Accurate Passes'), ('saves', 'Saves'))]} for a in ('MIN', 'SJ')]}
_pages = _G.soccer_recap(_ev, _sum)
assert [p['label'] for p in _pages] == ['GOALS', 'GOALS', 'SHOTS', 'SAVES'], _pages
assert _pages[0]['rows'] == [('JUDD', '45', 'SJ'), ('GUNN OG', '82', 'MIN')] and _pages[1]['rows'] == [('CHANCALAY', '90+4', 'MIN')]
assert [p['label'] for p in _G.soccer_recap({'competitions': [{'details': []}]}, _sum)] == ['SHOTS', 'SAVES']  # no goals, no goal page

# Penalty shootouts (to do 34): kicks in order from ESPN's soccer list and hockey's SO plays, each kick its own alert
# (never a normal goal), the win on a shootout, FINAL PENS / FINAL SO, and the slide's marks
_L, _R = {'id': '1', 'abbr': 'MIN'}, {'id': '2', 'abbr': 'SEA'}
_so = _G.shootout({'summary': {'shootout': [
    {'id': '2', 'shots': [{'id': '10', 'player': 'Albert Rusnák', 'didScore': True}, {'id': '12', 'player': 'A Roldan', 'didScore': False}]},
    {'id': '1', 'shots': [{'id': '11', 'player': 'Kelvin Yeboah', 'didScore': True}]}]}}, 'soccer', _L, _R)
assert [(k['side'], k['name'], k['how']) for k in _so['kicks']] == [('right', 'A.RUSNAK', 'SCORES'), ('left', 'K.YEBOAH', 'SCORES'), ('right', 'A.ROLDAN', 'MISSED')]
assert _so['left'] == [True] and _so['right'] == [True, False] and _so['score'] == (1, 1) and _so['next'] == 'left'
_hp = lambda i, team, text, goal: {'id': i, 'period': {'number': 5, 'displayValue': 'SO'}, 'shootingPlay': True, 'scoringPlay': goal,
                                   'text': text, 'team': {'id': team}, 'participants': [{'type': 'shooter', 'athlete': {'displayName': 'Kirill Kaprizov'}}]}
_so = _G.shootout({'summary': {'plays': [_hp('a', '1', 'Kaprizov Wrist Shot saved by X', False), _hp('b', '2', 'Y Wrist Shot Hit Left Post', False),
                                         _hp('c', '1', 'Kaprizov Goal', True)]}}, 'hockey', _L, _R)
assert [k['how'] for k in _so['kicks']] == ['SAVED', 'MISSED', 'SCORES'] and _so['rounds'] == 3
assert _G.shootout({'summary': {}}, 'hockey', _L, _R) is None and _G.shootout({'summary': {}}, 'soccer', _L, _R, True)['kicks'] == []
from pixel import slides as _SL
assert _SL.so_window({'rounds': 5, 'left': [True] * 7, 'right': [True] * 6}) == (2, 7)  # sudden death: the last 5 rounds
for _f, _lg, _sp, _ours, _final, _kicks in (('usa.1/2025-10-27-SEA-at-MIN.jsonl.gz', 'soccer/usa.1', 'soccer', 'MIN', 'FINAL PENS', 9),
                                            ('nhl/2025-11-01-DAL-at-FLA.jsonl.gz', 'hockey/nhl', 'hockey', 'FLA', 'FINAL SO', 6)):
    _rec = Path('data/recordings') / _f  # built by tools/shootout_replay.py from the real games' final data
    if not _rec.exists():
        continue
    _feed = G.GameFeed('t', _lg, _sp, ours=_ours)
    _gs = [_feed.parse(_p['raw']) for _p in read(_rec)]
    _kinds = [a['kind'] for a in _feed.alerts]
    assert _kinds.count('so_goal') + _kinds.count('so_miss') == _kicks and _kinds[-1] == 'win', _kinds
    assert not {'goal_hockey', 'pk_goal', 'pk_save', 'pk_miss'} & set(_kinds), _kinds
    assert _gs[-1]['final'] == _final and 'shootout' in _gs[-1]['leaders'][-1]
    assert _SL.shootout_slide(_gs[3]) is not None
    for _a in _feed.alerts[:2]:
        _fr, _ms, _ = anim.steps(_a, blank())
        assert len(_fr) <= 120 and len(_gif.make(_fr, _ms)) <= 45_000

# Console changes show at once (2026-11-14): a switched-on feature's slide goes up now, ahead of live turns; the look
# ahead draws slides it hasn't tried, so ones with nothing to show (an off-season final) never appear in Up next
_on = lambda c: new()
_sched = Scheduler({'a': (_on, ()), 'b': (_on, ()), 'off': (lambda c: None, ()), 'cal': (_on, ()), 'g': (_on, ())},
                   live={'g'})
_ctx = SimpleNamespace(settings={'live_share': 80, 'seconds_per_slide': 30}, feeds={}, now=None, scrolls=[], intro=None)
assert all(n['name'] != 'off' for n in _sched.mix(_ctx.settings, 12, ctx=_ctx)['next'])
_sched.frame(_ctx)
_sched.show_soon('cal')
assert _sched.frame(_ctx)[0] == 'cal' and _sched.frame(_ctx)[0] == 'cal'  # its own slot, held
_sched.show_soon('off', wait=0.05)  # nothing to show: given up, the rotation carries on
assert _sched.frame(_ctx)[0] == 'cal'
__import__("time").sleep(0.06)
assert _sched.frame(_ctx)[0] == 'cal' and _sched.soon is None

# Standings start at the bottom and climb to first place (Matt, 2026-11-14)
from pixel import slides as _SL2
_rows = [(_SL2.ROW, (lambda k: lambda img, y: _SL2.draw_text(img, (0, y), str(k), (255, 255, 255)))(k)) for k in range(1, 13)]
_at = lambda e, up: _SL2.list_slide(SimpleNamespace(elapsed=e, settings={'seconds_per_slide': 30}), 'T', 'S', _rows, up)
assert _at(0, True).tobytes() == _at(29, False).tobytes() and _at(29, True).tobytes() == _at(0, False).tobytes()

# Live basketball leader rows keep an empty column between the name and the number, still and scrolling (to do 87)
import copy as _cp87
from pixel import games as _G87, slides as _S87
for _nm, _nu in (('T.SHANNON JR.', '4'), ('T.SHANNON JR.', '24'), ('ABCDEFGHIJKLMNOPQ', '4'), ('ABCDEFGHIJKLMNOPQ', '24')):
    _g = _cp87.deepcopy(_G87.SAMPLE_GAMES['wolves'])
    _g['leaders'][0]['teams'][next(iter(_g['leaders'][0]['teams']))] = (_nm, _nu)
    for _sc in (None, []):  # None: no scrolling, the name is cut to fit; []: long names scroll
        _cx = SimpleNamespace(now=datetime(2026, 10, 26, 21, 0), settings={'seconds_per_slide': 30}, elapsed=0, cycle=0, slot=0,
                              scrolls=_sc, feeds={'g': SimpleNamespace(data=_g)})
        _im = _S87.live_game('g')(_cx)
        for _t in ([0] if _sc is None else [0, 2.2, 3, 4, 5, 6, 7, 8]):
            _f = _S87.draw_scrolls(_im.copy(), _cx.scrolls, _t) if _sc is not None else _im
            _num = [x for x in range(60) if any(_f.getpixel((x, y)) == _S87.WHITE for y in range(38, 43))]
            _name = [x for x in range(60) if any(_f.getpixel((x, y)) not in ((0, 0, 0), _S87.WHITE) for y in range(38, 43))]
            assert _num and _name and min(_num) - max(_name) >= 2, (_nm, _nu, _sc, _t)
