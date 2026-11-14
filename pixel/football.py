"""Football's replays (to do 49): the rushing touchdown and the fumble, the receiving touchdown and the interception.
Each is cut like a TV replay: a wide shot, a detailed slow-motion close-up, wide again, then the winner close up.
Each pair is the same pictures up to its reveal (the BOOM, or the flash at the catch), so the ending stays hidden.
The small players are letter maps (spr); the big ones are built from their joints (figure), so any pose can be drawn."""
import math
import random

from PIL import Image, ImageDraw, ImageOps

from pixel import anim
from pixel.anim import LO, HI, INK, WHITE, YELLOW, FIELD, art, cut, jolted, hk_crowd, bk_sparks
from pixel.font import draw_text, text_width

RUN_A = [  # running right, ball tucked, full stride
    '.....OOOO.......',
    '....OJJWJO......',
    '....OJJJJwO.....',
    '....OJJFFwO.....',
    '.....OOOOO......',
    '...OOJJJJO......',
    '..OLJJJJJJOO....',
    '..OJJWWJOBBO....',
    '..OFOJJJOBBO....',
    '...OOJJJJOO.....',
    '....OWWWWO......',
    '...OWWWWWWO.....',
    '..OWWO.OWWWO....',
    '.OWWO...OWWO....',
    '.OwO.....OwO....',
    '.OKO.....OKKO...',
    '..O.......OO....',
]
RUN_B = RUN_A[:11] + [  # legs passing
    '....OWWWWO......',
    '....OWWOWWO.....',
    '....OWWOWWO.....',
    '.....OwOwO......',
    '....OKKOKKO.....',
    '.....OO.OO......',
]
LOWER = [  # the shoulder dropped, helmet down, driving
    '................',
    '................',
    '........OOOO....',
    '......OOJJWJO...',
    '....OOLLJJJJwO..',
    '...OJJLLJJFFwO..',
    '..OJJJJJJOOOO...',
    '..OJJWWJOBBO....',
    '..OFOJJJOBBO....',
    '...OOJJJJOO.....',
    '....OWWWWO......',
    '...OWWWWWWO.....',
    '..OWWO.OWWWO....',
    '.OWWO...OWWO....',
    '.OwO.....OwO....',
    '.OKO.....OKKO...',
    '..O.......OO....',
]
SET = [  # the defender squared up, knees bent, hands out
    '................',
    '......OOOO......',
    '.....OJJWJO.....',
    '.....OJJJJwO....',
    '.....OJJFFwO....',
    '....OOOOOOO.....',
    '...OLJJJJJOOO...',
    '..OJJJWWJJFFO...',
    '..OJJJJJJOOO....',
    '...OJJJJJO......',
    '...OWWWWWO......',
    '..OWWWWWWWO.....',
    '..OWWO.OWWWO....',
    '.OWWO...OWWO....',
    '.OwO.....OwO....',
    '.OKO.....OKKO...',
    '..O.......OO....',
]
REEL = [  # hit: head back, arms flung up, feet off the ground
    '..........OO....',
    '.....OOOO.OFO...',
    '....OJWJJOOJO...',
    '....OJJJJwOJO...',
    '....OJJFFwOJO...',
    '.OO.OOOOOOJO....',
    'OFJOOJJJJJO.....',
    '.OOJJJWWJJO.....',
    '...OJJJJJO......',
    '...OJJJJJO......',
    '...OWWWWWO......',
    '...OWWWWWWO.....',
    '...OWWOOWWWO....',
    '....OWWOOWWO....',
    '....OwO..OwO....',
    '....OKKO.OKKO...',
    '.....OO...OO....',
]
UP = [  # in the end zone, both arms up
    '.OO.......OO....',
    'OFFO.OOOO.OFFO..',
    '.OJO.OJJWJOOJO..',
    '.OJO.OJJJJwOJO..',
    '.OJOOOJJFFwOJO..',
    '..OJJOOOOOOJO...',
    '..OLJJJJJJJO....',
    '...OJJWWJJO.....',
    '...OJJJJJJO.....',
    '...OJJJJJJO.....',
    '...OWWWWWWO.....',
    '...OWWWWWWO.....',
    '...OWWOOWWO.....',
    '...OWWO.OWWO....',
    '...OwO..OwO.....',
    '..OKKO..OKKO....',
    '...OO....OO.....',
]
BALL = ['.OOOO.', 'OBWWBO', '.OOOO.']
FEET, GOAL = 55, 45  # the wide shot's turf line under the players, and the goal line


def spr(rows, jersey, flip=False, angle=0, scale=1):
    """A sprite as a picture, cropped to what's drawn: turned angle degrees clockwise, then blown up."""
    w, h = max(map(len, rows)), len(rows)
    im = Image.new('RGBA', (w, h))
    art(ImageDraw.Draw(im), 0, 0, rows, jersey, flip)
    if angle:
        im = im.rotate(-angle, Image.NEAREST, expand=True)
    im = im.crop(im.getbbox())
    return im.resize((im.width * scale, im.height * scale), Image.NEAREST)


def stand(img, s, cx, bottom):
    """Paste a sprite centred on cx with its lowest pixel on the row `bottom`, and a shadow on the turf under it."""
    img.paste(s, (round(cx - s.width / 2), round(bottom - s.height + 1)), s)


