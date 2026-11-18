"""The Viking eats the cheese (to do 54): a 36-frame loop for Vikings-Packers days, drawn on the 60 x 60 slide canvas.
Beats: the wheel comes up and his mouth opens (0-5), chomp (6), chewing (7-13), back for more (14-16), a bigger
chomp (17), then a grin while the wheel drops away, with SKOL held for 1.4 s (20-33) and two frames without it, so the last
frame leads back into frame 0."""
import math
from functools import lru_cache

from PIL import Image, ImageDraw

from .font import draw_centered

N, MS = 36, 100
BG, INK = (30, 10, 56), (12, 4, 24)
PURPLE, PURPLE_D = (96, 44, 168), (62, 26, 112)
GOLD, GOLD_D = (255, 198, 47), (196, 136, 16)
HAIR, HAIR_D = (255, 214, 70), (206, 150, 24)
SKIN, SKIN_D = (240, 185, 140), (200, 140, 100)
WHITE, BONE = (250, 250, 250), (196, 196, 206)
CHEESE, CHEESE_D, HOLE = (255, 176, 20), (214, 126, 8), (176, 98, 4)
FLAG = (40, 170, 80)
MOUTH = (22, 40)  # the middle of his mouth: the wheel's edge comes here to be bitten
REST = (47, 40)  # the wheel's centre, held out to the side
R = 14


def _at(pairs, k):
    """The value at frame k from (frame, value) pairs, straight lines between them."""
    for (a, va), (b, vb) in zip(pairs, pairs[1:]):
        if a <= k <= b:
            return va + (vb - va) * (k - a) / (b - a)
    return pairs[-1][1]


def _wheel(img, cx, cy, bites):
    """The cheese, its flag and the fist holding it; bites are (radius, dy) circles out of its left edge."""
    lay = Image.new('RGBA', img.size)
    d = ImageDraw.Draw(lay)
    d.line([(cx + 3, cy - R - 7), (cx + 3, cy - R + 2)], fill=BONE)  # the toothpick
    d.polygon([(cx + 4, cy - R - 7), (cx + 10, cy - R - 5), (cx + 4, cy - R - 3)], fill=FLAG)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=CHEESE, outline=CHEESE_D)
    d.arc([cx - R + 2, cy - R + 2, cx + R - 2, cy + R - 2], 20, 110, fill=CHEESE_D)
    for hx, hy, hr in ((-6, -5, 2), (3, -7, 1), (5, 1, 3), (-4, 5, 2), (-9, 1, 1), (1, 8, 1), (9, -5, 1)):
        d.ellipse([cx + hx - hr, cy + hy - hr, cx + hx + hr, cy + hy + hr], fill=HOLE)
    for br, dy in bites:
        d.ellipse([cx - R - br + 2, cy + dy - br, cx - R + br + 2, cy + dy + br], fill=(0, 0, 0, 0))
    d.polygon([(cx + 6, cy + 9), (cx + 14, cy + 9), (cx + 18, 60), (cx + 4, 60)], fill=PURPLE, outline=PURPLE_D)  # sleeve
    d.rounded_rectangle([cx + 4, cy + 5, cx + 13, cy + 12], 2, fill=SKIN, outline=SKIN_D)  # the fist
    for x in (cx + 7, cx + 10):
        d.line([(x, cy + 6), (x, cy + 9)], fill=SKIN_D)
    img.paste(lay, (0, 0), lay)


