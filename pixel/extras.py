"""Phase 6 extras: photos, stocks, news, this day in MN history, and the daily scene."""
import hashlib
import html
import json
import logging
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

from .feeds import Feed

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
PHOTOS = Path(os.environ.get('PHOTOS_DIR') or ROOT / 'pictures')
PHOTO_CACHE = ROOT / 'data' / 'photos'
SIZE = 60  # the inner canvas


# ---------- Photos ----------

def faces(img):
    """Face boxes (x, y, w, h) in a PIL image, from OpenCV's bundled detector. Runs locally."""
    import cv2
    import numpy as np
    gray = cv2.cvtColor(np.asarray(img.convert('RGB')), cv2.COLOR_RGB2GRAY)
    scale = 800 / max(gray.shape)
    small = cv2.resize(gray, None, fx=scale, fy=scale) if scale < 1 else gray
    detector = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    found = detector.detectMultiScale(small, scaleFactor=1.1, minNeighbors=6, minSize=(30, 30))
    s = 1 / scale if scale < 1 else 1
    return [tuple(int(v * s) for v in f) for f in found]


CROPS = ROOT / 'data' / 'photo_crops.json'  # file name -> crop set in the console


def auto_crop(img):
    """A square around everyone's faces, with room for hair and shoulders; the centre when there are none.
    As fractions: x, y the centre (of width, height), s the side (of the shorter edge)."""
    w, h = img.size
    boxes = faces(img)
    if not boxes:
        return {'x': 0.5, 'y': 0.5, 's': 1.0}
    x0 = min(x for x, y, fw, fh in boxes)
    y0 = min(y for x, y, fw, fh in boxes)
    x1 = max(x + fw for x, y, fw, fh in boxes)
    y1 = max(y + fh for x, y, fw, fh in boxes)
    side = max(x1 - x0, y1 - y0) * 1.9  # a close-up: faces fill about half the square
    return {'x': (x0 + x1) / 2 / w, 'y': ((y0 + y1) / 2 + (y1 - y0) * 0.15) / h, 's': min(1.0, side / min(w, h))}


def apply_crop(img, c):
    w, h = img.size
    side = max(8, min(c['s'] * min(w, h), w, h))
    left = min(max(0, c['x'] * w - side / 2), w - side)
    top = min(max(0, c['y'] * h - side / 2), h - side)
    return img.crop((int(left), int(top), int(left + side), int(top + side)))


def load_crops():
    try:
        return json.loads(CROPS.read_text())
    except (OSError, ValueError):
        return {}


def save_crop(name, crop):
    """Store the crop picked in the console for one photo (None goes back to the automatic one)."""
    if name not in photo_names():
        raise ValueError('no such photo')
    crops = load_crops()
    if crop is None:
        crops.pop(name, None)
    else:
        crops[name] = {k: min(1.0, max(0.0, float(crop[k]))) for k in ('x', 'y', 's')}
    CROPS.parent.mkdir(parents=True, exist_ok=True)
    CROPS.write_text(json.dumps(crops, indent=1))


def photo_names():
    return sorted(p.name for p in PHOTOS.glob('*') if p.suffix.lower() in ('.jpg', '.jpeg', '.png', '.heic', '.webp'))


def open_photo(name):
    """A photo by its file name, only from the photos folder, turned upright."""
    if name not in photo_names():
        raise ValueError('no such photo')
    return ImageOps.exif_transpose(Image.open(PHOTOS / name)).convert('RGB')


def photo_list():
    """Each photo with its crop for the console: the one set there, or the automatic one."""
    crops = load_crops()
    out = []
    for name in photo_names():
        try:
            out.append({'name': name, 'crop': crops.get(name) or _auto_crop_cached(name), 'auto': name not in crops})
        except Exception as e:
            log.warning('photo %s skipped: %s', name, e)
    return out


def _auto_crop_cached(name):
    mtime = (PHOTOS / name).stat().st_mtime_ns
    if _AUTO.get(name, (None,))[0] != mtime:
        _AUTO[name] = (mtime, auto_crop(open_photo(name)))
    return _AUTO[name][1]


