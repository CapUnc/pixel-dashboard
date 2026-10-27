"""Data collectors. Each feed runs in its own thread, retries with backoff, and keeps its last good data."""
import logging
import math
import os
import threading
import time
from datetime import date, datetime, timedelta, timezone

import requests

log = logging.getLogger(__name__)

LAT, LON = 44.7974, -93.5273  # Shakopee, MN


class Feed:
    def __init__(self, name, fetch, every, stale_after=None):
        """every: seconds between fetches, or a function of the last data (poll faster while a game is live)."""
        self.name, self.fetch, self.every = name, fetch, every
        self.stale_after = stale_after or every * 3
        self._data = self.last_ok = self.error = None
        self.test_data = None  # test mode: shown instead of real data until cleared

    @property
    def data(self):
        return self.test_data if self.test_data is not None else self._data

    @property
    def stale(self):
        return self.last_ok is not None and time.time() - self.last_ok > self.stale_after

    def start(self):
        threading.Thread(target=self._run, name=self.name, daemon=True).start()

    def _run(self):
        backoff = 10
        while True:
            try:
                self._data = self.fetch()
                self.last_ok, self.error, backoff = time.time(), None, 10
                time.sleep(self.every(self._data) if callable(self.every) else self.every)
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


def current_win_prob(summary, period, clock):
    """Home win chance for the newest play, or None when ESPN's play feed doesn't match the scoreboard.
    ESPN's list isn't always in play order, and live plays sometimes lag or carry the period's start
    clock (seen in OT: every play stamped 5:00, which pinned the chance at 99.9%)."""
    plays = {p['id']: p for p in summary.get('plays') or []}
    points = [(int(plays[w['playId']].get('sequenceNumber') or 0), w) for w in summary.get('winprobability') or []
              if w['playId'] in plays]
    if not points:
        return None
    _, newest = max(points, key=lambda pw: pw[0])
    play = plays[newest['playId']]
    if play['period']['number'] != period or abs(_clock_secs(play['clock']['displayValue']) - _clock_secs(clock)) > 60:
        return None
    return newest['homeWinPercentage']


def fetch_team_game(league, abbr):
    """Today's game for one team from ESPN's scoreboard, plus win probability while it's live."""
    for e in _get(f'{ESPN}/{league}/scoreboard')['events']:
        comp = e['competitions'][0]
        teams = [{'abbr': c['team']['abbreviation'], 'score': int(c.get('score') or 0),
                  'colors': [c['team'].get('color'), c['team'].get('alternateColor')],
                  'home': c['homeAway'] == 'home'} for c in comp['competitors']]
        if abbr not in (t['abbr'] for t in teams):
            continue
        status = e['status']
        game = {'id': e['id'], 'state': status['type']['state'], 'period': status.get('period') or 0,
                'clock': status.get('displayClock', ''), 'detail': status['type'].get('shortDetail', ''),
                'teams': teams, 'home_win': None}
        if game['state'] == 'in':
            summary = _get(f"{ESPN}/{league}/summary?event={e['id']}")
            game['home_win'] = current_win_prob(summary, game['period'], game['clock'])
        return game
    return None


def _game_poll(game):
    return 15 if game and game['state'] == 'in' else 60


# Test mode sample: a close Wolves game late in the 3rd
SAMPLE_GAMES = {
    'wolves': {'id': 'sample', 'state': 'in', 'period': 3, 'clock': '4:12', 'detail': '4:12 - 3rd',
               'home_win': 0.38, 'teams': [
                   {'abbr': 'CLE', 'score': 87, 'colors': ['860038', 'bc945c'], 'home': True},
                   {'abbr': 'MIN', 'score': 91, 'colors': ['266092', '79bc43'], 'home': False}]},
}


def all_feeds():
    return {
        'weather': Feed('Weather (NWS)', fetch_weather, 600),
        'wolves': Feed('Timberwolves (ESPN)', lambda: fetch_team_game('basketball/nba', 'MIN'), _game_poll,
                       stale_after=180),
    }
