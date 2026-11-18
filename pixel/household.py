"""Phase 5, household: severe weather (NWS alerts and radar), iCloud calendars, reminders, the grocery list,
messages, countdowns and holidays. Matt's own entries (messages, countdowns, the grocery list, reminders)
live in data/household.json; the console and the iPhone Shortcut change them."""
import io
import json
import logging
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from PIL import Image

from .feeds import CENTRAL, LAT, LON, NWS, Feed, _session

log = logging.getLogger(__name__)
DATA = Path(__file__).resolve().parent.parent / 'data'


# ---------- Matt's entries ----------

class Store(dict):
    """data/household.json: messages, countdowns, grocery list, calendar switches, reminders."""
    DEFAULTS = {'messages': [], 'countdowns': [], 'grocery': {'items': [], 'updated': None},
                'calendars': {}, 'reminders': [],
                'subscriptions': []}  # calendar links: {id, name, url, on}; the url is a secret, kept here only

    def __init__(self, path=DATA / 'household.json'):
        self.path, self.lock = path, threading.Lock()
        saved = json.loads(path.read_text()) if path.exists() else {}
        super().__init__({**self.DEFAULTS, **{k: v for k, v in saved.items() if k in self.DEFAULTS}})

    def save(self):
        self.path.parent.mkdir(exist_ok=True)
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self, indent=2))
        tmp.replace(self.path)


def live_messages(store, now):
    return [m for m in store['messages'] if datetime.fromisoformat(m['expires']) > now]


# ---------- Severe weather ----------

COMPASS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']


def _first(params, key):
    return ((params or {}).get(key) or [''])[0]


