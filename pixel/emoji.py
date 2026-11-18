"""Emoji for messages and countdowns (to do 67): Apple's emoji font, shrunk to LED size. The board has no emoji of
its own, so each is drawn big from the font and shrunk; its faded edge becomes LEDs off.

The font is only on a Mac. Elsewhere (Docker on the NAS) picture() returns None and messages show without one,
until an open emoji set (Twemoji or Noto) is bundled in assets/."""
import unicodedata
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

APPLE = Path('/System/Library/Fonts/Apple Color Emoji.ttc')
OLD = {'heart': '❤️', 'cake': '🎂', 'star': '⭐', 'cart': '🛒'}  # the hand-drawn pictures messages had before
JOINERS = '‍️⃣'  # zero-width joiner, "draw as emoji", keycap


def _part(c):
    """A character that belongs to an emoji: a symbol, a joiner, a skin tone or a flag letter."""
    o = ord(c)
    return unicodedata.category(c) == 'So' or c in JOINERS or 0x1F3FB <= o <= 0x1F3FF or 0x1F1E6 <= o <= 0x1F1FF \
        or 0xE0020 <= o <= 0xE007F


def _joins(prev, c):
    """c carries on the emoji before it (a joined family, a skin tone, the second letter of a flag)."""
    o = ord(c)
    return prev.endswith('‍') or c in JOINERS or 0x1F3FB <= o <= 0x1F3FF or 0xE0020 <= o <= 0xE007F or \
        (0x1F1E6 <= o <= 0x1F1FF and len(prev) == 1 and 0x1F1E6 <= ord(prev) <= 0x1F1FF)


def split(text):
    """(the text with its emoji taken out, the first emoji in it or '')."""
    words, found, cur = [], [], ''
    for c in text:
        if _part(c):
            if cur and _joins(cur, c):
                cur += c
            else:
                if cur:
                    found.append(cur)
                cur = c
            words.append(' ')
        else:
            if cur:
                found.append(cur)
                cur = ''
            words.append(c)
    if cur:
        found.append(cur)
    return ' '.join(''.join(words).split()), (found[0] if found else '')


def valid(pic):
    """A picture the console may send: nothing, or one emoji."""
    return pic == '' or (len(pic) <= 16 and all(_part(c) for c in pic) and split(pic)[1] == pic)


@lru_cache(maxsize=1)
def _font():
    return ImageFont.truetype(str(APPLE), 160) if APPLE.exists() else None  # 160 is one of its drawn sizes


@lru_cache(maxsize=256)
def picture(pic, size):
    """The emoji at most size x size, cropped to its lit pixels, or None when it can't be drawn."""
    font = _font()
    if not pic or not font or size < 6:
        return None
    # ponytail: Pillow here has no text shaping (raqm), so a joined emoji (skin tone, family) draws its parts side
    # by side; only the first part is drawn (the plain thumb, the man) and flags don't draw at all. Install
    # libraqm and drop this line if that matters.
    pic = pic[0] + ('️' if pic[1:2] == '️' else '')
    big = Image.new('RGBA', (220, 200))
    ImageDraw.Draw(big).text((0, 0), pic, font=font, embedded_color=True)
    box = big.getbbox()
    if not box:
        return None
    big = big.crop(box)
    k = size / max(big.size)
    small = big.resize((max(1, round(big.width * k)), max(1, round(big.height * k))), Image.LANCZOS)
    out = Image.new('RGB', small.size)
    out.paste(small.convert('RGB'), (0, 0), small.getchannel('A').point(lambda v: 255 if v > 110 else 0))
    box = out.getbbox()
    return out.crop(box) if box else None


def centre_x(pic, width):
    """Where to put the picture across so the middle of its colour sits in the middle, not its box (Matt's pick,
    2026-11-18): a pizza slice's tip points left, so box-centred it looks 2 pixels too far right."""
    px, tot, xs = pic.load(), 0, 0
    for y in range(pic.height):
        for x in range(pic.width):
            v = sum(px[x, y])
            tot += v
            xs += v * x
    weight = xs / tot if tot else (pic.width - 1) / 2
    return max(0, min(width - pic.width, round((width - 1) / 2 - weight)))
