"""Data collectors. Each feed runs in its own thread, retries with backoff, and keeps its last good data."""
import logging
import math
import re
import os
import threading
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from . import recorder

log = logging.getLogger(__name__)

LAT, LON = 44.7974, -93.5273  # Shakopee, MN
CENTRAL = ZoneInfo('America/Chicago')


class Feed:
    def __init__(self, name, fetch, every, stale_after=None):
        """every: seconds between fetches, or a function of the last data (poll faster while a game is live)."""
        self.name, self.fetch, self.every = name, fetch, every
        self.stale_after = stale_after or every * 3
        self._data = self.last_ok = self.error = None
        self.test_data = None  # test mode: shown instead of real data until cleared
        self._wake = threading.Event()

    @property
    def data(self):
        return self.test_data if self.test_data is not None else self._data

    @property
    def stale(self):
        return self.last_ok is not None and time.time() - self.last_ok > self.stale_after

    def refresh(self):
        """Fetch now instead of waiting for the next poll (after a settings change)."""
        self._wake.set()

    def start(self):
        threading.Thread(target=self._run, name=self.name, daemon=True).start()

    def _run(self):
        backoff = 10
        while True:
            try:
                self._data = self.fetch()
                self.last_ok, self.error, backoff = time.time(), None, 10
                self._wake.wait(self.every(self._data) if callable(self.every) else self.every)
                self._wake.clear()
            except Exception as e:
                self.error = str(e)
                log.warning('%s failed, retry in %ss: %s', self.name, backoff, e)
                time.sleep(backoff)
                backoff = min(backoff * 2, 600)


# ---------- National Weather Service ----------

NWS = 'https://api.weather.gov'
_session = requests.Session()
_session.headers['User-Agent'] = f"pixel-dashboard ({os.environ.get('NWS_CONTACT', 'home display, Shakopee MN')})"
_grid = {}


def _get(url):
    r = _session.get(url, timeout=15)
    r.raise_for_status()
    return r.json()


def _c_to_f(c):
    return None if c is None else round(c * 9 / 5 + 32)


COMPASS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']


def condition(icon_url, text=''):
    """Map an NWS icon URL to one of our weather icon names."""
    if not icon_url:
        return None
    parts = icon_url.split('?')[0].split('/')
    night = 'night' in parts
    code = parts[-1].split(',')[0]
    heavy = 'heavy' in (text or '').lower()
    if code in ('skc', 'few'):
        return 'clear_night' if night else ('sunny' if code == 'skc' else 'mostly_sunny')
    if code == 'sct':
        return 'partly_cloudy_night' if night else 'partly_cloudy'
    if code in ('bkn', 'ovc'):
        return 'cloudy'
    if code.startswith('wind'):
        return 'windy'
    if code in ('snow', 'blizzard'):
        return 'heavy_snow' if heavy or code == 'blizzard' else 'light_snow'
    if code in ('rain', 'rain_showers', 'rain_showers_hi'):
        return 'heavy_rain' if heavy else 'light_rain'
    if 'sleet' in code or 'fzra' in code or code == 'rain_snow':
        return 'sleet'
    if code.startswith('tsra') or code in ('tornado', 'hurricane', 'tropical_storm'):
        return 'thunderstorm'
    if code in ('fog', 'haze', 'smoke', 'dust'):
        return 'fog'
    return {'hot': 'very_hot', 'cold': 'very_cold'}.get(code, 'cloudy')


def _pop(period):
    return (period.get('probabilityOfPrecipitation') or {}).get('value') or 0


def _days(periods):
    """Collapse day/night forecast periods into per-date highs and lows."""
    days = {}
    for p in periods:
        d = datetime.fromisoformat(p['startTime']).date()
        day = days.setdefault(d, {'date': d, 'high': None, 'low': None, 'cond': None, 'pop': 0})
        day['high' if p['isDaytime'] else 'low'] = p['temperature']
        if p['isDaytime'] or day['cond'] is None:
            day['cond'] = condition(p['icon'], p['shortForecast'])
        day['pop'] = max(day['pop'], _pop(p))
    return list(days.values())[:7]