def alert_details(p, now):
    """The extra lines for an NWS alert, by kind (tornado, thunderstorm, winter, cold or heat)."""
    event, desc = p['event'], (p.get('description') or '').replace('\n', ' ')
    params, out = p.get('parameters') or {}, []
    ends = p.get('ends') or p.get('expires')
    if 'Tornado' in event:
        if ends:
            mins = int((datetime.fromisoformat(ends) - now).total_seconds() // 60)
            out.append(f'ENDS IN {mins} MIN' if mins < 120 else f"UNTIL {datetime.fromisoformat(ends).astimezone(CENTRAL):%-I:%M %p}")
        motion = re.search(r'(\d+)DEG\.\.\.(\d+)KT', _first(params, 'eventMotionDescription'))
        if motion:  # NWS gives where the storm comes from; it moves the other way
            toward = (int(motion[1]) + 180) % 360
            out.append(f"MOVING {COMPASS[round(toward / 45) % 8]} {round(int(motion[2]) * 1.15)} MPH")
    elif 'Thunderstorm' in event:
        gust, hail = _first(params, 'maxWindGust'), _first(params, 'maxHailSize')
        if gust:
            out.append(f"GUSTS {gust.upper().replace('MPH', '').strip()} MPH")
        if hail and hail not in ('0.00', '0'):
            out.append(f'HAIL {hail} IN')
    elif any(w in event for w in ('Winter', 'Blizzard', 'Snow', 'Ice')):
        snow = re.search(r'(\d+) to (\d+) inches', desc, re.I) or re.search(r'(\d+) inches', desc, re.I)
        if snow:
            out.append(f"SNOW {snow[1]}-{snow[2]} IN" if snow.lastindex == 2 else f'SNOW {snow[1]} IN')
        when = re.search(r'WHEN\.\.\.(.*?)(\*|$)', desc)
        if when:
            out.append(when[1].strip().rstrip('.').upper())
        chill = re.search(r'wind chills? (?:as low as|of) (-?\d+)', desc, re.I)
        if chill:
            out.append(f'WIND CHILL {chill[1]}')
    elif any(w in event for w in ('Cold', 'Chill', 'Heat', 'Freeze')):
        feels = re.search(r'(?:wind chills?|heat ind(?:ex|ices)|temperatures?) (?:as low as|as high as|up to|of) (-?\d+)', desc, re.I)
        if feels:
            out.append(f'FEELS LIKE {feels[1]}')
        if ends:
            out.append(f"UNTIL {datetime.fromisoformat(ends).astimezone(CENTRAL):%a %-I %p}".upper())
    return out


def is_major(alert):
    """Severe weather happening now (NWS severity Extreme or Severe warnings: tornado, severe thunderstorm, winter
    storm) takes over the display. Watches (conditions are right; nothing yet) and advisories (frost, fog, wind)
    just get a weather alert page in the rotation, even when NWS rates a watch Extreme."""
    return alert.get('severity') in ('Extreme', 'Severe') and not is_watch(alert)


def is_watch(alert):
    return 'Watch' in alert.get('event', '')


def wants_radar(alert):
    """Warnings and severe watches (tornado, severe thunderstorm) get the radar loop."""
    return alert.get('severity') in ('Extreme', 'Severe')


def fetch_nws_alerts():
    """Every active NWS alert for Shakopee (an advisory counts, per the spec)."""
    now = datetime.now(timezone.utc)
    feats = (_session.get(f'{NWS}/alerts/active?point={LAT},{LON}', timeout=15).json() or {}).get('features') or []
    out = []
    for f in feats:
        p = f['properties']
        if p.get('status') not in (None, 'Actual'):
            continue  # tests and exercises
        out.append({'id': p['id'], 'event': p['event'], 'severity': p.get('severity'),
                    'ends': p.get('ends') or p.get('expires'), 'details': alert_details(p, now)})
    order = {'Extreme': 0, 'Severe': 1, 'Moderate': 2}
    return sorted(out, key=lambda a: order.get(a['severity'], 3))


IEM = 'https://mesonet.agron.iastate.edu'
RADAR_WMS = (IEM + '/cgi-bin/wms/{path}?service=WMS&version=1.1.1&request=GetMap&layers={layer}&styles=&srs=EPSG:4326'
             '&width=60&height=60&format=image/png&transparent=true&bbox={bbox}')
RADAR_SPAN = 1.6  # degrees of longitude across the 60 pixels: about 80 miles, Shakopee in the middle


def _radar_frame(path, layer, bbox, drop_gray=False):
    r = requests.get(RADAR_WMS.format(path=path, layer=layer, bbox=bbox), timeout=30)
    r.raise_for_status()
    if 'image' not in r.headers.get('content-type', ''):
        raise ValueError(f'radar: no image for {layer}')
    img = Image.open(io.BytesIO(r.content)).convert('RGBA')
    frame = Image.new('RGB', img.size)
    frame.paste(img, mask=img.split()[3].point(lambda a: 255 if a > 60 else 0))
    if drop_gray:  # the model paints drizzle-level echoes grey; real radar hardly shows them, so leave them out
        frame.putdata([(0, 0, 0) if max(c) - min(c) < 40 else c for c in frame.getdata()])
    return frame


def fetch_radar(past_minutes=(50, 40, 30, 20, 10, 0), ahead=(15, 30, 45, 60)):
    """The last hour of radar and the next hour of the HRRR model's simulated radar, from one source (Iowa State's
    Mesonet): echoes only, no map, on black, oldest first. 'future_from' is where the forecast starts."""
    half_w, half_h = RADAR_SPAN / 2, RADAR_SPAN / 2 * 0.71  # a degree of longitude is shorter up here
    bbox = f'{LON - half_w},{LAT - half_h},{LON + half_w},{LAT + half_h}'
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    now -= timedelta(minutes=now.minute % 5)  # the mosaic updates every 5 minutes
    frames, times = [], []
    for m in past_minutes:
        frames.append(_radar_frame('nexrad/n0q.cgi', 'nexrad-n0q-900913' + (f'-m{m:02d}m' if m else ''), bbox))
        times.append((now - timedelta(minutes=m)).isoformat())
    future_from = len(frames)
    try:  # the latest HRRR run started hours ago: pick the frames whose valid time is in the next hour
        init = datetime.fromisoformat(requests.get(f'{IEM}/data/gis/images/4326/hrrr/refd_0000.json', timeout=15)
                                      .json()['model_init_utc'].replace('Z', '+00:00'))
        for a in ahead:
            t = now + timedelta(minutes=a)
            minute = round((t - init).total_seconds() / 60 / 15) * 15
            if 0 < minute <= 1080:
                frames.append(_radar_frame('hrrr/refd.cgi', f'refd_{minute:04d}', bbox, drop_gray=True))
                times.append((init + timedelta(minutes=minute)).isoformat())
    except (requests.RequestException, ValueError, KeyError) as e:
        log.warning('radar forecast skipped: %s', e)  # the past still shows
    return {'frames': frames, 'times': times, 'future_from': future_from, 'time': times[future_from - 1]}


# ---------- Countdowns and holidays ----------

def ordinal(n):
    return f"{n}{'TH' if 10 <= n % 100 <= 20 else {1: 'ST', 2: 'ND', 3: 'RD'}.get(n % 10, 'TH')}"


def next_date(d, today):
    """This year's (or next year's) date for a yearly event. Feb 29 falls on Feb 28 in other years."""
    for year in (today.year, today.year + 1):
        try:
            when = d.replace(year=year)
        except ValueError:
            when = date(year, 2, 28)
        if when >= today:
            return when


def countdown_text(c, today):
    """(days left, the line under the name): 'TURNS 5', '10TH ANNIVERSARY', or the event's own name."""
    born = date.fromisoformat(c['date'])
    when = next_date(born, today) if c['type'] in ('birthday', 'anniversary') else born
    if not when or when < today:
        return None, ''
    years = when.year - born.year
    line = f'TURNS {years}' if c['type'] == 'birthday' else f'{ordinal(years)} ANNIVERSARY' \
        if c['type'] == 'anniversary' else ''
    return (when - today).days, line


def easter(year):
    """Anonymous Gregorian algorithm."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    return date(year, month, (h + l - 7 * m + 114) % 31 + 1)


def nth_weekday(year, month, weekday, n):
    """n-th weekday (0 = Monday) of a month; n = -1 for the last, -2 the next to last. A fifth one that the month
    doesn't have comes out in the next month, so check the month when that matters."""
    if n > 0:
        first = date(year, month, 1)
        return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    last = date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7 + 7 * (-1 - n))