def _viking(d, bob, mouth, puff, grin):
    """Face on, a little left of centre. bob: the beard's drop in px; mouth: how far open (0-10); puff: cheeks out."""
    x, y = MOUTH
    for sx in (-1, 1):  # braids, behind everything
        bx = x + sx * 15
        d.rectangle([bx - 2, 30, bx + 2, 53 + bob], fill=HAIR, outline=HAIR_D)
        for by in range(34, 52, 4):
            d.line([(bx - 2, by + bob), (bx + 2, by + bob)], fill=HAIR_D)
        d.rectangle([bx - 2, 50 + bob, bx + 2, 51 + bob], fill=PURPLE)
    d.ellipse([x - 13 - puff, 16, x + 13 + puff, 46], fill=SKIN, outline=SKIN_D)  # the face
    d.polygon([(x - 13 - puff, 34), (x + 13 + puff, 34), (x + 11, 50 + bob), (x + 4, 58 + bob), (x - 4, 58 + bob),
               (x - 11, 50 + bob)], fill=HAIR, outline=HAIR_D)  # the beard
    for bx in (x - 6, x, x + 6):
        d.line([(bx, 50 + bob), (bx, 55 + bob)], fill=HAIR_D)
    for sx in (-1, 1):  # horns, then the helmet over their roots
        d.polygon([(x + sx * 11, 19), (x + sx * 16, 17), (x + sx * 21, 9), (x + sx * 20, 2), (x + sx * 17, 8),
                   (x + sx * 13, 12)], fill=WHITE, outline=BONE)
    d.pieslice([x - 14, 5, x + 14, 35], 180, 360, fill=PURPLE, outline=PURPLE_D)
    d.rectangle([x - 14, 19, x + 14, 22], fill=GOLD, outline=GOLD_D)
    d.rectangle([x - 1, 22, x + 1, 30], fill=GOLD, outline=GOLD_D)  # the nose guard
    for rx in (x - 9, x, x + 9):
        d.point([(rx, 20), (rx, 21)], fill=GOLD_D)
    for sx in (-1, 1):
        ex = x + sx * 6
        if grin:  # happy eyes: arcs
            d.line([(ex - 2, 28), (ex, 26), (ex + 2, 28)], fill=INK)
        else:
            d.rectangle([ex - 2, 26, ex + 1, 28], fill=WHITE)
            d.rectangle([ex - 1 + (1 if mouth > 4 else 0), 27, ex + (1 if mouth > 4 else 0), 28], fill=INK)
            d.line([(ex - 3, 24 - (1 if mouth > 4 else 0)), (ex + 2, 24 - (1 if mouth > 4 else 0))], fill=HAIR_D)
    d.rectangle([x - 2, 30, x + 2, 33], fill=SKIN_D)  # the nose
    top = y - 3
    if grin:
        d.rectangle([x - 7, top, x + 7, top + 5], fill=INK)
        d.rectangle([x - 6, top + 1, x + 6, top + 3], fill=WHITE)
        for tx in range(x - 4, x + 6, 3):
            d.line([(tx, top + 1), (tx, top + 3)], fill=BONE)
    elif mouth >= 1:
        m = round(mouth)
        d.rounded_rectangle([x - 6, top, x + 6, top + 2 + m], 2, fill=INK)
        d.rectangle([x - 4, top + 1, x + 4, top + 2], fill=WHITE)  # top teeth
        if m > 5:
            d.rectangle([x - 3, top + m - 1, x + 3, top + m], fill=(220, 70, 90))  # the tongue
    else:
        d.line([(x - 5, top + 2), (x + 5, top + 2)], fill=INK)
    for sx in (-1, 1):  # the moustache droops either side of the mouth
        d.polygon([(x + sx * 1, 34), (x + sx * 9, 35), (x + sx * 10, 42 + bob), (x + sx * 8, 42 + bob), (x + sx * 7, 37)],
                  fill=HAIR, outline=HAIR_D)


def _crumbs(d, since):
    """Bits of cheese flying off a bite, `since` frames ago."""
    if not 0 <= since < 6:
        return
    for i in range(9):
        a = -2.6 + i * 0.42
        px = MOUTH[0] + 6 + math.cos(a) * (3 + i % 3) * (since + 1) * 0.9
        py = MOUTH[1] - 1 + math.sin(a) * 2.5 * (since + 1) + 0.55 * since * since
        d.point([(round(px), round(py))], fill=CHEESE if i % 2 else GOLD)


def frame(k):
    img = Image.new('RGB', (60, 60), BG)
    d = ImageDraw.Draw(img)
    for i in range(0, 60, 6):  # faint rays behind him
        d.line([(MOUTH[0], 28), (i * 2 - 30, 0)], fill=(40, 16, 72))
    reach = _at([(0, 0), (2, 0), (5, 1), (6, 1), (8, 0), (13, 0), (16, 1), (17, 1), (19, 0), (23, 0)], k)
    lift = _at([(0, 42), (3, 0), (20, 0), (23, 42)], k)  # the wheel comes up from below, and drops away at the end
    mouth = _at([(0, 0), (2, 0), (5, 10), (5.5, 10), (6, 0), (7, 0), (8, 3), (9, 0), (10, 3), (11, 0), (12, 3), (13, 0),
                 (16, 10), (16.5, 10), (17, 0), (18, 3), (19, 0), (23, 0)], k)
    chewing = 7 <= k <= 13 or 18 <= k <= 19
    bob = 1 if chewing and k % 2 == 0 else 0
    grin = k >= 20
    bites = ([(6, 0)] if k >= 6 else []) + ([(8, -5), (7, 6)] if k >= 17 else [])
    shake = 1 if k in (6, 17) else 0
    _viking(d, bob, mouth, 1 if chewing else 0, grin)
    cx = REST[0] - reach * (REST[0] - MOUTH[0] - R + 3)
    _wheel(img, round(cx), round(REST[1] + lift), bites)
    _crumbs(d, k - 6)
    _crumbs(d, k - 17)
    if 20 <= k <= 33:  # held, with two white flashes as it lands
        d.rectangle([0, 49, 59, 59], fill=INK)
        draw_centered(img, 50, 'SKOL', WHITE if k in (20, 22) else GOLD, 2)
    if shake:
        img = img.transform(img.size, Image.AFFINE, (1, 0, -1, 0, 1, 1), fillcolor=BG)
    return img


@lru_cache(maxsize=1)
def frames():
    return [frame(k) for k in range(N)]


if __name__ == '__main__':  # a contact sheet and a GIF to look at: uv run python -m pixel.skol out.png out.gif
    import sys
    fs = frames()
    sheet = Image.new('RGB', (12 * 62, 3 * 62), (60, 60, 60))
    for i, f in enumerate(fs):
        sheet.paste(f, (i % 12 * 62 + 1, i // 12 * 62 + 1))
    sheet.resize((sheet.width * 4, sheet.height * 4), Image.NEAREST).save(sys.argv[1])
    big = [f.resize((480, 480), Image.NEAREST) for f in fs]
    big[0].save(sys.argv[2], save_all=True, append_images=big[1:], duration=MS, loop=0)