def shadow(img, cx, y, half):
    for x in range(round(cx - half), round(cx + half) + 1):
        for yy in (y, y + 1):
            if LO <= x <= HI and LO <= yy <= HI:
                img.putpixel((x, yy), tuple(v * 3 // 5 for v in img.getpixel((x, yy))))


def flashes(d, k, y0, y1, n=3):
    """Camera flashes going off in the stands."""
    rnd = random.Random(k * 7 + 1)
    for _ in range(n):
        x, y = rnd.randrange(LO + 1, HI), rnd.randrange(y0 + 1, y1)
        d.line([(x - 1, y), (x + 1, y)], fill=WHITE)
        d.line([(x, y - 1), (x, y + 1)], fill=WHITE)


SKIN, SKIN_D, PANTS, PANTS_D, MASK, CLEAT = (240, 185, 140), (200, 140, 100), (245, 245, 245), (185, 190, 200), (175, 180, 190), (45, 45, 55)


def chain(d, pts, widths, fills):
    """A limb: thick round-ended segments joined end to end, outlined."""
    for grow, cols in ((2, [INK] * len(fills)), (0, fills)):
        for a, b, w, col in zip(pts, pts[1:], widths, cols):
            w += grow
            d.line([a, b], fill=col, width=w)
            for p in (a, b):
                d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=col)


def off(p, ang, n, f):
    """n pixels from p. Angle 0 is straight down, 90 the way he faces, 180 up."""
    return p[0] + f * n * math.sin(math.radians(ang)), p[1] + n * math.cos(math.radians(ang))


def burst(img, cx, cy, rx, ry, fill, edge=(230, 40, 30), spikes=12):
    """A comic-book burst: a spiky star, edged in red."""
    d = ImageDraw.Draw(img)
    for grow, col in ((2, edge), (0, fill)):
        pts = []
        for i in range(spikes * 2):
            a, r = i * math.pi / spikes + 0.2, 1 if i % 2 == 0 else 0.62
            pts.append((cx + (rx + grow) * r * math.cos(a), cy + (ry + grow) * r * math.sin(a)))
        d.polygon(pts, fill=col)


def boom(img, k):
    """BOOM! in a burst over the hit, shaking between two sizes."""
    big_one = k % 2
    burst(img, 26, 16, 24 if big_one else 22, 14 if big_one else 13, YELLOW if big_one else WHITE)
    burst(img, 26, 16, 19, 9, (255, 150, 30), edge=(255, 150, 30))
    w = text_width('BOOM!', 2)
    for dx, dy, col in ((1, 1, INK), (0, 0, (230, 40, 30))):
        draw_text(img, (26 - w // 2 + 1 + dx, 11 + dy), 'BOOM!', col, 2)


BROWN = (150, 80, 40)
PALE = (SKIN, SKIN_D)
DARK = ((141, 85, 54), (105, 60, 38))  # the running back's, the receiver's and the cornerback's skin


def toned(im):
    """A small player's sprite with the darker skin."""
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            if px[x, y][:3] in ((240, 185, 140), (200, 140, 100)):
                px[x, y] = DARK[px[x, y][:3] == (200, 140, 100)] + (255,)
    return im



def figure(d, hip, f, jersey, lean, legs, arms, ball=False, ground=59, s=1.0, look=0, skin=(SKIN, SKIN_D)):
    """A player from the side, built from his joints so any pose can be drawn: f is 1 facing right, -1 left; lean is
    his body tipped forward (negative: going over backwards); legs and arms are (upper, lower) angles (0 down, 90 the
    way he faces, 180 up), the near one first. A hip height of None stands him on the ground. s is his size (1 is
    the close-up); look tips his face up."""
    dark, hi = tuple(v * 3 // 5 for v in jersey), tuple(v + (255 - v) * 35 // 100 for v in jersey)
    w = lambda v: max(2, round(v * s))
    x, y = hip
    if y is None:
        y = ground - 2 * s - max(8 * s * (math.cos(math.radians(a)) + math.cos(math.radians(b))) for a, b in legs)
    hip = (x, y)
    sh, fwd, up = off(hip, 180 - lean, 12 * s, f), 90 - lean, 180 - lean
    head = off(sh, up, 7 * s, f)

    def leg(angles, near):
        knee = off(hip, angles[0], 8 * s, f)
        foot = off(knee, angles[1], 8 * s, f)
        chain(d, [hip, knee, foot, off(foot, angles[1] + 90, 3 * s, f)], (w(6), w(4), w(3)),
              (PANTS, jersey, CLEAT) if near else (PANTS_D, dark, CLEAT))

    def arm(angles, near):
        elbow = off(sh, angles[0], 6 * s, f)
        hand = off(elbow, angles[1], 6 * s, f)
        chain(d, [sh, elbow, hand], (w(5), w(4)), (jersey, skin[0]) if near else (dark, skin[1]))
        return hand

    leg(legs[1], False)
    arm(arms[1], False)
    chain(d, [hip, sh], (w(10),), (jersey,))
    if s >= 0.8:  # shaded down his back, a white number
        d.line([off(off(hip, fwd, -3, f), up, 1, f), off(off(sh, fwd, -3, f), up, -2, f)], fill=dark, width=3)
        n = off(off(hip, up, 6, f), fwd, 1, f)
        d.rectangle([n[0] - 1, n[1] - 2, n[0] + 1, n[1] + 2], fill=WHITE)
    leg(legs[0], True)
    r = 7 * s
    if s >= 0.8:
        d.ellipse([sh[0] - r, sh[1] - r + 1, sh[0] + r, sh[1] + r - 1], fill=jersey, outline=INK)  # shoulder pad
        d.line([off(sh, up, 4, f), off(off(sh, up, 3, f), fwd, -4, f)], fill=hi)
    d.ellipse([head[0] - r, head[1] - r, head[0] + r, head[1] + r], fill=jersey, outline=INK)  # helmet
    top = -90 - f * lean
    if s >= 0.8:
        d.arc([head[0] - 5, head[1] - 5, head[0] + 5, head[1] + 5], top - 75, top + 75, fill=WHITE, width=2)
        fwd += look
        up += look
        face = off(off(head, fwd, 4, f), up, -2, f)
        d.ellipse([face[0] - 3, face[1] - 3, face[0] + 3, face[1] + 3], fill=skin[0])
        d.point(off(face, up, 1, f), INK)
        d.line([off(off(head, fwd, 6, f), up, 1, f), off(off(head, fwd, 9, f), up, -3, f), off(off(head, fwd, 3, f), up, -7, f)],
               fill=MASK)
        d.line([off(off(head, fwd, 5, f), up, -3, f), off(off(head, fwd, 8, f), up, -3, f)], fill=MASK)
    else:
        d.point(head, WHITE)
        face = off(head, fwd, r - 1, f)
        d.rectangle([face[0] - 0.5, face[1], face[0] + 0.5, face[1] + 1], fill=skin[0])
    hand = arm(arms[0], True)
    if ball:
        pigskin(d, hand[0] - s, hand[1] - s, 4 * s, 3 * s)
    return hand


def pigskin(d, x, y, rx=4, ry=3):
    d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=BROWN, outline=INK)
    if rx >= 3:
        d.line([(x - 1, y), (x + 1, y)], fill=WHITE)


def stadium(img, crowd, zone_of, goal=45, bounce=None):
    """The wide shot's field from the side: stands, wall, turf, and the end zone on the right."""
    d = ImageDraw.Draw(img)
    zone = tuple(v * 2 // 3 for v in zone_of)
    hk_crowd(img, LO, 19, *crowd, bounce=bounce)
    d.rectangle([LO, 20, HI, 23], fill=(28, 30, 44))
    d.line([(LO, 21), (HI, 21)], fill=tuple(v // 2 for v in zone_of))
    d.rectangle([LO, 24, HI, HI], fill=zone)
    for x in range(goal + 4, HI + 30, 6):  # the end zone's slanted paint
        d.line([(x, 24), (x - 14, HI)], fill=tuple(min(255, v + 40) for v in zone))
    d.rectangle([LO, 24, goal, HI], fill=FIELD)
    for x in range(goal - 160, goal, 20):  # mown stripes, a yard line every 10
        d.rectangle([max(LO, x), 24, max(LO, x + 9), HI], fill=(26, 124, 48))
    for x in range(goal - 160, goal, 10):
        if x >= LO:
            d.line([(x, 24), (x, HI)], fill=(120, 190, 130))
    for x in range(LO, goal, 2):  # hash marks
        d.point((x, 31), (120, 190, 130))
        d.point((x, 59), (120, 190, 130))
    d.rectangle([goal - 1, 24, goal, HI], fill=WHITE)
    d.rectangle([goal - 1, 58, goal + 1, HI], fill=(255, 130, 20))  # the pylon
    if goal <= HI:
        d.line([(59, 8), (59, 23)], fill=YELLOW)  # the goal post, edge on
        d.line([(58, 8), (60, 8)], fill=YELLOW)
    return d


def close_field(img, k, crowd, turf=FIELD, speed=13, line=True):
    """The close-up's backdrop: the stands big and soft, the wall, the turf racing by."""
    d = ImageDraw.Draw(img)
    hk_crowd(img, LO, 21, *crowd, big=True)
    d.rectangle([LO, 22, HI, 25], fill=(28, 30, 44))
    d.rectangle([LO, 26, HI, HI], fill=turf)
    lite, mid = tuple(min(255, v + 40) for v in turf), tuple(min(255, v + 14) for v in turf)
    rnd = random.Random(3)
    for _ in range(14):
        y, b, n = rnd.randrange(28, HI), rnd.randrange(0, 90), rnd.randrange(5, 14)
        x = (b - k * speed) % 90 - 20
        d.line([(max(LO, x), y), (min(HI, x + n), y)], fill=mid if y % 2 else lite)
    lx = 44 - k * 7  # a yard line going by
    if line and lx >= LO:
        d.rectangle([lx, 26, lx + 1, HI], fill=(170, 215, 175))
    return d


def hero(img, k, col, crowd, style, confetti=True, skin=(SKIN, SKIN_D)):
    """The last second: the winner close up, facing us. 'one': a finger up, the ball in the other hand. 'both': the
    ball held over his head in both hands. 'point': the ball tucked, pointing the other way (our ball)."""
    hk_crowd(img, LO, HI, *crowd, big=True, bounce=k)
    img.paste(Image.blend(img, Image.new('RGB', img.size, (0, 0, 24)), 0.5))  # the stands pushed back
    d = ImageDraw.Draw(img)
    flashes(d, k, LO, 44, 4)
    rnd = random.Random(9)
    for _ in range(26 if confetti else 0):
        x, y0, sp, c2 = rnd.randrange(LO, HI), rnd.randrange(60), rnd.choice((2, 3, 4)), rnd.choice((col, WHITE, YELLOW))
        y = (y0 + k * sp) % 60 + LO
        d.rectangle([x, y, x + (k + x) % 2, y], fill=c2)
    b = (k // 2) % 2  # he pumps
    dark, hi = tuple(v * 3 // 5 for v in col), tuple(v + (255 - v) * 35 // 100 for v in col)

    def ball(box):
        d.ellipse(box, fill=BROWN, outline=INK)
        x0, y0, x1, y1 = box
        if x1 - x0 > y1 - y0:
            d.line([((x0 + x1) // 2 - 3, (y0 + y1) // 2), ((x0 + x1) // 2 + 3, (y0 + y1) // 2)], fill=WHITE)
            for xx in (-2, 0, 2):
                d.line([((x0 + x1) // 2 + xx, (y0 + y1) // 2 - 1), ((x0 + x1) // 2 + xx, (y0 + y1) // 2 + 1)], fill=WHITE)
        else:
            d.line([((x0 + x1) // 2, y0 + 3), ((x0 + x1) // 2, y1 - 4)], fill=WHITE)
            for yy in range(y0 + 4, y1 - 4, 2):
                d.line([((x0 + x1) // 2 - 1, yy), ((x0 + x1) // 2 + 1, yy)], fill=WHITE)

    def glove(x, y):
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=WHITE, outline=INK)

    if style == 'one':
        chain(d, [(15, 41 - b), (7, 29 - 2 * b), (11, 15 - 2 * b)], (7, 6), (col, skin[0]))
        chain(d, [(49, 41 - b), (57, 29 - 2 * b), (53, 16 - 2 * b)], (7, 6), (dark, skin[1]))
        glove(11, 12 - 2 * b)
        d.rectangle([9, 4 - 2 * b, 12, 9 - 2 * b], fill=WHITE, outline=INK)
        ball([47, 3 - 2 * b, 59, 17 - 2 * b])
        glove(53, 17 - 2 * b)
    elif style == 'both':
        chain(d, [(15, 41 - b), (9, 27 - 2 * b), (19, 12 - 3 * b)], (7, 6), (col, skin[0]))
        chain(d, [(49, 41 - b), (55, 27 - 2 * b), (45, 12 - 3 * b)], (7, 6), (dark, skin[1]))
    else:
        chain(d, [(15, 41 - b), (8, 33 - b), (5, 21 - 2 * b)], (7, 6), (col, skin[0]))
        glove(5, 18 - 2 * b)
        d.rectangle([3, 9 - 2 * b, 6, 15 - 2 * b], fill=WHITE, outline=INK)
    d.polygon([(15, 42 - b), (49, 42 - b), (45, HI), (19, HI)], fill=col, outline=INK)  # his chest
    d.polygon([(40, 44 - b), (48, 44 - b), (44, HI), (40, HI)], fill=dark)
    # shoulder pads under the jersey: one broad yoke, nearly flat across the top, squared off at the shoulders
    # (the shape of FB_FRONT's shoulders in anim.py, which Matt approved). No curved lower edge: the chest stays flat.
    d.polygon([(26, 36 - b), (38, 36 - b), (51, 38 - b), (55, 41 - b), (55, 47 - b), (52, 49 - b), (12, 49 - b),
               (9, 47 - b), (9, 41 - b), (13, 38 - b)], fill=col, outline=INK)
    d.polygon([(41, 37 - b), (51, 39 - b), (54, 41 - b), (54, 47 - b), (52, 48 - b), (41, 48 - b)], fill=dark)
    d.line([(17, 49 - b), (40, 49 - b)], fill=col)  # the yoke runs into the chest: no line across it
    d.line([(41, 49 - b), (47, 49 - b)], fill=dark)
    d.line([(14, 39 - b), (25, 37 - b)], fill=hi)
    for x, seam in ((16, dark), (48, INK)):  # where each shoulder cap meets the yoke
        d.line([(x, 40 - b), (x, 48 - b)], fill=seam)
    for x in (10, 50):  # sleeve stripes
        d.line([(x, 46 - b), (x + 4, 46 - b)], fill=WHITE)
    d.line([(27, 37 - b), (32, 43 - b), (37, 37 - b)], fill=WHITE, width=2)  # the collar
    d.rectangle([28, 33 - b, 36, 37 - b], fill=skin[1])
    top = 12 if style == 'both' else 10  # room for the ball over his head
    d.ellipse([20, top - b, 44, 36 - b], fill=col, outline=INK)  # the helmet
    d.ellipse([24, top + 3 - b, 29, top + 8 - b], fill=hi)
    d.rectangle([31, top + 1 - b, 33, 21 - b], fill=WHITE)
    d.rounded_rectangle([24, 20 - b, 40, 34 - b], 3, fill=skin[0], outline=INK)  # his face
    for x in (28, 35):
        d.rectangle([x, 23 - b, x + 1, 24 - b], fill=INK)
        d.line([(x - 1, 26 - b), (x + 2, 26 - b)], fill=(60, 40, 40))  # eye black
    d.rectangle([29, 28 - b, 35, 29 - b], fill=(110, 25, 30))  # shouting
    d.line([(29, 28 - b), (35, 28 - b)], fill=WHITE)
    for yy in (31, 34):  # the facemask
        d.line([(22, yy - b), (42, yy - b)], fill=MASK)
    for x in (27, 32, 37):
        d.line([(x, 31 - b), (x, 36 - b)], fill=MASK)
    d.line([(22, 27 - b), (22, 34 - b), (26, 37 - b), (38, 37 - b), (42, 34 - b), (42, 27 - b)], fill=MASK)
    if style == 'both':
        ball([22, 3 - 3 * b + LO - 2, 42, 13 - 3 * b])
        glove(20, 10 - 3 * b)
        glove(44, 10 - 3 * b)
    elif style == 'point':  # the ball tucked against his chest
        chain(d, [(49, 41 - b), (53, 52 - b), (40, 54 - b)], (7, 6), (dark, skin[1]))
        ball([26, 47 - b, 44, 57 - b])
        glove(38, 55 - b)


# ---------------------------------------------------------------- the run: touchdown or fumble
RUN = (dict(lean=48, legs=((62, -8), (-30, -80)), arms=((15, 95), (-45, 20))),
       dict(lean=48, legs=((-30, -80), (62, -8)), arms=((15, 95), (40, 80))))
FLAT = dict(lean=-90, legs=((96, 88), (84, 98)), arms=((262, 270), (250, 262)))
BRACED = dict(lean=22, legs=((42, -12), (-22, -32)), arms=((72, 108), (60, 98)))
# the run's close-up, picture by picture: (hip, facing, pose) for the runner and the defender
TRUCK_R = [((x, None), 1, {**RUN[k % 2], 'lean': 48 if k < 5 else 30}) for k, x in enumerate((4, 13, 21, 23, 25, 29, 36, 50))]
TRUCK_D = [((47, None), -1, BRACED),
           ((44, None), -1, dict(lean=26, legs=((46, -14), (-24, -34)), arms=((78, 112), (66, 102)))),
           ((41, 43), -1, dict(lean=-18, legs=((30, 12), (-8, -18)), arms=((140, 172), (115, 160)))),
           ((49, 37), -1, dict(lean=-50, legs=((72, 40), (44, 18)), arms=((200, 215), (168, 190)))),
           ((54, 36), -1, dict(lean=-78, legs=((100, 62), (76, 40)), arms=((235, 250), (205, 222)))),
           ((50, 45), -1, dict(lean=-92, legs=((118, 80), (96, 58)), arms=((250, 262), (228, 240)))),
           ((38, 54), -1, dict(lean=-90, legs=((128, 86), (104, 64)), arms=((258, 268), (240, 250)))),
           ((36, 55), -1, FLAT)]
FUMBLE_R = TRUCK_R[:3] + [  # stood up by the hit, the ball gone, then down on his back
    ((21, 44), 1, dict(lean=-8, legs=((22, 4), (-14, -26)), arms=((125, 155), (100, 140)))),
    ((19, 43), 1, dict(lean=-38, legs=((52, 24), (22, 0)), arms=((155, 172), (130, 160)))),
    ((19, 48), 1, dict(lean=-70, legs=((88, 52), (62, 30)), arms=((205, 218), (182, 200)))),
    ((22, 54), 1, dict(lean=-90, legs=((122, 84), (100, 66)), arms=((255, 265), (238, 248)))),
    ((22, 55), 1, FLAT)]
FUMBLE_D = TRUCK_D[:3] + [  # he holds his ground, turns, and scoops it up
    ((41, None), -1, dict(lean=34, legs=((44, -10), (-24, -40)), arms=((84, 100), (72, 95)))),
    ((40, None), -1, dict(lean=30, legs=((40, -10), (-22, -36)), arms=((80, 100), (70, 95)))),
    ((40, None), 1, dict(lean=34, legs=((50, -10), (-26, -60)), arms=((62, 82), (50, 70)))),
    ((43, None), 1, dict(lean=72, legs=((66, -24), (-12, -72)), arms=((28, 40), (16, 30)))),
    ((45, None), 1, dict(lean=14, legs=((16, 0), (-14, -8)), arms=((40, 125), (30, 110))))]
FUMBLE_BALL = (None, None, None, (36, 30), (45, 19), (52, 31), (53, 54), None)


def run_replay(alert, fumble):
    """The rushing touchdown, or (fumble) the same run with the ball knocked loose at the hit."""
    c, other = anim.colors(alert)
    att, dfn = (other, c) if fumble else (c, other)  # a turnover's alert belongs to the defence
    crowd = (att, dfn)  # the same stands whoever ends up with it
    R, D = (FUMBLE_R, FUMBLE_D) if fumble else (TRUCK_R, TRUCK_D)
    step = lambda k: RUN_A if k % 2 == 0 else RUN_B

    def wide(img, k):
        stadium(img, crowd, att)
        dx, rx = 34 - k * 0.5, -6 + k * 2.6
        for x in (dx, rx):
            shadow(img, x, FEET, 5)
        stand(img, spr(SET, dfn, flip=True), dx, FEET - (k % 2))
        stand(img, toned(spr(LOWER if k >= 8 else step(k), att)), rx, FEET)

    def close(img, k):
        d = close_field(img, k if not fumble or k < 3 else 2 + (k - 2) // 3, crowd)
        (rh, rf, rp), (dh, df, dp) = R[k], D[k]
        shadow(img, dh[0] + (6 if dp['lean'] < -80 else 0), 59, 12 if dp['lean'] < -40 else 8)
        shadow(img, rh[0] + (4 if rp['lean'] > 0 else -6), 59, 9)
        if fumble and k >= 3:  # the runner behind now: the defender is the one to watch
            order = ((rh, rf, att, rp, False, DARK), (dh, df, dfn, dp, k == 7, PALE))
        else:
            order = ((dh, df, dfn, dp, False, PALE), (rh, rf, att, rp, True, DARK))
        for hip, f, col, pose, ball, skin in order:
            figure(d, hip, f, col, ball=ball, skin=skin, **pose)
        landed = 6
        if k == landed:  # someone lands: dust
            cx = 22 if fumble else 44
            for px, py in ((-12, -1), (-8, -3), (17, -2), (21, 0), (-4, 1), (13, 1), (-15, 1), (24, -4)):
                d.rectangle([cx + px, 58 + py, cx + px + 1, 59 + py], fill=(200, 200, 170))

    def hit(img, k):
        close(img, k)
        if k == 2:  # the flash of the hit
            img.paste(Image.blend(img, Image.new('RGB', img.size, WHITE), 0.55))
            burst(img, 34, 34, 13, 11, YELLOW)
        elif k in (3, 4):
            boom(img, k)
        d = ImageDraw.Draw(img)
        if fumble and FUMBLE_BALL[k]:  # the ball, loose
            x, y = FUMBLE_BALL[k]
            if k in (3, 4):
                d.ellipse([x - 6, y - 5, x + 6, y + 5], outline=YELLOW)
            pigskin(d, x, y, 4 if k % 2 else 3, 3 if k % 2 else 4)
        shift = {2: (3, -1), 3: (-2, 1), 6: (0, 2)}.get(k)
        if shift:
            jolted(img, img.copy(), shift)

    def score(img, k):  # he runs on over the goal line and spikes it
        d = stadium(img, crowd, att, bounce=k if k >= 4 else None)
        if k >= 4:
            flashes(d, k, LO, 19)
        if k in (4, 5):  # the goal line lights up as he crosses
            d.rectangle([43, 24, 46, HI], fill=YELLOW)
        shadow(img, 33, FEET, 8)
        stand(img, spr(REEL, dfn, flip=True, angle=90), 33, FEET)  # flat on his back
        for i in range(2):  # seeing stars
            a = k * 0.9 + i * math.pi
            d.point((39 + round(3 * math.cos(a)), 46 + round(math.sin(a))), YELLOW)
        if k < 7:
            shadow(img, 34 + k * 3, FEET, 5)
            stand(img, toned(spr(step(k), att)), 34 + k * 3, FEET)
            return
        rx, hop = 53, (1 if k >= 10 and k % 2 else 0)
        shadow(img, rx, FEET, 5)
        stand(img, toned(spr(UP, att)), rx, FEET - hop)
        ball = spr(BALL, att)
        if k == 7:
            stand(img, ball, rx + 5, FEET - 17)
        elif k == 8:
            stand(img, ball, rx + 2, FEET - 6)
        else:
            u = k - 9
            stand(img, spr(BALL, att, angle=90 * (u % 2)), rx - 2 - 3 * u, FEET + 1 - round(9 * math.sin(min(1, u / 5) * math.pi)))
            if k == 9:
                bk_sparks(d, rx, FEET + 1, 0, rays=((-3, -2), (3, -2), (-4, 0), (4, 0)))

    def taken(img, k):  # the defender has it and goes the other way; the runner stays down
        d = stadium(img, crowd, att, bounce=k if k >= 2 else None)
        if k >= 2:
            flashes(d, k, LO, 19)
        shadow(img, 22, FEET, 8)
        stand(img, toned(spr(REEL, att, angle=-90)), 22, FEET)
        for i in range(2):
            a = k * 0.9 + i * math.pi
            d.point((16 + round(3 * math.cos(a)), 46 + round(math.sin(a))), YELLOW)
        if k < 8:
            x = 40 - k * 3.5
            shadow(img, x, FEET, 5)
            stand(img, spr(step(k), dfn, flip=True), x, FEET)
        else:
            shadow(img, 12, FEET, 5)
            stand(img, spr(UP, dfn, flip=True), 12, FEET - k % 2)
            stand(img, spr(BALL, dfn), 7, FEET - 17 - k % 2)

    return (cut(wide, 10) + cut(hit, 8, (2, 2, 2, 3, 3, 2, 2, 2)) + cut(taken if fumble else score, 12)
            + cut(lambda img, k: hero(img, k, dfn if fumble else att, crowd, 'point' if fumble else 'one', not fumble,
                                    PALE if fumble else DARK), 13))


# ---------------------------------------------------------------- the pass: touchdown or interception
NB_A, NB_B = ([r.replace('B', 'J') for r in rows] for rows in (RUN_A, RUN_B))  # running, no ball
GOALP = 34  # the pass's wide shot is further in: more end zone
STRIDE = (dict(lean=18, legs=((48, -6), (-28, -70)), arms=((-40, 30), (50, 110))),
          dict(lean=18, legs=((-28, -70), (48, -6)), arms=((50, 110), (-40, 30))))
GATHER = dict(lean=26, legs=((50, -30), (-10, -60)), arms=((-30, 10), (-40, 0)))
LEAP = dict(lean=6, legs=((14, -36), (-22, -56)))
TUMBLE = dict(lean=-42, legs=((70, 30), (40, 5)), arms=((170, 190), (140, 170)))
LANDED = dict(lean=8, legs=((14, 0), (-14, -6)), arms=((36, 122), (26, 108)))


def pass_replay(alert, picked, six=False):
    """The receiving (or passing) touchdown, or (picked) the same throw taken by the cornerback; six: he then runs
    it all the way back."""
    c, other = anim.colors(alert)
    att, dfn = (other, c) if picked else (c, other)
    crowd = (att, dfn)  # the same stands whoever ends up with it

    # ---------- shot 1: wide, the throw ----------
    ARC = {9: (17, 30), 10: (26, 21), 11: (36, 13), 12: (47, 7), 13: (58, 3)}

    def throw(img, k):  # midfield, no end zone in sight: they run off down the field, he sets and lets it go
        d = stadium(img, crowd, att, 99)
        for i, (x, col) in enumerate(((51 + k * 5, dfn), (34 + k * 5, att))):  # the corner a step ahead of him
            if x < HI + 10:  # drawn like the quarterback, at his size
                shadow(img, x + 1, FEET, 5)
                figure(d, (x, None), 1, col, s=0.6, ground=FEET + 1, skin=DARK, **STRIDE[(k + i) % 2])
        qx = 15 - min(k, 4) * 1.5  # his drop back
        arm = ((30, 110), (50, 100)) if k < 6 else ((-125, -170), (60, 80)) if k < 9 else \
            ((150, 165), (20, 40)) if k == 9 else ((80, 50), (-20, 10))
        legs = (((20, 0), (-20, -10)), ((-14, -6), (16, 0)))[k % 2] if k < 5 else ((16, 0), (-18, -8))
        shadow(img, qx + 1, FEET, 5)
        hand = figure(d, (qx, None), 1, att, 2 if k < 9 else 14, legs, arm, s=0.6, ground=FEET + 1)
        if k < 9:
            pigskin(d, hand[0], hand[1] - (0 if k < 6 else 1), 3, 2)
        else:
            x, y = ARC[k]
            d.line([(x - 5, y + 4), (x - 2, y + 2)], fill=(200, 200, 220))
            pigskin(d, x, y, 3, 2)

    # ---------- shot 2: the ball in the night sky ----------
    def sky(img, k):
        d = ImageDraw.Draw(img)
        for y in range(LO, HI + 1):
            d.line([(LO, y), (HI, y)], fill=(6 + y // 6, 8 + y // 5, 26 + y // 2))
        rnd = random.Random(4)
        for _ in range(12):
            d.point((rnd.randrange(LO, HI), rnd.randrange(LO, 40)), (150, 160, 200))
        for bx in (6, 46):  # the light towers
            lx = bx - k * 2
            d.rectangle([lx, 50, lx + 12, 56], fill=(40, 44, 60))
            d.line([(lx + 6, 57), (lx + 6, HI)], fill=(40, 44, 60))
            for i in range(3):
                for j in range(2):
                    d.rectangle([lx + 1 + i * 4, 51 + j * 3, lx + 3 + i * 4, 52 + j * 3], fill=WHITE if (i + j + k) % 3 else (255, 240, 180))
        cx, cy = 16 + k * 9, 30 - round(10 * math.sin((k + 0.5) / 4 * math.pi)) + 4
        for i in range(5):  # the air off it
            d.line([(cx - 24 - i * 3, cy - 6 + i * 3), (cx - 15, cy - 6 + i * 3)], fill=(70, 80, 130))
        d.ellipse([cx - 14, cy - 8, cx + 14, cy + 8], fill=BROWN, outline=INK)
        d.chord([cx - 13, cy - 7, cx + 13, cy + 7], 200, 340, fill=(185, 105, 55))
        d.chord([cx - 13, cy - 7, cx + 13, cy + 7], 20, 160, fill=(115, 60, 30))
        for sx in (-9, 9):  # the white stripes
            d.line([(cx + sx, cy - 5), (cx + sx, cy + 5)], fill=WHITE, width=2)
        ly = cy + (-4, 0, 4, 99)[k % 4]  # the laces roll round as it spirals
        if ly < cy + 50:
            d.line([(cx - 5, ly), (cx + 5, ly)], fill=WHITE)
            for xx in (-4, -1, 2, 5):
                d.line([(cx + xx, ly - 1), (cx + xx, ly + 1)], fill=WHITE)

    # ---------- shot 3: close up, slow motion: both go up for it ----------
    WX = (15, 20, 24, 26, 27, 27, 27, 26)
    HIP = (None, None, 41, 35, 34)
    BALLP = ((4, 4), (11, 4), (19, 5), (26, 6), (32, 8))
    zone = tuple(v * 2 // 3 for v in att)

    def jump(img, k):
        fig = lambda *args, **kw: figure(*args, skin=DARK, **kw)
        d = close_field(img, k if k < 3 else 3, crowd, turf=zone, speed=9, line=False)
        wx, cx = WX[k], WX[k] + 13
        won_x, lost_x = (cx, wx) if picked else (wx, cx)
        for x in (wx, cx):
            shadow(img, x + 3, 59, 8 if k < 2 or k == 7 else 5)
        if k < 2:
            pose = STRIDE[k % 2] if k == 0 else GATHER
            for x, col in ((cx, dfn), (wx, att)):
                fig(d, (x, None), 1, col, look=35, **pose)
        elif k < 5:  # up they go, the same until the ball gets there
            y = HIP[k]
            fig(d, (cx, y + 1), 1, dfn, arms=((196, 206), (184, 196)), look=50, **LEAP)
            fig(d, (wx, y), 1, att, arms=((158, 166), (146, 158)), look=50, **LEAP)
        else:
            cols = {wx: att, cx: dfn}
            if k == 5:  # one of them has it
                fig(d, (lost_x, 39), 1, cols[lost_x], arms=((120, 150), (100, 130)), look=30, **LEAP)
                hand = fig(d, (won_x, 31), 1, cols[won_x], arms=((178, 184) if picked else (176, 172), (165, 175)), look=50, **LEAP)
                pigskin(d, hand[0], hand[1] - 3, 5, 4)
                bk_sparks(d, hand[0], hand[1] - 3, 1, rays=((-3, -2), (3, -2), (-3, 2), (3, 2), (0, -3)))
            elif k == 6:  # coming down
                fig(d, (lost_x + (5 if picked else -5), 46), 1, cols[lost_x], **TUMBLE)
                fig(d, (won_x, 40), 1, cols[won_x], ball=True, arms=LANDED['arms'], **LEAP)
            else:
                fig(d, (lost_x + (8 if picked else -8), 55), 1, cols[lost_x], **FLAT)
                fig(d, (won_x, None), 1, cols[won_x], ball=True, **LANDED)
        if k < 5:
            x, y = BALLP[k]
            d.line([(x - 7, y - 2), (x - 3, y - 1)], fill=(200, 200, 220))
            pigskin(d, x, y, 5 if k % 2 else 4, 3 if k % 2 else 4)
        if k == 4:  # the flash as hands and ball meet
            img.paste(Image.blend(img, Image.new('RGB', img.size, WHITE), 0.6))
            burst(img, 32, 9, 12, 8, YELLOW)

    # ---------- shot 4: wide again ----------
    def after(img, k):
        d = stadium(img, crowd, att, GOALP, bounce=k)
        flashes(d, k, LO, 19)
        if picked:  # he brings it back the other way
            shadow(img, 44, FEET, 8)
            stand(img, toned(spr(REEL, att, angle=-90)), 44, FEET)
            x = 50 - k * 5
            shadow(img, x, FEET, 5)
            stand(img, toned(spr(RUN_A if k % 2 else RUN_B, dfn, flip=True)), x, FEET)
        else:
            shadow(img, 54, FEET, 8)
            stand(img, toned(spr(REEL, dfn, flip=True, angle=90)), 54, FEET)
            if k < 2:
                d.rectangle([GOALP - 2, 24, GOALP + 1, HI], fill=YELLOW)
            hop = k % 2 if k > 1 else 0
            shadow(img, 43, FEET, 5)
            stand(img, toned(spr(UP, att)), 43, FEET - hop)
            stand(img, spr(BALL, att), 48, FEET - 17 - hop)

    def back(img, k):  # the pick six: the camera runs with him the length of the field, into the far end zone
        goal = max(30, 118 - k * 8)  # drawn going right, then the whole picture is turned round: he's going left
        d = stadium(img, crowd, dfn, goal, bounce=k if goal == 30 else None)
        x = 22 + k
        if goal == 30:
            flashes(d, k, LO, 19)
            if k < 13:
                d.rectangle([goal - 2, 24, goal + 1, HI], fill=YELLOW)
        chase = 12 - k * 2.5  # the one man with a chance, falling behind
        if chase > -8:
            shadow(img, chase, FEET, 5)
            stand(img, spr(NB_A if k % 2 else NB_B, att), chase, FEET)
        shadow(img, x if goal > 30 else 40, FEET, 5)
        if k < 13:
            stand(img, toned(spr(RUN_A if k % 2 else RUN_B, dfn)), x, FEET)
        else:
            stand(img, toned(spr(UP, dfn)), 40, FEET - k % 2)
            stand(img, spr(BALL, dfn), 45, FEET - 17 - k % 2)
        img.paste(ImageOps.mirror(img))

    shared = cut(throw, 14) + cut(sky, 4, (2, 2, 2, 2)) + cut(jump, 8, (1, 1, 2, 2, 2, 3, 2, 2))
    if six:
        return shared + cut(back, 17) + cut(lambda img, k: hero(img, k, dfn, crowd, 'one', True, DARK), 13)
    return shared + cut(after, 7) + cut(
        lambda img, k: hero(img, k, dfn if picked else att, crowd, 'point' if picked else 'both', not picked, DARK), 13)