def holidays(year):
    """Day-of holidays: name -> date."""
    return {
        "NEW YEAR'S DAY": date(year, 1, 1), "VALENTINE'S DAY": date(year, 2, 14),
        "ST. PATRICK'S DAY": date(year, 3, 17), 'EASTER': easter(year),
        "MOTHER'S DAY": nth_weekday(year, 5, 6, 2), "FATHER'S DAY": nth_weekday(year, 6, 6, 3),
        'MEMORIAL DAY': nth_weekday(year, 5, 0, -1), 'FOURTH OF JULY': date(year, 7, 4),
        'LABOR DAY': nth_weekday(year, 9, 0, 1), 'HALLOWEEN': date(year, 10, 31),
        'THANKSGIVING': nth_weekday(year, 11, 3, 4), 'CHRISTMAS': date(year, 12, 25),
    }


def holiday_today(today):
    return next((name for name, d in holidays(today.year).items() if d == today), None)


# ---------- Reminders (to do 94) ----------

NTH = (1, 2, 3, 4, 5, -2, -1)  # first to fifth, next to last, last


def reminder_on(r, day):
    """Whether a repeating reminder shows on this day, by Apple's rules: every N weeks on some weekdays (weeks
    start on Sunday, as in Apple Calendar here), or every N months on dates 1 to 31 ('each') or on the
    n-th weekday ('on'). From its start date to its end date (None: never ends). 0 = Monday, as in Python."""
    start = date.fromisoformat(r['start'])
    if day < start or (r.get('until') and day > date.fromisoformat(r['until'])):
        return False
    if r['unit'] == 'week':
        sunday = lambda d: d - timedelta(days=(d.weekday() + 1) % 7)
        return day.weekday() in r['days'] and (sunday(day) - sunday(start)).days // 7 % r['every'] == 0
    if ((day.year - start.year) * 12 + day.month - start.month) % r['every']:
        return False
    if r['mode'] == 'each':
        return day.day in r['dates']  # the 31st in a 30-day month is skipped, as Apple does
    return nth_weekday(day.year, day.month, r['weekday'], r['nth']) == day


def reminders_on(store, day):
    return [r for r in store.get('reminders', []) if reminder_on(r, day)]


def clean_reminder(body):
    """A reminder from the console's form, checked; raises ValueError on anything that doesn't make sense."""
    every = int(body.get('every') or 1)
    r = {'text': str(body.get('text', '')).strip()[:100], 'picture': str(body.get('picture') or '').strip(),
         'start': date.fromisoformat(str(body.get('start'))).isoformat(), 'every': every, 'unit': body.get('unit'),
         'until': date.fromisoformat(str(body['until'])).isoformat() if body.get('until') else None}
    if not r['text'] or not 1 <= every <= 99 or r['unit'] not in ('week', 'month'):
        raise ValueError('a reminder needs words and how it repeats')
    if r['until'] and r['until'] < r['start']:
        raise ValueError('the end date is before the start')
    if r['unit'] == 'week':
        r['days'] = sorted({int(d) for d in body.get('days') or []} & set(range(7)))
        if not r['days']:
            raise ValueError('pick at least one day of the week')
    elif body.get('mode') == 'each':
        r['mode'], r['dates'] = 'each', sorted({int(d) for d in body.get('dates') or []} & set(range(1, 32)))
        if not r['dates']:
            raise ValueError('pick at least one date')
    else:
        r['mode'], r['nth'], r['weekday'] = 'on', int(body.get('nth', 1)), int(body.get('weekday', 0))
        if r['nth'] not in NTH or r['weekday'] not in range(7):
            raise ValueError('pick which weekday of the month')
    return r