def _snow_next_24h(grid):
    """Sum forecast snowfall (inches) over intervals starting in the next 24 hours."""
    now = datetime.now(timezone.utc)
    total = 0.0
    for v in grid.get('snowfallAmount', {}).get('values', []):
        start = datetime.fromisoformat(v['validTime'].split('/')[0])
        if now - timedelta(hours=6) <= start < now + timedelta(hours=24):
            total += (v['value'] or 0) / 25.4
    return round(total, 1)


def fetch_weather():
    if not _grid:
        p = _get(f'{NWS}/points/{LAT},{LON}')['properties']
        stations = _get(p['observationStations'])['features']
        _grid.update(forecast=p['forecast'], hourly=p['forecastHourly'], grid=p['forecastGridData'],
                     station=stations[0]['properties']['stationIdentifier'])
    periods = _get(_grid['forecast'])['properties']['periods']
    hours = _get(_grid['hourly'])['properties']['periods'][:13]
    grid = _get(_grid['grid'])['properties']
    try:
        obs = _get(f"{NWS}/stations/{_grid['station']}/observations/latest")['properties']
    except requests.RequestException:
        obs = {}

    def ov(key):
        return (obs.get(key) or {}).get('value')

    now_hour = hours[0]
    temp = _c_to_f(ov('temperature'))
    feels = _c_to_f(ov('windChill') if ov('windChill') is not None else ov('heatIndex'))
    if temp is None:  # station missed a report; fall back to this hour's forecast
        temp = now_hour['temperature']
    wind_kmh, wind_deg = ov('windSpeed'), ov('windDirection')
    if wind_kmh is not None:
        wind_mph = round(wind_kmh / 1.609)
        wind_dir = COMPASS[round(wind_deg / 45) % 8] if wind_deg is not None else ''
    else:
        wind_mph = int(now_hour['windSpeed'].split()[0])
        wind_dir = now_hour['windDirection']

    today = periods[0]
    return {
        'temp': temp,
        'feels': feels if feels is not None else temp,
        'wind_mph': wind_mph,
        'wind_dir': wind_dir,
        'cond': condition(obs.get('icon') or now_hour['icon'], obs.get('textDescription') or ''),
        'high': today['temperature'] if today['isDaytime'] else None,
        'low': next(p['temperature'] for p in periods if not p['isDaytime']),
        'pop': max(_pop(p) for p in periods[:2]),
        'snow_in': _snow_next_24h(grid),
        'days': _days(periods),
        'hours': [(datetime.fromisoformat(h['startTime']), h['temperature']) for h in hours],
    }


# ---------- Sunrise / sunset (NOAA sunrise equation, computed locally) ----------

def sun_times(d: date, lat=LAT, lon=LON):
    """Return (sunrise, sunset) as UTC datetimes for the given date."""
    n = d.toordinal() - date(2000, 1, 1).toordinal()
    j = n - lon / 360
    m = math.radians((357.5291 + 0.98560028 * j) % 360)
    c = 1.9148 * math.sin(m) + 0.02 * math.sin(2 * m) + 0.0003 * math.sin(3 * m)
    lam = math.radians((math.degrees(m) + c + 180 + 102.9372) % 360)
    transit = 2451545.0 + j + 0.0053 * math.sin(m) - 0.0069 * math.sin(2 * lam)
    decl = math.asin(math.sin(lam) * math.sin(math.radians(23.4397)))
    phi = math.radians(lat)
    cos_w = (math.sin(math.radians(-0.833)) - math.sin(phi) * math.sin(decl)) / (math.cos(phi) * math.cos(decl))
    w = math.degrees(math.acos(cos_w))

    def jd_to_dt(jd):
        return datetime.fromtimestamp((jd - 2440587.5) * 86400, timezone.utc)

    return jd_to_dt(transit - w / 360), jd_to_dt(transit + w / 360)