_AUTO = {}


def photo_thumb(name, size=480):
    """The whole photo, small, as JPEG bytes, for picking a crop in the console."""
    import io
    img = open_photo(name)
    img.thumbnail((size, size))
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=85)
    return buf.getvalue()


def led_photo(path, crop=None):
    """A photo as 60x60 LED art: turned upright, cropped (the console's crop, else to faces), shrunk, a little more
    colour and contrast (LEDs wash out soft photos). Cached by file, modification time and crop."""
    stat = path.stat()
    key = hashlib.sha1(f'{path.name}{stat.st_mtime_ns}{json.dumps(crop, sort_keys=True)}'.encode()).hexdigest()[:16]
    cached = PHOTO_CACHE / f'{key}.png'
    if cached.exists():
        return Image.open(cached).convert('RGB')
    img = ImageOps.exif_transpose(Image.open(path)).convert('RGB')
    square = apply_crop(img, crop or auto_crop(img))
    out = square.resize((SIZE, SIZE), Image.LANCZOS)
    out = ImageEnhance.Contrast(ImageEnhance.Color(out).enhance(1.3)).enhance(1.15)
    PHOTO_CACHE.mkdir(parents=True, exist_ok=True)
    out.save(cached)
    return out


def scan_photos():
    """Every photo in the folder, ready to show. Re-scanned every 10 minutes, so new photos appear on their own."""
    crops = load_crops()
    out = []
    for p in (PHOTOS / n for n in photo_names()):
        try:
            out.append({'name': p.name, 'image': led_photo(p, crops.get(p.name))})
        except Exception as e:  # e.g. a HEIC without a decoder: skip it, keep the rest
            log.warning('photo %s skipped: %s', p.name, e)
    return out


# ---------- Stocks ----------

STOCKS = [('^GSPC', 'S+P 500'), ('VTI', 'VTI')]  # the font has no & (the spec keeps it out)
CHART = 'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={range}&interval={interval}'


def _chart(symbol, span, interval):
    import requests
    r = requests.get(CHART.format(symbol=symbol, range=span, interval=interval), headers={'User-Agent': 'Mozilla/5.0'},
                     timeout=15)
    r.raise_for_status()
    res = r.json()['chart']['result'][0]
    meta = res['meta']
    prices = [p for p in res['indicators']['quote'][0]['close'] if p is not None]
    last, prev = meta['regularMarketPrice'], meta.get('chartPreviousClose') or meta.get('previousClose')
    return meta, {'prices': prices, 'prev': prev, 'change': (last - prev) / prev * 100 if prev else 0.0}


def fetch_stocks():
    """The S&P 500 index and VTI from Yahoo's public chart data (no key): price, change since the last close with
    today's prices, and the change over the last month with its daily closes.
    ponytail: unofficial endpoint; swap in Finnhub with a key if it breaks."""
    out = []
    for symbol, name in STOCKS:
        meta, today = _chart(symbol, '1d', '5m')
        _, month = _chart(symbol, '1mo', '1d')
        period = meta.get('currentTradingPeriod', {}).get('regular', {})
        out.append({'name': name, 'price': meta['regularMarketPrice'], **today, 'month': month,
                    'open': period.get('start', 0) <= time.time() <= period.get('end', 0)})
    return out


# ---------- Gemini text (news picks, MN history) ----------

GEMINI_TEXT_MODEL = 'gemini-flash-latest'


def gemini_json(prompt):
    """One Gemini text call that answers in JSON. Only public text (headlines, history entries) goes out."""
    import requests
    key = os.environ.get('GEMINI_API_KEY')
    if not key:
        raise RuntimeError('GEMINI_API_KEY is not set')
    body = {'contents': [{'parts': [{'text': prompt}]}], 'generationConfig': {'responseMimeType': 'application/json'}}
    for model in (GEMINI_TEXT_MODEL, 'gemini-flash-lite-latest'):  # the lite model when the main one stays busy
        r = None
        for wait in (5, 20, None):
            try:
                r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                                  headers={'x-goog-api-key': key}, timeout=60, json=body)
            except requests.RequestException:
                r = None  # a timeout counts as busy
            if (r is not None and r.status_code not in (429, 500, 503)) or wait is None:
                break
            time.sleep(wait)
        if r is not None and r.ok:
            return json.loads(r.json()['candidates'][0]['content']['parts'][0]['text'])
    raise RuntimeError(f"Gemini {r.status_code if r is not None else 'timed out'}")