# ---------- iCloud calendars (CalDAV) ----------

DAV = {'d': 'DAV:', 'c': 'urn:ietf:params:xml:ns:caldav'}


def _dav(method, url, body, auth, depth='0'):
    r = requests.request(method, url, data=body, auth=auth, timeout=30,
                         headers={'Depth': depth, 'Content-Type': 'application/xml; charset=utf-8'})
    r.raise_for_status()
    return ET.fromstring(r.content)


def _href(root, path):
    el = root.find(f'.//{path}/d:href', DAV)
    return el.text if el is not None else None


_dav_cache = {}


def icloud_calendars(auth):
    """[(name, url)] of the account's calendars. ponytail: discovery cached until restart."""
    if 'calendars' not in _dav_cache:
        base = 'https://caldav.icloud.com'
        prop = lambda p: f'<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop>{p}</d:prop></d:propfind>'
        principal = _href(_dav('PROPFIND', base + '/', prop('<d:current-user-principal/>'), auth), 'd:current-user-principal')
        home = _href(_dav('PROPFIND', base + principal, prop('<c:calendar-home-set/>'), auth), 'c:calendar-home-set')
        home = home if home.startswith('http') else base + home
        root = _dav('PROPFIND', home, prop('<d:displayname/><d:resourcetype/>'), auth, depth='1')
        cals = []
        for resp in root.findall('d:response', DAV):
            if resp.find('.//c:calendar', DAV) is None:
                continue
            name = resp.find('.//d:displayname', DAV)
            href = resp.find('d:href', DAV).text
            cals.append((name.text if name is not None else href, href if href.startswith('http') else
                         home.split('/', 3)[0] + '//' + home.split('/', 3)[2] + href))
        _dav_cache['calendars'] = cals
    return _dav_cache['calendars']


def _ics_events(text):
    """SUMMARY and DTSTART of each VEVENT in server-expanded iCalendar text."""
    text = re.sub(r'\r?\n[ \t]', '', text)  # unfold long lines
    for block in re.findall(r'BEGIN:VEVENT(.*?)END:VEVENT', text, re.S):
        summary = re.search(r'^SUMMARY[^:]*:(.*)$', block, re.M)
        start = re.search(r'^DTSTART([^:]*):(\d{8})(T(\d{6})(Z?))?', block, re.M)
        if not start:
            continue
        d = datetime.strptime(start[2], '%Y%m%d')
        all_day = not start[3]
        if not all_day:
            d = datetime.strptime(start[2] + start[4], '%Y%m%d%H%M%S')
            d = d.replace(tzinfo=timezone.utc).astimezone(CENTRAL) if start[5] else d.replace(tzinfo=CENTRAL)
        else:
            d = d.replace(tzinfo=CENTRAL)
        yield {'title': (summary[1] if summary else 'EVENT').replace('\\,', ','), 'start': d.isoformat(),
               'all_day': all_day}


def fetch_calendar(store):
    """The next 7 days of events from the iCloud calendars Matt switched on. Needs ICLOUD_USER and
    ICLOUD_APP_PASSWORD (an app-specific password) in the environment; without them there are no events.
    ponytail: untested against iCloud until those are set."""
    user, pw = os.environ.get('ICLOUD_USER'), os.environ.get('ICLOUD_APP_PASSWORD')
    if not user or not pw:
        return {'calendars': [], 'events': [], 'configured': False}
    auth = (user, pw)
    cals = icloud_calendars(auth)
    now = datetime.now(timezone.utc)
    span = f'start="{now:%Y%m%dT000000Z}" end="{now + timedelta(days=8):%Y%m%dT000000Z}"'
    body = ('<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><c:calendar-data>'
            f'<c:expand {span}/></c:calendar-data></d:prop><c:filter><c:comp-filter name="VCALENDAR">'
            f'<c:comp-filter name="VEVENT"><c:time-range {span}/></c:comp-filter></c:comp-filter></c:filter>'
            '</c:calendar-query>')
    events = []
    for name, url in cals:
        if not store['calendars'].get(name):
            continue  # switched off (the default) in the console
        root = _dav('REPORT', url, body, auth, depth='1')
        for data in root.findall('.//c:calendar-data', DAV):
            events += [dict(e, calendar=name) for e in _ics_events(data.text or '')]
    return {'calendars': [n for n, _ in cals], 'events': sorted(events, key=lambda e: e['start']), 'configured': True}