# ---------- ESPN games ----------

ESPN = 'https://site.api.espn.com/apis/site/v2/sports'


def _clock_secs(clock):
    minutes, _, secs = (clock or '0').rpartition(':')
    return int(minutes or 0) * 60 + float(secs or 0)


def current_win_prob(summary, period, clock, home_score, away_score):
    """(home win chance for the newest play, whether it reflects the current score), or None.
    ESPN's list isn't always in play order. Its play feed often trails the scoreboard by a few points late in
    games (free throws, reviews): then the number is still shown, marked not current. When the play's period
    or clock is off, the number is garbage (seen in OT: every play stamped 5:00, chance pinned at 99.9%)."""
    plays = {p['id']: p for p in summary.get('plays') or []}
    points = [(int(plays[w['playId']].get('sequenceNumber') or 0), w) for w in summary.get('winprobability') or []
              if w['playId'] in plays]
    if not points:
        return None
    _, newest = max(points, key=lambda pw: pw[0])
    play = plays[newest['playId']]
    if play['period']['number'] != period or abs(_clock_secs(play['clock']['displayValue']) - _clock_secs(clock)) > 60:
        return None
    current = (play.get('homeScore'), play.get('awayScore')) == (home_score, away_score)
    return newest['homeWinPercentage'], current


def game_status(status, periods=4):
    """Short status for the ticker: Q3, HALF, OT, 2OT, FINAL."""
    state, p = status['type']['state'], status.get('period') or 0
    if state == 'post':
        return 'FINAL'
    if status['type'].get('shortDetail', '').upper().startswith('HALF'):
        return 'HALF'
    return f'Q{p}' if p <= periods else ('OT' if p == periods + 1 else f'{p - periods}OT')


def _others(events, skip_id):
    """Other games on the same scoreboard, for the ticker: "KC 10 DEN 7 Q3"."""
    out = []
    for e in events:
        if e['id'] == skip_id or e['status']['type']['state'] == 'pre':
            continue
        away, home = sorted(e['competitions'][0]['competitors'], key=lambda c: c['homeAway'] != 'away')
        out.append(f"{away['team']['abbreviation']} {away.get('score', 0)} {home['team']['abbreviation']} "
                   f"{home.get('score', 0)} {game_status(e['status'])}")
    return out


def fetch_game_raw(league, abbr):
    """Raw ESPN data for one team's game today: its scoreboard event, the trimmed summary while it's live,
    and the other games' scores. This is exactly what gets recorded for replay."""
    events = _get(f'{ESPN}/{league}/scoreboard')['events']
    event = next((e for e in events if abbr in (c['team']['abbreviation'] for c in e['competitions'][0]['competitors'])),
                 None)
    summary = None
    if event and event['status']['type']['state'] in ('in', 'post'):  # post: leaders for the final summary
        summary = recorder.trim_summary(_get(f"{ESPN}/{league}/summary?event={event['id']}"))
    return {'event': event, 'summary': summary, 'others': _others(events, event and event['id'])}


def league_of(event):
    """'nfl', 'nba'... from the event's links or uid, used to name cached logos."""
    uid = event.get('uid', '')  # e.g. s:20~l:28~e:401873009 (football, NFL)
    return {'l:28': 'nfl', 'l:46': 'nba', 'l:59': 'wnba', 'l:90': 'nhl', 'l:10': 'mlb', 'l:23': 'ncf',
            'l:770': 'mls'}.get(next((p for p in uid.split('~') if p.startswith('l:')), ''), 'team')