PUNCTUATION = str.maketrans({'\u2018': "'", '\u2019': "'", '\u201c': "'", '\u201d': "'", '"': "'", '&': '+',
                             '\u2013': '-', '\u2014': '-', '\u2026': '...'})


def _clean(text):
    """Plain text the LED font can draw: tags and entities gone, curly quotes and dashes made plain, & as +."""
    text = html.unescape(re.sub(r'<[^>]+>', '', text or '')).translate(PUNCTUATION)
    return re.sub(r'\s+', ' ', text).strip()


# ---------- News ----------

NEWS_FEEDS = [('STAR TRIBUNE', 'local', 'https://www.startribune.com/local/index.rss2'),
              ('KARE 11', 'local', 'https://www.kare11.com/feeds/syndication/rss/news/local'),
              ('BRING ME NEWS', 'local', 'https://bringmethenews.com/.rss/full/'),
              ('NPR', 'national', 'https://feeds.npr.org/1001/rss.xml'),
              ('ESPN', 'sports', 'https://www.espn.com/espn/rss/news')]


def fetch_headlines():
    import requests
    from email.utils import parsedate_to_datetime
    items = []
    for source, kind, url in NEWS_FEEDS:
        try:
            r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=15)
            r.raise_for_status()
            root = ET.fromstring(r.content)
        except Exception as e:
            log.warning('news feed %s failed: %s', source, e)
            continue
        for it in root.iter('item'):
            title = _clean(it.findtext('title'))
            when = it.findtext('pubDate')
            try:
                ts = parsedate_to_datetime(when).timestamp() if when else time.time()
            except (TypeError, ValueError):
                ts = time.time()
            if title and time.time() - ts < 36 * 3600:
                items.append({'title': title, 'source': source, 'kind': kind, 'time': ts})
    return items


def fetch_news():
    """Headlines from local, national and sports feeds; Gemini picks the most interesting few each hour.
    Without Gemini, the newest two from each kind."""
    items = fetch_headlines()
    if not items:
        raise RuntimeError('no headlines from any feed')
    picks = []
    try:
        numbered = '\n'.join(f"{i}. [{it['kind']}] {it['title']}" for i, it in enumerate(items[:80]))
        answer = gemini_json(
            'These are current headlines for a family in Shakopee, Minnesota. Pick the 6 most interesting for a '
            'living-room display: mix local Minnesota, national and sports; skip ads, betting picks, fantasy '
            'rankings, listicles and duplicates of the same story. Answer as JSON: {"picks": [numbers]}\n\n' + numbered)
        picks = [items[i] for i in answer.get('picks', []) if isinstance(i, int) and 0 <= i < min(80, len(items))]
    except Exception as e:
        log.warning('news picks by Gemini failed, using the newest: %s', e)
    if not picks:
        for kind in ('local', 'national', 'sports'):
            picks += sorted((it for it in items if it['kind'] == kind), key=lambda it: -it['time'])[:2]
    return picks


# ---------- This day in MN history ----------

THIS_DAY = 'https://www.mnhs.org/mnopedia/thisday'


