"""Alert animations, drawn in code over the dimmed slide. Each alert is one or more segments of 40 frames or fewer
(75 ms a frame, 3 seconds a segment). Teams fill colour slots, so one animation works for any team.
Players are hand-drawn letter maps (art()) in the style of Matt's reference images."""
import math
from functools import lru_cache
from pathlib import Path
import random
import re
import zlib

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from .font import draw_centered, draw_right, draw_text, fit_name, fit_scale, text_width
from .logos import logo
from .slides import paste as paste_art, so_marks, so_window, team_color, team_colors

FRAME_MS = 75
SEG = 40
WHITE, GRAY, YELLOW, RED, GREEN = (255, 255, 255), (150, 150, 150), (255, 210, 74), (255, 50, 50), (61, 190, 106)
TEAL, CORAL = (47, 211, 176), (255, 122, 89)
BROWN, SKIN, FIELD, ICE = (190, 110, 50), (240, 190, 140), (20, 110, 40), (220, 235, 245)
LO, HI = 2, 61  # drawable area inside the 2-pixel border


def colors(alert):
    """(our colour, other colour), split when the two teams look alike. Always the real teams' colours, fantasy
    plays included (they used to be teal and coral)."""
    return team_colors(alert['team'], alert['other'])


def dim(base):
    return ImageEnhance.Brightness(base.convert('RGB')).enhance(0.22)


def ease(t):
    return 1 - (1 - t) ** 2


# ---------- Building blocks ----------

def big(img, y, text, color, max_scale=3):
    draw_centered(img, y, text, color, fit_scale(text, HI - LO + 1, max_scale))


def small(img, y, text, color):
    """One centred line of the small font. Too wide, it's fitted like a name (to do 28): the last name, else cut."""
    draw_centered(img, y, fit_name(text or '', HI - LO + 1, (1,), 1)[0][0], color)