def parse_game(raw, ours, sport):
    """Everything the live slides need. Our team goes on the left; in other teams' games, away is left."""
    if not raw or not raw.get('event'):
        return {'state': None, 'ticker': (raw or {}).get('others', [])}
    e = raw['event']
    comp, status = e['competitions'][0], e['status']
    teams = [{'abbr': c['team']['abbreviation'], 'id': c['id'], 'score': int(c.get('score') or 0),
              'colors': [c['team'].get('color'), c['team'].get('alternateColor')],
              'home': c['homeAway'] == 'home', 'logo': c['team'].get('logo'),
              'record': next((r.get('summary') for r in c.get('records') or [] if r.get('summary')), '')}
             for c in comp['competitors']]
    teams.sort(key=lambda t: (t['abbr'] != ours, t['home']))
    left, right = teams
    tv = next((n for b in comp.get('broadcasts') or [] for n in b.get('names') or []), '')
    game = {'id': e['id'], 'sport': sport, 'league': league_of(e), 'start': e.get('date'), 'tv': tv,
            'state': status['type']['state'], 'period': status.get('period') or 0,
            'clock': status.get('displayClock', ''), 'detail': status['type'].get('shortDetail', ''),
            'left': left, 'right': right, 'home_win': None, 'win_current': True, 'ticker': raw.get('others', [])}
    clock_out = _clock_secs(game['clock']) == 0 and game['period'] >= 4
    game['over'] = game['state'] == 'post' or (game['state'] == 'in' and clock_out and left['score'] != right['score'])
    # ponytail: 0:00 in the 4th with a lead counts as over; a rare untimed down after time expires could still score
    if game['over']:
        p = game['period']
        game['final'] = 'FINAL' if p <= 4 else 'FINAL OT' if p == 5 else f'FINAL {p - 4}OT'
        game['leaders'] = top_performers(raw.get('summary'), sport)
    if game['state'] != 'in' or game['over']:
        return game
    sit = comp.get('situation') or {}
    if sport == 'football':
        if game['detail'].upper().startswith(('HALF', 'END')):
            sit = dict(sit, down=None, possession=None)  # no down, distance or possession during breaks
        game['home_win'] = ((sit.get('lastPlay') or {}).get('probability') or {}).get('homeWinPercentage')
        game.update(football_situation(sit, left, right))
    elif raw.get('summary'):
        home, away = (left, right) if left['home'] else (right, left)
        win = current_win_prob(raw['summary'], game['period'], game['clock'], home['score'], away['score'])
        if win:
            game['home_win'], game['win_current'] = win
    return game


LEADER_CATEGORY = {'basketball': ('points', 'POINTS'), 'football': ('passingYards', 'PASS YDS')}


def top_performers(summary, sport):
    """{team abbr: (J.NAME, number)} for the sport's headline stat, plus its label; empty when ESPN has none."""
    key, label = LEADER_CATEGORY.get(sport, ('', ''))
    out = {}
    for team in (summary or {}).get('leaders') or []:
        cat = next((c for c in team.get('leaders') or [] if c.get('name') == key), None)
        top = (cat or {}).get('leaders') or []
        if not top:
            continue
        shown = top[0].get('displayValue', '')
        yards = re.search(r'(\d+) YDS', shown)
        number = yards.group(1) if yards else shown.split()[0] if shown else ''
        name = top[0].get('athlete', {}).get('shortName', '').upper().replace('. ', '.')
        out[team.get('team', {}).get('abbreviation')] = (name, number)
    return {'label': label, 'teams': out} if out else None


def football_situation(sit, left, right):
    """Down, distance, and ball position measured in yards from the left team's goal line (0-100)."""
    poss = {left['id']: 'left', right['id']: 'right'}.get(sit.get('possession'))
    if not poss or not sit.get('down') or not sit.get('possessionText'):  # breaks leave a stale down with no spot
        return {'possession': poss, 'down': None}
    side, _, yards = (sit.get('possessionText') or '50').rpartition(' ')
    yards = int(yards)
    ball = yards if side == left['abbr'] else 100 - yards if side == right['abbr'] else 50
    goal = 'Goal' in (sit.get('shortDownDistanceText') or '')
    return {'possession': poss, 'down': sit['down'], 'distance': sit.get('distance'), 'goal': goal,
            'spot': sit.get('possessionText') or '', 'ball': ball, 'red_zone': bool(sit.get('isRedZone'))}


