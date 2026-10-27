"""Team logos from ESPN, shrunk to LED size. Downloads happen in the background; until a logo is ready
(or if it can't be fetched) slides fall back to the team's letters. Hand-cleaned versions in
assets/logos/<league>-<abbr>-<size>.png win over the automatic ones."""
import logging
import threading
from pathlib import Path

import requests
from PIL import Image

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'data' / 'logos'
HAND = ROOT / 'assets' / 'logos'
_ready, _pending = {}, set()
_lock = threading.Lock()


def dark_url(url):
    """ESPN's version made for dark backgrounds, when the URL follows their usual pattern."""
    return url.replace('/500/', '/500-dark/') if url and '/500/' in url else url


def shrink(img, size, colors=8):
    """Logo -> size x size LED art: crop to the mark, fit, hard alpha edge, few colors, no near-black."""
    img = img.convert('RGBA')
    img = img.crop(img.getbbox())
    img.thumbnail((size, size), Image.LANCZOS)
    canvas = Image.new('RGBA', (size, size))
    canvas.paste(img, ((size - img.width) // 2, (size - img.height) // 2))
    alpha = canvas.split()[3].point(lambda a: 255 if a >= 110 else 0)
    rgb = Image.new('RGB', (size, size))
    rgb.paste(canvas.convert('RGB'), mask=alpha)
    q = rgb.quantize(colors=colors, method=Image.Quantize.MEDIANCUT).convert('RGB')
    out = Image.new('RGB', (size, size))
    for y in range(size):
        for x in range(size):
            if not alpha.getpixel((x, y)):
                continue
            c = q.getpixel((x, y))
            m = max(c)
            if m < 45:
                continue  # black outlines are LEDs off
            if m < 140:  # dark navy or purple: lift it so it shows
                c = tuple(min(255, round(v * 140 / m)) for v in c)
            out.putpixel((x, y), c)
    return out


def _fetch(key, url, size, path):
    try:
        raw = CACHE / 'raw' / f'{key}.png'
        if not raw.exists():
            for u in dict.fromkeys([dark_url(url), url]):  # dark version first, regular as a fallback
                r = requests.get(u, timeout=20)
                if r.ok and r.headers.get('content-type', '').startswith('image'):
                    raw.parent.mkdir(parents=True, exist_ok=True)
                    raw.write_bytes(r.content)
                    break
        if raw.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix('.tmp')
            shrink(Image.open(raw), size).save(tmp, 'PNG')
            tmp.replace(path)  # atomic: readers never see half a file
    except Exception as e:
        log.warning('logo %s failed: %s', key, e)
    finally:
        with _lock:
            _pending.discard((key, size))
            if not path.exists():
                _ready[key, size] = None  # no logo to be had: use letters, don't retry until restart


def logo(team, league, size):
    """The team's logo at size x size, or None while it's still downloading or when there isn't one."""
    if not team.get('logo'):
        return None
    key = f"{league}-{team['abbr'].lower()}"
    if (key, size) in _ready:
        return _ready[key, size]
    for path in (HAND / f'{key}-{size}.png', CACHE / str(size) / f'{key}.png'):
        if path.exists():
            try:
                _ready[key, size] = Image.open(path).convert('RGB')
                return _ready[key, size]
            except OSError:
                return None  # still being written by another process; try again next frame
    with _lock:
        if (key, size) not in _pending:
            _pending.add((key, size))
            threading.Thread(target=_fetch, args=(key, team['logo'], size, CACHE / str(size) / f'{key}.png'),
                             daemon=True).start()
    return None
