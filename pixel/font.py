"""3x5 variable-width pixel font. Caps only; scale by whole numbers (2x-4x use proper large fonts)."""
from functools import lru_cache
from pathlib import Path

_GLYPHS = {
    'A': '.#. #.# ### #.# #.#', 'B': '##. #.# ##. #.# ##.', 'C': '.## #.. #.. #.. .##',
    'D': '##. #.# #.# #.# ##.', 'E': '### #.. ##. #.. ###', 'F': '### #.. ##. #.. #..',
    'G': '.## #.. #.# #.# .##', 'H': '#.# #.# ### #.# #.#', 'I': '### .#. .#. .#. ###',
    'J': '..# ..# ..# #.# .#.', 'K': '#.# #.# ##. #.# #.#', 'L': '#.. #.. #.. #.. ###',
    'M': '#...# ##.## #.#.# #...# #...#', 'N': '#..# ##.# #.## #..# #..#',
    'O': '.##. #..# #..# #..# .##.', 'P': '##. #.# ##. #.. #..',
    'Q': '.##. #..# #..# #.#. .#.#', 'R': '##. #.# ##. #.# #.#', 'S': '.## #.. .#. ..# ##.',
    'T': '### .#. .#. .#. .#.', 'U': '#.# #.# #.# #.# ###', 'V': '#.# #.# #.# #.# .#.',
    'W': '#...# #...# #.#.# ##.## #...#', 'X': '#.# #.# .#. #.# #.#', 'Y': '#.# #.# .#. .#. .#.',
    'Z': '### ..# .#. #.. ###',
    '0': '### #.# #.# #.# ###', '1': '.#. ##. .#. .#. ###', '2': '##. ..# .#. #.. ###',
    '3': '##. ..# .#. ..# ##.', '4': '#.# #.# ### ..# ..#', '5': '### #.. ##. ..# ##.',
    '6': '.## #.. ### #.# ###', '7': '### ..# .#. .#. .#.', '8': '### #.# ### #.# ###',
    '9': '### #.# ### ..# ##.',
    '.': '. . . . #', ':': '. # . # .', ',': '. . . # #', "'": '# # . . .', '!': '# # # . #',
    '-': '.. .. ## .. ..', '+': '... .#. ### .#. ...', '/': '..# ..# .#. #.. #..',
    '?': '##. ..# .#. ... .#.', '%': '#.# ..# .#. #.. #.#', '(': '.# #. #. #. .#',
    ')': '#. .# .# .# #.', '$': '.## #.. .#. ..# ##.', ';': '. # . # #', '°': '## ## .. .. ..', ' ': '.. .. .. .. ..',
    '|': '# # # # #',
    '#': '.#.#. ##### .#.#. ##### .#.#.', '@': '.##. #..# #.## #... .###',
}
GLYPHS = {c: g.split() for c, g in _GLYPHS.items()}
HEIGHT = 5