def recording_path(folder, event):
    day = datetime.fromisoformat(event['date'].replace('Z', '+00:00')).astimezone(CENTRAL).date()
    return recorder.RECORDINGS / folder / f"{day}-{event['shortName'].replace(' ', '').replace('@', '-at-')}.jsonl.gz"


class GameFeed(Feed):
    """One team's game today. Every poll while it's live (and the first one after) is recorded for replay."""

    def __init__(self, name, league, abbr, sport):
        self.league, self.abbr, self.sport = league, abbr, sport
        self.folder = league.split('/')[-1]
        self._last_state = None
        self._ended = {}  # game id -> when we first saw it over (ESPN gives no end time)
        super().__init__(name, self._poll, lambda g: 15 if g and g['state'] == 'in' and not g['over'] else
                         300 if g and g['over'] else 60, stale_after=900)

    def _poll(self):
        raw = fetch_game_raw(self.league, self.abbr)
        state = raw['event'] and raw['event']['status']['type']['state']
        if state == 'in' or self._last_state == 'in':
            recorder.append(recording_path(self.folder, raw['event']), raw)
        self._last_state = state
        return self.parse(raw)

    def parse(self, raw):
        game = parse_game(raw, self.abbr, self.sport)
        if game.get('over'):
            game['ended_at'] = self._ended.setdefault(game['id'], time.time())
            if game['leaders']:
                self._ended[game['id'], 'leaders'] = game['leaders']
            game['leaders'] = game['leaders'] or self._ended.get((game['id'], 'leaders'))  # keep them if ESPN drops them
        return game


def _team(abbr, score, colors, home, tid, league):
    return {'abbr': abbr, 'id': tid, 'score': score, 'colors': colors, 'home': home, 'record': '',
            'logo': f'https://a.espncdn.com/i/teamlogos/{league}/500/scoreboard/{abbr.lower()}.png'}


# Test mode samples
SAMPLE_GAMES = {
    'wolves': {'id': 'sample', 'sport': 'basketball', 'state': 'in', 'period': 3, 'clock': '4:12',
               'detail': '4:12 - 3rd', 'home_win': 0.38, 'ticker': ['LAL 98 DEN 101 Q4', 'BOS 110 NY 104 FINAL'],
               'league': 'nba', 'left': _team('MIN', 91, ['266092', '79bc43'], False, '16', 'nba'),
               'right': _team('CLE', 87, ['860038', 'bc945c'], True, '5', 'nba')},
    'vikings': {'id': 'sample', 'sport': 'football', 'state': 'in', 'period': 3, 'clock': '4:12',
                'detail': '4:12 - 3rd', 'home_win': 0.41, 'ticker': ['KC 10 DEN 7 Q2', 'SEA 24 LAR 21 FINAL'],
                'league': 'nfl', 'left': _team('MIN', 21, ['4f2683', 'ffc62f'], False, '16', 'nfl'),
                'right': _team('GB', 17, ['204e32', 'ffb612'], True, '9', 'nfl'),
                'possession': 'left', 'down': 2, 'distance': 7, 'goal': False, 'spot': 'GB 34', 'ball': 66,
                'red_zone': False},
}


def all_feeds():
    return {
        'weather': Feed('Weather (NWS)', fetch_weather, 600),
        'vikings': GameFeed('Vikings (ESPN)', 'football/nfl', 'MIN', 'football'),
        'wolves': GameFeed('Timberwolves (ESPN)', 'basketball/nba', 'MIN', 'basketball'),
    }