# ---------- Subscribed calendars (any .ics link, like a Google calendar's secret address) ----------

def ics_between(text, start, end):
    """Events in an .ics file from start to end, repeating ones expanded (recurring-ical-events handles the repeat
    rules and time zones). All-day events start at midnight Central."""
    import icalendar
    import recurring_ical_events
    out = []
    for ev in recurring_ical_events.of(icalendar.Calendar.from_ical(text)).between(start, end):
        d = ev.get('DTSTART').dt
        all_day = not isinstance(d, datetime)
        d = datetime(d.year, d.month, d.day, tzinfo=CENTRAL) if all_day else \
            d.astimezone(CENTRAL) if d.tzinfo else d.replace(tzinfo=CENTRAL)
        out.append({'title': str(ev.get('SUMMARY') or 'EVENT'), 'start': d.isoformat(), 'all_day': all_day})
    return out


def subscription_url(url):
    """webcal:// is just https:// for calendars. Anything else is refused."""
    url = str(url or '').strip()
    url = 'https://' + url[len('webcal://'):] if url.lower().startswith('webcal://') else url
    if not re.match(r'https://[^\s/]+\.[^\s]+$', url):
        raise ValueError('paste a calendar link (webcal:// or https://...ics)')
    return url


def fetch_subscriptions(store):
    """The next 7 days from every subscribed calendar that's switched on. One that fails is skipped, the rest
    still show; its error is kept for the console."""
    now = datetime.now(CENTRAL)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    events, errors = [], {}
    for sub in list(store['subscriptions']):
        if not sub.get('on'):
            continue
        try:
            r = requests.get(sub['url'], timeout=30)
            r.raise_for_status()
            events += [dict(e, calendar=sub['name']) for e in ics_between(r.content, start, start + timedelta(days=8))]
        except Exception as e:
            log.warning('calendar %s failed: %s', sub['name'], e)
            errors[sub['id']] = str(e)[:120]
    if errors and len(errors) == sum(1 for s in store['subscriptions'] if s.get('on')):
        raise RuntimeError('; '.join(errors.values()))  # all of them failed: the feed shows as not updating
    return {'events': sorted(events, key=lambda e: e['start']), 'errors': errors}


def feeds(store):
    alerts_feed = Feed('NWS alerts', fetch_nws_alerts, 120, stale_after=900)

    def radar():  # only during severe weather or a severe watch: no need to fetch radar on a quiet day
        return fetch_radar() if any(wants_radar(a) for a in alerts_feed.data or []) else None
    return {'nws_alerts': alerts_feed,
            'radar': Feed('Radar (NOAA)', radar, lambda d: 300 if d else 120, stale_after=1800),
            'calendar': Feed('iCloud calendars', lambda: fetch_calendar(store), 900, stale_after=7200),
            'subscribed': Feed('Subscribed calendars', lambda: fetch_subscriptions(store), 1800, stale_after=4 * 3600)}


# ---------- Test mode ----------

SAMPLE_ALERTS = [{'id': 'sample-tornado', 'event': 'Tornado Warning', 'severity': 'Extreme',
                  'ends': None, 'details': ['ENDS IN 25 MIN', 'MOVING NE 29 MPH']},
                 {'id': 'sample-winter', 'event': 'Winter Storm Warning', 'severity': 'Severe', 'ends': None,
                  'details': ['SNOW 8-12 IN', 'FROM 6 PM FRIDAY TO NOON SATURDAY', 'WIND CHILL -25']},
                 {'id': 'sample-frost', 'event': 'Frost Advisory', 'severity': 'Moderate', 'ends': None,
                  'details': ['LOWS 30-33', 'UNTIL WED 9 AM']}]


def sample_radar():
    """A made-up storm line crossing the middle, for test mode."""
    frames = []
    for k in range(6):
        img = Image.new('RGB', (60, 60))
        px = img.load()
        for y in range(60):
            for x in range(60):
                dist = abs(x - (8 + k * 6) - (y - 30) * 0.4)
                if dist < 9 and (x * 7 + y * 3) % 5:
                    px[x, y] = (40, 200, 60) if dist > 5 else (240, 220, 40) if dist > 2 else (230, 40, 40)
        frames.append(img)
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    times = [(now + timedelta(minutes=10 * (k - 4))).isoformat() for k in range(6)]  # four past, two forecast
    return {'frames': frames, 'times': times, 'future_from': 4, 'time': 'sample'}