def band(img, y, h, color, text='', text_color=WHITE, max_scale=2):
    """A full-width banner strip (dark fill in the colour, bright edges) with its text centred on it."""
    d = ImageDraw.Draw(img)
    d.rectangle([LO, y, HI, y + h - 1], fill=tuple(v // 4 for v in color))
    d.line([(LO, y), (HI, y)], fill=color)
    d.line([(LO, y + h - 1), (HI, y + h - 1)], fill=color)
    if text:
        scale = min(fit_scale(text, HI - LO - 1, max_scale), (h - 4) // 5)
        draw_centered(img, y + (h - 5 * scale + 1) // 2, text, text_color, scale)


def fireworks(img, t, palette, spots=((14, 16), (32, 10), (50, 16))):
    """Three bursts, left, middle, right, each starting a little after the last."""
    d = ImageDraw.Draw(img)
    for k, (cx, cy) in enumerate(spots):
        u = t * 1.6 - k * 0.25
        if not 0 < u < 1:
            continue
        r = 2 + ease(u) * 11
        c = palette[k % len(palette)]
        fade = tuple(int(v * (1 - u * 0.7)) for v in c)
        for a in range(12):
            ang = a * math.pi / 6
            for back in (0, 2):
                x, y = cx + (r - back) * math.cos(ang), cy + (r - back) * math.sin(ang) + u * 4
                if LO <= x <= HI and LO <= y <= HI:
                    d.point((x, y), fade if back else WHITE)


def confetti(img, t, palette, seed=7, loop=0):
    """Falling confetti. It moves on every other frame with 30 pieces: frames that repeat cost the GIF almost
    nothing, so the win alerts start fast (group 12). loop: a GIF of this many frames that repeats with no jump
    (the win screen, to do 39): each piece falls a whole 64 or 128 pixels and sways a whole number of times."""
    d = ImageDraw.Draw(img)
    rnd = random.Random(seed)
    t = int(t * loop / 2) / (loop / 2) if loop else int(t * 20) / 20
    for _ in range(30):
        x0, speed, c = rnd.uniform(LO, HI), rnd.uniform(25, 60), rnd.choice(palette)
        if loop:
            speed = 64 if speed < 42 else 128
        y = LO - 5 + (t * speed + rnd.uniform(0, 60)) % 64
        x = x0 + 2 * math.sin((2 * math.pi * 3 * t if loop else t * 9) + x0)
        if LO <= y <= HI:
            d.rectangle([x, y, x + 1, y], fill=c)


def scoreline(img, y, alert):
    """Both teams and scores; tighter versions when three-digit scores won't fit."""
    l, r = alert['left'], alert['right']
    small(img, y, score_text(alert), WHITE)


def score_text(alert):
    l, r = alert['left'], alert['right']
    for text in (f"{l['abbr']} {l['score']}  {r['abbr']} {r['score']}", f"{l['abbr']} {l['score']} {r['abbr']} {r['score']}"):
        if text_width(text) <= HI - LO + 1:
            return text
    return f"{l['score']}-{r['score']}"


def seg(fn, n=SEG):
    return [(fn, i / (n - 1)) for i in range(n)]


def beat(fn, n=14, flash=False):
    """Hold the end of a segment for about a second (14 frames) so the moment lands before the text: the puck in
    the net, the ball in the seats, the catch. flash alternates the last two moments (a goal light blinking)."""
    return seg(lambda img, t: fn(img, 0.96 if flash and int(t * 6) % 2 else 1.0), n)


# ---------- Players (football and baseball) ----------

# Hand-drawn in the style of the football references: black outline, shaded jersey, striped helmet and facemask.
# O outline; J jersey, j its shadow, L its highlight (all from the team colour); W white, w light grey, g grey;
# F skin, f skin shadow, h hair; K cleats, k their shine; B ball, M glove; Y, y keeper's gloves.
INK = (18, 18, 26)


def art(d, x, y, rows, jersey, flip=False, scale=1):
    """Draw a hand-drawn sprite (it carries its own outline); flip mirrors it to face left; scale blows it up."""
    pal = {'O': INK, 'J': jersey, 'j': tuple(int(v * 0.6) for v in jersey),
           'L': tuple(int(v + (255 - v) * 0.35) for v in jersey), 'W': (250, 250, 250), 'w': (190, 195, 205),
           'g': (120, 125, 135), 'F': (240, 185, 140), 'f': (200, 140, 100), 'K': (45, 45, 55), 'k': (150, 155, 165),
           'B': (150, 80, 40), 'M': (130, 75, 35), 'h': (110, 70, 40), 'Y': (250, 215, 40), 'y': (200, 160, 20),
           'P': (40, 40, 60)}
    x, y, k = round(x), round(y), scale
    for r, row in enumerate(rows):
        for col, ch in enumerate(row[::-1] if flip else row):
            if ch != '.':
                d.rectangle([x + col * k, y + r * k, x + col * k + k - 1, y + r * k + k - 1], fill=pal[ch])


def toppled(img, x, y, rows, jersey, angle, flip=False):
    """The sprite at (x, y) tipping over on its feet: angle 0 is standing, 90 flat on his face to the right (negative
    falls to the left). A real fall, instead of swapping to a lying-down sprite, which looked like he deflated."""
    w, h = max(map(len, rows)), len(rows)
    side = 2 * max(w, h)
    spr = Image.new('RGBA', (side, side))
    art(ImageDraw.Draw(spr), side // 2 - w // 2, side // 2 - h, rows, jersey, flip)
    spr = spr.rotate(-angle, Image.NEAREST, center=(side // 2, side // 2))
    sink = round(w / 4 * abs(math.sin(math.radians(angle))))  # lying down, his back is the top: lift him onto the turf
    img.paste(spr, (round(x + w / 2 - side / 2), round(y + h - side / 2 - sink)), spr)


def spun(img, cx, cy, rows, jersey, angle, flip=False):
    """The sprite turned angle degrees about its middle, centred on (cx, cy): someone sent flying, tumbling as he
    goes, still the full player (never swapped for a flat lying-down sprite)."""
    w, h = max(map(len, rows)), len(rows)
    side = 2 * max(w, h)
    spr = Image.new('RGBA', (side, side))
    art(ImageDraw.Draw(spr), side // 2 - w // 2, side // 2 - h // 2, rows, jersey, flip)
    spr = spr.rotate(-angle, Image.NEAREST, center=(side // 2, side // 2))
    img.paste(spr, (round(cx - side / 2), round(cy - side / 2)), spr)


FB_TOP = [  # running right, ball tucked
    '.......OOOOO....',
    '......OJJWJJO...',
    '.....OJJJWJJJO..',
    '.....OJJJJWJJO..',
    '.....OJJJJOwwwO.',
    '.....OjJJJOFFwO.',
    '......OjjJOFFwO.',
    '.......OOjOfFO..',
    '....OOOJJOOOO...',
    '...OLLJJJJJJO...',
    '..OLLJJWWJJJJO..',
    '..OLJJWWJJJJJO..',
    '..OJJJJJJJOFFO..',
    '.OfOJJJJJOBBFO..',
    '.OfOjJJJJOBBBO..',
    '..OOjjJJJJOOO...',
    '....OjJJJJjO....',
]
LEGS = [[  # full stride
    '....OWWWWWWO....',
    '...OWWJWWWWWOO..',
    '..OWWJWWOOWWWWO.',
    '.OWWJWWO..OWWWWO',
    'OWWJWWO....OWWWO',
    'OWJWWO.....OWWO.',
    'OwWWO.....OWWO..',
    'OKkO......OWwO..',
    'OKKO.....OKKKO..',
    'OKKkO....OKKKkO.',
    '.OOO.....OOOOO..',
], [  # legs passing
    '....OWWWWWWO....',
    '....OWWJWWWO....',
    '....OWWJOWWO....',
    '...OWWJWOWWO....',
    '...OWJWWOWWO....',
    '..OWWJWO.OWWO...',
    '..OwWWO..OWwO...',
    '..OKkO...OKKO...',
    '.OKKKO...OKKkO..',
    '.OKKkO...OOOO...',
    '..OOO...........',
]]
FB_FRONT = [  # facing us, ball under his arm
    '.......OOOOO.......',
    '......OJJWJJO......',
    '.....OJJJWJJJO.....',
    '.....OJJJWJJJO.....',
    '.....OJOOOOOJO.....',
    '.....OOwFwFwOO.....',
    '.....OJwFFFwJO.....',
    '......OOwwwOO......',
    '...OOOOOfFfOOOOO...',
    '..OLLLJJJJJJJjjjO..',
    '.OLWLJJJJJJJJJjWjO.',
    '.OLLJJWWWJWWWJJjjO.',
    '.OJJJJJJWJJJWJJjjO.',
    '.OFOJJJJWJJJWJJOFO.',
    'OBBFOJJWJJJWJJJOFO.',
    'OBBBOJJWJJJWJJJOFfO',
    '.OBFOjJJJJJJJJjOFFO',
    '..OOOOWWWWWWWWOOOO.',
    '.....OWWWWWWWWO....',
    '.....OWJWWOWWJO....',
    '.....OWJWO.OWJO....',
    '.....OWJWO.OWJO....',
    '.....OwWWO.OWwO....',
    '.....OJJJO.OJJJO...',
    '.....OWWWO.OWWWO...',
    '....OKKKKO.OKKKKO..',
    '....OKKKkO.OKKKkO..',
    '.....OOOO...OOOO...',
]


DIVE = [  # a tackler laid out, arms reaching for the heels in front of him
    '..............OOOOO.....',
    '.....OOOOOOOOOJJWJJO....',
    '..OOOJJJJJJJJJJJJJwwO...',
    '.OKKWWWWJJJJJJJJjOFFOFFO',
    '.OKKWWWWWjjJJJJOOOOOFFO.',
    '..OOOOOOOOOOOOO....OO...',
]


FB_BLOCK = [  # facing us, both arms straight up: the shot-blocker
    'OFFO...........OFFO',
    'OFFO...........OFFO',
    '.OJO...OOOOO...OJO.',
    '.OJO..OJJWJJO..OJO.',
    '.OJJOOJJJWJJJOOJJO.',
    '..OJOJJJJWJJJJOJO..',
    '..OJOJOOOOOOOJOJO..',
    '..OJOOOwFwFwOOOJO..',
    '..OLJOJwFFFwJOJjO..',
    '..OLLJOOwwwOOJjjO..',
    '..OLJJJJfFfJJJjjO..',
    '..OLJJJJJJJJJJjjO..',
    '..OLJJWWWJWWWJjjO..',
    '..OJJJJJWJJJWJJjO..',
    '..OJJJJJWJJJWJJjO..',
    '...OJJJWJJJWJJjO...',
    '...OjJJWJJJWJJjO...',
    '....OOWWWWWWWOO....',
] + FB_FRONT[18:]


def fb_runner(d, x, y, color, t, flip=False):
    art(d, x, y, FB_TOP + LEGS[int(t * 14) % 2], color, flip)


# ---------- Football ----------

def field(d, color, end_zone=12):
    """Night stadium, then the field from y=26 down: yard lines, and the end zone (this many pixels wide, 0 for
    none) on the right in team colour."""
    rink_back(d, 26, 20)
    d.rectangle([LO, 26, HI, HI], fill=FIELD)
    for x in range(LO + 4, HI - end_zone, 9):
        d.line([(x, 26), (x, HI)], fill=(60, 160, 80))
    if end_zone:
        d.rectangle([HI - end_zone + 1, 26, HI, HI], fill=tuple(v // 2 for v in color))
        d.line([(HI - end_zone, 26), (HI - end_zone, HI)], fill=WHITE)  # the goal line


def football(d, x, y, t, scale=1.0):
    """A brown football with white laces, turning over in a spiral."""
    rx, ry = 3.5 * scale, 2 * scale
    d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=BROWN, outline=INK)
    lace = round(math.sin(t * 40) * rx * 0.4)  # the laces roll round as it spirals
    d.line([(x + lace - 1, y), (x + lace + 1, y)], fill=WHITE)


def run_play(off, dfn, ending, label):
    """A running play up to the hit: the back takes it up the field, a defender squares up. How it ends stays hidden
    until the contact: 'truck' he lowers his shoulder and sends the defender flying; 'fumble' the hit pokes the
    ball loose and the defender dives on it."""
    hit_x = 12  # where they meet
    squared = FB_TOP[:12] + [r.replace('B', 'J').replace('F', 'J') for r in FB_TOP[12:]] + LEGS[1]
    no_ball = [r.replace('B', 'J') for r in FB_TOP]

    def approach(img, t):  # both running at each other: the back from the left, the tackler in from the right
        d = ImageDraw.Draw(img)
        field(d, off)
        art(d, HI + 2 - (HI + 2 - hit_x - 14) * t, 32, no_ball + LEGS[int(t * 14 + 1) % 2], dfn, flip=True)
        fb_runner(d, LO - 16 + (hit_x + 2 - LO + 16) * t, 32, off, t)

    def impact(d, x, y, t):
        """The pop: a starburst at the contact point."""
        r = 3 + 6 * min(1, t / 0.1)
        for a in range(8):
            ang = a * math.pi / 4 + 0.3
            d.line([(x + 2 * math.cos(ang), y + 2 * math.sin(ang)), (x + r * math.cos(ang), y + r * math.sin(ang))],
                   fill=WHITE if a % 2 else YELLOW)

    def fumble(img, t):
        d = ImageDraw.Draw(img)
        field(d, off)
        shake = (1 if int(t * 40) % 2 else -1) if t < 0.12 else 0
        art(d, hit_x + 4 + shake, 32 + (4 if t > 0.4 else 0), no_ball + LEGS[0], off)  # stood up, ball gone
        u = min(1, t / 0.45)  # the ball squirts out, up and forward, and bounces
        bx_end = hit_x + 14 + 22
        bx = hit_x + 14 + 22 * u
        by = 44 - 18 * math.sin(u * math.pi) if t < 0.45 else 56 - 3 * abs(math.sin((t - 0.45) * 25)) * (1 - t)
        # the defender: squared up, then a real dive for the ball (feet off the ground, an arc, chest first onto it),
        # a puff of dust as he lands, then up with it, both arms raised
        w, h = max(map(len, squared)), len(squared)
        stand = (hit_x + 15 + w / 2, 32 + h / 2)
        land = (bx_end - 3, 49)
        if t < 0.35:
            art(d, hit_x + 15, 32, squared, dfn, flip=True)
            football(d, bx, by, t * 3)
        elif t < 0.6:
            u = (t - 0.35) / 0.25
            football(d, bx, by, t * 3)
            spun(img, stand[0] + (land[0] - stand[0]) * u, stand[1] + (land[1] - stand[1]) * u - 8 * math.sin(math.pi * u),
                 squared, dfn, 85 * ease(u))
        elif t < 0.7:  # on it
            spun(img, land[0], land[1], squared, dfn, 85)
            if t < 0.66:
                for px, py in ((-12, 6), (-8, 7), (10, 6), (14, 7), (-4, 8), (6, 8)):
                    d.point((land[0] + px, land[1] + py), (170, 170, 150))
        else:  # up with it
            ux, uy = land[0] - 9, 32
            art(d, ux, uy, FB_BLOCK, dfn)
            football(d, ux + 16, uy - 2, 0)
        if t < 0.25:
            impact(d, hit_x + 17, 44, t)
        if t > 0.72:
            d.rectangle([LO, LO, HI, 13], fill=(8, 12, 40))
            big(img, 3, 'FUMBLE!', RED if int(t * 16) % 2 else WHITE, 2)

    def rush(img, t):
        """The rushing TD in one go: the back never slows, lowers his shoulder through the defender at HIT, and runs
        on into the end zone; the defender is shoved off the top right corner, never seen on the ground."""
        d = ImageDraw.Draw(img)
        field(d, off)
        HIT = 0.44
        rx = LO - 16 + 66 * t  # one steady speed from the left edge into the end zone
        shake = (1 if int(t * 80) % 2 else -1) if HIT <= t < HIT + 0.05 else 0
        if t < HIT + 0.02:  # squared up, waiting for him
            art(d, hit_x + 16 + shake, 32, squared, dfn, flip=True)
        else:
            u = (t - HIT - 0.02) / 0.25
            if u < 1.4:
                spun(img, hit_x + 26 + 46 * u, 44 - 38 * u + 8 * u * u, squared, dfn, -320 * u, flip=True)
        fb_runner(d, rx + shake, 33 if HIT <= t < HIT + 0.05 else 32, off, t)  # the shoulder dip at the hit
        if HIT <= t < HIT + 0.12:
            impact(d, hit_x + 17, 41, t - HIT)
        if t > 0.85:
            big(img, 4, label, YELLOW, 2)

    if ending == 'truck':
        return seg(rush, 40) + beat(rush, 8)
    return seg(approach, 22) + seg(fumble, 34) + beat(fumble)


def td_run(alert, label):
    """He takes it up the field, lowers his shoulder and runs straight over a defender, then into the end zone."""
    c, other = colors(alert)
    return run_play(c, other, 'truck', label) + _end(celebrate(alert, label))


def pass_play(off, dfn, ending, label, flight_view=True, only_arrive=False, run_in=False):
    """A pass play up to the catch: the quarterback drops back and lets it fly, the view follows the ball, the
    receiver runs under it with the cornerback on his hip. How it ends stays hidden till the last moment: 'catch'
    he hauls it in as the cornerback falls; 'pick' the cornerback jumps the route and takes it."""
    no_ball = [r.replace('B', 'J') for r in FB_TOP]

    def drop(img, t):
        d = ImageDraw.Draw(img)
        field(d, off, end_zone=0)  # midfield: the end zone is 40 yards away
        cocked = 0.35 < t < 0.8
        top = FB_TOP if t < 0.8 else no_ball
        arm = ['..OLJJJJJJO.OFF.', '..OLJJJJJJOFFO..', '..OJJJJJJJOOO...'] if cocked else top[11:14]
        x = 24 - 6 * ease(min(1, t / 0.35))  # drops back
        art(d, x, 32, top[:11] + arm + top[14:] + LEGS[1], off)
        if cocked:
            football(d, x + 14, 41, 0)  # up by his ear
        if t >= 0.8:  # released
            u = (t - 0.8) / 0.2
            football(d, x + 16 + u * 30, 40 - u * 24, t)

    def flight(img, t):
        d = ImageDraw.Draw(img)
        field(d, off, end_zone=0)
        shift = int(t * 90) % 9  # the field rushes by underneath
        d.rectangle([LO, 26, HI, HI], fill=FIELD)
        for x in range(LO - shift + 9, HI, 9):
            d.line([(x, 26), (x, HI)], fill=(60, 160, 80))
        football(d, 32, 14 - math.sin(t * math.pi) * 6 + t * 6, t, 1.3)

    def arrive(img, t):
        d = ImageDraw.Draw(img)
        field(d, off, end_zone=26 if only_arrive or run_in else 12)  # the new scene: a deep end zone
        rx = 30 + 12 * ease(t)
        cx = rx - 17 + (8 * ease((t - 0.45) / 0.15) if ending in ('pick', 'int') and t > 0.45 else 0)
        if ending == 'catch':
            caught = t > 0.6
            if t < 0.55:  # the cornerback, a step behind, trying to keep up
                art(d, cx, 30, no_ball + LEGS[int(t * 14 + 1) % 2], dfn)
            else:  # beaten as the ball arrives: he dives at the receiver's heels and lands face first behind him
                fall = min(1, (t - 0.55) / 0.15)
                toppled(img, rx - 22 - 12 * fall, 30, no_ball + LEGS[1], dfn, 88 * fall ** 2)
            art(d, rx, 32, (FB_TOP if caught else no_ball) + LEGS[int(t * 14) % 2], off)
            if caught:
                big(img, 4, label, YELLOW, 2)
        else:
            caught = t > 0.6
            rx = min(rx, 34 + 4 * t)  # the receiver pulls up as it's taken from in front of him
            art(d, rx, 32 + (2 if caught else 0), no_ball + LEGS[int(t * 14) % 2 if not caught else 1], off)
            leap = 7 * math.sin(min(1, max(0, t - 0.45) / 0.3) * math.pi)  # the cornerback cuts in front and rises
            if ending == 'int':  # with the ball: turned round, two steps, then down on one knee holding it (no return)
                px = cx if t < 0.6 else cx + 4 - 10 * min(1.0, (t - 0.6) / 0.2)
            else:
                px = cx if t < 0.6 else cx + 4 - 70 * (t - 0.6)  # with the ball: turned round and gone the other way
            art(d, px, 30 - leap, (FB_TOP if caught else no_ball) + LEGS[int(t * 14 + 1) % 2], dfn, flip=t > 0.6)
            if caught:
                d.rectangle([LO, LO, HI, 13], fill=(8, 12, 40))
                big(img, 3, 'PICKED OFF!', YELLOW if int(t * 16) % 2 else WHITE, 2)
        if not caught:
            u = t / 0.6
            tx = rx + 11 if ending == 'catch' else cx + 11
            football(d, LO + (tx - LO) * u, 6 + (45 - 6) * u, t)

    def runin(img, t):  # receiver and cornerback in from the left, stride for stride, before the ball comes
        d = ImageDraw.Draw(img)
        field(d, off, end_zone=26)
        rx = LO - 20 + (30 - LO + 20) * t
        art(d, rx - 17, 30, no_ball + LEGS[int(t * 14 + 1) % 2], dfn)
        art(d, rx, 32, no_ball + LEGS[int(t * 14) % 2], off)

    if only_arrive or run_in:  # the new alerts: the run-in, then the decisive moment (the ball in, the catch)
        return (seg(runin, 14) if run_in else []) + seg(arrive, 26)
    return seg(drop, 24) + (seg(flight, 16) if flight_view else []) + seg(arrive, 26) + beat(arrive)


def td_pass(alert, label):
    """A pass play that ends in the end zone, the receiver hauling it in."""
    c, other = colors(alert)
    return pass_play(c, other, 'catch', label) + celebrate(alert, label)


def celebrate(alert, label):
    """The scorer facing us, ball under his arm, fireworks behind him."""
    c, _ = colors(alert)

    def party(img, t):
        d = ImageDraw.Draw(img)
        fireworks(img, t, [c, YELLOW, WHITE], spots=((12, 34), (52, 30), (32, 40)))
        big(img, 4, label, c if label != 'TOUCHDOWN' else YELLOW, 2)
        lines = [x for x in (alert.get('player'), alert.get('sub')) if x]
        for n, line in enumerate(lines):
            small(img, 15 + n * 7, line, c if n == 0 and alert.get('player') else WHITE)
        art(d, 22, 33 - int(abs(math.sin(t * 8)) * 3), FB_FRONT, c)  # bouncing
    return seg(party, 30)  # the last frame is then held as a still


def td_return(alert):
    """Close-up: the returner flies past would-be tacklers, speed lines streaming, yards counting up."""
    c, other = colors(alert)
    yards = alert.get('yards') or 0
    back = alert.get('sub') in ('PICK SIX', 'FUMBLE RETURN')  # the defense scores at the other end: run it leftward

    def facing(img):
        if back:
            img.paste(ImageOps.mirror(img))

    def burst(img, t):
        d = ImageDraw.Draw(img)
        d.rectangle([LO, LO, HI, HI], fill=(10, 60, 25))
        rnd = random.Random(int(t * 40))
        for _ in range(16):
            y, x = rnd.randint(LO, HI), rnd.randint(LO, HI)
            d.line([(x, y), (x - rnd.randint(4, 12), y)], fill=(60, 160, 80))
        people = [(12 + k * 22, HI + 10 - ((t * 140 + k * 45) % 110), other, True) for k in range(2)]  # tacklers
        people.append((20 + int(math.sin(t * 20)), 24, c, False))
        for y, x, color, flip in sorted(people):  # further up the screen is further away: drawn first
            fb_runner(d, x, y, color, t + y / 50, flip=flip)
        facing(img)
        d.rectangle([LO, LO, LO + 29, LO + 7], fill=(10, 30, 15))
        draw_text(img, (LO + 1, LO + 1), f'{int(yards * ease(t)):>3} YDS', YELLOW)
    def score(img, t):  # out of the close-up: he crosses the goal line, the last man diving at his heels
        d = ImageDraw.Draw(img)
        field(d, c, end_zone=21)  # closer in: a wider end zone, so he ends all the way in it
        x = LO - 14 + 57 * ease(t)
        dx = x - 26 + 10 * min(1, t * 1.6)
        chaser = [r.replace('B', 'J') for r in FB_TOP] + LEGS[int(t * 14) % 2 if t < 0.45 else 1]
        if t < 0.45:
            art(d, dx, 32, chaser, other)
        else:  # dives at his heels and goes down face first, a real fall
            fall = min(1, (t - 0.45) / 0.15)
            toppled(img, dx - 6 * fall, 32, chaser, other, 88 * fall ** 2)
        fb_runner(d, x, 32, c, t)
        facing(img)
        if t > 0.75:
            big(img, 4, 'TOUCHDOWN', YELLOW, 2)

    opening = pass_play(other, c, 'pick', '', run_in=True) if alert.get('sub') == 'PICK SIX' else \
        run_play(other, c, 'fumble', '') if alert.get('sub') == 'FUMBLE RETURN' else []  # how the ball changed hands
    if alert.get('sub') == 'PICK SIX':  # kept within the Pixoo's 60 frames at every other frame: from the pick
        return opening + seg(score, 24) + _end(celebrate(alert, 'TOUCHDOWN'))  # straight to the score
    return opening + seg(burst, 30) + seg(score, 24) + _end(beat(score) + celebrate(alert, 'TOUCHDOWN'))


def uprights(img, flash=False, home=None):
    """Behind the kicker, looking at the goalposts: night stadium, the home team's end zone with its name in it
    (to do 37), the goal line, the field, thick yellow posts on a curved base at the back of the end zone."""
    d = ImageDraw.Draw(img)
    rink_back(d, 36, 26)
    d.rectangle([LO, 36, HI, HI], fill=FIELD)
    for y in (50, 59):  # yard lines running away from us
        d.line([(LO, y), (HI, y)], fill=(60, 160, 80))
    if home:
        zone = team_color(home['colors'])
        d.rectangle([LO, 36, HI, 45], fill=zone)
        small(img, 39, home.get('name') or home['abbr'], tuple((v + 255) // 2 for v in zone))  # a light tint
    d.line([(LO, 46), (HI, 46)], fill=WHITE)  # the goal line
    color = WHITE if flash else YELLOW
    d.rectangle([31, 30, 33, 44], fill=color)  # the base post
    d.rectangle([20, 29, 44, 31], fill=color)  # crossbar
    d.rectangle([20, 4, 22, 31], fill=color)  # uprights
    d.rectangle([42, 4, 44, 31], fill=color)


BLOCK_AT = 0.33  # how far into the kick the blocker gets there: the ball all but at the bar, headed in
CROSSBAR_AT = 0.7  # when a kick that hits the crossbar comes down onto it
UPRIGHT_AT = 0.6  # when a kick that hits an upright gets to it


def kick_label(label):
    """'52 YD FIELD GOAL' -> ('FIELD GOAL', '52 YARDS'): too wide for the screen on one line."""
    m = re.match(r'(\d+) YD (.+)', label or '')
    return (m[2], f'{m[1]} YARDS') if m else (label, '')


def kicked_ball(d, x, y, scale, turn=0.0):
    """A kicked football seen from behind: standing up and down, laces showing, not lying sideways like a pass,
    and tumbling end over end: tall, then nearly round as an end turns toward us, then tall again (turn: radians)."""
    rx = 2 * scale
    ry = rx + (1.5 * scale) * abs(math.cos(turn))
    d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=BROWN, outline=INK)
    if ry >= 2.5 and math.cos(turn) > 0.3:  # the laces only while their side is toward us
        d.line([(x, y - 1), (x, y + 1)], fill=WHITE)


def kick(alert, label, outcome):
    """Field goal or extra point, from behind the kicker. outcome: good, WIDE LEFT, WIDE RIGHT, SHORT, HIT UPRIGHT,
    HIT CROSSBAR, MISS or BLOCKED. Every kick starts the same, ball rising straight at the posts, so nobody can
    tell how it ends until it does (except HIT UPRIGHT: off line from the kick, so the doink isn't a jump); BLOCKED: a defender dives in from off the left edge and gets a hand on it."""
    c, other = colors(alert)

    side = -1 if zlib.crc32(str(alert.get('text') or alert.get('player') or label).encode()) % 2 else 1  # crossbar

    def fly(img, t):
        d = ImageDraw.Draw(img)
        doink = (outcome == 'HIT CROSSBAR' and CROSSBAR_AT <= t < CROSSBAR_AT + 0.04
                 or outcome == 'HIT UPRIGHT' and UPRIGHT_AT <= t < UPRIGHT_AT + 0.04)
        uprights(img, flash=(outcome == 'good' and t > 0.7 and int(t * 20) % 2 == 0) or doink,
                 home=next((s for s in (alert['left'], alert['right']) if s.get('home')), None))
        x, y, size = 32, 56 - 44 * ease(t), 4 - 2 * t  # flies away from us and shrinks
        if outcome == 'BLOCKED':
            hit_y = 56 - 44 * ease(BLOCK_AT)  # all but at the bar, headed straight between the posts
            # the blocker flies in arms first from off the left edge, on screen only a moment before his hands meet
            # the ball, then carries on across and drops out of view
            if t <= BLOCK_AT:
                bx, by, ang = 18 + (t - BLOCK_AT) * 720, hit_y + 3, 75
            else:
                k = t - BLOCK_AT
                bx, by, ang = 18 + 100 * k, hit_y + 3 + 160 * k * k, 75 + 60 * k
                u = min(1.0, k / 0.3)  # swatted: back down toward us and off to the right
                x, y, size = 32 + 34 * u, hit_y + 50 * u * u, 4 - 2 * BLOCK_AT + u
            if t > BLOCK_AT - 0.06:
                spun(img, bx, by, FB_BLOCK, other, ang)
            if BLOCK_AT <= t < BLOCK_AT + 0.06:  # the smack
                for px, py in ((-3, -3), (3, -3), (-4, 1), (4, 1), (0, -4)):
                    d.point((32 + px, hit_y + py), YELLOW)
        elif outcome in ('WIDE LEFT', 'MISS'):  # no reason given: it clearly misses, the same as wide left
            x -= 18 * t ** 2
        elif outcome == 'WIDE RIGHT':
            x += 18 * t ** 2
        elif outcome == 'SHORT':  # runs out of height below the bar and lands on the grass in front of the post
            if t < 0.85:
                y = 94.1 * t * t - 94.1 * t + 56
            else:
                y = 44 - (3 * math.sin(math.pi * (t - 0.85) / 0.1) if t < 0.95 else 0)  # one small bounce
        elif outcome == 'HIT CROSSBAR' and t > 0.55:  # up well above the bar, then down onto it, then off to the side
            top = 56 - 44 * ease(0.55)
            if t < CROSSBAR_AT:
                y = top + (27 - top) * ((t - 0.55) / (CROSSBAR_AT - 0.55)) ** 2  # dropping onto the top of the bar
            else:
                k = (t - CROSSBAR_AT) / (1 - CROSSBAR_AT)
                x = 32 + side * 30 * k  # off the bar and away past an upright
                y = 27 - 9 * k + 45 * k * k
                if t < CROSSBAR_AT + 0.05:
                    for px, py in ((-4, -2), (4, -2), (-3, -4), (3, -4), (0, -5)):
                        d.point((32 + px, 28 + py), YELLOW)
            size = 4 - 2 * min(t, CROSSBAR_AT)
        elif outcome == 'HIT UPRIGHT':  # off line from the kick, drifting right onto the post, then doink and down
            if t < UPRIGHT_AT:
                x = 32 + 9.5 * t / UPRIGHT_AT
            else:
                k = t - UPRIGHT_AT
                x, y = 41.5 - 15 * k, 56 - 44 * ease(UPRIGHT_AT) + 60 * k
                size = 4 - 2 * UPRIGHT_AT
                if k < 0.05:
                    for px, py in ((2, -3), (2, 3), (-2, -4), (-2, 4)):
                        d.point((43 + px, 19 + py), WHITE)
        kicked_ball(d, x, y, size / 2, t * 14)  # end over end, about three times a second
    result = 'GOOD!' if outcome == 'good' else 'BLOCKED!' if outcome == 'BLOCKED' else 'NO GOOD'

    def say(img, t):
        if t > 0.25 or int(t * 16) % 2:
            big(img, 14, result, GREEN if outcome == 'good' else RED, 3)
        what, dist = kick_label(label)
        big(img, 34, what, other if outcome == 'BLOCKED' else c, 2)  # a block is the other team's moment
        if dist and outcome == 'good':
            small(img, 48, dist, WHITE)
        if outcome == 'BLOCKED' and alert.get('player'):
            small(img, 48, alert['player'], WHITE)
        elif outcome not in ('good', 'BLOCKED') and alert.get('reason'):
            small(img, 48, outcome, WHITE)
        elif alert.get('sub') and label != alert.get('sub'):
            small(img, 48, alert['sub'], WHITE)
    return seg(fly, 40) + _end(beat(fly) + seg(say, 30))


def blocked_kick(alert, label):
    """The same kick as every field goal, until a defender dives in from the side and blocks it."""
    return kick(alert, label, 'BLOCKED')


def turnover(alert):
    """An interception or a fumble: the same opening as a pass or a run, so it could still be a touchdown, until
    the ball changes hands. Then who took it."""
    c, other = colors(alert)  # c: the defense that took it
    play = pass_play(other, c, 'int', '', run_in=True) if alert.get('sub') == 'INTERCEPTION' else run_play(other, c, 'fumble', '')
    return play + _end(banner(alert, c, [alert.get('sub', ''), alert.get('player', '')]))


def safety(alert):
    """The ball carrier backs into his own end zone and gets flattened there: two points the other way."""
    c, other = colors(alert)
    no_ball = [r.replace('B', 'J') for r in FB_TOP]

    def tackle(img, t):
        d = ImageDraw.Draw(img)
        field(d, other, end_zone=22)  # his own end zone
        cx = 34 + 10 * min(1, t / 0.5)  # backpedalling with the ball
        dx = LO - 16 + (cx - 12 - LO + 16) * min(1, t / 0.5)  # the defender closing in
        if t < 0.5:
            art(d, cx, 32, FB_TOP + LEGS[int(t * 14) % 2], other, flip=True)
            art(d, dx, 32, no_ball + LEGS[int(t * 14 + 1) % 2], c)
        else:  # the hit: the tackler drives through him, and both go down in the end zone (a real fall, not flat sprites)
            fall = min(1, (t - 0.5) / 0.12)
            toppled(img, cx - 14, 32, FB_TOP + LEGS[1], other, 85 * fall ** 2, flip=True)  # knocked flat on his back
            toppled(img, cx - 24 + 3 * fall, 32, no_ball + LEGS[1], c, 48 * fall ** 2)  # driving into him, still up on
            # his knees at an angle: two bodies, not one flat heap
            if t < 0.6:
                for ox, oy in ((0, -4), (3, -2), (-3, -3), (1, 2)):
                    d.point((cx + ox, 46 + oy), YELLOW)
        if t > 0.6:
            d.rectangle([LO, LO, HI, 13], fill=(8, 12, 40))
            big(img, 3, 'SAFETY', YELLOW, 2)

    def stamp(img, t):
        big(img, 12, 'SAFETY', c, 3)
        big(img, 36, '+2', YELLOW, 3)
        small(img, 54, alert['team']['abbr'], c)
    return seg(tackle, 32) + _end(beat(tackle) + seg(stamp, 30))


def banner(alert, color=None, lines=None, flash=True):
    """Generic alert: a full-width banner with the label, then detail lines. Every kind falls back to this."""
    c = color or colors(alert)[0]
    lines = lines if lines is not None else [alert.get('sub', ''), alert.get('player', '')]

    def show(img, t):
        slide = int((1 - ease(min(1, t * 4))) * 64)
        lit = not flash or t > 0.3 or int(t * 20) % 2
        band(img, 10 - slide, 20, c, alert['label'] if lit else '')
        y = 36
        for line in lines:
            if line:
                small(img, y, line, YELLOW if y == 36 else c)
                y += 8
    return seg(show)


def red_zone(alert):
    """Inside the 20: the runner with the ball, the end zone ahead glowing red."""
    c, _ = colors(alert)

    def show(img, t):
        d = ImageDraw.Draw(img)
        field(d, c, end_zone=20)
        if int(t * 8) % 2:
            d.rectangle([HI - 19, 26, HI, HI], fill=(150, 20, 20))  # the end zone pulses red
        d.line([(HI - 40, 26), (HI - 40, HI)], fill=WHITE)  # the 20
        draw_text(img, (HI - 46, 28), '20', WHITE)
        fb_runner(d, 6 + 8 * ease(t), 32, c, t)
        band(img, 2, 14, RED, 'RED ZONE' if int(t * 8) % 2 == 0 else '', max_scale=1)
        d.rectangle([LO, 16, HI, 23], fill=(0, 0, 0))  # its own strip: no yard line or red end zone through it
        small(img, 17, alert.get('player') or alert['team']['abbr'], c)
    return seg(show)


# ---------- Hockey ----------

# Hockey players are hand-drawn further down (HK_*), from the style references in assets/style-refs.
STICK, PUCK, NET_RED, MESH = (150, 95, 45), (10, 10, 10), (230, 30, 30), (170, 170, 170)
RINK_ICE, RINK_RED, CREASE, BOARDS = (235, 240, 245), (220, 30, 30), (120, 170, 230), (110, 110, 110)
MITT, BAT, DIRT, GRASS, GRASS2 = (130, 75, 35), (215, 165, 95), (170, 115, 65), (30, 120, 50), (40, 140, 60)
def rink_back(d, ice_y, crowd_to=15, boards=0):
    """Dark arena with a few crowd lights, the boards (this many pixels tall) with a yellow kick plate, then the ice."""
    rnd = random.Random(3)
    d.rectangle([LO, LO, HI, ice_y - 1], fill=(8, 12, 40))
    for _ in range(26):
        x, y = rnd.randrange(LO, HI - 2), rnd.randrange(LO, crowd_to)
        d.line([(x, y), (x + 2, y)], fill=rnd.choice([(230, 190, 40), (200, 40, 40), (40, 90, 200), (200, 200, 200)]))
    if boards:
        d.rectangle([LO, ice_y - boards - 1, HI, ice_y - 2], fill=BOARDS)
        d.line([(LO, ice_y - 1), (HI, ice_y - 1)], fill=YELLOW)  # kick plate
    d.rectangle([LO, ice_y, HI, HI], fill=RINK_ICE)


HK_GOALIE = [  # front-on, like the goalie reference: mask and cage, big striped pads, blocker and glove
    '.........OOOOOOOO.........',
    '........OWWWWWWWWO........',
    '.......OWWWwJJwWWWO.......',
    '.......OWWKgKgKgWWO.......',
    '.......OWWgKgKgKWWO.......',
    '.......OWWKgKgKgWWO.......',
    '........OWWgKgKWWO........',
    '....OOOOOOwWWWWwOOOOOO....',
    '...OLLJJJJJJJJJJJJJJjjO...',
    '..OLLJJJJJJJJJJJJJJJJjjO..',
    '.OLJJWWJJJJJJJJJJJJJWWJjO.',
    '.OJJJWWJJJJJJJJJJJJJWWJjO.',
    'OWWWOJJJJJJJJJJJJJJJJOWWWO',
    'OWWwOJJWWWWWWWWWWWWJJOWWWWO'[:26],
    'OWWwOJJJJJJJJJJJJJJJJOWwWWO'[:26],
    'OWWWOjjjjjjjjjjjjjjjjOWWWO',
    '.OOO.OjjjjjjjjjjjjjjO.OOO.',
    '...OOWWWWWWWOOWWWWWWWOO...',
    '..OWWWWWWWWWOOWWWWWWWWWO..',
    '..OWwwwwwwWWOOWWwwwwwwWO..',
    '..OWWWWWWWWWOOWWWWWWWWWO..',
    '..OWJJJJJJJWOOWJJJJJJJWO..',
    '..OWWWWWWWWWOOWWWWWWWWWO..',
    '..OWwwwwwwWWOOWWwwwwwwWO..',
    '..OWWWWWWWWWOOWWWWWWWWWO..',
    '.OWWWWWWWWWWOOWWWWWWWWWWO.',
    '.OKKKKKKKKKKO.OKKKKKKKKKO.',
    '..OOOOOOOOOO...OOOOOOOOO..',
]
HK_SKATER = [  # side-on, facing right: helmet and visor, gloves on the stick
    '.......OOOOO........',
    '......OJJJJJO.......',
    '.....OJJJJJJJO......',
    '.....OJJJJJwwwO.....',
    '.....OjJJJOFFFO.....',
    '......OjjOFFFO......',
    '....OOOOJJOOO.......',
    '...OLLJJJJJJJO......',
    '..OLLJJJJJJJJJO.....',
    '..OLJJWWJJJJJJjO....',
    '..OJJJJJJJJJJjjjO...',
    '..OJJJJJJJJJJOKKO...',
    '..OWWWWWWWWWWOKKO...',
    '...OJJJJJJJJjOOO....',
    '...OPPPPPPPPPO......',
    '...OPPPPPPPPPO......',
]
HK_STRIDE = [[
    '...OJJJO..OJJJO.....',
    '..OJJJO....OJJJO....',
    '..OWWWO....OWWWO....',
    '.OJJJO......OJJJO...',
    '.OKKKKO.....OKKKKO..',
    'OWWWWWO....OWWWWWO..',
    '.OOOOO......OOOOO...',
    '....................',
], [
    '....OJJJOJJJO.......',
    '....OJJJOJJJO.......',
    '....OWWWOWWWO.......',
    '....OJJJOJJJO.......',
    '...OKKKKOKKKKO......',
    '..OWWWWWWWWWWWO.....',
    '...OOOOOOOOOOO......',
    '....................',
]]
HK_GOALIE_SAD = ['.' * 26] + HK_GOALIE[:7] + HK_GOALIE[8:]  # head down


LAMP = [  # an arena goal light: a red dome on a grey base
    '...OOOO...',
    '..ORRRRO..',
    '.ORRRRRRO.',
    '.ORRRRRRO.',
    'ORRRRRRRRO',
    'OggggggggO',
    'OddddddddO',
    '.OOOOOOOO.',
]


def goal_lamp(d, x, y, on, t, rows=LAMP, clear=True):
    """The goal light. Off: a dark red dome. On: bright red, a white beacon stripe sweeping across it like the
    turning lamp inside, and rays flaring round it."""
    w, h = len(rows[0]), len(rows)
    sweep = 1 + int(t * 40) % (w - 2)  # the column the beacon is pointing out of
    cx, cy = x + (w - 1) / 2, y + h // 3
    if on and clear:  # in front of the crowd: clear the lights behind it, then a red halo, so the lamp stands out
        reach = w // 2 + 4
        d.ellipse([cx - reach, cy - reach, cx + reach, cy + reach // 2 + 2], fill=(8, 12, 40))
        d.ellipse([x - 1, y - 2, x + w, y + h - 2], fill=(110, 15, 15))
    pal = {'O': INK, 'g': (150, 150, 160), 'd': (90, 90, 100)}
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == 'R':
                color = ((255, 240, 210) if abs(c - sweep) <= 1 else (255, 45, 35)) if on else (100, 20, 20)
            elif ch in pal:
                color = pal[ch]
            else:
                continue
            d.point((x + c, y + r), color)
    if on:  # the glow
        reach = w // 2 + 3 + int(t * 20) % 2
        for k in range(8):
            if k in (5, 6, 7) or (k + int(t * 20)) % 2:  # flicker; nothing pointing down into the base
                continue
            ang = math.pi + k * math.pi / 4
            x1, y1 = cx + reach * math.cos(ang), cy + reach * math.sin(ang)
            d.line([(cx + (reach - 2) * math.cos(ang), cy + (reach - 2) * math.sin(ang)), (x1, y1)],
                   fill=(255, 70, 50))


# ---------- Hockey's replays: the goal and the penalty shot (Matt's sign-off on the mock-ups, 2026-11-14, to do 48) ----------
# Cut like basketball's: a shot of the play, the close-up straight on at Matt's goalie (twice size, slow motion) for
# the moment the puck beats him or he gloves it, then the net straight on and wide for what follows.
# A goalie in his stance is as tall as the net (6 by 4 feet), so his mask comes up to the crossbar in both views.

HK_RIM = (205, 210, 225)  # the puck's lit edge: a black puck is an LED turned off, so on the dark net it needs one
HK_NET_DARK, HK_MESH = (14, 16, 26), (120, 125, 138)
HK_BAR, HK_POST = 10, 55  # the close-up: the crossbar's top row, the right post's left column
HK_CORNER = (49, 19)  # the close-up's top corner: over his glove, under the bar, inside the post
HK_NET = (14, 49, 23, 46)  # the wide net: left, right, top, the goal line
HK_PLANTED = [  # the shooting stance: skates wide apart, knees bent, both blades on the ice
    '..OJJJJO..OJJJJO....',
    '.OJJJO......OJJJO...',
    '.OWWWO......OWWWO...',
    'OJJJO........OJJJO..',
    'OKKKKO.......OKKKKO.',
    'OWWWWWO.....OWWWWWO.',
    '.OOOOO.......OOOOO..',
    '....................',
]
HK_DRIVE = [  # the follow-through: his weight over the bent front knee, the back skate kicked up off the ice behind
    '...OJJJO..OJJJJO....',
    '.OOJJJO.....OJJJO...',
    'OKOWWO......OWWWO...',
    'OKKJO........OJJJO..',
    'OWWO.........OKKKKO.',
    '.OO.........OWWWWWO.',
    '.............OOOOO..',
    '....................',
]
HK_CHEER = [  # the scorer side-on, both arms up, his stick held over his head (HK_SKATER's body)
    '.BBBBBBBBBBBBBBBBBB.',
    '..OWWO......OWWO....',
    '..OWWO.OOOOO.OWWO...',
    '..OJJOOJJJJJOOJJO...',
    '..OJJOJJJJJJJOJJO...',
    '..OJJOJJJJJwwwOJO...',
    '..OJJOjJJJOFFFOJO...',
    '..OJJJOjjOFFFOJJO...',
    '..OLJJJOJJOOOJJJO...',
    '...OLJJJJJJJJJJO....',
    '...OJJWWJJJJJJjO....',
    '...OJJJJJJJJJjjO....',
    '...OWWWWWWWWWWWO....',
    '...OJJJJJJJJJjO.....',
    '...OPPPPPPPPPO......',
    '...OPPPPPPPPPO......',
]
HK_ABOVE = [  # a skater from above, heading up the ice: helmet, shoulders, gloves forward
    '..OWO..',
    '.OOJOO.',
    'OJJJJJO',
    'OJJWJJO',
    'OJJJJJO',
    '.OOOOO.',
]
HK_GOALIE_ABOVE = [  # the goalie from above, facing down the ice: pads and gloves spread wide, the mask in the middle
    '..OOOOOOOOO..',
    '.OJJJJJJJJJO.',
    'OWWJJJWJJJWWO',
    'OWWWOJWJOWWWO',
    '.OOO.OOO.OOO.',
]
HK_BOTTLE = ['.cc.', '.cc.', 'WWWW', 'WWWW', 'JJJJ', 'WWWW', 'WWWW', 'WWWW']  # the water bottle on top of the net


def hk_crowd(img, y0, y1, c, other, big=False, bounce=None):
    """The penalty box's fans behind the glass. bounce (a frame number): they're up, every other pair hopping."""
    pb_crowd(ImageDraw.Draw(img), y0, y1, c, other, big=big)
    if bounce is not None:
        w = 4 if big else 2
        for x in range(LO, HI + 1, w):
            if (x // w + bounce // 2) % 2:
                img.paste(img.crop((x, y0 + 1, min(x + w, HI + 1), y1 + 1)), (x, y0))


def hk_glass(d, top, bottom):
    d.line([(LO, top), (HI, top)], fill=PB_POST)
    for x in range(LO + 5, HI, 12):
        d.line([(x, top), (x, bottom)], fill=PB_POST)


def red_wash(img, k):
    """The goal light sweeping the building: the whole picture washed red, stronger every other pair of frames. The
    goal's flash is this, not a white one."""
    img.paste(Image.blend(img, Image.new('RGB', img.size, (255, 25, 25)), 0.34 if (k // 2) % 2 == 0 else 0.12))


def hk_puck(d, x, y, r):
    """The puck up close, seen a little from above: a dark disc with a lit edge."""
    d.ellipse([x - r, y - r * 0.6, x + r, y + r * 0.6], fill=(34, 34, 42), outline=HK_RIM)
    if r >= 3:
        d.ellipse([x - r + 1, y - r * 0.6 - 1, x + r - 1, y + r * 0.2], fill=(74, 74, 90), outline=HK_RIM)


def hk_bottle(img, x, y, c, turn=0):
    """The water bottle, its band in the scoring team's colour, turned in quarter turns as it tumbles."""
    b = Image.new('RGBA', (4, 8))
    for r, row in enumerate(HK_BOTTLE):
        for k, ch in enumerate(row):
            if ch != '.':
                b.putpixel((k, r), {'c': (60, 60, 70), 'W': (240, 240, 245), 'J': c}[ch] + (255,))
    b = b.rotate(90 * (turn % 4), expand=True)
    img.paste(b, (round(x), round(y)), b)


def hk_closeup(c, other, goalie2, cheering):
    """The close-up, straight on at the glove-side top corner, as a draw function. goalie2: Matt's goalie at twice
    size, or None for an empty net. cheering: the home crowd hops once the light or the glove goes."""
    def face(img, k, lean=0.0, pk=None, blade=None, tail=None, amp=0.0, lift=0, slump=0, burst=0.0, bottle_at=(40, 2, 0),
             drops=(), shift=(0, 0), lamp=False, bg=HK_NET_DARK, glove=(47, 26)):
        """lean: -1 he's gone the wrong way (our left), +1 across to his glove side. lift: him reaching up. slump: him
        sinking. amp: how far the mesh is pushed out round the corner. pk: the puck (x, y, radius), tail: where it
        was a frame ago. blade: the shooter's stick blade, nearest us. burst 0..1: the snap of the glove."""
        scene = Image.new('RGB', (64, 64))
        d = ImageDraw.Draw(scene)
        hk_crowd(scene, LO, HK_BAR - 1, c, other, big=True, bounce=k if (lamp or burst) and cheering else None)
        d.rectangle([LO, HK_BAR, HI, HI], fill=(22, 24, 36))  # past the post: the boards behind the net, in the dark
        d.rectangle([LO, HK_BAR + 3, HK_POST - 1, HI], fill=bg)  # inside the net
        for x in range(LO, HK_POST):  # the mesh, a diamond weave, pushed out where the puck hit
            for y in range(HK_BAR + 3, HI + 1):
                dx, dy = x - HK_CORNER[0], y - HK_CORNER[1]
                push = amp * math.exp(-(dx * dx + dy * dy) / 60)
                if (x + y) % 6 == 0 or round(x - y - 1.4 * push) % 6 == 0:
                    d.point((x, y), HK_MESH if push < 0.8 else (190, 195, 205))
        d.rectangle([LO, HK_BAR, HK_POST + 2, HK_BAR + 2], fill=NET_RED)  # the crossbar and the post, each with a highlight
        d.rectangle([HK_POST, HK_BAR, HK_POST + 2, HI], fill=NET_RED)
        d.line([(LO, HK_BAR), (HK_POST + 2, HK_BAR)], fill=(255, 110, 100))
        d.line([(HK_POST, HK_BAR), (HK_POST, HI)], fill=(255, 110, 100))
        if goalie2:
            scene.paste(goalie2, (-4 + round(5 * lean), 8 - lift + slump), goalie2)  # his mask up at the crossbar
        hk_bottle(scene, bottle_at[0], bottle_at[1], c, turn=bottle_at[2])
        for x, y in drops:
            d.point((x, y), (170, 215, 255))
        if burst:
            for a in range(0, 360, 45):
                r0, r1 = 6 + 6 * burst, 9 + 9 * burst
                ca, sa = math.cos(math.radians(a + 20)), math.sin(math.radians(a + 20))
                d.line([(glove[0] + r0 * ca, glove[1] + r0 * sa), (glove[0] + r1 * ca, glove[1] + r1 * sa)],
                       fill=WHITE if a % 90 else YELLOW)
        if blade:
            bx, by = blade
            d.polygon([(bx - 9, by + 2), (bx + 9, by - 1), (bx + 10, by + 3), (bx - 8, by + 6)], fill=STICK, outline=INK)
            d.line([(bx - 8, by + 5), (bx - 16, HI)], fill=STICK, width=3)
        if tail and pk:
            d.line([tail, pk[:2]], fill=(235, 235, 245), width=2)
        if pk:
            hk_puck(d, *pk)
        if lamp:
            red_wash(scene, k)
        jolted(img, scene, shift)
    return face


def hk_scores(face, img, i, k, lean):
    """Picture i of 9 of the puck going in, close up and at full speed: the corner bulges, the picture jolts, the
    bottle jumps off the bar with a spray of water, the light comes on, the puck drops down inside the net and the
    goalie sinks. lean: where the goalie had got to."""
    t = (i + 1) / 9
    bx, by = 40 + 9 * t, 2 - 26 * t + 44 * t * t
    drops = [(round(bx + 2 + dx * (i + 1)), round(by + 3 + dy * (i + 1) + i * i * 0.3)) for dx, dy in ((-1.5, -1), (1, -1.6), (2, -0.4))]
    face(img, k + i, lean, (HK_CORNER[0] - 1, min(HI - 2, HK_CORNER[1] + (0, 0, 1, 3, 7, 13, 21, 31, 40)[i]), 2.5),
         amp=(6, 5, 3.5, 2.5, 2, 1.5, 1, 1, 1)[i], slump=min(i // 2, 3), bottle_at=(bx, by, i // 2),
         drops=drops if i < 6 else (), shift=((2, -2), (-1, 1), (1, 0), (0, 0))[i] if i < 4 else (0, 0), lamp=True)


def hk_after(c, other, goalie, scored, cheering):
    """The net straight on and wide, after the shot, as a draw function. scored: the lamp turning, the red wash, the
    puck in the bulged corner, the goalie sunk, the bottle on the ice, and the scorer skating past in front with his
    stick in the air (an empty net: the puck low at the back, the bottle still up). Saved: no light, the goalie tall with the puck in his raised glove, hopping, the bottle still on
    the net, and the shooter gliding away. goalie: Matt's goalie, or None for an empty net."""
    x0, x1, y0, y1 = HK_NET
    sy = HI - 2 - len(HK_SKATER) - len(HK_STRIDE[0])

    def draw(img, i):
        d = ImageDraw.Draw(img)
        hk_crowd(img, LO, 21, c, other, bounce=i if cheering else None)
        hk_glass(d, 5, 21)
        pb_boards(img, 22, 33)
        d.rectangle([LO, 34, HI, HI], fill=RINK_ICE)
        d.ellipse([16, 41, 47, 57], fill=CREASE)
        d.rectangle([LO, y1, HI, y1 + 1], fill=RINK_RED)  # the goal line
        d.rectangle([x0 + 2, y0 + 2, x1 - 2, y1 - 1], fill=HK_NET_DARK)
        for x in range(x0 + 2, x1 - 1, 2):
            for y in range(y0 + 2, y1, 2):
                d.point((x + (1 if scored and goalie and y < 30 and x > 38 else 0), y), MESH)
        d.rectangle([x0, y0, x0 + 1, y1], fill=NET_RED)
        d.rectangle([x1 - 1, y0, x1, y1], fill=NET_RED)
        d.rectangle([x0, y0, x1, y0 + 1], fill=NET_RED)
        goal_lamp(d, 27, 15, scored, i / 24)
        if scored:
            px = 43 if goalie else 31  # the puck where it went in: under the bulged corner, or slid to the back
            d.rectangle([px, 42, px + 2, 43], fill=PUCK)
            d.point((px, 42), HK_RIM)
            if goalie:
                img.paste(goalie, (18, 24), goalie)  # sunk on his pads (he stands at 21)
                hk_bottle(img, 51, 50, c, turn=1)  # knocked off, on the ice
            else:
                hk_bottle(img, 20, 15, c)  # a slider doesn't shake it off the net
            red_wash(img, i)
            art(ImageDraw.Draw(img), -22 + 6 * i, sy + 1, HK_CHEER + HK_STRIDE[(i // 2) % 2], c)
        else:
            hop = (i // 3) % 2
            img.paste(goalie, (18, 21 - hop), goalie)
            d.rectangle([41, 30 - hop, 42, 30 - hop], fill=PUCK)
            d.point((43, 30 - hop), HK_RIM)
            hk_bottle(img, 20, 15, c)
            sx = 30 + 3 * i
            art(d, sx, sy + 2, HK_SKATER + HK_STRIDE[1], c)
            d.line([(sx + 15, sy + 14), (sx + 20, sy + 23)], fill=STICK, width=2)  # his stick, down
            d.line([(sx + 20, sy + 23), (sx + 24, sy + 23)], fill=STICK, width=2)
    return draw


def hk_open_net(c, other, cheering):
    """The empty net close up and straight on, as a draw function of pictures 0..13: the whole net with nobody in
    it, the ice in front. Pictures 0..4 (slow motion): the puck slides in from our side along the ice, shrinking, its
    track behind it. Pictures 5..13 (full speed): it's over the line and into the back of the net, low, the mesh
    pushed out round it, a jolt, and the light washes the picture red."""
    X0, X1, BAR, LINE = 8, 55, 12, 46  # the posts, the crossbar's top row, the goal line
    IN = (32, 41)  # where it hits the back of the net

    def draw(img, n):
        i = n - 5  # pictures since it crossed the line
        scene = Image.new('RGB', (64, 64))
        d = ImageDraw.Draw(scene)
        hk_crowd(scene, LO, BAR - 1, c, other, big=True, bounce=n if i >= 0 and cheering else None)
        d.rectangle([LO, BAR, HI, LINE - 1], fill=(22, 24, 36))  # the boards behind the net, in the dark
        d.rectangle([LO, LINE, HI, HI], fill=RINK_ICE)
        d.ellipse([6, LINE - 12, 57, LINE + 24], fill=CREASE)
        d.rectangle([X0 + 3, BAR + 3, X1 - 3, LINE - 1], fill=HK_NET_DARK)  # inside the net, its floor the ice
        d.rectangle([X0 + 3, LINE - 5, X1 - 3, LINE - 1], fill=(96, 108, 132))
        amp = (5, 4, 3, 2, 1.5, 1, 1, 0.5, 0.5)[i] if i >= 0 else 0
        for x in range(X0 + 3, X1 - 2):
            for y in range(BAR + 3, LINE):
                push = amp * math.exp(-((x - IN[0]) ** 2 + (y - IN[1]) ** 2) / 60)
                if (x + y) % 6 == 0 or round(x - y - 1.4 * push) % 6 == 0:
                    d.point((x, y), HK_MESH if push < 0.8 else (190, 195, 205))
        d.rectangle([LO, LINE, HI, LINE + 1], fill=RINK_RED)  # the goal line
        d.rectangle([X0, BAR, X1, BAR + 2], fill=NET_RED)
        for x in (X0, X1 - 2):
            d.rectangle([x, BAR, x + 2, LINE + 1], fill=NET_RED)
            d.line([(x, BAR), (x, LINE + 1)], fill=(255, 110, 100))
        d.line([(X0, BAR), (X1, BAR)], fill=(255, 110, 100))
        hk_bottle(scene, 40, BAR - 8, c)
        u = ease(min(n, 4) / 4)
        at = (18 + (IN[0] - 18) * u, 60 + (LINE + 2 - 60) * u)
        d.line([(18, HI), at], fill=(196, 210, 228), width=2)  # its track on the ice
        if i < 0:
            hk_puck(d, at[0], at[1], 6 - 3 * u)
        else:
            hk_puck(d, IN[0], (44, 42, 41, 41, 41, 41, 41, 41, 41)[i], 2.5)
            red_wash(scene, n)
        jolted(img, scene, ((0, -2), (0, 1), (0, 0))[i] if 0 <= i < 3 else (0, 0))
    return draw


def hk_duel(alert, scored):
    """(scorer's colour, goalie's colour, the goalie, him at twice size, is the home crowd cheering) for a hockey
    alert: they cheer when their man scored, or when their goalie stopped it."""
    c, other = colors(alert)
    goalie = goalie_front(other, tuple(alert['other'].get('colors') or ()))
    winner = (alert['team'] if scored else alert['other'])['abbr']  # home is on the game's two sides, not on these
    home = any(alert[side].get('home') and alert[side]['abbr'] == winner for side in ('left', 'right'))
    return c, other, goalie, goalie.resize((goalie.width * 2, goalie.height * 2), Image.NEAREST), home


def hockey_goal(alert, with_goalie=True):
    """A goal, in three shots. Wide and side-on, on the penalty box's rink: he skates in along the boards with the
    puck, plants his skates and winds up (slow motion), then drives through it onto his front knee, the puck gone
    in a streak with ice chips off the blade. Close up and straight on: slow motion as the puck comes from our side
    for the top corner and the goalie leans for it a beat late; then full speed, the net bulges and the light goes
    red (hk_scores). Wide and straight on: the horn (hk_after). Empty net: the same shot kept flat along the ice,
    then the puck sliding into the open net (hk_open_net), then the horn with nobody in goal."""
    c, other, goalie, goalie2, cheering = hk_duel(alert, True)
    if not with_goalie:
        goalie = goalie2 = None
    face, sy, X, FLY = hk_closeup(c, other, goalie2, cheering), HI - 2 - len(HK_SKATER) - len(HK_STRIDE[0]), 12, 5

    def rink(img):
        d = ImageDraw.Draw(img)
        hk_crowd(img, LO, PB_TOP - 1, c, other)
        hk_glass(d, PB_GLASS_TOP, PB_TOP - 1)
        pb_boards(img, PB_TOP, PB_BOT)
        d.rectangle([LO, PB_ICE, HI, HI], fill=RINK_ICE)
        d.rectangle([44, PB_ICE, 46, HI], fill=(60, 110, 220))  # the blue line he shoots from
        return d

    def stick(d, sx, angle, drop=0):
        """His stick from his hands at this angle (0 points right, 90 down); returns where the puck sits on the blade."""
        hx, hy = sx + 15, sy + 12 + drop
        ex, ey = hx + 10 * math.cos(math.radians(angle)), hy + 10 * math.sin(math.radians(angle))
        d.line([(hx, hy), (ex, ey)], fill=STICK, width=2)
        d.line([(ex, ey), (ex + 4, ey)], fill=STICK, width=2)
        return ex + 5, ey

    def shooter(d, legs, lean):  # his body lean pixels forward of his legs, and lower when it's forward
        art(d, X, sy + len(HK_SKATER), legs, c)
        art(d, X + lean, sy + max(0, lean - 1), HK_SKATER, c)

    def rush(img, i):  # in from the left, the puck on his stick
        d = rink(img)
        sx = -16 + 4 * i
        art(d, sx, sy, HK_SKATER + HK_STRIDE[i % 2], c)
        bx, by = stick(d, sx, 65)
        d.rectangle([bx, by + i % 2, bx + 1, by + i % 2], fill=PUCK)

    def windup(img, i):  # skates planted wide, his weight going back with the stick, back then up behind him
        d = rink(img)
        shooter(d, HK_PLANTED, (-1, -2)[i])
        stick(d, X + (-1, -2)[i], (150, 215)[i])
        d.rectangle([X + 24, sy + 21, X + 25, sy + 21], fill=PUCK)

    def fire(img, i):  # through the puck: his weight comes onto the front knee, the back skate lifting
        d = rink(img)
        lean = (1, 3, 3)[i]
        shooter(d, HK_PLANTED if i == 0 else HK_DRIVE, lean)
        bx, _ = stick(d, X + lean, (62, 15, -25)[i], drop=max(0, lean - 1))
        py = sy + 21
        if i == 0:
            d.rectangle([bx, py, bx + 1, py], fill=PUCK)
            for dx, dy in ((2, -3), (4, -1), (3, -5)):
                d.point((bx + dx, py + dy), (150, 200, 255))
        elif i == 1:
            rise = 9 if with_goalie else 0  # up for the corner, or flat along the ice at an empty net
            d.line([(X + 26, py), (HI, py - rise)], fill=(120, 130, 150))
            d.line([(X + 40, py - rise * 4 // 9), (HI, py - rise)], fill=PUCK, width=2)
            rnd = random.Random(3)
            for _ in range(8):
                d.point((X + 24 + rnd.randrange(10), py - rnd.randrange(7)), (150, 200, 255))

    def flight(i):  # where the puck is and how big: from our side of the shooter, shrinking as it goes
        u = ease(i / (FLY - 1))
        return 12 + (HK_CORNER[0] - 12) * u, 60 + (HK_CORNER[1] - 60) * u, 7 - 4.5 * u

    def shot(img, i):
        u = i / (FLY - 1)
        face(img, i, 0.8 * u, flight(i), tail=flight(i - 1)[:2] if i else None, lift=round(2 * u))

    start, horn = cut(rush, 8) + cut(windup, 2, (2, 2)) + cut(fire, 3), cut(hk_after(c, other, goalie, True, cheering), 16)
    if not with_goalie:
        slide = hk_open_net(c, other, cheering)
        return start + cut(slide, FLY, (2,) * FLY) + cut(lambda img, i: slide(img, FLY + i), 9) + horn
    return start + cut(shot, FLY, (2,) * FLY) + cut(lambda img, i: hk_scores(face, img, i, FLY, 0.8), 9) + horn


GOALIE_FRONT = Path(__file__).resolve().parent.parent / 'assets' / 'approved' / 'hockey' / 'goalie_front' / '0.png'
HOOP = Path(__file__).resolve().parent.parent / 'assets' / 'approved' / 'basketball' / 'hoop' / '0.png'
SHOOTER = Path(__file__).resolve().parent.parent / 'assets' / 'approved' / 'basketball' / 'shooter'
DUNK = Path(__file__).resolve().parent.parent / 'assets' / 'approved' / 'basketball' / 'dunk'
RIM_AT = (28, 4)  # the close-up rim (Matt's, at 75%, his pick 2026-11-03): its backboard at the right edge


@lru_cache(maxsize=32)
def shooter_frames(main, team_colors_raw):
    """Matt's jump shooter (drawn in Gemini, chosen 2026-11-03): gather, rise, release, 12 x 34 each. Magenta (the
    jersey and shorts) in his team's colour, cyan (the trim) in its second colour, else white. Black is see-through."""
    return [team_sprite(SHOOTER / f'{k}.png', main, team_colors_raw) for k in range(3)]


def team_sprite(path, main, team_colors_raw):
    """One of Matt's Gemini players: magenta (the jersey and shorts) in his team's colour, cyan (the trim) in its
    second colour, else white. Black is see-through."""
    trim = trim_color(main, team_colors_raw)
    shade = lambda c, k: tuple(int(v * k) for v in c)  # noqa: E731
    cyan = lambda c: c[2] > 150 and c[0] < 160 and c != (255, 255, 255)  # noqa: E731  (cleanup left some blues)
    src = Image.open(path).convert('RGB')
    out = Image.new('RGBA', src.size)
    for y in range(src.height):
        for x in range(src.width):
            c = src.getpixel((x, y))
            if c == (0, 0, 0):
                continue
            if c == (255, 0, 255):
                c = main
            elif c in ((170, 0, 170), (120, 70, 200)):
                c = shade(main, 0.65)
            elif c == (0, 170, 170):
                c = shade(trim, 0.7)
            elif cyan(c):
                c = trim
            out.putpixel((x, y), c + (255,))
    return out


SKIN_TONES = ((150, 95, 60), (230, 150, 110), (190, 120, 80))  # in Matt's Gemini players


def closeup_sprite(path, main, team_colors_raw, prep=None):
    """One of Matt's close-up players (the dunk, the rebound, the assist) in his team's colours at twice size, tidied:
    the grey fringe the white background left goes, so do specks touching nothing, and his black outline becomes
    solid (black is see-through), so the rim and net don't show through him. prep(pixels) edits the frame first."""
    f = team_sprite(path, main, team_colors_raw)
    px = f.load()
    if prep:
        prep(px)
    inside = lambda x, y: 0 <= x < f.width and 0 <= y < f.height  # noqa: E731
    for _ in range(2):  # the fringe: greys touching the background
        fringe = [(x, y) for y in range(f.height) for x in range(f.width) if px[x, y][3]
                  and max(px[x, y][:3]) - min(px[x, y][:3]) < 20 and min(px[x, y][:3]) > 90
                  and any(inside(x + dx, y + dy) and not px[x + dx, y + dy][3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        for xy in fringe:
            px[xy] = (0, 0, 0, 0)
    seen = set()
    for start in [(x, y) for y in range(f.height) for x in range(f.width) if px[x, y][3]]:
        if start in seen:
            continue
        blob, todo = [], [start]
        while todo:
            x, y = todo.pop()
            if (x, y) in seen or not inside(x, y) or not px[x, y][3]:
                continue
            seen.add((x, y))
            blob.append((x, y))
            todo += [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
        if len(blob) < 4:  # specks the cleanup left, touching nothing
            for xy in blob:
                px[xy] = (0, 0, 0, 0)
    edge = [(x, y) for y in range(f.height) for x in range(f.width) if px[x, y][3] == 0 and any(
        inside(x + dx, y + dy) and px[x + dx, y + dy][3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    for xy in edge:
        px[xy] = INK + (255,)
    return f.resize((f.width * 2, f.height * 2), Image.NEAREST)


def _drop_ball(px):
    """The slam with the ball gone from his hand (the code drops it through the net)."""
    for y in range(0, 8):
        for x in range(5, 13):
            if px[x, y][3] and px[x, y][:3] not in SKIN_TONES:
                px[x, y] = (0, 0, 0, 0)


@lru_cache(maxsize=32)
def dunker_frames(main, team_colors_raw):
    """Matt's dunker (drawn in Gemini, 2026-11-03): rising with the ball, cocked back, the slam, the follow-through,
    hanging, hanging and shouting, and the slam again with his hand empty."""
    return [closeup_sprite(DUNK / f'player{k}.png', main, team_colors_raw) for k in range(6)] + [
        closeup_sprite(DUNK / 'player2.png', main, team_colors_raw, _drop_ball)]


@lru_cache(maxsize=1)
def closeup_ball_sprite():
    """The ball from Matt's lob drawing (passer2, in the air), at the close-ups' twice size, so a flying ball looks
    like the one in the players' hands (a drawn circle looked a finer resolution). Cut to its round outline."""
    src = Image.open(DUNK.parent / 'assist' / 'passer2.png').convert('RGB')
    out = Image.new('RGBA', (10, 10))
    for y in range(10):
        for x in range(10):
            c = src.getpixel((19 + x, y)) if y < 9 else (0, 0, 0)
            if c != (0, 0, 0) and (x - 4.5) ** 2 + (y - 4.2) ** 2 <= 5.2 ** 2:  # the ball, not his fingers
                out.putpixel((x, y), c + (255,))
    return out.resize((20, 20), Image.NEAREST)


def closeup_ball(img, cx, cy, turn=0.0):
    """Matt's ball centred on (cx, cy), turned by turn degrees (rolling), in quarter turns: any other angle
    scrambles his pixels."""
    b = closeup_ball_sprite().rotate(90 * (round(turn / 90) % 4))
    img.paste(b, (round(cx) - 10, round(cy) - 10), b)


@lru_cache(maxsize=32)
def passer_frames(main, team_colors_raw):
    """Matt's point guard (Gemini, 2026-11-03) for the assist: sizing it up, the windup, the lob, the
    follow-through, pointing."""
    return [closeup_sprite(DUNK.parent / 'assist' / f'passer{k}.png', main, team_colors_raw) for k in range(5)]


@lru_cache(maxsize=32)
def rebounder_frames(main, team_colors_raw):
    """Matt's center (Gemini, 2026-11-03) for the rebound: leaping, the grab, pulling it down, chinning it,
    shouting."""
    return [closeup_sprite(DUNK.parent / 'rebound' / f'rebounder{k}.png', main, team_colors_raw) for k in range(5)]


@lru_cache(maxsize=8)
def hoop_layers(path=HOOP, flip=False):
    """Matt's hoop (chosen 2026-11-03) as (the whole hoop, its front layer, the rim's middle row). The front layer is
    what the ball goes behind once it's through: the front half of the orange rim and the net below it, within the
    rim's width. Black is see-through."""
    src = Image.open(path).convert('RGB')
    if flip:
        src = src.transpose(Image.FLIP_LEFT_RIGHT)
    w, h = src.size
    orange = [(x, y) for y in range(h) for x in range(w) if (lambda c: c[0] > 200 and 70 < c[1] < 170 and c[2] < 100)(src.getpixel((x, y)))]
    top, bottom = min(y for _, y in orange), max(y for _, y in orange)
    left, right = min(x for x, _ in orange), max(x for x, _ in orange)
    mid = (top + bottom) // 2
    hoop, front = Image.new('RGBA', (w, h)), Image.new('RGBA', (w, h))
    for y in range(h):
        for x in range(w):
            c = src.getpixel((x, y))
            if c == (0, 0, 0):
                continue
            hoop.putpixel((x, y), c + (255,))
            if left <= x <= right and (y > bottom or (y >= mid and (x, y) in orange)):
                front.putpixel((x, y), c + (255,))
    return hoop, front, mid


@lru_cache(maxsize=64)
def goalie_front(main, team_colors_raw):
    """The head-on goalie (assets/approved/hockey/goalie_front, chosen by Matt 2026-11-03): magenta parts (jersey,
    chest) in his team's colour as the alert shows it, cyan parts (pads, blocker, glove) in its second colour if that's
    usable and stands apart (or its main colour when the jersey has gone to white), else classic white pads. Black
    stays see-through."""
    src = Image.open(GOALIE_FRONT).convert('RGB')
    raw = [c for c in team_colors_raw if c and len(c) == 6]
    alts = [team_color([c]) for c in raw[1:] + raw[:1]]  # its second colour, else its main one (a white jersey)
    pad = next((a for a in alts if a != WHITE and sum(abs(x - y) for x, y in zip(a, main)) >= 120), (225, 228, 235))
    shade = lambda c, k: tuple(int(v * k) for v in c)  # noqa: E731
    swap = {(255, 0, 255): main, (170, 0, 170): shade(main, 0.65),
            (0, 255, 255): pad, (0, 170, 170): shade(pad, 0.7), (40, 120, 60): shade(pad, 0.7)}
    out = Image.new('RGBA', (src.width + 2, src.height + 2))
    solid = set()
    for y in range(src.height):
        for x in range(src.width):
            c = src.getpixel((x, y))
            if c != (0, 0, 0):
                out.putpixel((x + 1, y + 1), swap.get(c, c) + (255,))
                solid.add((x + 1, y + 1))
    for x, y in solid:  # a dark outline all round, so a white or grey goalie stands out from the grey netting
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (nx, ny) not in solid and 0 <= nx < out.width and 0 <= ny < out.height:
                out.putpixel((nx, ny), INK + (255,))
    return out


HK_GLOVE = [  # the goalie's catching glove, palm out: brown leather, the cuff in his team colour
    '.OOOOO.',
    'OBBBBBO',
    'OBMhMBO',
    'OBhhhBO',
    'OBMhMBO',
    'OBBBBBO',
    '.OJJJO.',
    '..OOO..',
]
PB_BOX = (18, 24, 38)
PB_BOARD, PB_BLUE, PB_POST = (205, 208, 214), (30, 80, 190), (150, 175, 195)  # the boards and the glass (to do 35)
PB_GLASS_TOP, PB_TOP, PB_BOT, PB_ICE = 13, 33, 44, 45  # the wide shot: glass top, boards top and bottom, ice
PB_OPENING, PB_DOOR = (23, 40), (25, 31)  # the box's opening behind the glass, and its door in the boards
PB_LEAF, PB_SWOOSH = ['..#', '.##', '##.', '#..'], ['#...#', '.#.#.', '..#..']
PB_ADS = [(3, 'QUIX', PB_LEAF, (40, 150, 60)), (37, 'ZOOP', PB_SWOOSH, (210, 50, 50))]  # made up: no real companies
PB_SKIN = [(240, 185, 140), (200, 140, 100), (150, 95, 60)]
PB_FRONT = [  # sitting in the box, facing us, at twice size in the close-up
    '....OOOOOO....',
    '...OJJJJJJO...',
    '..OJJLLJJJJO..',
    '..OJJJJJJJJO..',
    '..OwwwwwwwwO..',
    '..OFOFFFFOFO..',
    '..OFFFffFFFO..',
    '...OFFFFFFO...',
    '....OOFFOO....',
    '.OOOOJJJJOOOO.',
    'OLLJJJJJJJJLLO',
    'OLJJWWWWWWJJLO',
    'OJJJJJJJJJJJJO',
    'OJjJJJJJJJJjJO',
    'OJjJJJJJJJJjJO',
    'OJjJJJJJJJJjJO',
]
PB_SAD = [  # head dropped, helmet tipped forward, shoulders slumped
    '..............',
    '..............',
    '..............',
    '....OOOOOO....',
    '...OJJJJJJO...',
    '..OJJLLJJJJO..',
    '..OJJJJJJJJO..',
    '..OJJJJJJJJO..',
    '..OwwwwwwwwO..',
    '.OOOFffffFOOO.',
    'OLJJOOOOOOJJLO',
    'OJJJWWWWWWJJJO',
    'OJJJJJJJJJJJJO',
    'OJjJJJJJJJJjJO',
    'OJjJJJJJJJJjJO',
    'OJjJJJJJJJJjJO',
]
PB_MID = ['..............'] + PB_FRONT[:8] + PB_FRONT[9:]  # on the way down


def pb_crowd(d, y0, y1, c, other, big=False):
    """Fans behind the glass: a head and a shirt each, mostly in the home colour."""
    rnd = random.Random(5 if big else 7)
    d.rectangle([LO, y0, HI, y1], fill=(22, 22, 34))
    step = 4 if big else 3
    for y in range(y0 + 1, y1 - (2 if big else 1), step):
        d.line([(LO, y + step - 1), (HI, y + step - 1)], fill=(40, 40, 55))  # each row of seats
        for x in range(LO + (y // step % 2) * (2 if big else 1), HI + 1, step if big else 2):
            if rnd.random() < 0.8:
                shirt = rnd.choice([c, c, c, other, (230, 230, 230), (200, 60, 60)])
                w = 1 if big else 0
                d.rectangle([x, y, x + w, y], fill=rnd.choice(PB_SKIN))
                d.rectangle([x, y + 1, x + w, y + 1 + w], fill=shirt)


def pb_boards(img, y0, y1, door=None):
    """Light grey boards, a blue stripe along the top, the yellow kick plate along the bottom, made-up ads."""
    d = ImageDraw.Draw(img)
    d.rectangle([LO, y0, HI, y1], fill=PB_BOARD)
    d.rectangle([LO, y0, HI, y0 + 1], fill=PB_BLUE)
    d.line([(LO, y1), (HI, y1)], fill=YELLOW)
    for x, name, mark, c in PB_ADS:
        for r, row in enumerate(mark):
            for k, ch in enumerate(row):
                if ch == '#':
                    d.point((x + k, y0 + 4 + r), c)
        draw_text(img, (x + len(mark[0]) + 2, y0 + 4), name, c)
    if door is not None:  # 0 shut .. 1 open
        x0, x1 = PB_DOOR
        if door > 0:
            d.rectangle([x0, y0, x1, y1], fill=PB_BOX)  # the doorway, and the door swung back against the boards
            d.rectangle([x1 + 1, y0, x1 + 1 + round(2 * door), y1], fill=(150, 150, 160))
        else:
            d.rectangle([x0, y0 + 2, x1, y1 - 1], outline=(150, 150, 160))


def pb_clock(img, x, y, secs):
    ImageDraw.Draw(img).rectangle([x, y, x + 14, y + 6], fill=(0, 0, 0))
    draw_text(img, (x + 1, y + 1), f'{secs // 60}:{secs % 60:02d}', RED)


def penalty(alert):
    """The penalty box (to do 35). The wide shot, straight on: fans fill the picture above the boards, glass with
    thin posts all along, the box a darker opening behind its own glass; the door in the boards opens, he skates in
    from the left, steps up and sits, the door shuts. Cut to the close-up: him facing us at twice size, the crowd above,
    the team stripe, the bench, bottles and stick rack, the clock counting down; then his head drops."""
    c, other = colors(alert)
    minutes = alert.get('minutes') or 2
    x0, x1 = PB_OPENING

    def wide(img, t):
        d = ImageDraw.Draw(img)
        pb_crowd(d, LO, PB_TOP - 1, c, other)
        d.line([(LO, PB_GLASS_TOP), (HI, PB_GLASS_TOP)], fill=PB_POST)
        for x in range(LO + 5, HI, 12):  # glass panes, thin posts the whole length
            d.line([(x, PB_GLASS_TOP), (x, PB_TOP - 1)], fill=PB_POST)
        d.rectangle([x0, PB_GLASS_TOP + 4, x1, PB_TOP - 1], fill=PB_BOX)  # the box, behind its own glass
        d.rectangle([x0, PB_GLASS_TOP + 4, x1, PB_GLASS_TOP + 5], fill=(60, 66, 80))
        d.rectangle([x0 + 1, PB_TOP - 5, x1 - 1, PB_TOP - 4], fill=(70, 50, 30))  # the bench
        for x in (x0, x1):
            d.line([(x, PB_GLASS_TOP + 4), (x, PB_TOP - 1)], fill=PB_POST)
        door = min(1.0, t / 0.15) if t < 0.75 else max(0.0, 1 - (t - 0.75) / 0.1)
        sx = -16 + (19 + 16) * ease(min(1.0, t / 0.55))  # skates over to the door
        up = min(1.0, max(0.0, (t - 0.55) / 0.2))  # steps up and in: further away, so higher on the screen
        legs = HK_STRIDE[int(t * 12) % 2 if t < 0.55 else 1]
        rows = HK_SKATER + legs
        sy = (HI - 2 - len(rows)) - (HI - 2 - len(rows) - (PB_TOP - 11)) * up
        if up > 0.5:  # inside: the boards hide his legs (through the open doorway you still see him)
            art(d, sx, sy, rows, c)
        pb_boards(img, PB_TOP, PB_BOT, door)
        d.rectangle([LO, PB_ICE, HI, HI], fill=RINK_ICE)
        if up <= 0.5:
            art(d, sx, sy, rows, c)
        if door == 0 and t > 0.85:  # the door shut: the clock on the glass starts
            pb_clock(img, 43, PB_GLASS_TOP + 4, minutes * 60)

    def close(rows, n0):  # n0: frames since the cut
        def draw(img, t):
            d = ImageDraw.Draw(img)
            pb_crowd(d, LO, 21, c, other, big=True)
            d.rectangle([LO, 22, HI, 43], fill=(30, 34, 44))  # the back wall of the box
            d.rectangle([LO, 25, HI, 26], fill=c)  # the team stripe
            d.line([(LO, 27), (HI, 27)], fill=tuple(v // 2 for v in c))
            for x in (50, 53, 56, 59):  # the stick rack
                d.line([(x, 29), (x - 1, 36)], fill=(210, 180, 120))
                d.line([(x - 1, 36), (x - 3, 37)], fill=(210, 180, 120))
            for x, bc in ((5, (230, 230, 230)), (9, (60, 160, 90))):  # water bottles on the bench
                d.rectangle([x, 32, x + 2, 37], fill=bc)
                d.rectangle([x, 31, x + 1, 31], fill=(120, 120, 130))
            d.rectangle([LO, 38, HI, 40], fill=(150, 95, 50))  # the bench behind him
            d.line([(LO, 41), (HI, 41)], fill=(90, 55, 30))
            art(d, 18, 12, rows, c, scale=2)
            pb_boards(img, 44, HI)  # the box's front wall: the same boards, his legs behind it
            for x in (LO, HI):  # the glass frame, nearest us
                d.line([(x, LO), (x, 43)], fill=PB_POST)
            pb_clock(img, 45, 4, minutes * 60 - int(n0 * FRAME_MS / 1000))  # real time: n0 is frames since the cut
        return draw

    return (seg(wide, 30) + [(close(PB_FRONT, k), 0) for k in range(14)] +  # a beat facing us, then 3 frames down
            [(close(PB_MID, k), 0) for k in (14, 15)] + [(close(PB_SAD, k), 0) for k in range(16, 32)])


def penalty_shot(alert, scored):
    """A penalty shot (and a shootout attempt, which plays its first 40 frames), in three shots. From above, at twice
    size: he carries the puck in alone from the blue line, weaving, the puck swapping sides of his stick and his
    tracks cut in the ice, the goalie coming out to shadow him. Close up and straight on, in slow motion: the deke
    on the blade nearest us, forehand then backhand, and the shot high to the glove side. Scored: the goalie has gone
    the wrong way and it's in (hk_scores). Saved: he gets across and the glove takes it with a snap and a jolt, then
    he lifts it. Then the net straight on and wide (hk_after). The result is on screen by frame 27."""
    c, other, goalie, goalie2, cheering = hk_duel(alert, scored)
    face = hk_closeup(c, other, goalie2, cheering)
    RUSH, FLY, GLOVE = 12, 3, (47, 26)  # GLOVE: where his glove is once he's across: the puck ends there on a save
    weave = lambda i: i / (RUSH - 1) * math.pi * 2.4  # noqa: E731

    def carrier(i):  # his sprite's corner: up the ice, weaving
        return 24 + 10 * math.sin(weave(i)), 50 - 22 * i / (RUSH - 1)

    def above(img, i):
        d = ImageDraw.Draw(img)
        d.rectangle([LO, LO, HI, HI], fill=RINK_ICE)
        d.rectangle([LO, 46, HI, 48], fill=(60, 110, 220))  # the blue line
        for cx in (11, 52):  # the faceoff circles and their dots
            d.ellipse([cx - 8, 24, cx + 8, 40], outline=RINK_RED)
            d.rectangle([cx - 1, 31, cx, 32], fill=RINK_RED)
        d.chord([13, -4, 50, 30], 0, 180, fill=CREASE)  # the crease, in front of the goal line
        d.line([(LO, 13), (HI, 13)], fill=RINK_RED)
        d.rectangle([19, 3, 44, 12], fill=(200, 205, 215), outline=NET_RED)  # the net from above
        for x in range(21, 44, 2):
            for y in range(5, 12, 2):
                d.point((x, y), (150, 155, 165))
        d.line([(LO, LO), (HI, LO)], fill=(150, 160, 175))  # the end boards
        pts = [carrier(k) for k in range(i + 1)]
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):  # the tracks his skates have cut
            for off in (5, 9):
                d.line([(xa + off, ya + 11), (xb + off, yb + 11)], fill=(196, 210, 228))
        sx, sy = pts[-1]
        art(d, 18 + 0.35 * (sx - 24), 10 + min(4, i // 3), HK_GOALIE_ABOVE, other, scale=2)  # out to meet him
        side = 1 if math.cos(weave(i)) > 0 else -1  # the puck swaps sides as he weaves
        hx, hy = sx + 7 + 7 * side, sy - 2
        d.line([(sx + 7 + 3 * side, sy + 5), (hx, hy)], fill=STICK, width=2)
        art(d, sx, sy, HK_ABOVE, c, scale=2)
        d.rectangle([hx - 1, hy - 3, hx + 1, hy - 2], fill=PUCK)

    DEKE = ((16, 53, -0.4), (9, 54, -0.9), (22, 53, -1.0 if scored else -0.2), (34, 52, -1.0 if scored else 0.4))
    END = HK_CORNER if scored else GLOVE

    def deke(img, i):  # forehand, backhand; the goalie follows the puck
        x, y, lean = DEKE[i]
        face(img, i, lean, (x, y - 3, 6), blade=(x, y))

    def flight(i):
        u = (i + 1) / FLY
        return 34 + (END[0] - 34) * u, 49 + (END[1] - 49) * u, 6 - 3.5 * u

    def shoot(img, i):  # it leaves the blade for the glove side, up high
        if scored:
            face(img, 4 + i, -1.0, flight(i), tail=flight(i - 1)[:2] if i else (34, 49))
        elif i < FLY - 1:
            face(img, 4 + i, 0.4 + 0.6 * (i + 1) / FLY, flight(i), tail=flight(i - 1)[:2] if i else (34, 49), lift=i + 1)
        else:  # the instant it hits the glove
            face(img, 4 + i, 1.0, lift=3, burst=0.3, bg=(40, 44, 60), glove=GLOVE)

    def save(img, i):  # the glove has it: a snap, a jolt, then he holds it up
        up = (0, 0, 0, 1, 1, 2, 2, 2, 2)[i]
        face(img, 7 + i, 1.0, (GLOVE[0], GLOVE[1] - up, 2) if i > 1 else None, lift=3 + up, burst=(0.6, 1.0)[i] if i < 2 else 0,
             shift=((1, -1), (-1, 1), (0, 0))[i] if i < 3 else (0, 0), glove=GLOVE)

    result = cut(lambda img, i: hk_scores(face, img, i, 7, -1.0), 9) if scored else cut(save, 9)
    return cut(above, RUSH) + cut(deke, 4, (2, 2, 2, 2)) + cut(shoot, FLY, (2, 2, 2)) + result + \
        cut(hk_after(c, other, goalie, scored, cheering), 14)


# ---------- Soccer ----------

def soccer_ball(d, x, y, r):
    d.ellipse([x - r, y - r, x + r, y + r], fill=WHITE)
    if r >= 3:
        d.regular_polygon((x, y, max(1, r / 2.5)), 5, fill=(20, 20, 20))


KEEPER_HEAD = [
    '.......OOOOO........',
    '......OhhhhhO.......',
    '.....OhhhhhhhO......',
    '.....OhFFFFFhO......',
    '.....OFOFFFOFO......',
    '.....OFFFFFFFO......',
    '......OFFfFFO.......',
    '.......OOFOO........',
]
KEEPER_BODY = [
    '...OOOOJJJJJOOOO....',
    '..OLJJJJJJJJJJjjO...',
    '.OLJJJJJJJJJJJJjjO..',
    '.OJJOJJJJJJJJOJjjO..',
    '.OFFOJJJJJJJJOFFO...',
    '.OFFOJJJJJJJJOFFO...',
    'OYYYOJJJJJJJJOYYYO..',
    'OYYYYOjJJJJJjOYYYYO.',
    'OyYYYOjjjjjjjOYYYyO.',
    '.OOOOjjjjjjjjjOOOO..',
    '....OjjjjOjjjjO.....',
    '....OjjjO.OjjjO.....',
    '....OFFFO.OFFFO.....',
    '....OFFFO.OFFFO.....',
    '....OJJJO.OJJJO.....',
    '....OJJJO.OJJJO.....',
    '....OWJJO.OWJJO.....',
    '...OKKKKO.OKKKKO....',
    '...OOOOO...OOOOO....',
]
KEEPER = KEEPER_HEAD + KEEPER_BODY
KEEPER_SAD = [  # head down, eyes shut
    '....................',
    '.......OOOOO........',
    '......OhhhhhO.......',
    '.....OhhhhhhhO......',
    '.....OhhhhhhhO......',
    '.....OhFFFFFhO......',
    '.....OFOOFOOFO......',
    '......OFFfFFO.......',
] + KEEPER_BODY
KEEPER_UP = [  # gloves up over his head
    'OYYYO.........OYYYO.',
    'OYYYYO.......OYYYYO.',
    'OYYYYO.......OYYYYO.',
    '.OFFO..OOOOO..OFFO..',
    '.OFFO.OhhhhhO.OFFO..',
    '.OFFOOhhhhhhhOOFFO..',
    '.OFFOOhFFFFFhOOFFO..',
    '..OFOOFOFFFOFOOFO...',
    '..OFOOFFFFFFFOOFO...',
    '...OO.OFFfFFO.OO....',
    '...OOOOOFOOOOOO.....',
    '..OLJJJJJJJJJJjjO...',
    '.OLJJJJJJJJJJJJjjO..',
    '.OJJJJJJJJJJJJJjjO..',
    '..OJJJJJJJJJJJjO....',
    '..OOjJJJJJJJJjOO....',
    '....OjjjjjjjjjO.....',
] + KEEPER_BODY[9:]


def soccer_goal(alert, kind='goal'):
    """Front-on, like the keeper reference: white posts, grey net, the keeper in his gloves. The shot comes from
    the viewer; a goal bursts the net in the top corner and the keeper's head drops; a save, he goes up and
    gloves it; a miss sails over the bar."""
    c, other = colors(alert)
    beaten = kind in ('goal', 'pk_goal', 'own_goal')

    def shot(img, t):
        d = ImageDraw.Draw(img)
        d.rectangle([LO, LO, HI, HI], fill=(8, 8, 12))
        d.rectangle([LO, 50, HI, HI], fill=GRASS)
        hit = beaten and t > 0.72
        tx, ty = {'pk_miss': (58, 3), 'own_goal': (14, 30)}.get(kind, (49, 19))  # a save heads for the same corner
        for x in range(9, 56, 5):  # the net; it bulges back where the ball went in
            dx = 1 if hit and abs(x - tx) < 7 else 0
            d.line([(x + dx, 15), (x + dx, 49)], fill=(80, 80, 85))
        for y in range(18, 50, 5):
            d.line([(7, y), (56, y)], fill=(80, 80, 85))
        d.rectangle([4, 12, 59, 14], fill=WHITE)  # crossbar
        d.rectangle([4, 12, 6, 50], fill=WHITE)  # posts
        d.rectangle([57, 12, 59, 50], fill=WHITE)
        for x in range(LO, HI, 3):  # tufts
            d.point((x, 49 - (x * 7) % 3 // 2), (60, 170, 70))
        u = ease(min(1, t / 0.72))
        x, y = 32 + (tx - 32) * u, 62 + (ty - 62) * u
        if kind == 'pk_save' and t > 0.4:  # he reads it: a full-stretch dive to the corner, gloves first
            dv = ease(min(1, (t - 0.4) / 0.32))
            fall = ease(min(1.0, max(0.0, t - 0.72) / 0.16))  # then down onto the grass on his side
            spun(img, 32 + (tx - 8 - 32) * dv + 2 * fall, 36 + (ty + 7 - 36) * dv + (41 - ty - 7) * fall, KEEPER_UP,
                 other, 70 * dv + 22 * fall)
            if 0.86 < t < 0.94:  # the landing
                for px in (-12, -7, 6, 11):
                    d.point((tx - 6 + px, 49), (170, 170, 150))
            if t > 0.72:  # palmed away: off past the post
                v = (t - 0.72) / 0.28
                x, y = tx + 18 * v, ty - 6 * v + 10 * v * v
        else:
            art(d, 22, 23, KEEPER_SAD if beaten and t > 0.8 else KEEPER, other)
        soccer_ball(d, x, y, max(2, round(7 - 5 * u)))  # shrinks with depth
        if kind == 'pk_save' and 0.72 < t < 0.8:  # the touch
            for px, py in ((-3, -3), (3, -3), (0, -4), (-4, 1)):
                d.point((tx + px, ty + py), YELLOW)
        if hit and t < 0.9:  # the net takes it: a burst of lines
            for a in range(8):
                ang = a * math.pi / 4
                d.line([(tx + 4 * math.cos(ang), ty + 4 * math.sin(ang)),
                        (tx + 7 * math.cos(ang), ty + 7 * math.sin(ang))], fill=(200, 200, 200))
    out = seg(shot, 30) + beat(shot, 20 if beaten else 14)  # hold on the keeper: head down, or the ball in his gloves
    if kind in ('goal', 'pk_goal'):
        def party(img, t):
            fireworks(img, t, [c, YELLOW, WHITE])
            big(img, 27, 'GOAL!', YELLOW, 3)
            small(img, 45, alert.get('sub') or f"{alert['team']['abbr']} SCORES", WHITE)
            small(img, 53, alert.get('player', ''), c)
        return out + _end(seg(party))
    return out + _end(banner(alert, c, [alert['team']['abbr'], alert.get('player', '')]))


REF = [  # the referee, one arm straight up with the card
    '...............OFO..',
    '...............OFO..',
    '...............OFO..',
    '.......OOOOO...OFO..',
    '......OhhhhhO..OFO..',
    '.....OhhhhhhhO.OFO..',
    '.....OhFFFFFhO.OFO..',
    '.....OFOFFFOFO.OJO..',
    '.....OFFFFFFFO.OJO..',
    '......OFFfFFO.OJJO..',
    '...OOOOOFOOOOOJJO...',
    '..OLJJJJJJJJJJjO....',
    '.OLJJJJJJJJJJJjO....',
    '.OJJOJJJJJJJJJjO....',
    '.OFFOJJJJJJJJjO.....',
    '.OFFOJJJJJJJJjO.....',
    '.OFFOjJJJJJJjO......',
    '..OOOjjjjjjjjO......',
] + KEEPER_BODY[10:]


STANDING = KEEPER_HEAD + [r.replace('Y', 'F').replace('y', 'f') for r in KEEPER_BODY]  # a field player (no gloves)
REF_RAISE = REF[:6] + REF[5:13] + REF[12:15] + REF[14:]  # arm up; one more row of hair and two of torso, so his
# head and body match STANDING's height (REF alone is 3 rows shorter below the raised arm); 30 rows, drawn 3 higher
REF_KIT = (85, 85, 95)  # grey: black would vanish into the night


# The player sent off (to do 33): side-on facing left, head down, in a two-pose walk. Same style as STANDING.
SIDE_TOP = [
    '.....OOOOO....',
    '....OhhhhhO...',
    '...OhhhhhhhO..',
    '...OhhhhhhhO..',
    '...OFFhhhhhO..',
    '..OFOFFhhhhO..',
    '...OFFFFFFO...',
    '....OOFFOO....',
    '....OOOOOO....',
    '...OJJJJJJO...',
    '...OJLLJJJjO..',
    '...OJOOJJJjO..',
    '...OJOLOJJjO..',
    '...OJOJOJJjO..',
    '...OjOFOJjjO..',
    '...OjOFOjjjO..',
    '...OjOFOjjjO..',
    '...OOOFOOOO...',
    '....OjOOjjO...',
    '....OjjjjjO...',
]
SIDE_LEGS = [
    '....OFFFFO....',
    '....OFFFFO....',
    '....OJJJJO....',
    '....OJJJJO....',
    '....OWJJJO....',
    '..OKKKKKO.....',
    '..OOOOOOO.....',
]
SIDE_STRIDE = [
    '...OFFOOFFO...',
    '..OFFO..OFFO..',
    '..OJJO...OJJO.',
    '.OJJO....OJJO.',
    '.OWJO.....OWO.',
    'OKKKO....OKKKO',
    'OOOO.....OOOO.',
]
SIDE = SIDE_TOP + SIDE_LEGS
SIDE_WALK = [SIDE_TOP + SIDE_STRIDE, SIDE]
STANDING_SAD = KEEPER_SAD[:8] + STANDING[8:]  # facing us, head dropped: the moment before he turns away
POCKET = STANDING[:12] + [  # the referee reaching round to his back pocket: that arm bent behind him (to do 32)
    '.OFFOJJJJJJJJOFFO...',
    '..OFFJJJJJJJJOFFO...',
    '...OOJJJJJJJJOFFFO..',
    '....OOjJJJJJjOFFFFO.',
    '.....OjjjjjjjOFFFfO.',
    '....OjjjjjjjjjOOOO..',
] + STANDING[18:]


def card(alert, red, second=False):
    """Every card starts the same, so nobody knows which it is: the player stands there in his team's colours, the
    referee walks up, reaches into his pocket and brings the card out edge-on, raises it, and only then does it turn
    to face us, yellow or red. A second yellow (to do 32): the yellow held up, then that arm down, his other hand to
    his back pocket, and that arm up with the red, never two arms up at once. A red (to do 33): the player turns
    side-on and walks off the left edge, head down, while the referee holds the card up."""
    c, _ = colors(alert)
    first = YELLOW if second or not red else RED
    words = not _ACTION_ONLY[0]  # the label and name, left out when the end card follows (to do 30)
    rx, ry = 30, 24  # where the referee stops

    def label(img, t, color):
        if words and t > 0.6:
            small(img, 4, '2ND YELLOW' if second else 'RED CARD' if red else 'YELLOW CARD', color)
            small(img, 55, alert.get('player', ''), WHITE)

    def scene(img, t):
        d = ImageDraw.Draw(img)
        ballpark(d, 50, 20)
        art(d, 6, 24, STANDING, c)  # the player, waiting
        walk = ease(min(1.0, t / 0.35))
        x, y = HI + 2 - (HI + 2 - rx) * walk, ry - (abs(math.sin(t * 22)) if t < 0.35 else 0)
        if t < 0.5:
            art(d, x, y, STANDING, REF_KIT)
            if t > 0.38:  # into the back pocket: the card comes out edge-on, a dark sliver, so you can't see which
                u = (t - 0.38) / 0.12
                d.rectangle([x + 16, y + 15 - 8 * u, x + 17, y + 21 - 8 * u], fill=(40, 40, 45))
        else:
            art(d, x, y - 3, REF_RAISE, REF_KIT)  # the same height as walking, feet on the same line
            cx, cy = x + 14, y - 13  # in his raised hand
            if t < 0.58:
                d.rectangle([cx + 2, cy, cx + 3, cy + 9], fill=(40, 40, 45))  # still edge-on
            else:  # turned to face us
                d.rectangle([cx, cy, cx + 6, cy + 9], fill=first, outline=INK)
        label(img, t, YELLOW if first == YELLOW else RED)

    def red_up(d, phase=1.0):
        """The referee with the red up: in his right hand (a straight red), or his left (a second yellow), the arm
        mirrored, sleeve and all. phase < 1: still edge-on."""
        if second:
            art(d, rx - 1, ry - 3, REF_RAISE, REF_KIT, flip=True)
            if phase < 1:
                d.rectangle([rx + 1, ry - 13, rx + 2, ry - 4], fill=(40, 40, 45))
            else:
                d.rectangle([rx - 2, ry - 13, rx + 4, ry - 4], fill=RED, outline=INK)
        else:
            art(d, rx, ry - 3, REF_RAISE, REF_KIT)
            d.rectangle([rx + 14, ry - 13, rx + 20, ry - 4], fill=RED, outline=INK)

    def pocket(img, t):  # the yellow arm down, his other hand to his back pocket
        d = ImageDraw.Draw(img)
        ballpark(d, 50, 20)
        art(d, 6, 24, STANDING, c)
        art(d, rx, ry, POCKET, REF_KIT)
        label(img, 1, YELLOW)

    def raise_red(img, t):  # that arm comes up, the red edge-on, then turned to face us
        d = ImageDraw.Draw(img)
        ballpark(d, 50, 20)
        art(d, 6, 24, STANDING, c)
        red_up(d, 0 if t < 0.3 else 1)
        label(img, 1, RED)

    def leave(img, t):  # he drops his head, turns side-on and walks off the left edge; the ref holds the red up
        d = ImageDraw.Draw(img)
        ballpark(d, 50, 20)
        red_up(d)
        k = round(t * 25)
        if k == 0:
            art(d, 6, 24, STANDING_SAD, c)
        elif k == 1:
            art(d, 8, 24, SIDE, c)
        else:
            step = k - 2
            art(d, 8 - (step + 1), 24 + (step // 3) % 2, SIDE_WALK[(step // 3) % 2], c)  # a pixel a frame, a bob a step
        label(img, 1, RED)

    if not red:
        return seg(scene, 40) + beat(scene, 16)
    if second:
        opening = [(scene, i / 39) for i in range(40)]  # the yellow up: held about 1.3 s once it faces us
        return opening + seg(pocket, 8) + seg(raise_red, 10) + beat(raise_red, 8) + seg(leave, 26)
    return seg(scene, 40) + beat(scene, 10) + seg(leave, 26)


# ---------- Baseball, basketball ----------

# Baseball sprites in the same hand-drawn style (see art()).
BATTER = [  # facing right; hands at (12, 12), the bat is drawn as a line so it can swing
    '.....OOOOO........',
    '....OJJLJJO.......',
    '...OJJLJJJJO......',
    '...OJJJJJJJJOO....',
    '...OjJJJJOOOOOO...',
    '...OjjJOFFFFO.....',
    '....OjOFFfFFO.....',
    '.....OOFFFFO......',
    '....OOJOOOO.......',
    '...OJJJJJJO.......',
    '..OLJJJJJJJO......',
    '..OLJJJWJJJOOO....',
    '..OJJJWJJJOFFFO...',
    '..OJJJJJJJOFFO....',
    '..OjJJJJJjOOO.....',
    '...OjJJJJjO.......',
    '...OOOJJOOO.......',
    '...OWWWWWWO.......',
    '..OWWWWWWWWO......',
    '..OWWWOOWWWO......',
    '.OWWWO..OWWWO.....',
    '.OWWO....OWWO.....',
    'OWWO......OWWO....',
    'OJJO......OJJO....',
    'OJJO......OJJO....',
    'OKKO......OKKKO...',
    'OKKKO.....OKKKKO..',
    '.OOO.......OOOO...',
]
BB_TOP = [  # running right, batting helmet, arms pumping
    '.......OOOOO....',
    '......OJJLJJO...',
    '.....OJJLJJJJO..',
    '.....OJJJJJJJOOO',
    '.....OjJJJOOOOO.',
    '.....OjjJOFFFO..',
    '......OjOFfFFO..',
    '.......OOFFFO...',
    '....OOOJJOOO....',
    '...OLLJJJJJO....',
    '..OLLJJJJJJJOO..',
    '.OFLJJJJJJJOFFO.',
    '.OFOJJJJJJJOFO..',
    'OFFOJJJJJJJOO...',
    '.OOOjJJJJJO.....',
    '....OjJJJJjO....',
    '....OOJJJJOO....',
]
SLIDER = [  # feet first, leaning back, hand up
    '..OOOOO...................',
    '.OJJLJJO..................',
    '.OJJJJJJOO................',
    '.OjjOFFFO.................',
    'OFOOFFFFO.................',
    'OFFOOFFO..................',
    '.OOJJJJOO.................',
    '..OJJJJJJO................',
    '..OjJJJJJJOO..............',
    '...OjJJJJJWWOOOOO.........',
    '....OjjJWWWWWWWWWOOOOO....',
    '.....OOWWWWWWWWWWWWWJJKKO.',
    '......OWWJWWOOOOOOOOOJJKKO',
    '.......OOOOO........OOOOO.',
]
CATCHER = [  # crouched facing left, mask and mitt
    '.....OOOOO......',
    '....OKKKKKO.....',
    '...OwKwKKKKO....',
    '...OKwKwFKKO....',
    '...OwKwKFKO.....',
    '....OOKKKOO.....',
    '..OOOjjjjjOOO...',
    'OOMMOjjjjjjJJO..',
    'OMMMMOjjjjjJJO..',
    'OMMMMOjjjjjJJO..',
    '.OMMOOjjjjjOOO..',
    '..OOOWWWWWWWWO..',
    '....OWWWWWWWWWO.',
    '...OjjjOOOWWWWO.',
    '...OjjjO..OjjjO.',
    '..OjjjjO..OjjjO.',
    '..OKKKKO.OKKKKO.',
    '...OOOO...OOOO..',
]
UMP_CROUCH = [
    '....OOOO....',
    '...OKKKKO...',
    '..OKwKwKKO..',
    '..OwKwKKKO..',
    '...OOKKOO...',
    '.OOKKKKKKOO.',
    'OKKKKKKKKKKO',
    'OKKKKKKKKKKO',
    '.OKKKKKKKKO.',
    '.OggggggggO.',
    'OgggOOOOgggO',
    'OggO....OggO',
    'OKKO....OKKO',
    '.OO......OO.',
]
UMP_SAFE = [  # arms out: safe
    '.........OOOO.........',
    '........OKKKKO........',
    '.......OKKKKKKO.......',
    '........OFFFFO........',
    '........OFfFFO........',
    '.........OFFO.........',
    'OOOOOOOOOKKKKOOOOOOOOO',
    'OFFKKKKKKKKKKKKKKKKFFO',
    'OOOOOOOOKKKKKKOOOOOOOO',
    '.......OKKKKKKO.......',
    '.......OKKKKKKO.......',
    '.......OKKKKKKO.......',
    '.......OggggggO.......',
    '.......OggggggO.......',
    '.......OgggOggO.......',
    '.......OggO.OggO......',
    '.......OggO.OggO......',
    '.......OggO.OggO......',
    '......OKKKO.OKKKO.....',
    '.......OOO...OOO......',
]
FIELDER = [  # an outfielder from behind, number on his back, glove on our right
    '.....OOOOO......',
    '....OJJJJJO.....',
    '...OJJJJJJJO....',
    '...OJJJJJJJO....',
    '....OjjjjjO.....',
    '....OFFFFFO.....',
    '..OOOJJJJJOOO...',
    '.OJJJJJJJJJJJO..',
    'OJJJJWWWWJJJJJO.',
    'OFJJJJJJWJJJJMMO',
    'OFJJJJJWJJJJJMMO',
    'OFOJJJJWJJJJOMMO',
    'OFOJJJWJJJJJOOO.',
    '.OOjJJJJJJJjO...',
    '...OjJJJJJjO....',
    '...OOOJJJOOO....',
    '...OWWWWWWWO....',
    '...OWWWWWWWO....',
    '...OWWWOWWWO....',
    '...OWWO.OWWO....',
    '...OWWO.OWWO....',
    '...OJJO.OJJO....',
    '...OJJO.OJJO....',
    '..OKKKO.OKKKO...',
    '...OOO...OOO....',
]
FIELDER_LEAP = ['..........OMMO..', '..........OMMO..', '..........OFO...', '..........OFO...'] + FIELDER[:9] + [
    'OFJJJJJJWJJJJO..',
    'OFJJJJJWJJJJJO..',
    'OFOJJJJWJJJJO...',
    'OFOJJJWJJJJJO...',
] + FIELDER[13:]
BB_LEGS = [[row.replace('OKkO......OWwO', 'OJJO......OJJO') for row in LEGS[0]], LEGS[1]]


def bb_runner(d, x, y, color, t):
    art(d, x, y, BB_TOP + BB_LEGS[int(t * 14) % 2], color)


def ballpark(d, ground_y, crowd_to=None):
    """Night ballpark: dark stands with crowd lights, then grass from ground_y down."""
    rink_back(d, ground_y, crowd_to or ground_y - 2)
    for x in range(LO, HI + 1):
        d.line([(x, ground_y), (x, HI)], fill=GRASS if (x // 4) % 2 else GRASS2)  # mowing stripes


def bat(d, hx, hy, angle, length=13):
    """The bat from the hands out at an angle (0 points at the pitcher, -90 straight up)."""
    a = math.radians(angle)
    d.line([(hx, hy), (hx + length * math.cos(a), hy + length * math.sin(a))], fill=BAT, width=2)


def home_run(alert):
    """At the plate: the pitch comes in, a full swing, and the ball is gone. Then the outfield: it carries over
    the fielder's leap at the wall and into the seats. Then fireworks and the distance counting up."""
    c, other = colors(alert)

    def swing(img, t):
        d = ImageDraw.Draw(img)
        ballpark(d, 24, 20)
        d.rectangle([LO, 50, HI, HI], fill=DIRT)
        d.rectangle([26, 57, 38, 58], fill=WHITE)  # the plate, edge-on
        bx, by = 6 + (7 * min(1.0, (t - 0.8) / 0.2) if t > 0.8 else 0), 31  # after the drop: first steps to first
        art(d, bx, by, BATTER, c)
        hx, hy = 6 + 12, by + 12  # where his hands were for the swing
        # the swing as key positions: (time, hands dx, hands dy, bat angle; 0 points at the pitcher, -90 up)
        keys = [(0.0, 0, 0, -115), (0.36, 0, 0, -115), (0.42, -2, -1, -130),  # ready, then the load
                (0.46, 2, 2, -172),  # hands drive forward, the barrel drops flat behind them
                (0.52, 4, 3, 0),  # through the zone: level at the pitcher on contact
                (0.58, 4, -1, -55), (0.66, 2, -6, -100), (1.0, 2, -6, -100)]  # extension, a one-handed finish up high
        if t > 0.7:  # he lets the bat go: it tumbles once and lands on the dirt beside the plate, a little bounce
            u = min(1.0, (t - 0.7) / 0.18)
            fx, fy = hx + 2 - 9 * u, hy - 6 + (57 - hy + 6) * u * u
            if u >= 1 and t < 0.94:
                fy -= 2 * math.sin(math.pi * (t - 0.88) / 0.06) if t < 0.94 else 0
            bat(d, fx, fy, -100 - 260 * u if u < 1 else 180)
        for (t0, x0, y0, a0), (t1, x1, y1, a1) in zip(keys if t <= 0.7 else [], keys[1:]):
            if t <= t1:
                u = (t - t0) / (t1 - t0) if t1 > t0 else 1
                px, py = hx + x0 + (x1 - x0) * u, hy + y0 + (y1 - y0) * u
                if (t0, t1) == (0.46, 0.52):  # whipping round the body, seen from the side: flat, the barrel
                    phi = math.pi * (1 - u)   # swinging from behind him to out in front
                    for k in range(12):  # a swoosh along the barrel's path so far
                        q = math.pi - (math.pi - phi) * k / 11
                        d.point((px + 13 * math.cos(q), py + 1 + 4 * math.sin(q)), (120, 95, 60))
                    d.line([(px, py), (px + 13 * math.cos(phi), py + 1 + 4 * math.sin(phi))], fill=BAT, width=2)
                else:
                    wag = 5 * math.sin(t * 25) if t < 0.36 else 0  # the waggle while he waits
                    bat(d, px, py, a0 + (a1 - a0) * u + wag)
                d.rectangle([px - 1, py - 1, px, py], fill=SKIN)  # his hands on the handle
                break
        if t < 0.5:
            u = t / 0.5
            x, y = HI - u * (HI - hx - 12), hy - 2 + 3 * u
        else:
            u = (t - 0.5) / 0.2  # gone, up and out to right field
            x, y = hx + 14 + u * 50, hy - u * 55
        if LO <= x <= HI - 1 and LO <= y <= HI - 1:
            d.rectangle([x, y, x + 1, y + 1], fill=WHITE)
        if 0.5 <= t < 0.58:  # crack of the bat
            for dx, dy in ((15, -4), (18, 0), (15, 4), (11, -6)):
                d.point((hx + dx, hy + dy), YELLOW)

    def carry(img, t):
        d = ImageDraw.Draw(img)
        ballpark(d, 30, 12)
        d.rectangle([LO, 15, HI, 25], fill=(20, 60, 40))  # the wall
        d.line([(LO, 15), (HI, 15)], fill=YELLOW)
        if alert.get('sub'):
            draw_centered(img, 18, alert['sub'], WHITE)  # the distance, on the wall
        d.rectangle([LO, 26, HI, 31], fill=DIRT)  # warning track
        back = ease(min(1, t / 0.45))  # he backs up to the wall, then leaps
        leap = math.sin(min(1, max(0, t - 0.45) / 0.3) * math.pi) * 9
        fx, fy = 14, 36 - 8 * back - leap
        if 0.45 < t < 0.75:
            art(d, fx, fy - 4, FIELDER_LEAP, other)
        else:
            art(d, fx, fy, FIELDER, other)
        u = min(1, t / 0.72)  # from behind the camera: big and low, then small as it carries out
        x, y = 30 + 16 * u, 66 - 60 * ease(u)
        r = 3 - 2.3 * u
        if t < 0.74:
            d.ellipse([x - r, y - r, x + r, y + r], fill=WHITE, outline=INK)
        else:  # in the seats: the crowd there lights up
            for k in range(14):
                d.point((38 + (k * 7) % 20, 2 + (k * 5) % 11), YELLOW if int(t * 20 + k) % 2 else c)

    def party(img, t):
        fireworks(img, t, [c, YELLOW, WHITE])
        big(img, 26, 'HOME RUN', YELLOW, 2)
        small(img, 40, alert.get('player', ''), c)
        feet = re.match(r'(\d+)', alert.get('sub', ''))
        if feet:
            small(img, 48, f"{round(int(feet[1]) * min(1, t * 2.5))} FT", WHITE)  # counts up
        if 'left' in alert:
            small(img, 56, score_text(alert), GRAY)
    return seg(swing, 30) + seg(carry, 32) + _end(beat(carry) + seg(party))


def plate_scene(d):
    """Home plate from the side: stands, grass, the dirt circle, chalk batter's boxes and the plate."""
    ballpark(d, 24, 20)
    d.rectangle([LO, 38, HI, HI], fill=DIRT)
    d.line([(LO, 38), (HI, 38)], fill=(150, 100, 55))
    d.rectangle([8, 52, 26, 59], outline=WHITE)  # batter's boxes either side of the plate
    d.rectangle([40, 52, 58, 59], outline=WHITE)
    d.polygon([(28, 57), (38, 57), (38, 58), (33, 60), (28, 58)], fill=WHITE)  # the plate


def run_scored(alert):
    """The runner comes down the line and slides into home under the tag, past the catcher and the umpire; the
    throw is late. SAFE!, then the run."""
    c, other = colors(alert)

    def slide(img, t):
        d = ImageDraw.Draw(img)
        plate_scene(d)
        safe = t > 0.74
        if safe:
            art(d, 40, 33, UMP_SAFE, (40, 40, 50))
        else:
            art(d, 50, 44, UMP_CROUCH, (40, 40, 50))
        art(d, 36, 41, CATCHER, other)
        if t < 0.45:
            bb_runner(d, LO - 16 + 22 * t / 0.45, 31, c, t)
        else:
            u = ease(min(1, (t - 0.45) / 0.2))
            x = 2 + 10 * u  # feet reach the plate
            art(d, x, 45, SLIDER, c)
            rnd = random.Random(int(t * 12))
            for _ in range(int(30 * (1 - min(1, (t - 0.45) / 0.45)))):  # dust
                px, py = x + rnd.randint(4, 28), 46 + rnd.randint(-5, 12)
                d.point((px, py), (225, 190, 145))
        if 0.4 < t < 0.72:  # the throw, from the outfield, into the mitt just too late
            u = (t - 0.4) / 0.32
            bx, by = HI - u * (HI - 37), 24 + 25 * u
            d.rectangle([bx, by, bx + 1, by + 1], fill=WHITE)
        if safe:
            d.rectangle([LO, LO, HI, 19], fill=(8, 12, 40))  # clear the crowd lights behind the call
            big(img, 3, 'SAFE!', YELLOW if int(t * 16) % 2 else WHITE, 3)

    def score(img, t):
        band(img, 8, 18, c, 'RUN SCORES')
        n = alert.get('runs') or 1
        big(img, 32, f"{alert['team']['abbr']} +{n}", c, 2)
        if 'left' in alert:
            small(img, 50, score_text(alert), WHITE)
    return seg(slide, 34) + _end(beat(slide) + seg(score, 24))


def mob(img, t, c, seed=5):
    """The team pours onto the field and jumps around home plate; helmets fly."""
    d = ImageDraw.Draw(img)
    plate_scene(d)
    rnd = random.Random(seed)
    for k in range(4):
        home = -2 + k * 15 + rnd.randint(-1, 1)
        x = home - 40 * max(0, 1 - t * 3) * (1 if k % 2 else -1)  # run in from both dugouts
        hop = abs(math.sin(t * 9 + k * 1.3)) * 7 if t > 0.3 else 0
        bb_runner(d, x, 31 - hop, c, t + k * 0.25)
        if k in (1, 2) and t > 0.4:  # helmets in the air
            u = (t - 0.4 + k * 0.2) % 0.5 / 0.5
            hy = 28 - math.sin(u * math.pi) * 16
            d.rectangle([x + 6, hy, x + 10, hy + 2], fill=c, outline=INK)


def walk_off(alert):
    """The winning run slides in; the catcher and the ump slide off, and the team runs in from both sides to mob
    the plate (Matt's notes, 2026-11-03); then WALK-OFF WIN with confetti."""
    c, _ = colors(alert)

    other = colors(alert)[1]

    def pile(img, t):  # the same scene as the slide: the catcher and the ump slide off as they are, and the team
        d = ImageDraw.Draw(img)  # runs in from both sides and jumps around him
        plate_scene(d)
        off = 40 * ease(min(1.0, t / 0.2))  # quick, off the right, no running
        if 40 + off < HI:
            art(d, 40 + off, 33, UMP_SAFE, (40, 40, 50))
        if 36 + off < HI:
            art(d, 36 + off, 41, CATCHER, other)
        if t < 0.15:
            art(d, 12, 45, SLIDER, c)  # still on the plate, then up
        else:
            bb_runner(d, 14, 31 - abs(math.sin(t * 9)) * 6, c, t)
        for k, (start, target) in enumerate(((-22, -4), (-22, 9), (70, 28), (70, 41))):  # two from each side, face to
            x = start + (target - start) * ease(min(1.0, max(0.0, t - 0.08) / 0.35))  # face, each on his own beat
            hop = abs(math.sin(t * 9 + k * 1.3)) * 7 if t > 0.45 else 0
            art(d, x, 31 - hop, BB_TOP + BB_LEGS[int((t + k * 0.25) * 14) % 2], c, flip=start > 0)  # right two face left
        if t > 0.5:
            confetti(img, t, [c, YELLOW, WHITE], seed=4)
        d.rectangle([LO, LO, HI, 14], fill=(8, 12, 40))
        big(img, 3, 'WALK-OFF', YELLOW if int(t * 12) % 2 else WHITE, 2)

    def win_(img, t):
        confetti(img, t, [c, YELLOW, WHITE], seed=3)
        big(img, 10, 'WALK-OFF', YELLOW, 2)
        big(img, 26, 'WIN!', c, 3)
        if 'left' in alert:
            small(img, 50, score_text(alert), WHITE)
    return run_scored(alert)[:48] + seg(pile) + _end(seg(win_, 30))  # the slide and its beat, then the pile


BB_SHOOTER = [  # side-on facing right, rising on the jump shot, both hands up under the ball
    '.........OFFO...',
    '........OFFFO...',
    '........OFFO....',
    '.......OFFO.....',
    '.....OOOFFO.....',
    '....OhhhhOO.....',
    '....OhhhFFO.....',
    '....OhFFFFFO....',
    '.....OFFFFO.....',
    '......OFFO......',
    '....OOJJJJOO....',
    '...OFLJJJJjFO...',
    '...OFLJWWJjFO...',
    '...OOJJJWJjOO...',
    '....OJJWJJjO....',
    '....OJWWWJjO....',
    '....OjJJJjjO....',
    '....OJJJJJJO....',
    '....OJWJOJWJO...',
    '....OJJO.OJJO...',
    '....OFFO..OFFO..',
    '....OFFO..OFFO..',
    '....OFFO..OFFO..',
    '....OWWO..OWWO..',
    '....OWWO..OWWO..',
    '...OKKKO.OKKKKO.',
    '...OOOO..OOOOO..',
]


def basketball(d, cx, cy, r):
    """A basketball: orange, outlined, with its seams once it's big enough to show them."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(235, 115, 35), outline=INK)
    if r >= 3:
        seam = (70, 35, 10)
        d.line([(cx - r + 1, cy), (cx + r - 1, cy)], fill=seam)
        d.line([(cx, cy - r + 1), (cx, cy + r - 1)], fill=seam)
    if r >= 5:  # the curved side seams
        d.arc([cx - r * 1.7, cy - r + 1, cx - r * 0.3, cy + r - 1], -55, 55, fill=seam)
        d.arc([cx + r * 0.3, cy - r + 1, cx + r * 1.7, cy + r - 1], 125, 235, fill=seam)


def swish(alert):
    """Two shots. The jumper: he rises and lets it go toward the hoop. Then the close-up: the ball drops through
    the rim and the net snaps; nothing but net."""
    c, _ = colors(alert)

    def jumper(img, t):
        d = ImageDraw.Draw(img)
        rink_back(d, 50, 30)
        d.rectangle([LO, 50, HI, HI], fill=(190, 135, 75))  # the floor
        d.line([(LO, 50), (HI, 50)], fill=(230, 180, 110))
        # Matt's shooter: the gather (ball at his chest), the rise (ball over his head), the release at the top of
        # the jump, the follow-through as the ball goes off toward the hoop
        gather, rising, release = shooter_frames(c, tuple(alert['team'].get('colors') or ()))
        rise = math.sin(min(1.0, max(0.0, t - 0.25) / 0.6) * math.pi) * 6
        px, py = 18, round(17 - rise)
        pose = gather if t < 0.25 else rising if t < 0.55 else release
        img.paste(pose, (px, py), pose)
        if t < 0.25:
            basketball(d, px + 11, py + 13, 4)  # at his chest
        elif t < 0.55:
            basketball(d, px + 7, py - 2, 4)  # up over his head
        else:  # released: up and away toward the hoop, off the top right
            u = (t - 0.55) / 0.45
            basketball(d, px + 10 + 40 * u, py + 3 - 18 * u - 4 * math.sin(u * math.pi), 4)

    def drop(img, t):
        """Matt's hoop (drawn in Gemini, cleaned to 60 x 56 LEDs): the ball drops in front of the backboard and the
        back of the rim, then behind the front of the rim and the net strands, through and out the bottom."""
        d = ImageDraw.Draw(img)
        d.rectangle([LO, LO, HI, HI], fill=(8, 12, 40))
        hoop, front, mid = hoop_layers()
        img.paste(hoop, (LO, LO), hoop)
        bx, by = 32, -10 + 80 * t
        basketball(d, bx, by, 8)
        if by >= LO + mid:  # through the rim: its front edge and the net are in front of the ball now
            sway = (1 if int(t * 30) % 2 else -1) if 0.55 < t < 0.8 else 0  # the net snaps as it goes
            img.paste(front, (LO + sway, LO), front)

    # the ball drops through the net and out the bottom, no pause; then a moment on the empty net, still swaying
    return seg(jumper, 22) + seg(drop, 26) + beat(lambda img, t: drop(img, 1.0 - 0.02 * (int(t * 8) % 2)), 10)


# ---------- Basketball's replays: the dunk, the rebound, the assist (Matt's sign-off on the mock-ups, 2026-11-10) ----------
# Each cuts like a TV replay: a wide shot of the play with small hand-drawn players, Matt's close-up drawing for the
# big moment (slow motion, then a flash and a jolt), and back out wide. Slow motion is a picture drawn twice or more
# in the timeline: gif.make folds the repeats into one longer frame.
# The small players: O outline; J jersey, j shorts; T headband; S skin, s its shadow; h hair; W socks, K shoes; e eye;
# A a wristband and H big hair, each drawn only on the player who has one (bk_kit).

BK_HEAD = (
    '....HOOOOH....',
    '...HOhhhhOH...',
    '...HOTTTTO....',
    '...HOsSSSO....',
    '...HHsSeSO....',
    '....HOsSO.....',
)
BK_RUN_A = BK_HEAD + (  # full stride, the dribbling hand out in front
    '....OJJJJO....',
    '...OJJJJJOOO..',
    '..OsOJWJJSSSO.',
    '..OsOJJJJOOSO.',
    '..OOOJJJJO.O..',
    '....OjjjjO....',
    '....OjTjjjO...',
    '...OjjOOjjjO..',
    '..OsSO..OsSO..',
    '.OsSO....OsSO.',
    'OsSO......OSO.',
    'OWO.......OWO.',
    'OKKO......OKKO',
    'OOOO......OOOO',
)
BK_RUN_B = BK_HEAD + (  # legs passing, the arms swapped; also a man standing
    '....OJJJJO....',
    '..OOOJJJJO....',
    '.OSSsJWJJOO...',
    '.OOOOJJJJsO...',
    '....OJJJJsO...',
    '....OjjjjOO...',
    '....OjTjjO....',
    '....OjjOjjO...',
    '....OsOOsSO...',
    '....OsO.OsSO..',
    '....OsO..OSO..',
    '....OWO.OWO...',
    '....OKKOOKKO..',
    '....OOOOOOOO..',
)
BK_CROUCH = ('.' * 14,) * 3 + BK_HEAD + (  # knees bent, both hands out in front: the gather, boxing out, a landing
    '....OJJJJO....',
    '...OJJJJJOOO..',
    '...OsJWJJASO..',
    '...OOJJJJOO...',
    '....OjjjjO....',
    '...OjjTjjjO...',
    '..OsSOOOjsSO..',
    '..OsO....OsO..',
    '..OWO....OWO..',
    '..OKKO...OKKO.',
    '..OOOO...OOOO.',
)
BK_FLY = (  # in the air: the ball arm cocked back over his head, the other reaching, one knee up
    'OO............',
    'OSO...OOOO....',
    'OSSO.OhhhhO...',
    '.OSSOOTTTTO...',
    '..OSsOsSSSO...',
    '...OsOsSeSO...',
    '....OOOsSO....',
    '....OJJJJOOO..',
    '....OJWJJJSSO.',
    '....OJJJJOOSSO',
    '....OJJJJO.OO.',
    '...OjjjjjOO...',
    '..OjjTjjjjsO..',
    '.OsSOOOOOsSO..',
    'OsSO.....OSO..',
    'OWO......OWO..',
    'OKKO.....OKKO.',
    'OOOO.....OOOO.',
)
BK_SLAM = (  # in the air at the rim: the ball arm up and over, about to throw it down
    '......OOOO.OO.',
    '.....OhhhhOSSO',
    '.....OTTTTOSO.',
    '.....OsSSSOSO.',
    '.....OsSeSSO..',
    '......OsSOO...',
    '....OOJJJJO...',
    '...OsJJWJJO...',
    '..OsOJJJJO....',
    '..OO.OJJJJO...',
    '....OjjjjjO...',
    '...OjjTjjjO...',
    '..OsSOOOjsO...',
    '.OsSO...OsSO..',
    '.OWO.....OWO..',
    'OKKO.....OKKO.',
    'OOOO.....OOOO.',
)
BK_JUMP = (  # both arms straight up, legs hanging: going up for it, or holding the ball out of reach
    '...OO....OO...',
    '..OSSO..OSSO..',
    '..OsSO..OsSO..',
    '..OsSOOOOsSO..',
    '..OsOhhhhOSO..',
    '..OsOTTTTOAO..',
    '..OsOsSSSOAO..',
    '..OsOsSeSOSO..',
    '..OJJOsSOJJO..',
    '...OJJJJJJO...',
    '...OJJWJJJO...',
    '...OJJJJJJO...',
    '...OJJJJJJO...',
    '...OjjjjjjO...',
    '...OjjTjjjO...',
    '...OjjOOjjO...',
    '...OsSO.OsSO..',
    '...OsSO.OsSO..',
    '...OsO...OsO..',
    '...OWO...OWO..',
    '...OKKO..OKKO.',
    '...OOOO..OOOO.',
)
_BK_HANG = (  # hanging from the rim by both hands, head back, shouting
    '.......OOOO...',
    '.......OSSO...',
    '.......OsSO...',
    '......OOsSO...',
    '.....OhOsSO...',
    '....OhhTOSO...',
    '....OsSTOSO...',
    '....OseSSOO...',
    '....OsWWO.....',
    '.....OsSO.....',
    '....OJJJJO....',
    '....OJWJJO....',
    '....OJJJJO....',
    '....OJJJJO....',
    '....OjjjjO....',
    '....OjTjjO....',
    '....OjjjjO....',
)
BK_HANG = (_BK_HANG + (  # his legs swung forward
    '....OsOOsO....',
    '....OsO.OsO...',
    '.....OsO.OsO..',
    '.....OWO.OWO..',
    '.....OKKOOKKO.',
    '.....OOOOOOOO.',
), _BK_HANG + (  # and back
    '....OsOOsO....',
    '...OsO.OsO....',
    '..OsO.OsO.....',
    '..OWO.OWO.....',
    '..OKKOOKKO....',
    '..OOOOOOOO....',
))
BK_FLOOR, BK_FEET, BK_CROWD_TO = 44, 56, 32  # the floor's top edge; the row his soles are on; the stands' last row
BK_RIM_Y, BK_RIM_X0, BK_BOARD_X, BK_BASELINE = 25, 46, 55, 58  # the rim's row and front end; the backboard; the end line
BK_NIGHT, BK_FLASH = (8, 12, 40), (235, 238, 255)
_bk_rnd = random.Random(11)
BK_CROWD = [(x, y, _bk_rnd.randrange(3), _bk_rnd.randrange(6)) for y in range(LO + 1, BK_CROWD_TO - 2, 3)
            for x in range(LO + (y % 2), HI + 1, 2) if _bk_rnd.random() < 0.8]  # each fan: a skin tone and a shirt


def trim_color(main, team_colors_raw):
    """A team's second colour for trim: the first of its colours that stands apart from its main one, else white."""
    raw = [c for c in team_colors_raw if c and len(c) == 6]
    alts = [team_color([c]) for c in raw[1:] + raw[:1]]
    return next((a for a in alts if sum(abs(x - y) for x, y in zip(a, main)) >= 120), (235, 235, 240))


def bk_kit(main, trim, look):
    """A small player's colours, so each matches the close-up he cuts to: 'dunker' (Matt's dunker: a headband),
    'center' (his rebounder: no headband, a wristband), 'guard' (his point guard: big hair, no headband), or 'them'
    (the other team's man: no headband, lighter skin, so the two never look like twins)."""
    hair, skin = (40, 28, 22), (190, 120, 80)
    pal = {'O': INK, 'J': main, 'j': tuple(int(v * 0.65) for v in main), 'T': trim, 'S': skin, 's': (150, 95, 60),
           'h': hair, 'W': (245, 245, 245), 'K': (200, 205, 215), 'e': (30, 20, 20), 'A': skin, 'H': None}
    if look == 'center':
        pal.update(T=hair, A=trim)
    elif look == 'guard':
        pal.update(T=hair, H=hair)
    elif look == 'them':
        pal.update(T=hair, S=(230, 170, 125), s=(190, 130, 95), A=(230, 170, 125))
    return tuple(sorted(pal.items(), key=lambda kv: kv[0]))


@lru_cache(maxsize=256)
def bk_sprite(rows, kit, flip=False):
    pal = dict(kit)
    im = Image.new('RGBA', (len(rows[0]), len(rows)))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != '.' and pal[ch]:
                im.putpixel((x, y), pal[ch] + (255,))
    return im.transpose(Image.FLIP_LEFT_RIGHT) if flip else im


def bk_arena(img, k, team, trim, other, wild=0.0, bend=0, shake=0):
    """The wide shot's background, side-on: the crowd, the lit boards along the sideline, the court with its lines and
    the key in the team's colour, and the basket on the right. k: the frame, for what flickers. wild 0..1: how many
    camera flashes pop, and past half the crowd is up and bouncing. bend: the rim's front end pulled down this far
    (the net sways with it). shake: the backboard knocked this many pixels sideways."""
    d = ImageDraw.Draw(img)
    d.rectangle([LO, LO, HI, BK_CROWD_TO], fill=(16, 16, 28))
    shirts = (team, team, team, other, (230, 230, 230), (200, 60, 60))
    for x, y, skin, shirt in BK_CROWD:  # they sit back in the dark
        up = 1 if wild > 0.5 and (x + k) % 4 < 2 else 0
        d.point((x, y - up), tuple(v * 2 // 5 for v in SKIN_TONES[skin]))
        d.point((x, y + 1 - up), tuple(v * 2 // 5 for v in shirts[shirt]))
    rnd = random.Random(k * 7 + 1)
    for _ in range(int(1 + 9 * wild)):  # camera flashes
        x, y = rnd.randrange(LO + 1, HI - 1), rnd.randrange(LO + 2, BK_CROWD_TO - 3)
        if rnd.random() < 0.5:
            d.line([(x - 1, y), (x + 1, y)], fill=(170, 170, 200))
            d.line([(x, y - 1), (x, y + 1)], fill=(170, 170, 200))
        d.point((x, y), WHITE)
    d.rectangle([LO, BK_CROWD_TO + 1, HI, BK_FLOOR - 1], fill=(26, 28, 44))  # the wall under the stands
    for x in range(LO, HI + 1, 15):  # the lit boards
        c = team if (x // 15) % 2 else trim
        d.rectangle([x, BK_CROWD_TO + 3, x + 13, BK_FLOOR - 3], fill=tuple(v // 3 for v in c))
        d.line([(x, BK_CROWD_TO + 3), (x + 13, BK_CROWD_TO + 3)], fill=tuple(v * 2 // 3 for v in c))
    d.rectangle([LO, BK_FLOOR, HI, HI], fill=(190, 135, 75))  # the floor
    d.line([(LO, BK_FLOOR), (HI, BK_FLOOR)], fill=(230, 180, 110))
    line = (240, 235, 225)  # the court's lines: both sidelines, the three-point arc, the key and its circle, the baseline
    d.line([(LO, BK_FLOOR + 1), (HI, BK_FLOOR + 1)], fill=line)
    d.line([(LO, HI - 1), (HI, HI - 1)], fill=line)
    d.arc([8, BK_FLOOR + 2, 108, HI - 2], 90, 270, fill=line)
    d.rectangle([32, BK_FLOOR + 5, BK_BASELINE, HI - 4], fill=tuple(v * 4 // 5 for v in team), outline=line)
    d.arc([26, BK_FLOOR + 5, 38, HI - 4], 90, 270, fill=line)
    d.line([(BK_BASELINE, BK_FLOOR + 1), (BK_BASELINE, HI - 1)], fill=line)
    bx = BK_BOARD_X + shake  # the basket: the post and its arm, the backboard side-on, the rim and the net
    d.rectangle([60, 22, HI, BK_FLOOR + 3], fill=(70, 74, 90))
    d.line([(bx + 2, 21), (HI, 21)], fill=(70, 74, 90))
    d.line([(bx + 2, 22), (HI, 22)], fill=(50, 52, 66))
    d.rectangle([bx, 11, bx + 1, 27], fill=(240, 240, 245))
    d.line([(bx + 1, 11), (bx + 1, 27)], fill=(160, 165, 180))
    d.line([(BK_RIM_X0, BK_RIM_Y + bend), (bx - 1, BK_RIM_Y)], fill=(255, 110, 30))
    sway = (k % 2) * 2 - 1 if bend else 0
    for r in range(1, 7):  # the net, narrowing
        for x in range(BK_RIM_X0 + r // 3, bx - r // 3):
            if (x + r) % 2 == 0:
                d.point((x + (sway if r > 2 else 0), BK_RIM_Y + r + (bend if x < BK_RIM_X0 + 4 else 0)), (225, 225, 235))


def bk_shadow(img, x, small=False):
    """A small player's shadow on the floor under him, darkening what's there. It stays down when he's in the air
    (smaller then), which is what shows how high he is."""
    for sx in range(x + (4 if small else 2), x + (10 if small else 12)):
        if LO <= sx <= HI:
            img.putpixel((sx, BK_FEET + 1), tuple(v * 3 // 5 for v in img.getpixel((sx, BK_FEET + 1))))


def bk_stand(img, rows, kit, x, lift=0, flip=False):
    """A small player with his soles on the floor line, or lift pixels above it, and his shadow."""
    bk_shadow(img, x, small=lift > 3)
    spr = bk_sprite(rows, kit, flip)
    img.paste(spr, (x, BK_FEET - len(rows) + 1 - lift), spr)


def bk_ball(img, xy):
    basketball(ImageDraw.Draw(img), round(xy[0]), round(xy[1]), 2)


def bk_streaks(d, k, team, down=False):
    """Speed lines racing past behind a close-up: sideways, or down the picture (he's rising; a negative k runs them
    up, he's falling)."""
    rnd = random.Random(5)
    shades = [tuple(v // 2 for v in team), tuple(v // 3 for v in team), (70, 80, 120), (150, 160, 200)]
    for _ in range(16):
        a, b, n, c = rnd.randrange(LO, HI), rnd.randrange(0, 90), rnd.randrange(6, 20), rnd.choice(shades)
        at = (b + k * 17) % 90 - 20 if down else (b - k * 15) % 90 - 20
        if at + n >= LO and at <= HI:
            d.line([(a, max(LO, at)), (a, min(HI, at + n))] if down else [(max(LO, at), a), (min(HI, at + n), a)], fill=c)


def bk_sparks(d, x, y, k, rays=((-3, -3), (-4, 0), (-2, 3), (1, -4))):
    """A clang off the rim: short lines out from (x, y), further out on the second frame (k 1)."""
    for dx, dy in rays:
        d.line([(x + dx * (1 + k), y + dy * (1 + k)), (x + dx * (2 + k), y + dy * (2 + k))], fill=YELLOW if k else WHITE)


def cut(draw, n, holds=()):
    """One shot as timeline steps: pictures draw(img, 0..n-1), picture i drawn holds[i] times over (once past the end
    of holds). Twice is slow motion."""
    return [(lambda img, t, i=i: draw(img, i), 0) for i in range(n) for _ in range(holds[i] if i < len(holds) else 1)]


def jolted(img, scene, shift):
    """The whole picture knocked shift pixels off its place for a frame (an impact), black where it left."""
    ImageDraw.Draw(img).rectangle([0, 0, 63, 63], fill=(0, 0, 0))
    img.paste(scene, shift)


def dunk(alert):
    """The slam dunk, in three shots (to do 47). Wide: he dribbles in on the break, gathers and takes off, slowing as
    he rises to the rim, his shadow left on the floor. Close up (Matt's dunker and rim, Gemini, 2026-11-03; he's on
    the rim's far side, so the rim and net are in front of him): slow motion with the ball cocked back and speed
    lines past him, then the arm comes down at full speed, a flash, the picture jolts, lines burst from the ring and
    the ball rockets out of the net. Wide again: he hangs on the bent rim, legs swinging, the ball bounces away and
    the crowd is up, cameras flashing."""
    c, oc = colors(alert)
    raw = tuple(alert['team'].get('colors') or ())
    trim = trim_color(c, raw)
    kit = bk_kit(c, trim, 'dunker')
    poses = dunker_frames(c, raw)
    rims = [hoop_layers(DUNK / f'rim{k}.png', True) for k in range(3)]
    RX, RY = RIM_AT
    ring_x, ring_y = RX + 9, RY + rims[0][2]  # where the ball goes in: the near half of the ring
    TAKEOFF, FLIGHT, HANG = 9, 10, 16

    def drive(img, i):  # in from the left, two hard dribbles
        bk_arena(img, i, c, trim, oc)
        x = round(-6 + (TAKEOFF + 6) * i / 8)
        bk_stand(img, BK_RUN_A if i % 4 < 2 else BK_RUN_B, kit, x)
        bk_ball(img, (x + 13, BK_FEET - 12 + 10 * abs(math.sin(i / 8 * math.pi * 2))))

    def gather(img, i):
        bk_arena(img, 8 + i, c, trim, oc)
        bk_stand(img, BK_CROUCH, kit, TAKEOFF)
        bk_ball(img, (TAKEOFF + 11, BK_FEET - 11))

    def fly(img, i):  # up fast, slowing to the top of the jump
        t = i / (FLIGHT - 1)
        x, y = round(TAKEOFF + 1 + 20 * t), round(BK_FEET - 19 - 25 * math.sin(t * math.pi / 2))
        bk_arena(img, 10 + i, c, trim, oc, wild=0.25 + 0.5 * i / FLIGHT)
        bk_shadow(img, x, small=i > 2)
        spr = bk_sprite(BK_FLY, kit)
        img.paste(spr, (x, y), spr)
        bk_ball(img, (x, y - 1))

    def closeup(img, pose, at, k, rim=0, ball=None, bg=BK_NIGHT, lines=None, burst=0.0, shift=(0, 0)):
        scene = Image.new('RGB', (64, 64), bg)
        d = ImageDraw.Draw(scene)
        if lines:
            bk_streaks(d, k, c, down=lines == 'down')
        hoop, front, _ = rims[rim]
        scene.paste(poses[pose], at, poses[pose])
        scene.paste(hoop, (RX, RY), hoop)
        if ball:  # out of the net, a streak behind it; the ring's front edge and the net in front of it
            d.line([(ball[0], ball[1] - 22), (ball[0], ball[1] - 8)], fill=(255, 150, 60), width=3)
            closeup_ball(scene, *ball)
            scene.paste(front, (RX, RY), front)
        if burst:  # the rim rattles: lines burst out from the ring
            for a in range(0, 360, 30):
                r0, r1 = 13 + 16 * burst, 19 + 26 * burst
                ca, sa = math.cos(math.radians(a + 15)), math.sin(math.radians(a + 15)) * 0.8
                d.line([(ring_x + r0 * ca, ring_y + r0 * sa), (ring_x + r1 * ca, ring_y + r1 * sa)],
                       fill=WHITE if a % 60 else YELLOW)
        jolted(img, scene, shift)

    SLAMMED = (ring_x - 17, ring_y - 2)

    def cock(img, i):  # hanging in the air, the ball back behind his head
        closeup(img, 1, (-4 + 3 * i, 2 - 2 * i), i, lines='side')

    def slam(img, i):  # the arm comes over and down
        u = ease(i / 2)
        closeup(img, 2, (round(ring_x - 23 + 6 * u), round(ring_y - 18 + 16 * u)), 3 + i, lines='down')

    def flash(img, i):
        closeup(img, 6, SLAMMED, 0, rim=1, bg=BK_FLASH)

    def rattle(img, i):  # the picture jolts, the ball rockets out
        closeup(img, 6, SLAMMED, i, rim=1 if i < 3 else 2, ball=(ring_x, ring_y + 10 + 14 * i), burst=(i + 1) / 5,
                shift=((0, 3), (-1, -2), (1, 2), (0, -1), (0, 0))[i])

    def hang(img, i):
        t = i / (HANG - 1)
        bk_arena(img, 30 + i, c, trim, oc, wild=1.0, bend=2 if i < 10 else 1, shake=(1, -1, 1, 0)[i] if i < 4 else 0)
        at = (BK_RIM_X0 - 9, BK_RIM_Y + 1)
        bk_shadow(img, at[0], small=True)
        spr = bk_sprite(BK_HANG[(i // 3) % 2], kit)
        img.paste(spr, at, spr)
        # the ball: out of the net, off the floor in the key, and away to the left in smaller and smaller hops
        bounce, hops = 5 * t, int(5 * t)
        high = (0, 20, 12, 6, 2, 0)[hops]
        y = BK_FEET - 1 - high * math.sin((bounce - hops) * math.pi) if hops else 34 + (BK_FEET - 35) * bounce ** 2
        bk_ball(img, (51 - 44 * t, y))

    return cut(drive, 8) + cut(gather, 2) + cut(fly, FLIGHT, (1, 1, 1, 1, 1, 1, 2, 2, 2, 2)) + cut(cock, 3, (2, 2, 2)) + \
        cut(slam, 3) + cut(flash, 1) + cut(rattle, 5) + cut(hang, HANG)


def rebound(alert):
    """10 rebounds, in three shots (to do 47). Wide: two men jostle under the basket, ours on the inside; a shot
    drops onto the front of the rim and clangs off, the ball pops up and both go up, ours first and higher, slowing
    at the top as it comes down to his hands. Close up (Matt's center, Gemini, 2026-11-03): slow motion as he rises
    with the ball dropping in, a flash and a jolt as both hands clamp on, then he rips it down and chins it. Wide
    again: he lands in a crouch with a thud and a puff of dust, the other man comes down empty-handed and backs off,
    and he stands with the ball held high."""
    c, oc = colors(alert)
    raw = tuple(alert['team'].get('colors') or ())
    trim = trim_color(c, raw)
    us, them = bk_kit(c, trim, 'center'), bk_kit(oc, trim, 'them')
    poses = rebounder_frames(c, raw)
    hoop = hoop_layers(DUNK / 'rim0.png', True)[0]
    RX, RY = RIM_AT[0], RIM_AT[1] + 10  # lower than the dunk's, so the ball has room above the ring
    JX = (29, 19, 22, 23, 35)  # each pose's jersey middle, so his body stays put as the poses change
    CATCH = (24 - JX[1] + 27, 9)  # where the ball sits in his hands overhead, close up
    US_X, THEM_X, UP = 31, 17, 9  # he has the inside spot, between the other man and the basket
    HIT = (BK_RIM_X0 - 1, BK_RIM_Y - 3)  # the ball against the front of the rim
    HANDS = (US_X + 7, 17)  # where it comes down to: between his hands at the top of his jump

    def shot(img, i):  # a shot from off the left drops onto the front of the rim; the two of them jostle under it
        t = i / 6
        bk_arena(img, i, c, trim, oc)
        bk_stand(img, BK_CROUCH, them, THEM_X + (i // 2) % 2)
        bk_stand(img, BK_CROUCH, us, US_X - (i // 2) % 2)
        bk_ball(img, (LO + 4 + (HIT[0] - LO - 4) * t, 12 + (HIT[1] - 12) * t - 9 * math.sin(t * math.pi)))

    def clang(img, i):  # the rim dips, sparks off its front end
        bk_arena(img, 7 + i, c, trim, oc, bend=1, shake=1 - 2 * i)
        bk_stand(img, BK_CROUCH, them, THEM_X)
        bk_stand(img, BK_CROUCH, us, US_X)
        bk_ball(img, HIT)
        bk_sparks(ImageDraw.Draw(img), HIT[0], HIT[1], i)

    def up(img, i):  # the ball pops up and comes down; he goes first and higher
        t = i / (UP - 1)
        bk_arena(img, 9 + i, c, trim, oc, wild=0.2 + 0.4 * t)
        if i < 3:
            bk_stand(img, BK_CROUCH, them, THEM_X)
        else:
            bk_stand(img, BK_JUMP, them, THEM_X + 2, lift=round(7 * math.sin((i - 3) / (UP - 4) * math.pi / 2)))
        if i < 1:
            bk_stand(img, BK_CROUCH, us, US_X)
        else:
            bk_stand(img, BK_JUMP, us, US_X, lift=round(15 * math.sin((i - 1) / (UP - 2) * math.pi / 2)))
        bk_ball(img, (HIT[0] + (HANDS[0] - HIT[0]) * t, HIT[1] + (HANDS[1] - HIT[1]) * t - 15 * math.sin(t * math.pi)))

    def closeup(img, pose, y, k, ball=None, bg=BK_NIGHT, lines=1, shift=(0, 0)):
        """lines: 1 the speed lines run down (he's rising), -1 up (he's coming down), 0 none."""
        scene = Image.new('RGB', (64, 64), bg)
        if lines:
            bk_streaks(ImageDraw.Draw(scene), k * lines, c, down=True)
        scene.paste(hoop, (RX, RY), hoop)
        if ball:
            closeup_ball(scene, *ball)
        scene.paste(poses[pose], (24 - JX[pose], y), poses[pose])  # he's in front of the basket
        jolted(img, scene, shift)

    def rise(img, i):  # arms up, the ball dropping to his hands
        closeup(img, 0, 12 - 4 * i, i, ball=(CATCH[0], -14 + 7 * i))

    def flash(img, i):  # both hands on it
        closeup(img, 1, 0, 0, bg=BK_FLASH, lines=0)

    def clamp(img, i):  # the picture jolts
        closeup(img, 1, 0, i, lines=0, shift=((0, -2), (1, 1), (0, -1), (0, 0))[i])

    def rip(img, i):  # he pulls it down and chins it, falling
        pose, y = ((2, 3), (2, 6), (3, 8), (3, 10), (3, 11))[i]
        closeup(img, pose, y, i, lines=-1)

    def land(img, i):
        scene = Image.new('RGB', (64, 64))
        bk_arena(scene, 40 + i, c, trim, oc, wild=1.0)
        d = ImageDraw.Draw(scene)
        bk_stand(scene, BK_CROUCH if i < 4 else BK_RUN_B, them, THEM_X + 2 - min(i, 6))  # empty-handed, backing off
        if i < 5:  # down in a crouch, the ball at his chest, dust kicked up either side
            bk_stand(scene, BK_CROUCH, us, US_X)
            bk_ball(scene, (US_X + 9, BK_FEET - 11))
            for side in (-1, 1) if i else ():
                px = US_X + 7 + side * (6 + 2 * i)
                d.point((px, BK_FEET - i // 2), (235, 215, 180))
                d.point((px - side, BK_FEET + 1 - i), (210, 185, 150))
        else:  # then up, the ball held high out of reach
            hop = (i // 3) % 2
            bk_stand(scene, BK_JUMP, us, US_X, lift=hop)
            bk_ball(scene, (US_X + 7, BK_FEET - len(BK_JUMP) - 1 - hop))
        jolted(img, scene, ((0, 2), (0, -1))[i] if i < 2 else (0, 0))  # the thud

    return cut(shot, 7) + cut(clang, 2) + cut(up, UP, (1, 1, 1, 1, 1, 1, 2, 2, 2)) + cut(rise, 4, (2, 2, 2, 2)) + \
        cut(flash, 1) + cut(clamp, 4) + cut(rip, 5) + cut(land, 14)


POINT = 22  # frames on the passer pointing at the end of 10 assists, about 1.6 s (Matt: hold on him longer)


def alley_oop(alert, point=True):
    """10 assists, and the alley-oop dunk: the passer's play, in four shots (to do 47). Wide: the point guard
    dribbles on the left, his man in front of him, and a teammate breaks for the basket; the guard picks the ball
    up. Close up (Matt's point guard, Gemini, 2026-11-03): he sizes it up, winds up in slow motion, a flash as it
    leaves his hands, and the lob flies off the top right. Wide again: the lob goes over the defender's reach into
    the cutter's two hands at the top of his jump, he cocks it back as he glides to the rim, throws it down and hangs
    there while the ball bounces away. Then the guard close up, pointing at him (point; left off the alley-oop dunk,
    which is the dunker's alert and ends on him)."""
    c, oc = colors(alert)
    raw = tuple(alert['team'].get('colors') or ())
    trim = trim_color(c, raw)
    guard, mate, them = bk_kit(c, trim, 'guard'), bk_kit(c, trim, 'dunker'), bk_kit(oc, trim, 'them')
    poses = passer_frames(c, raw)
    JX = (14, 13, 15, 13, 27)  # each pose's jersey, so he stays put as the poses change
    PASS_X, DEF_X, WAIT_X, TAKEOFF_X = 1, 14, 28, 33  # the passer; his defender; the cutter waiting, then going up
    LOB = 6
    CAUGHT = (TAKEOFF_X + 3, 13)  # the cutter's (x, lift) when the lob gets to him
    START = (PASS_X + 13, BK_FEET - 20)  # the passer's hand
    HOOK = (BK_RIM_X0 - 9, BK_RIM_Y + 1)  # where the hanging sprite goes, its hands on the rim

    def hands(x, lift):  # the ball held in the arms-up sprite's two hands
        return x + 6.5, BK_FEET - len(BK_JUMP) - lift + 1

    def setup(img, i):
        bk_arena(img, i, c, trim, oc)
        if i < 6:  # the cutter waits past the defender, then breaks for the basket
            bk_stand(img, BK_RUN_B, mate, WAIT_X)
        else:
            bk_stand(img, BK_RUN_A if i % 2 else BK_RUN_B, mate, WAIT_X + i - 6)
        bk_stand(img, BK_CROUCH, them, DEF_X + (i // 3) % 2, flip=True)
        if i < 10:
            bk_stand(img, BK_RUN_B, guard, PASS_X)
            bk_ball(img, (PASS_X + 12, BK_FEET - 11 + 9 * abs(math.sin(i / 5 * math.pi))))
        else:  # he picks the ball up: he's seen him
            bk_stand(img, BK_CROUCH, guard, PASS_X)
            bk_ball(img, (PASS_X + 11, BK_FEET - 11))

    def closeup(img, pose, k, ball=None, bg=BK_NIGHT, lines=False, shift=(0, 0), flashes=False):
        scene = Image.new('RGB', (64, 64), bg)
        d = ImageDraw.Draw(scene)
        if lines:
            bk_streaks(d, k, c)
        if flashes:  # the crowd's cameras going off behind him
            rnd = random.Random(k)
            for _ in range(7):
                x, y = rnd.randrange(LO + 1, HI - 1), rnd.randrange(LO + 1, 40)
                d.line([(x - 1, y), (x + 1, y)], fill=(170, 170, 200))
                d.line([(x, y - 1), (x, y + 1)], fill=(170, 170, 200))
                d.point((x, y), WHITE)
        if ball:  # the pass on its way, a streak behind it
            d.line([(ball[0] - 14, ball[1] + 8), (ball[0] - 5, ball[1] + 3)], fill=(255, 150, 60), width=3)
            closeup_ball(scene, *ball)
        scene.paste(poses[pose], (18 - JX[pose], 2), poses[pose])
        jolted(img, scene, shift)

    def windup(img, i):
        closeup(img, 1, i, lines=True)

    def release(img, i):  # full speed: the lob flies off the top right
        closeup(img, 3, 3 + i, ball=(18 - JX[3] + 50 + 9 * i, 6 - 6 * i), lines=True, shift=((-2, 1), (1, 0), (0, 0), (0, 0))[i])

    def others(img, i):  # the defender jumps and can't get there; the passer watches it go
        reach = max(0, min(i, 6 - i))
        bk_stand(img, BK_JUMP if reach else BK_CROUCH, them, DEF_X, lift=2 * reach, flip=True)
        bk_stand(img, BK_RUN_B, guard, PASS_X)

    def lob(img, i):  # up over the defender's hands and down into the cutter's, at the top of his jump
        t = i / (LOB - 1)
        up = math.sin(t * math.pi / 2)
        x, lift = round(TAKEOFF_X + (CAUGHT[0] - TAKEOFF_X) * up), round(CAUGHT[1] * up)
        bk_arena(img, 30 + i, c, trim, oc, wild=0.3)
        others(img, i)
        bk_stand(img, BK_JUMP if lift else BK_CROUCH, mate, x, lift=lift)
        end = hands(*CAUGHT)
        bk_ball(img, (START[0] + (end[0] - START[0]) * t, START[1] + (end[1] - START[1]) * t - 14 * math.sin(t * math.pi)))

    def carry(img, i):  # caught: he cocks it back and glides to the rim, then brings it up and over
        bk_arena(img, 36 + i, c, trim, oc, wild=0.6)
        others(img, LOB + i)
        if i < 2:
            x, y = CAUGHT[0] + 1 + i, BK_FEET - len(BK_JUMP) + 1 - CAUGHT[1] + 3  # his head where the arms-up one was
            ball = (x, y - 1)
            spr = bk_sprite(BK_FLY, mate)
        else:
            x, y = BK_RIM_X0 + 3 - 13, BK_RIM_Y - 3
            ball = (x + 13, y - 1)  # in his hand, over the rim
            spr = bk_sprite(BK_SLAM, mate)
        bk_shadow(img, x, small=True)
        img.paste(spr, (x, y), spr)
        bk_ball(img, ball)

    def slam(img, i):  # he throws it down and hangs on the bent rim, the ball through the net and bouncing away
        bk_arena(img, 40 + i, c, trim, oc, wild=1.0, bend=2 if i < 4 else 1, shake=(1, -1, 1, 0)[i] if i < 4 else 0)
        others(img, LOB + 3 + i)
        bk_shadow(img, HOOK[0], small=True)
        spr = bk_sprite(BK_HANG[(i // 3) % 2], mate)
        img.paste(spr, HOOK, spr)
        y = BK_RIM_Y + 4 + (BK_FEET - 1 - BK_RIM_Y - 4) * (min(i, 3) / 3) ** 2 if i <= 3 else \
            BK_FEET - 1 - 9 * math.sin((i - 3) / 3 * math.pi)
        bk_ball(img, (BK_RIM_X0 + 4 - 3 * max(0, i - 3), y))
        if i == 0:
            bk_sparks(ImageDraw.Draw(img), BK_RIM_X0 + 3, BK_RIM_Y, 1, ((-4, -3), (-5, 1), (0, -5), (3, -4)))

    def pointing(img, i):
        closeup(img, 4, 50 + i, flashes=True, shift=(0, -(i // 2 % 2)))

    return cut(setup, 12) + cut(lambda img, i: closeup(img, 0, i), 2, (2, 1)) + cut(windup, 3, (2, 2, 2)) + \
        cut(lambda img, i: closeup(img, 2, 0, bg=BK_FLASH), 1) + cut(release, 4) + cut(lob, LOB, (1, 1, 1, 1, 1, 2)) + \
        cut(carry, 3, (2, 2, 1)) + cut(slam, 7) + (cut(pointing, POINT) if point else [])


def milestone(alert):
    """A big night: the play, then the number counts up to the milestone with his name. The jump shot for points,
    the rebound for 10 REB, the alley-oop for 10 AST; double- and triple-doubles show his stat line instead."""
    label = alert.get('label', '')
    if 'DOUBLE' in label:
        return stat_line(alert)
    play = rebound(alert) if label.endswith('REB') else alley_oop(alert) if label.endswith('AST') else swish(alert)
    return play + count_up(alert)


def count_up(alert):
    """The number ticking up to the milestone (40 PTS), fireworks, and his name."""
    c, _ = colors(alert)
    m = re.match(r'(\d+)\s*(.*)', alert.get('label', ''))
    n, what = (int(m[1]), m[2]) if m else (0, alert.get('label', ''))

    def count(img, t):
        fireworks(img, t, [c, YELLOW, WHITE], spots=((10, 14), (54, 12), (32, 8)))
        shown = n if t > 0.6 else max(0, n - 6 + int(t / 0.6 * 6))  # ticks up the last few
        big(img, 12, str(shown), YELLOW if shown == n else WHITE, 4)
        small(img, 36, what, WHITE)
        small(img, 46, alert.get('player', ''), c)
    return seg(count, 34)


STAT_ORDER = ('PTS', 'REB', 'AST', 'STL', 'BLK')


def stat_line(alert):
    """A basketball rolls across the top, its seams turning, and DOUBLE-DOUBLE (or TRIPLE-DOUBLE) shows in yellow
    behind it; then his double-figure stats tick in one under another (24 PTS, 12 REB, 10 AST), then his name.
    Points always lead, even under 10."""
    c, _ = colors(alert)
    stats = alert.get('stats') or {}
    lines = [k for k in STAT_ORDER if stats.get(k, 0) >= 10 or k == 'PTS' and k in stats][:3]
    rows = [18, 29, 40] if len(lines) == 3 else [22, 34]

    def draw(img, t):
        fireworks(img, t, [c, YELLOW, WHITE], spots=((8, 30), (56, 30)))  # clear of the stat lines' ends
        small(img, 7, alert.get('label', ''), YELLOW)
        for k, (stat, y) in enumerate(zip(lines, rows)):
            u = (t - 0.1 - 0.2 * k) / 0.2  # each line in turn, its number ticking up the last few
            if u < 0:
                break
            n = stats[stat]
            shown = n if u >= 1 else max(0, n - 5 + int(u * 5))
            big(img, y, f'{shown} {stat}', WHITE if shown == n else GRAY, 2)
        if t > 0.1 + 0.2 * len(lines):
            small(img, 54, alert.get('player', ''), c)

    def roll(img, t):
        x = round(-10 + 84 * t)  # in off the left, out off the right
        title = img.copy()
        small(title, 7, alert.get('label', ''), YELLOW)
        if x > LO:  # the title shows behind the ball as it passes
            img.paste(title.crop((LO, 6, min(x, HI + 1), 13)), (LO, 6))
        closeup_ball(img, x, 10, -t * 84 / 9 * 180 / math.pi)  # rolling: turned by distance over radius
    return seg(roll, 16) + seg(draw, 30)


def big_run(alert):
    """On a run: a basket, then the run ticks up two at a time to 12-0."""
    c, _ = colors(alert)
    m = re.match(r'(\d+)-0', alert.get('label', ''))
    n = int(m[1]) if m else 10

    def tick(img, t):
        fireworks(img, t, [c, WHITE], spots=((12, 44), (52, 44)))
        shown = min(n, 2 * int(t / 0.7 * (n / 2 + 1)))
        band(img, 8, 24, c, f'{shown}-0', max_scale=3)
        small(img, 42, f"{alert['team']['abbr']} ON A RUN", c)
    return swish(alert) + seg(tick, 34)


WIN_FRAMES, WIN_SECONDS = 80, 60  # the win screen: a 6 s loop the Pixoo repeats, up for a minute (to do 39)


def win(alert):
    """Every sport's win (to do 39): confetti, the team's logo bobbing, WIN! and the score. One seamless loop of
    WIN_FRAMES; steps() keeps it up for WIN_SECONDS."""
    c, other = colors(alert)

    mark = logo(alert['team'], alert.get('league', 'team'), 30) if alert['team'].get('logo') else None

    def show(img, t):
        t = int(t * WIN_FRAMES / 2) / (WIN_FRAMES / 2)  # the logo's bob on the confetti's beat: every other frame repeats
        confetti(img, t, [c, team_color(alert['team']['colors'][1:] or alert['team']['colors']), WHITE, YELLOW],
                 loop=WIN_FRAMES)
        if mark:  # the team's logo, big, with WIN! under it
            bob = int(abs(math.sin(math.pi * 4 * t)) * 2)  # four bobs a loop
            paste_art(img, mark, (17, 2 - bob))
            big(img, 34, 'WIN!', c, 2)
            scoreline(img, 50, alert)
        else:
            band(img, 10, 21, c, 'WIN!', max_scale=3)  # white on a band in the team colour: readable at a glance
            small(img, 36, f"{alert['team']['abbr']} WINS", c)
            scoreline(img, 46, alert)
    return [(show, i / WIN_FRAMES) for i in range(WIN_FRAMES)]  # i / n, not n - 1: the last frame leads into the first


def heartbeat(alert):
    def show(img, t):
        d = ImageDraw.Draw(img)
        big(img, 6, 'CLOSE GAME', YELLOW, 1)
        scoreline(img, 16, alert)
        pts, x0 = [], LO
        for x in range(LO, HI + 1):
            u = (x - LO - t * 60) % 30
            y = 42 - (12 if 10 <= u < 12 else -6 if 12 <= u < 14 else 0)
            pts.append((x, y))
        d.line(pts, fill=RED)
        small(img, 54, alert.get('sub', ''), WHITE)
    return seg(show)


def fantasy_flip(alert):
    """A tug of war: Matt's teal against his opponent's coral, the split sliding across the middle as the win
    chance goes from one side of 50% to the other, then FAVORED! or UNDERDOG and ODDS FLIPPED (to do 40)."""
    me, opp = alert['team'], alert['other']
    ahead = alert['after'] > 0.5

    def tug(img, t):
        d = ImageDraw.Draw(img)
        small(img, 4, alert['sub'], GRAY)
        draw_text(img, (LO, 14), me['abbr'], TEAL)
        draw_right(img, HI, 14, opp['abbr'], CORAL)
        win = alert['before'] + (alert['after'] - alert['before']) * ease(min(1, t / 0.75))
        split = LO + round((HI - LO + 1) * win)
        d.rectangle([LO, 24, split - 1, 37], fill=TEAL)
        d.rectangle([split, 24, HI, 37], fill=CORAL)
        crossed = (win > 0.5) == ahead
        d.line([(32, 21), (32, 40)], fill=WHITE if crossed and int(t * 12) % 2 else GRAY)  # the 50% line
        draw_text(img, (LO, 43), f'{round(win * 100)}%', TEAL, 2)
        draw_right(img, HI, 43, f'{round((1 - win) * 100)}%', CORAL, 2)

    def say(img, t):
        band(img, 8, 22, TEAL if ahead else CORAL, alert['label'], max_scale=3)
        small(img, 36, 'ODDS FLIPPED', WHITE)
        small(img, 45, alert['sub'], GRAY)
        small(img, 54, f"{round(alert['after'] * 100)}% TO WIN", TEAL if ahead else CORAL)
    return seg(tug, 36) + beat(tug) + seg(say, 30)


def frames_for(alert):
    """(draw function, t) steps for an alert."""
    k, label = alert['kind'], alert.get('label', '')
    if k == 'severe':
        return banner(alert, RED, [alert['sub']] + alert.get('details', [])[:2]) * 2
    if k == 'td_rush':
        return td_run(alert, 'TOUCHDOWN')
    if k == 'td_pass':
        return td_pass(alert, 'TOUCHDOWN')
    if k == 'td_return':
        return td_return(alert)
    if k == 'td_defense':
        return td_return(alert)
    if k == 'two_point':
        return td_run(alert, '2-PT GOOD')
    if k in ('fg_good', 'extra_point'):
        return kick(alert, 'EXTRA POINT' if k == 'extra_point' else alert.get('sub') or 'FIELD GOAL', 'good')
    if k == 'fg_miss':  # no reason listed: a plain NO GOOD with a generic miss
        return kick(alert, 'FIELD GOAL', alert.get('reason') or 'MISS')
    if k == 'blocked':
        return blocked_kick(alert, alert.get('sub') or 'KICK')
    if k == 'safety':
        return safety(alert)
    if k == 'red_zone':
        return red_zone(alert)
    if k in ('goal_hockey', 'empty_net'):
        return hockey_goal(alert, with_goalie=k == 'goal_hockey')
    if k == 'penalty':
        return penalty(alert)
    if k in ('ps_goal', 'ps_save'):
        return penalty_shot(alert, k == 'ps_goal')
    if k in ('goal_soccer', 'pk_goal', 'pk_save', 'pk_miss', 'own_goal'):
        return soccer_goal(alert, {'goal_soccer': 'goal'}.get(k, k))
    if k in ('yellow_card', 'red_card'):
        return card(alert, k == 'red_card', alert.get('second_yellow'))
    if k == 'home_run':
        return home_run(alert)
    if k == 'run_scored':
        return run_scored(alert)
    if k in ('so_goal', 'so_miss'):  # a shootout kick: the penalty animation, cut to the shot and the result (~3 s)
        if alert['sport'] == 'hockey':
            return penalty_shot(alert, k == 'so_goal')[:40]
        return soccer_goal(alert, 'pk_goal' if k == 'so_goal' else 'pk_save' if alert['label'] == 'SAVED' else 'pk_miss')[:40]
    if k == 'walk_off':
        return walk_off(alert)
    if k == 'win':
        return win(alert)  # the same for every sport (basketball's jump shot is gone)
    if k == 'big_play' and label == 'TURNOVER':
        return turnover(alert)
    if k == 'milestone':
        return milestone(alert)
    if k == 'dunk':  # a Wolves dunk; an alley-oop dunk plays the passer's lob and ends on the dunker
        return alley_oop(alert, point=False) if alert.get('alley') else dunk(alert)
    if k == 'big_run':
        return big_run(alert)
    if k == 'fantasy_flip':
        return fantasy_flip(alert)
    if k == 'close_game':
        return heartbeat(alert)
    return banner(alert)  # big plays, milestones, big runs, and any kind without its own animation


# ---------- The new alerts: one GIF each (docs/alert-design-plan.md) ----------

_ACTION_ONLY = [False]  # while True, the old animations leave out their own text endings (see recipe())


def _end(parts):
    """An old animation's closing text (a banner, a stamp, fireworks and the score): left out when the new card
    takes its place."""
    return [] if _ACTION_ONLY[0] else parts


CARD_AFTER = {'td_rush', 'td_return', 'td_defense', 'fg_good', 'extra_point', 'fg_miss', 'blocked', 'safety',
              'goal_hockey', 'empty_net', 'penalty', 'ps_goal', 'ps_save', 'goal_soccer', 'pk_goal', 'pk_save',
              'pk_miss', 'own_goal', 'home_run', 'run_scored', 'walk_off', 'dunk', 'yellow_card', 'red_card'}  # plus turnovers (big_play TURNOVER)
LABELS = {'fg_good': 'GOOD!', 'extra_point': 'GOOD!', 'fg_miss': 'NO GOOD', 'blocked': 'BLOCKED!', 'goal_hockey': 'GOAL!',
          'empty_net': 'GOAL!', 'ps_goal': 'GOAL!', 'ps_save': 'SAVED!', 'goal_soccer': 'GOAL!', 'pk_goal': 'GOAL!',
          'pk_save': 'SAVED!', 'pk_miss': 'MISSED', 'own_goal': 'OWN GOAL', 'td_defense': 'TOUCHDOWN',
          'home_run': 'HOME RUN', 'run_scored': 'RUN SCORES', 'walk_off': 'WALK-OFF', 'penalty': 'PENALTY'}
# (a dunk's card keeps its own label: SLAM DUNK or ALLEY-OOP)


def card_alert(alert):
    """The alert as its card shows it: the label, who (the player, or what kind of kick), and a detail line that fits."""
    k = alert['kind']
    a = dict(alert, label=LABELS.get(k, alert.get('label') or ''))
    if k in ('fg_good', 'extra_point', 'fg_miss'):
        what, dist = kick_label(alert.get('sub') if k == 'fg_good' else '')
        a.update(player='EXTRA POINT' if k == 'extra_point' else what or 'FIELD GOAL',
                 sub=dist or alert.get('reason') or (f"{alert['yards']} YARDS" if alert.get('yards') else ''))
    elif k == 'blocked':  # the blocking team's moment
        a.update(team=alert['other'], other=alert['team'], player=alert.get('player') or alert['other']['abbr'],
                 sub=alert.get('sub') or 'KICK')
    elif k == 'big_play':  # a turnover: INTERCEPTION or FUMBLE, by whom
        a.update(label=alert.get('sub') or 'TURNOVER', sub='')
    elif k == 'walk_off':
        a.update(sub='WIN!')
    elif k == 'red_card':
        a.update(label='SECOND YELLOW' if alert.get('second_yellow') else 'RED CARD', sub='SENT OFF')
    elif k == 'penalty' and alert.get('minutes'):  # TRIPPING 2 MIN, or just the penalty if that won't fit
        full = f"{alert.get('sub', '')} {alert['minutes']} MIN".strip()
        a.update(sub=full if text_width(full) <= HI - LO - 1 else alert.get('sub', ''))
    return a


CARD_ONLY = {'two_point': 'CONVERSION', 'two_point_fail': '2-PT TRY FAILS', 'turnover': ''}  # alerts that are just the card (with this detail line if they have none)
CARD_MS, CARD_SECONDS, CUSHION_MS = 250, 4.0, 1000  # card pictures; how long the card stays (D1); see steps()
OLD_HOLD_MS = 2000  # alerts not redesigned yet: their last frame held this long, as before


def alert_card(alert, variant):
    """The card that ends every new alert (to do 29): the label on a 14 px band in the team colour (flashing), who
    did it (fitted, to do 28) and the detail line centred under it, then a tile per team, a dark tint of its colour
    with a bright top edge: its name, and its score in the big digits, the scorer's in yellow. A teal MINE on the
    detail line when it's Matt's fantasy player. Every text keeps a clear row or column from any edge."""
    c, oc = colors(alert)
    who = fit_name(alert.get('player') or alert['team']['abbr'], HI - LO - 1)
    sub = alert.get('sub', '')
    if alert.get('fantasy') == 'mine':
        sub = f'MINE {sub}' if sub and text_width(f'MINE {sub}') <= HI - LO - 1 else 'MINE'
    scorer = 'left' if alert['team']['abbr'] == alert['left']['abbr'] else 'right'

    def draw(img, t):
        d = ImageDraw.Draw(img)
        d.rectangle([LO, LO, HI, HI], fill=(0, 0, 0))
        if variant % 2:  # solid band, the label cut out of it
            d.rectangle([LO, LO, HI, LO + 13], fill=c)
            s = fit_scale(alert['label'], HI - LO - 1, 2)
            draw_centered(img, LO + (14 - 5 * s + 1) // 2, alert['label'], INK, s)
        else:
            band(img, LO, 14, c, alert['label'], WHITE)
        lines = [(text, s, c) for text, s in who] + ([(sub, 1, TEAL if sub.startswith('MINE') else WHITE)] if sub else [])
        gaps = [1] * (len(who) - 1) + [2] * (len(lines) > len(who))
        height = sum(5 * s for _, s, _ in lines) + sum(gaps)
        y = 17 + (19 - height) // 2  # rows 17 to 35: a clear row under the band and over the tiles
        for (text, s, color), gap in zip(lines, gaps + [0]):
            draw_centered(img, y, text, color, s)
            y += 5 * s + gap
        for side, x0 in (('left', LO), ('right', HI - 28)):  # two 29 px tiles, a 2 px gap between
            team, color = alert[side], c if side == scorer else oc
            d.rectangle([x0, 37, x0 + 28, HI], fill=tuple(v // 4 for v in color))
            d.line([(x0, 37), (x0 + 28, 37)], fill=color)
            abbr = fit_name(team['abbr'], 27, (1,), 1)[0][0]
            draw_text(img, (x0 + (29 - text_width(abbr)) // 2, 39), abbr, color)
            score = str(team['score'])
            s = fit_scale(score, 27, 3)
            draw_text(img, (x0 + (29 - text_width(score, s)) // 2, 45 + (15 - 5 * s) // 2), score,
                      YELLOW if side == scorer else WHITE, s)
    return draw


SO_CARD_SECONDS = 3.0  # the shootout card is shorter: a kick comes every 45 s or so


def shootout_card(alert, variant):
    """A shootout kick's card (to do 34): SCORES, SAVED or MISSED on a band in the shooter's team colour (flashing),
    his name, then each team's marks and count: the shootout so far, not the game score."""
    c, oc = colors(alert)
    so = alert['so']
    window = so_window(so)
    who = fit_name(alert.get('player') or alert['team']['abbr'], HI - LO - 1, (2, 1))[:1]

    def draw(img, t):
        d = ImageDraw.Draw(img)
        d.rectangle([LO, LO, HI, HI], fill=(0, 0, 0))
        if variant % 2:
            d.rectangle([LO, LO, HI, LO + 13], fill=c)
            draw_centered(img, LO + 2, alert['label'], INK, 2)
        else:
            band(img, LO, 14, c, alert['label'], WHITE)
        text, sc = who[0]
        draw_centered(img, 17 + (10 - 5 * sc) // 2 + (1 if sc == 1 else 0), text, c, sc)
        shooter = 'left' if alert['team']['abbr'] == alert['left']['abbr'] else 'right'
        for y, side in ((33, 'left'), (45, 'right')):
            color = c if side == shooter else oc
            draw_text(img, (LO + 1, y), alert[side]['abbr'], color)
            so_marks(img, LO + 1, y + 6, so[side], window, 5)
            draw_right(img, HI - 1, y + 2, str(sum(so[side])), YELLOW if side == shooter else WHITE, 2)
    return draw


def recipe(alert):
    """[(draw, t, ms)] for alerts that have been redesigned: the action at its own pace, a beat on the key moment,
    then the card cycling for CARD_SECONDS. None for the rest (they keep their old timeline for now)."""
    if alert['kind'] in ('so_goal', 'so_miss'):  # the shot and its result, a beat, then the shootout card
        action = frames_for(alert)
        steps = [(fn, t, FRAME_MS) for fn, t in action] + [(action[-1][0], action[-1][1], 800)]
        variants = [shootout_card(alert, v) for v in range(4)]
        return steps + [(variants[k % 4], 0, CARD_MS) for k in range(int(SO_CARD_SECONDS * 1000 / CARD_MS))]
    if alert['kind'] in CARD_ONLY:  # no play to show (a 2-pt try could be a run or a pass): the card drops in
        alert = dict(alert, sub=alert.get('sub') or CARD_ONLY[alert['kind']])
        first = alert_card(alert, 0)

        def drop(k):
            def draw(img, t):
                card_img = img.copy()
                first(card_img, 0)
                off = round(-64 * (1 - ease(k / 5)))
                img.paste(card_img.crop((0, -off, 64, 64)) if off else card_img, (0, 0))
            return draw
        steps = [(drop(k), 0, 60) for k in range(6)]
    elif alert['kind'] == 'td_pass':
        c, other = colors(alert)
        action = pass_play(c, other, 'catch', alert['label'], flight_view=False, only_arrive=True, run_in=True)
        steps = [(fn, t, 60) for fn, t in action]  # the run-in and the catch: about 2.4 s
        steps.append((action[-1][0], action[-1][1], 800))  # beat: the catch made, in the end zone
    elif alert['kind'] in CARD_AFTER or (alert['kind'] == 'big_play' and alert.get('label') == 'TURNOVER'):
        _ACTION_ONLY[0] = True  # the approved action as it is, without its old text ending
        try:
            action = frames_for(alert)
        finally:
            _ACTION_ONLY[0] = False
        steps = [(fn, t, FRAME_MS) for fn, t in action]
        steps.append((action[-1][0], action[-1][1], 800))  # beat: the key moment held
        alert = card_alert(alert)
    else:
        return None
    variants = [alert_card(alert, v) for v in range(4)]
    steps += [(variants[k % 4], 0, CARD_MS) for k in range(int(CARD_SECONDS * 1000 / CARD_MS))]
    return steps


def steps(alert, base):
    """(frames, durations ms, hand back after ms) for one alert as a GIF. Redesigned kinds use their recipe; the rest
    play their old timeline at FRAME_MS with the last frame held OLD_HOLD_MS. The GIF runs CUSHION_MS past the
    hand-back on its last frame, so a late hand-back never shows the start again (the Pixoo loops every GIF)."""
    plan = recipe(alert)
    if alert['kind'] == 'win':  # one loop, repeated by the Pixoo for a minute: no hold, no cushion
        under = dim(base)
        out = []
        for fn, t in frames_for(alert):
            img = under.copy()
            fn(img, t)
            ImageDraw.Draw(img).rectangle([0, 0, 63, 63], outline=(0, 0, 0), width=LO)
            out.append(img)
        return out, [FRAME_MS] * len(out), WIN_SECONDS * 1000
    if plan is None:
        plan = [(fn, t, FRAME_MS) for fn, t in frames_for(alert)]
        plan[-1] = (plan[-1][0], plan[-1][1], FRAME_MS + OLD_HOLD_MS)
    under = dim(base)
    out, ms = [], []
    for fn, t, d in plan:
        img = under.copy()
        fn(img, t)
        ImageDraw.Draw(img).rectangle([0, 0, 63, 63], outline=(0, 0, 0), width=LO)  # the border stays dark
        out.append(img)
        ms.append(d)
    hand_back = sum(ms)
    ms[-1] += CUSHION_MS
    return out, ms, hand_back


def frames(alert, base):
    """The finished 64x64 frames, drawn over the dimmed slide underneath."""
    under = dim(base)
    out = []
    for fn, t in frames_for(alert):
        img = under.copy()
        fn(img, t)
        ImageDraw.Draw(img).rectangle([0, 0, 63, 63], outline=(0, 0, 0), width=LO)  # the border stays dark
        out.append(img)
    return out