def fetch_history(today=None):
    """Today's entries from MNopedia's This Day in Minnesota History, and one Gemini shortens to fit the screen
    (or none, on a day with nothing interesting: the slide is skipped)."""
    import requests
    r = requests.get(THIS_DAY, headers={'User-Agent': 'Mozilla/5.0 (pixel-dashboard home display)'}, timeout=30)
    r.raise_for_status()
    page = r.text
    start = page.find('minnesotaHisFilterStrip')
    body = re.sub(r'<script.*?</script>|<style.*?</style>', '', page[start:], flags=re.S)
    lines = [_clean(l) for l in re.sub(r'<[^>]+>', '\n', body).split('\n')]
    lines = [l for l in lines if l]
    try:
        lines = lines[lines.index('Apply') + 1:]
    except ValueError:
        pass
    entries, year = [], None
    for l in lines:
        if l.startswith('Stay up to date'):
            break
        if re.fullmatch(r'\d{4}', l):
            year = l
            entries.append({'year': year, 'text': ''})
        elif year:
            entries[-1]['text'] = (entries[-1]['text'] + ' ' + l).strip()
    if not entries:
        return {'date': time.strftime('%Y-%m-%d'), 'pick': None}
    pick = None
    try:
        listing = '\n'.join(f"{i}. {e['year']}: {e['text']}" for i, e in enumerate(entries))
        answer = gemini_json(
            'Entries from This Day in Minnesota History. Pick the one a family would find most interesting on a '
            'small living-room display, and retell it in your own words in at most 70 characters, plain capitals-'
            'friendly text, no quotes. If none is interesting, answer {"pick": null}. Otherwise answer '
            '{"pick": number, "short": "text"}.\n\n' + listing)
        if isinstance(answer.get('pick'), int) and 0 <= answer['pick'] < len(entries) and answer.get('short'):
            pick = {'year': entries[answer['pick']]['year'], 'text': str(answer['short'])[:90]}
    except Exception as e:
        log.warning('MN history pick by Gemini failed: %s', e)
        first = min(entries, key=lambda e: len(e['text']))
        sentence = re.split(r'(?<=\.)\s', first['text'])[0]
        pick = {'year': first['year'], 'text': sentence if len(sentence) <= 90 else sentence[:90].rsplit(' ', 1)[0] + '...'}
    return {'date': time.strftime('%Y-%m-%d'), 'pick': pick}


# ---------- Daily scene (off by default) ----------

SCENES = ROOT / 'data' / 'daily_scene'
SCENE_PROMPT = """Make one 64x64 pixel scene following the rules above, except
the background can be a full scene. Today in Minnesota:
{weather}. Main event: {event}. Show at most two characters and
one or two props: {characters}. Bold
silhouettes. Keep the top 9 rows dark for text. No falling snow
or rain; that's animated separately. Do not draw any text, letters
or numbers. Use a dark background (dusk or night tones) so the
characters glow on the LEDs; never a white or pale sky."""


def scene_inputs(feeds, now):
    """(weather, event, characters) for today's scene: the weather, and the first game today of a followed
    team; characters come from team nicknames (a wolf for the Timberwolves), never logos or real mascots."""
    from .games import TEAMS
    w = feeds['weather'].data or {}
    weather = w.get('cond', 'clear').replace('_', ' ').replace(' night', '') + (' and cold' if (w.get('temp') or 50) < 32 else '')
    for t in TEAMS:
        info = feeds[f'info_{t.key}'].data or {}
        for u in info.get('upcoming', [])[:1]:
            when = datetime.fromisoformat(u['date'].replace('Z', '+00:00')).astimezone(now.tzinfo)
            if when.date() == now.date():
                event = f"Minnesota {t.name} {'vs' if u['home'] else 'at'} {u['opp']} ({t.league.split('/')[-1].upper()}) tonight"
                chars = (f'two characters drawn from what the team nicknames mean, not athletes: one for the Minnesota '
                         f'{t.name} and one for the {u["opp"]} team in the {t.league.split("/")[-1].upper()} (for example '
                         f'a wolf for the Timberwolves, a wizard for the Magic). No logos, real mascots, uniforms or jerseys')
                return weather, event, chars
    return weather, 'a quiet day at home in Minnesota', 'a person and a dog enjoying the weather'


