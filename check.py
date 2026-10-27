"""Self-check: uv run python check.py"""
from datetime import date, datetime, timedelta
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

# Scheduler skips slides with no data and honors pin
feeds = {'w': SimpleNamespace(stale=False)}
sched = Scheduler({'a': (lambda c: new(), ()), 'empty': (lambda c: None, ('w',)), 'b': (lambda c: new(), ())}, live=set())
ctx = SimpleNamespace(feeds=feeds, settings={'seconds_per_slide': 12, 'live_share': 90})
assert sched.frame(ctx)[0] == 'a'
sched.skip()
assert sched.frame(ctx)[0] == 'b'
sched.pinned = True
sched.since -= 60
assert sched.frame(ctx)[0] == 'b'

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

# Team colors: dark main colors are swapped for a bright alternate or brightened
from pixel.slides import team_color, period_label
assert team_color(['860038', 'bc945c']) == (200, 157, 98)  # Cavs wine -> gold
assert max(team_color(['0c2340', '000000'])) >= 200  # navy with black alternate -> brightened
assert period_label({'period': 3, 'clock': '4:12', 'detail': '4:12 - 3rd'}) == 'Q3 4:12'
assert period_label({'period': 2, 'clock': '0.0', 'detail': 'Halftime'}) == 'HALF'
assert period_label({'period': 6, 'clock': '1:02', 'detail': '1:02 - 2OT'}) == '2OT 1:02'

# Every slide leaves a dark 2-pixel border, even with wide values (3-digit scores, -15 lows, 12:45)
from pixel.feeds import SAMPLE_GAMES
from pixel.slides import SLIDES, place
wide_day = {'high': -15, 'low': -28, 'cond': 'very_cold', 'pop': 100}
weather = {'temp': -22, 'feels': -40, 'wind_mph': 25, 'wind_dir': 'NW', 'cond': 'heavy_snow', 'high': -15,
           'low': -28, 'pop': 100, 'snow_in': 12.5,
           'days': [dict(wide_day, date=date(2026, 1, d)) for d in (14, 15, 16)]}
game = dict(SAMPLE_GAMES['wolves'], teams=[dict(t, score=118) for t in SAMPLE_GAMES['wolves']['teams']])
ctx = SimpleNamespace(now=datetime(2026, 1, 14, 12, 45, tzinfo=TZ),
                      feeds={'weather': SimpleNamespace(data=weather), 'wolves': SimpleNamespace(data=game)})
for name, (fn, _) in SLIDES.items():
    img = place(fn(ctx))
    border = [img.getpixel((x, y)) for x in range(64) for y in range(64) if min(x, y, 63 - x, 63 - y) < 2]
    assert all(p == (0, 0, 0) for p in border), name

# Win chance: newest play by sequence (ESPN's list can be out of order), dropped when the feed lags the scoreboard
from pixel.feeds import current_win_prob
play = lambda i, seq, per, clk: {'id': i, 'sequenceNumber': str(seq), 'period': {'number': per}, 'clock': {'displayValue': clk}}
summary = {'plays': [play('a', 1, 4, '0.0'), play('b', 3, 5, '3:20'), play('c', 2, 5, '5:00')],
           'winprobability': [{'playId': 'a', 'homeWinPercentage': .5}, {'playId': 'b', 'homeWinPercentage': .76},
                              {'playId': 'c', 'homeWinPercentage': .999}]}
assert current_win_prob(summary, 5, '3:14') == .76  # newest play, not the last list entry
stuck = {'plays': summary['plays'][:1] + [play('c', 2, 5, '5:00')], 'winprobability': summary['winprobability']}
assert current_win_prob(stuck, 5, '3:14') is None  # OT plays stuck at 5:00 while the real clock says 3:14
print('ok')
