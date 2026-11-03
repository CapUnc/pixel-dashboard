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


def _fit_canvas(img, size):
    img = img.convert('RGBA')
    img = img.crop(img.getbbox())
    scale = size / max(img.size)
    return img, (max(1, round(img.width * scale)), max(1, round(img.height * scale)))


def _lift(c):
    m = max(c)
    if m < 45:
        return None  # black outlines are LEDs off
    return tuple(min(255, round(v * 140 / m)) for v in c) if m < 140 else c  # dark navy or purple: lift it


def outline_color(src):
    """The color of the logo's outermost stroke (the Vikings' white edge), or None when its edge isn't one color."""
    im = src.copy()
    im.thumbnail((300, 300))
    px, (w, h) = im.load(), im.size
    buckets = {}
    for y in range(h):
        for x in range(w):
            if px[x, y][3] >= 200 and any(not (0 <= x + dx < w and 0 <= y + dy < h) or px[x + dx, y + dy][3] < 50
                                          for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                buckets.setdefault(tuple(v // 32 for v in px[x, y][:3]), []).append(px[x, y][:3])
    if not buckets:
        return None
    top = max(buckets.values(), key=len)
    if len(top) < 0.9 * sum(map(len, buckets.values())):
        return None  # two-color edges (Twins red and white) stay as they are
    return _lift(tuple(sum(ch) // len(top) for ch in zip(*top)))


def shrink(img, size, method='smooth8', colors=None):
    """Logo -> size x size LED art, by one of several methods (compared on Oct 27 mockups, in git history before 15e5d59):
    smooth8: smooth resize, 8 colors. smooth16: smooth resize, 16 colors (keeps whites apart from golds).
    average: smooth resize, every pixel its true averaged color. majority: each LED takes the most common
    color under it in the full-size logo (crisp edges, real colors, nothing blended)."""
    src, (tw, th) = _fit_canvas(img, size)
    out = Image.new('RGB', (size, size))
    ox, oy = (size - tw) // 2, (size - th) // 2
    if method == 'silhouette':
        # The logo's outline filled with one team color, its edge LEDs in the other: colors=(fill, border).
        shape = shrink(img, size, 'average')
        lit = lambda x, y: 0 <= x < size and 0 <= y < size and shape.getpixel((x, y)) != (0, 0, 0)
        for y in range(size):
            for x in range(size):
                if lit(x, y):
                    edge = not all(lit(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                    out.putpixel((x, y), colors[1] if edge else colors[0])
        return out
    if method == 'majority':
        # The shape comes from the smooth version, so every LED it lights stays lit (no holes where the
        # logo's black outlines win the vote); the color is the most common non-black color under the LED.
        shape = shrink(img, size, 'average')
        sx, sy = src.width / tw, src.height / th
        for ty in range(th):
            for tx in range(tw):
                fallback = shape.getpixel((ox + tx, oy + ty))
                if fallback == (0, 0, 0):
                    continue
                block = src.crop((int(tx * sx), int(ty * sy), max(int(tx * sx) + 1, int((tx + 1) * sx)),
                                  max(int(ty * sy) + 1, int((ty + 1) * sy))))
                buckets = {}
                for p in block.getdata():  # group near-identical colors (anti-aliasing) before voting
                    if p[3] >= 110 and _lift(p[:3]):
                        buckets.setdefault(tuple(v // 24 for v in p[:3]), []).append(p[:3])
                if buckets:
                    winner = max(buckets.values(), key=len)
                    fallback = _lift(tuple(sum(ch) // len(winner) for ch in zip(*winner)))
                out.putpixel((ox + tx, oy + ty), fallback)
        return out
    small = src.resize((tw, th), Image.LANCZOS)
    alpha = small.split()[3].point(lambda a: 255 if a >= 110 else 0)
    rgb = Image.new('RGB', (tw, th))
    rgb.paste(small.convert('RGB'), mask=alpha)
    if method in ('smooth8', 'smooth16'):
        rgb = rgb.quantize(colors=8 if method == 'smooth8' else 16, method=Image.Quantize.MEDIANCUT).convert('RGB')
    for y in range(th):
        for x in range(tw):
            if alpha.getpixel((x, y)):
                c = _lift(rgb.getpixel((x, y)))
                if c:
                    out.putpixel((ox + x, oy + y), c)
    ring = outline_color(src) if method == 'average' else None
    if ring:
        # A thin outer stroke blends with the black line inside it into dim grays that look like gaps:
        # draw the shape's outer ring of LEDs solid in the stroke's color instead.
        inside = lambda x, y: 0 <= x < tw and 0 <= y < th and alpha.getpixel((x, y))
        for y in range(th):
            for x in range(tw):
                if inside(x, y) and not all(inside(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    out.putpixel((ox + x, oy + y), ring)
    return out


METHOD = 'average'  # Matt picked C (Oct 27 mockups): smooth, true colors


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
            shrink(Image.open(raw), size, METHOD).save(tmp, 'PNG')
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
