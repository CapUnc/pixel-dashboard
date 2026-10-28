"""Weather icons, 16x16, hand-drawn from a few parts (sun, clouds, moon, drops, flakes, bolt, thermometer) so they
match each other and the players. Black is LED-off, so it's the background."""
from functools import lru_cache

from PIL import Image, ImageDraw

PAL = {'Y': (255, 210, 50), 'y': (225, 160, 25), 'o': (255, 140, 30), 'W': (250, 250, 250), 'w': (195, 200, 212),
       'g': (130, 136, 152), 'd': (80, 86, 102), 'B': (70, 150, 255), 'b': (150, 205, 255), 'M': (235, 232, 200),
       'm': (180, 176, 140), 'R': (235, 55, 45), 'I': (150, 230, 255)}

CLOUD = [  # white, grey underside
    '.....WWW.....',
    '...WWWWWWW...',
    '..WWWWWWWWWw.',
    '.WWWWWWWWWWWw',
    'WWWWWWWWWWWWw',
    'wWWWWWWWWWWww',
    '.wwwwwwwwwww.',
]
DARK = [r.replace('W', 'g').replace('w', 'd') for r in CLOUD]  # a storm cloud
SMALL_CLOUD = [
    '...WWW...',
    '.WWWWWWw.',
    'WWWWWWWWw',
    'wwwwwwwww',
]
MOON = [
    '..MMM..',
    '.MMm...',
    'MMm....',
    'MMm....',
    'MMm....',
    'MMMm...',
    '.MMMM..',
    '..MMMMM',
]
FLAKE = ['.W.', 'WIW', '.W.']
BOLT = ['..YYY', '.YYY.', 'YYYYY', '..YY.', '.YY..', '.Y...']


def _put(d, x, y, rows):
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch != '.':
                d.point((x + c, y + r), PAL[ch])


def _sun(d, cx, cy, r, rays=True):
    if rays:
        for dx, dy in ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)):
            k = r + 2 if dx and dy else r + 3
            d.point((cx + dx * k, cy + dy * k), PAL['o'])
            d.point((cx + dx * (k - 1) if not (dx and dy) else cx + dx * (k - 1), cy + dy * (k - 1)), PAL['o'])
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=PAL['Y'])
    d.arc([cx - r, cy - r, cx + r, cy + r], 20, 160, fill=PAL['y'])  # shade on the lower edge


def _drops(d, xs, y0, length=2, color='B'):
    for i, x in enumerate(xs):
        y = y0 + (i % 2) * 2
        d.line([(x, y), (x - 1, y + length)], fill=PAL[color])


def _thermometer(d, x, level, color):
    d.rectangle([x, 1, x + 2, 11], fill=PAL['W'])
    d.rectangle([x + 1, 2 + (9 - level), x + 1, 11], fill=PAL[color])
    d.ellipse([x - 1, 10, x + 3, 14], fill=PAL[color])


def _draw(name, d):
    if name == 'sunny':
        _sun(d, 7, 7, 4)
    elif name == 'mostly_sunny':
        _sun(d, 7, 6, 4)
        _put(d, 7, 11, SMALL_CLOUD)
    elif name == 'partly_cloudy':
        _sun(d, 5, 5, 3)
        _put(d, 3, 7, CLOUD)
    elif name == 'cloudy':
        _put(d, 4, 2, DARK)
        _put(d, 1, 7, CLOUD)
    elif name == 'fog':
        _put(d, 2, 1, CLOUD)
        for y, x0, x1 in ((10, 1, 13), (12, 3, 15), (14, 0, 11)):
            d.line([(x0, y), (x1, y)], fill=PAL['w'])
    elif name == 'windy':
        for y, x1, curl in ((4, 11, True), (8, 14, True), (12, 9, False)):
            d.line([(0, y), (x1, y)], fill=PAL['W'])
            if curl:
                d.point((x1 + 1, y - 1), PAL['W'])
                d.point((x1 + 1, y - 2), PAL['W'])
                d.point((x1, y - 3), PAL['W'])
                d.point((x1 - 1, y - 2), PAL['w'])
    elif name == 'clear_night':
        _put(d, 4, 3, MOON)
        for x, y in ((12, 3), (13, 9), (2, 13)):
            d.point((x, y), PAL['W'])
            d.point((x - 1, y), PAL['w'])
            d.point((x + 1, y), PAL['w'])
            d.point((x, y - 1), PAL['w'])
            d.point((x, y + 1), PAL['w'])
    elif name == 'partly_cloudy_night':
        _put(d, 2, 1, MOON)
        d.point((13, 2), PAL['W'])
        _put(d, 3, 8, CLOUD)
    elif name == 'light_rain':
        _put(d, 1, 1, CLOUD)
        _drops(d, (4, 8, 12), 10, 3, 'b')
    elif name == 'heavy_rain':
        _put(d, 1, 1, DARK)
        _drops(d, (3, 6, 9, 12, 15), 9, 4)
        _drops(d, (4, 10), 13, 2)
    elif name == 'thunderstorm':
        _put(d, 1, 1, DARK)
        _put(d, 5, 9, BOLT)
        _drops(d, (3, 13), 10, 2)
    elif name == 'light_snow':
        _put(d, 1, 1, CLOUD)
        _put(d, 3, 10, FLAKE)
        _put(d, 11, 11, FLAKE)
        d.point((8, 13), PAL['W'])
    elif name == 'heavy_snow':
        _put(d, 1, 0, DARK)
        for x, y in ((2, 8), (7, 9), (12, 8), (4, 12), (10, 13)):
            _put(d, x, y, FLAKE)
    elif name == 'sleet':
        _put(d, 1, 1, CLOUD)
        _drops(d, (4, 12), 10, 3)
        _put(d, 7, 11, FLAKE)
    elif name == 'very_hot':
        _sun(d, 11, 4, 3, rays=False)
        _thermometer(d, 4, 9, 'R')
        for y in (10, 13):  # heat shimmer
            d.line([(9, y), (10, y - 1), (11, y), (12, y - 1), (13, y)], fill=PAL['o'])
    elif name == 'very_cold':
        _thermometer(d, 4, 2, 'B')
        _put(d, 10, 4, ['.I.I.', 'IIWII', '.WWW.', 'IIWII', '.I.I.'])


NAMES = ['sunny', 'mostly_sunny', 'partly_cloudy', 'cloudy', 'fog', 'windy', 'clear_night', 'partly_cloudy_night',
         'light_rain', 'heavy_rain', 'thunderstorm', 'light_snow', 'heavy_snow', 'sleet', 'very_hot', 'very_cold']


@lru_cache(maxsize=None)
def weather(name):
    """The 16x16 icon for a weather condition, or None for one we don't know."""
    if name not in NAMES:
        return None
    img = Image.new('RGB', (16, 16))
    _draw(name, ImageDraw.Draw(img))
    return img