# Large numbers are hand-drawn at full resolution instead of blowing up the 3x5 font,
# so bigger text gets rounder, cleaner digits. Keyed by height (2x, 3x, 4x). "row*n" repeats a row.
_BIG = {
    10: {
        '0': '.####. ###### ##..##*6 ###### .####.',
        '1': '.##. ###. .##.*6 ####*2',
        '2': '.####. ###### ##..## ...### ..###. .###.. ###... ##.... ######*2',
        '3': '.####. ###### ##..## ....## ..###. ..#### ....## ##..## ###### .####.',
        '4': '##..##*5 ######*2 ....##*3',
        '5': '######*2 ##.... #####. ###### ....##*2 ##..## ###### .####.',
        '6': '.####. ###### ##.... #####. ###### ##..##*3 ###### .####.',
        '7': '######*2 ....## ...### ..###. .###.. .##...*4',
        '8': '.####. ###### ##..##*2 .####. ###### ##..##*2 ###### .####.',
        '9': '.####. ###### ##..##*3 ###### .##### ....## ###### .####.',
        ':': '..*2 ##*2 ..*2 ##*2 ..*2', '-': '...*4 ###*2 ...*4', ' ': '...*10', '.': '..*8 ##*2',
    },
    15: {
        '0': '..####.. .######. ###..### ##....##*9 ###..### .######. ..####..',
        '1': '..##.. .###.. ####.. #.##.. ..##..*9 ######*2',
        '2': '..####.. .######. ###..### ##....## ......## .....### ....###. ...###.. ..###... .###.... '
             '###..... ##......*2 ########*2',
        '3': '..####.. .######. ###..### ##....## ......## .....### ...####.*2 .....### ......##*2 '
             '##....## ###..### .######. ..####..',
        '4': '##....##*7 ########*2 ......##*6',
        '5': '########*2 ##......*3 ######.. #######. .....### ......##*3 ##....## ###..### .######. ..####..',
        '6': '..####.. .######. ###...## ##......*2 ######.. #######. ###..### ##....##*4 ###..### .######. ..####..',
        '7': '########*2 ......## .....### .....##. ....###. ....##.. ...###.. ...##... ..###... ..##....*5',
        '8': '..####.. .######. ###..### ##....##*2 ###..### .######.*2 ###..### ##....##*3 ###..### .######. ..####..',
        '9': '..####.. .######. ###..### ##....##*4 ###..### .####### ..###### ......##*2 ##...### .######. ..####..',
        ':': '..*4 ##*2 ..*3 ##*2 ..*4', '-': '.....*6 #####*2 .....*7', ' ': '....*15',
    },
    20: {
        '0': '..#######.. .#########. ####...#### ###.....###*14 ####...#### .#########. ..#######..',
        '1': '....###.... ...####.... ..#####.... .##.###.... ....###....*14 ..#######..*2',
        '2': '..#######.. .#########. ####...#### ###.....### ........###*2 .......#### ......####. .....####.. '
             '....####... ...####.... ..####..... .####...... ####....... ###........*4 ###########*2',
        '3': '..#######.. .#########. ####...#### ###.....### ........###*3 .......#### ...#######. ...######.. '
             '...#######. .......#### ........###*4 ###.....### ####...#### .#########. ..#######..',
        '4': '###.....###*10 ###########*2 ........###*8',
        '5': '###########*2 ###........*5 #########.. ##########. .......#### ........###*6 ###.....### '
             '####...#### .#########. ..#######..',
        '6': '..#######.. .#########. ####....### ###........*4 #########.. ##########. ####...#### ###.....###*7 '
             '####...#### .#########. ..#######..',
        '7': '###########*2 ........###*2 .......#### .......###. ......####. ......###.. .....####.. .....###... '
             '....####... ....###.... ...####.... ...###.....*7',
        '8': '..#######.. .#########. ####...#### ###.....###*4 ####...#### .#########.*2 ####...#### ###.....###*6 '
             '####...#### .#########. ..#######..',
        '9': '..#######.. .#########. ####...#### ###.....###*7 ####...#### .########## ..######### ........###*4 '
             '###....#### .#########. ..#######..',
        ':': '...*5 ###*3 ...*4 ###*3 ...*5', '-': '......*8 ######*3 ......*9', ' ': '....*20',
    },
}
BIG = {h: {c: [r for tok in g.split() for r in [tok.split('*')[0]] * int((tok.split('*') + ['1'])[1])]
           for c, g in font.items()} for h, font in _BIG.items()}
BIG_GAP = {10: 1, 15: 2, 20: 2}  # pixels between large characters


def _glyph(c):
    return GLYPHS.get(c.upper(), GLYPHS[' '])  # unknown characters draw as a space


# Large letters come from the Jersey pixel fonts (Soft Type Project, SIL Open Font License: assets/fonts/OFL.txt),
# each drawn at the size where its capitals are exactly 10, 15 or 20 pixels tall, instead of blowing up the 3x5 font.
FONTS = Path(__file__).resolve().parent.parent / 'assets' / 'fonts'
JERSEY = {10: ('Jersey10-Regular.ttf', 19), 15: ('Jersey15-Regular.ttf', 27), 20: ('Jersey20-Regular.ttf', 34)}