def make_scene(feeds, now):
    """Draw today's scene with Gemini through the asset factory's request; shrink it to 60x60 LED art."""
    from . import factory
    weather, event, chars = scene_inputs(feeds, now)
    prompt = factory.MASTER_PROMPT + '\n\n' + SCENE_PROMPT.format(weather=weather, event=event, characters=chars)
    refs, _ = factory.references(factory.ASSET_LIST[0])
    raw = factory.gemini_image(factory.pick_model(), prompt, refs, 60, 60).convert('RGB')
    art = raw.resize((SIZE, SIZE), Image.BOX)
    art = art.quantize(colors=24, method=Image.Quantize.MEDIANCUT).convert('RGB')
    px = art.load()
    for y in range(SIZE):
        for x in range(SIZE):
            if max(px[x, y]) < 40 or y < 9:
                px[x, y] = (0, 0, 0)  # near-black is an LED off; the top rows stay dark for the text
    SCENES.mkdir(parents=True, exist_ok=True)
    art.save(SCENES / f'{now.date()}.png')
    return {'date': str(now.date()), 'event': event}


def scene_feed(feeds, settings):
    """Once each morning between 6 and 8 AM, only when the daily scene is switched on (it's off by default)."""
    from .feeds import CENTRAL

    def fetch():
        now = datetime.now(CENTRAL)
        path = SCENES / f'{now.date()}.png'
        if path.exists():
            return {'date': str(now.date()), 'image': Image.open(path).convert('RGB')}
        if settings['daily_scene'] and 6 <= now.hour < 8:
            make_scene(feeds, now)
            return {'date': str(now.date()), 'image': Image.open(path).convert('RGB')}
        return None
    return Feed('Daily scene (Gemini)', fetch, 900, stale_after=6 * 3600)


def feeds(all_feeds, settings):
    return {'photos': Feed('Photos', scan_photos, 600, stale_after=7200),
            'stocks': Feed('Stocks (Yahoo)', fetch_stocks, lambda d: 300 if d and any(s['open'] for s in d) else 1800,
                           stale_after=7200),
            'news': Feed('News', fetch_news, 3600, stale_after=4 * 3600),
            'history': Feed('MN history (MNopedia)', fetch_history,
                            lambda d: 3600 if not d or d['date'] != time.strftime('%Y-%m-%d') else 3 * 3600,
                            stale_after=26 * 3600),
            'scene': scene_feed(all_feeds, settings)}


# ---------- Test mode ----------

def _wave(base, n=78, amp=0.6):
    import math
    return [base * (1 + amp / 100 * math.sin(i / 9) + i * 0.0001) for i in range(n)]


SAMPLE_STOCKS = [{'name': 'S+P 500', 'price': 7728.06, 'change': 0.67, 'prices': _wave(7700), 'prev': 7676.77, 'open': True,
                  'month': {'prices': _wave(7500, n=22, amp=3), 'prev': 7480.10, 'change': 3.31}},
                 {'name': 'VTI', 'price': 376.20, 'change': -0.42, 'prices': _wave(378, amp=-0.5), 'prev': 377.79, 'open': True,
                  'month': {'prices': _wave(380, n=22, amp=-1), 'prev': 381.40, 'change': -1.36}}]
SAMPLE_NEWS = [{'title': "Children's Theatre is turning its 4th floor into a free ice skating rink",
                'source': 'BRING ME NEWS', 'kind': 'local', 'time': time.time() - 1800},
               {'title': 'Seahawks acquire eight-time Pro Bowl guard Nelson in trade with Colts', 'source': 'ESPN',
                'kind': 'sports', 'time': time.time() - 7200}]
SAMPLE_HISTORY = {'date': None, 'pick': {'year': '1991', 'text': 'Jack Morris throws a 10-inning shutout and the Twins win the World Series'}}


def sample_photos():
    """A made-up picture (not one of the family's photos) for test mode and the self-check."""
    img = Image.new('RGB', (SIZE, SIZE))
    for y in range(SIZE):
        for x in range(SIZE):
            img.putpixel((x, y), (40 + x * 3, 90 + y * 2, 200 - x * 2))
    return [{'name': 'sample', 'image': img}]