@lru_cache(maxsize=None)
def _jersey(height, c):
    """One capital (or digit, or mark) as rows of '#'/'.', cap height `height`, cropped to its ink."""
    from PIL import Image, ImageDraw, ImageFont
    name, size = JERSEY[height]
    font = ImageFont.truetype(str(FONTS / name), size)
    if c == ' ':
        return ['.' * (height // 4)] * height
    img = Image.new('1', (size * 2, size * 2), 0)
    d = ImageDraw.Draw(img)
    d.fontmode = '1'
    top = d.textbbox((0, 0), 'H', font=font)[1]  # the capitals' top row
    d.text((size // 2, 0), c.upper(), fill=1, font=font)
    box = img.getbbox()
    if not box:
        return ['.' * (height // 4)] * height
    return [''.join('#' if img.getpixel((x, y)) else '.' for x in range(box[0], box[2]))
            for y in range(top, top + height)]


def _big(text, scale):
    """The large font for this size: hand-drawn digits if they cover the text, else the Jersey letters."""
    h = HEIGHT * scale
    if scale > 1 and h in BIG and all(c in BIG[h] for c in text):
        return BIG[h]
    if scale > 1 and h in JERSEY and (FONTS / JERSEY[h][0]).exists():
        return {c: _jersey(h, c) for c in set(text)}
    return None


def text_width(text, scale=1):
    if not text:
        return 0
    font = _big(text, scale)
    if font:
        return sum(len(font[c][0]) for c in text) + BIG_GAP[HEIGHT * scale] * (len(text) - 1)
    return (sum(len(_glyph(c)[0]) for c in text) + len(text) - 1) * scale


def _blit(img, x, y, rows, scale, color):
    w, h = img.size
    for ry, row in enumerate(rows):
        for rx, bit in enumerate(row):
            if bit == '#':
                for dy in range(scale):
                    for dx in range(scale):
                        px, py = x + rx * scale + dx, y + ry * scale + dy
                        if 0 <= px < w and 0 <= py < h:
                            img.putpixel((px, py), color)


def draw_text(img, xy, text, color, scale=1):
    """Draw onto a PIL image; returns the width drawn. Pixels off the edge are clipped."""
    x, y = xy
    font = _big(text, scale)
    for c in text:
        if font:
            _blit(img, x, y, font[c], 1, color)
            x += len(font[c][0]) + BIG_GAP[HEIGHT * scale]
        else:
            rows = _glyph(c)
            _blit(img, x, y, rows, scale, color)
            x += (len(rows[0]) + 1) * scale
    return text_width(text, scale)


def draw_centered(img, y, text, color, scale=1):
    draw_text(img, ((img.size[0] - text_width(text, scale)) // 2, y), text, color, scale)


def draw_right(img, right_x, y, text, color, scale=1):
    draw_text(img, (right_x - text_width(text, scale) + 1, y), text, color, scale)


def fit_scale(text, max_width, max_scale=7):
    return max((s for s in range(1, max_scale + 1) if text_width(text, s) <= max_width), default=1)


def fit_name(name, width, scales=(2, 1), lines=2):
    """A player's name as [(text, scale)] lines that fit `width`, never scrolled (to do 28). In order: the full name
    big, the last name big, the full name small, the last name small, a hyphenated last name on two lines, and last
    the last name cut to fit. Only `scales` are tried; lines=1 skips the two-line split."""
    import re
    last = re.sub(r'^([A-Z]\.)+', '', name).strip() or name  # 'N.TRIANTIS' -> 'TRIANTIS'; 'EXTRA POINT' stays
    for s in scales:
        for text in (name, last):
            if text_width(text, s) <= width:
                return [(text, s)]
    s = min(scales)
    if lines > 1 and '-' in last:
        a, b = last.split('-', 1)
        if text_width(a + '-', s) <= width and text_width(b, s) <= width:
            return [(a + '-', s), (b, s)]
    while last and text_width(last, s) > width:
        last = last[:-1]
    return [(last, s)]
