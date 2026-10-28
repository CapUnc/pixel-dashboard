"""Alert animations, drawn in code over the dimmed slide. Each alert is one or more segments of 40 frames or fewer
(75 ms a frame, 3 seconds a segment). Teams fill colour slots, so one animation works for any team.
ponytail: players are simple code-drawn figures until the Gemini athletes are approved; frames() is the only
place that would change when they arrive."""
import math
import random

from PIL import Image, ImageDraw, ImageEnhance

from .font import draw_centered, draw_text, fit_scale, text_width
from .slides import team_color

FRAME_MS = 75
SEG = 40
WHITE, GRAY, YELLOW, RED, GREEN = (255, 255, 255), (150, 150, 150), (255, 210, 74), (255, 50, 50), (61, 190, 106)
TEAL, CORAL = (47, 211, 176), (255, 122, 89)
BROWN, SKIN, FIELD, ICE = (190, 110, 50), (240, 190, 140), (20, 110, 40), (220, 235, 245)
LO, HI = 2, 61  # drawable area inside the 2-pixel border


def colors(alert):
    """(our colour, other colour). Matt's fantasy players are teal, his opponent's coral."""
    c = TEAL if alert.get('fantasy') == 'mine' else CORAL if alert.get('fantasy') == 'opp' else team_color(alert['team']['colors'])
    return c, team_color(alert['other']['colors'])


def dim(base):
    return ImageEnhance.Brightness(base.convert('RGB')).enhance(0.22)


def ease(t):
    return 1 - (1 - t) ** 2


# ---------- Building blocks ----------

def big(img, y, text, color, max_scale=3):
    draw_centered(img, y, text, color, fit_scale(text, HI - LO + 1, max_scale))


def small(img, y, text, color):
    while text and text_width(text) > HI - LO + 1:
        text = text[:-1]
    draw_centered(img, y, text, color)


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


def confetti(img, t, palette, seed=7):
    d = ImageDraw.Draw(img)
    rnd = random.Random(seed)
    for _ in range(45):
        x0, speed, c = rnd.uniform(LO, HI), rnd.uniform(25, 60), rnd.choice(palette)
        y = LO - 5 + (t * speed + rnd.uniform(0, 60)) % 64
        x = x0 + 2 * math.sin(t * 9 + x0)
        if LO <= y <= HI:
            d.rectangle([x, y, x + 1, y], fill=c)


def runner(d, x, y, color, t, leap=0.0):
    """A 7x11 running figure (head, jersey in team colour, swinging legs). x, y: top-left."""
    y -= int(leap * 6)
    step = int(t * 16) % 2
    d.rectangle([x + 2, y, x + 4, y + 2], fill=SKIN)
    d.rectangle([x + 1, y + 3, x + 5, y + 6], fill=color)
    d.line([(x, y + 4), (x + 1, y + 3)], fill=SKIN)
    d.line([(x + 6, y + 4 + step), (x + 5, y + 3)], fill=SKIN)
    legs = [(x + 1, y + 10), (x + 5, y + 10)] if step else [(x + 2, y + 10), (x + 4, y + 10)]
    d.line([(x + 2, y + 7), legs[0]], fill=WHITE)
    d.line([(x + 4, y + 7), legs[1]], fill=WHITE)


def goalie(d, x, y, color, sad=False):
    """A blocky goalie or keeper standing in a net; head drops when sad."""
    d.rectangle([x, y + 3, x + 6, y + 9], fill=color)
    d.rectangle([x + 2, y + (2 if sad else 0), x + 4, y + (4 if sad else 2)], fill=SKIN)
    d.line([(x + 1, y + 10), (x + 1, y + 12)], fill=WHITE)
    d.line([(x + 5, y + 10), (x + 5, y + 12)], fill=WHITE)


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


# ---------- Football ----------

def field(d, color):
    d.rectangle([LO, 30, HI, 52], fill=FIELD)
    d.rectangle([HI - 8, 30, HI, 52], fill=tuple(v // 2 for v in color))  # end zone in team colour
    for x in range(LO + 6, HI - 8, 8):
        d.line([(x, 30), (x, 52)], fill=(60, 160, 80))
    d.line([(HI - 9, 30), (HI - 9, 52)], fill=WHITE)


def td_run(alert, label):
    c, _ = colors(alert)

    def run(img, t):
        d = ImageDraw.Draw(img)
        field(d, c)
        x = LO + int(ease(min(1, t * 1.15)) * 47)
        runner(d, x, 37, c, t, leap=max(0.0, math.sin(min(1, (t - 0.8) / 0.2) * math.pi)) if t > 0.8 else 0)
        big(img, 8, label, YELLOW, 2)
    return seg(run, 26) + celebrate(alert, label)


def td_pass(alert, label):
    c, _ = colors(alert)

    def throw(img, t):
        d = ImageDraw.Draw(img)
        field(d, c)
        runner(d, 8, 37, c, 0)
        runner(d, HI - 7, 37, c, t)
        bx = 14 + (HI - 20) * t
        by = 38 - math.sin(t * math.pi) * 34  # arcs out of the field band and back down
        d.ellipse([bx, by, bx + 3, by + 2], fill=BROWN)
        if t < 0.3:
            big(img, 8, label, YELLOW, 2)
    return seg(throw, 28) + celebrate(alert, label)


def celebrate(alert, label):
    c, _ = colors(alert)

    def party(img, t):
        fireworks(img, t, [c, YELLOW, WHITE])
        big(img, 30, label, c if label != 'TOUCHDOWN' else YELLOW, 2)
        if alert.get('sub'):
            small(img, 44, alert['sub'], WHITE)
        if alert.get('player'):
            small(img, 51, alert['player'], c)
    return seg(party)


def td_return(alert):
    """Close-up runner with speed lines and a yard counter (style C)."""
    c, _ = colors(alert)
    yards = alert.get('yards') or 0

    def burst(img, t):
        d = ImageDraw.Draw(img)
        rnd = random.Random(int(t * 40))
        for _ in range(14):
            y = rnd.randint(LO, HI)
            x = rnd.randint(LO, HI)
            d.line([(x, y), (x - rnd.randint(4, 12), y)], fill=GRAY)
        x0 = 22
        d.rectangle([x0 + 6, 14, x0 + 13, 21], fill=SKIN)  # head
        d.rectangle([x0 + 3, 22, x0 + 17, 36], fill=c)  # jersey
        step = int(t * 16) % 2
        d.line([(x0 + 6, 37), (x0 + (0 if step else 4), 48)], fill=WHITE, width=3)
        d.line([(x0 + 14, 37), (x0 + (20 if step else 16), 48)], fill=WHITE, width=3)
        d.ellipse([x0 + 16, 24, x0 + 21, 28], fill=BROWN)
        draw_text(img, (LO + 1, 52), f'{int(yards * ease(t)):>3} YDS', YELLOW)
    return seg(burst, 30) + celebrate(alert, 'TOUCHDOWN')


def uprights(d, flash=False):
    color = WHITE if flash else YELLOW
    d.line([(32, 30), (32, 50)], fill=color)
    d.line([(22, 30), (42, 30)], fill=color)
    d.line([(22, 30), (22, 8)], fill=color)
    d.line([(42, 30), (42, 8)], fill=color)


def kick(alert, label, outcome):
    """Field goal or extra point. outcome: good, WIDE LEFT, WIDE RIGHT, SHORT, HIT UPRIGHT, HIT CROSSBAR, blocked."""
    c, other = colors(alert)

    def fly(img, t):
        d = ImageDraw.Draw(img)
        uprights(d, flash=outcome == 'good' and t > 0.7 and int(t * 20) % 2 == 0)
        x, y, size = 32, 56 - 44 * ease(t), 4 - 2 * t  # flies away from us and shrinks
        if outcome == 'WIDE LEFT':
            x -= 18 * t ** 2
        elif outcome == 'WIDE RIGHT':
            x += 18 * t ** 2
        elif outcome == 'MISS':  # no reason given: a plain miss, just outside the right upright
            x += 13 * t ** 1.5
        elif outcome == 'SHORT':
            y = 56 - 40 * math.sin(t * math.pi * 0.75)
        elif outcome in ('HIT UPRIGHT', 'HIT CROSSBAR') and t > 0.6:  # doink: bounces back off
            y = 56 - 44 * ease(0.6) + (t - 0.6) * 60
            x = 32 + (10 if outcome == 'HIT UPRIGHT' else 0) - (t - 0.6) * 15
        elif outcome == 'blocked':
            if t > 0.35:
                y = 56 - 44 * ease(0.35) + (t - 0.35) * 50
                x = 32 - (t - 0.35) * 30
            runner(d, 28, 34 - int(min(t, 0.35) * 20), other, 0)
        d.ellipse([x - size, y - size / 2, x + size, y + size / 2], fill=BROWN)
    result = 'GOOD!' if outcome == 'good' else 'BLOCKED!' if outcome == 'blocked' else 'NO GOOD'

    def say(img, t):
        if t > 0.25 or int(t * 16) % 2:
            big(img, 14, result, GREEN if outcome == 'good' else RED, 3)
        big(img, 34, label, c, 2)
        if outcome not in ('good', 'blocked') and alert.get('reason'):
            small(img, 48, outcome, WHITE)
        elif alert.get('sub') and label != alert.get('sub'):
            small(img, 48, alert['sub'], WHITE)
    return seg(fly, 32) + seg(say, 30)


def safety(alert):
    c, other = colors(alert)

    def stamp(img, t):
        s = min(1, t * 3)
        big(img, 16, 'SAFETY', c if int(t * 10) % 2 else other, 3 if s >= 1 else 2)
        big(img, 38, '+2', YELLOW, 3)
    return seg(stamp)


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
    c, _ = colors(alert)

    def show(img, t):
        d = ImageDraw.Draw(img)
        band(img, 4, 14, RED, 'RED ZONE' if int(t * 8) % 2 == 0 else '', max_scale=1)
        small(img, 22, alert.get('player') or alert['team']['abbr'], c)
        d.rectangle([LO, 40, HI, 50], fill=FIELD)
        d.rectangle([HI - 6, 40, HI, 50], fill=RED if int(t * 8) % 2 else (120, 0, 0))
        d.line([(HI - 18, 40), (HI - 18, 50)], fill=YELLOW)  # the 20
        d.ellipse([HI - 14, 44, HI - 11, 46], fill=BROWN)
        small(img, 54, alert.get('sub', ''), WHITE)
    return seg(show)


# ---------- Hockey ----------

# Hockey sprites, from the style references (assets/style-refs/hockey-*): a front-on goalie who fills most of
# the net (white mask, striped jersey, white pads and gloves), and side-on skater, goalie and net.
# Letters are colour slots: J jersey, S stripe, P pants, H helmet; the rest are fixed below.
GOALIE_FRONT = [
    '........wWWWWw........',
    '.......WWWWWWWW.......',
    '.......WKKWWKKW.......',
    '.......WWWWWWWW.......',
    '.......wWWKKWWw.......',
    '....JJJJJwWWwJJJJJ....',
    '...JJJJJJJJJJJJJJJJ...',
    '..JJJJJJJJJJJJJJJJJJ..',
    '..JJJJJJJJJJJJJJJJJJ..',
    '.SSJJJJJJJJJJJJJJJJSS.',
    '.JJJJJJJJJJJJJJJJJJJJ.',
    'GGGJJJJJJJJJJJJJJJGGGG',
    'GGGGJJJJJJJJJJJJJGGGGG',
    'GGGGPPPPPPPPPPPPPGGGGG',
    'GGG.PPPPPPPPPPPPPPGGG.',
    '..WWWWWWWPPPPWWWWWWW..',
    '..WWWWWWW....WWWWWWW..',
    '..wwwwwww....wwwwwww..',
    '..WWWWWWW....WWWWWWW..',
    '..WWWWWWW....WWWWWWW..',
    '..wwwwwww....wwwwwww..',
    '.WWWWWWWW....WWWWWWWW.',
    'WWWWWWWWW....WWWWWWWWW',
]
SKATER = [  # facing right; two leg frames
    '.....HHHH.....',
    '....HHHHHH....',
    '....HHHHFF....',
    '.....HHHFF....',
    '...JJJJJJ.....',
    '..JJJJJJJJ....',
    '..JJSJJJJJJ...',
    '..JJSSJJJJJ...',
    '..JJJJJJJJGG..',
    '..JJJJJJJ.GG..',
    '..PPPPPP......',
    '..PPPPPPP.....',
]
SKATER_LEGS = [['.PPP...PP.....', '.JJ.....JJ....', 'JJ......JJ....', 'JJ.......JJ...', 'KKK......KKK..', 'wwww.....wwww.'],
               ['..PPPPP.......', '..JJ.JJ.......', '..JJ..JJ......', '.JJ....JJ.....', 'KKK....KKK....', 'www....wwww...']]
GOALIE_SIDE = [  # facing left, crouched
    '....WWW......',
    '...WWWWW.....',
    '...KWKWW.....',
    '...WWWWW.....',
    '..JJJJJJJJ...',
    '.JJJJJJJJJJ..',
    'GGJJJJJJJJJJ.',
    'GGGJJSSJJJJJ.',
    'GG.JJJJJJJJ..',
    '...PPPPPPPP..',
    '..WWWW.WWWW..',
    '..WwWW.WwWW..',
    '..WWWW.WWWW..',
    '.WWWWW.WWWWW.',
    'WWWWWW.WWWWW.',
]
STICK, PUCK, NET_RED, MESH = (150, 95, 45), (10, 10, 10), (230, 30, 30), (170, 170, 170)
RINK_ICE, RINK_RED, CREASE, BOARDS = (235, 240, 245), (220, 30, 30), (120, 170, 230), (110, 110, 110)
OUTLINE = (25, 30, 60)  # sprites are outlined so white pads and masks stand out on white ice


def sprite(d, x, y, rows, jersey, sad=False):
    """Draw a letter map at x, y with a dark outline. A sad sprite's head (the rows above the shoulders) drops
    a pixel."""
    dark = tuple(v // 2 for v in jersey)
    pal = {'W': WHITE, 'w': (120, 130, 150), 'K': (20, 20, 30), 'J': jersey, 'S': WHITE, 'P': dark, 'H': dark,
           'G': WHITE, 'F': SKIN}
    dots = [(x + col, y + r + (sad and r < 5), pal[ch]) for r, row in enumerate(rows) for col, ch in enumerate(row)
            if ch != '.']
    for px, py, _ in dots:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            d.point((px + dx, py + dy), OUTLINE)
    for px, py, c in dots:
        d.point((px, py), c)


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


def hockey_goal(alert, with_goalie=True):
    """Front-on: the shot comes from the viewer, over the goalie's glove into the top corner; the net bulges and the
    goal light flashes in the scorer's colour. Empty net: no goalie."""
    c, other = colors(alert)
    tag = alert.get('tag') or ''

    def shot(img, t):
        d = ImageDraw.Draw(img)
        rink_back(d, 42, 12, boards=10)  # the wall behind the net
        d.ellipse([16, 40, 47, 56], fill=CREASE)  # blue crease in front of the net
        d.rectangle([LO, 45, HI, 46], fill=RINK_RED)  # goal line
        d.arc([LO - 12, 50, 18, 76], 270, 360, fill=RINK_RED)  # faceoff circles in the corners
        d.arc([45, 50, HI + 12, 76], 180, 270, fill=RINK_RED)
        x0, x1, y0, y1 = 14, 49, 19, 45  # the net
        hit = t > 0.62
        for x in range(x0 + 2, x1 - 1, 2):
            for y in range(y0 + 2, y1, 2):
                d.point((x + (hit and y < 30 and x > 38), y), MESH)  # mesh; bulges where the puck went in
        d.rectangle([x0, y0, x0 + 1, y1], fill=NET_RED)
        d.rectangle([x1 - 1, y0, x1, y1], fill=NET_RED)
        d.rectangle([x0, y0, x1, y0 + 1], fill=NET_RED)
        light = c if hit and int(t * 20) % 2 else (90, 20, 20)
        d.rectangle([29, 13, 34, 17], fill=light)  # goal light on top of the net
        d.rectangle([28, 18, 35, 18], fill=(60, 60, 60))
        if with_goalie:
            sprite(d, 21, 25, GOALIE_FRONT, other, sad=t > 0.8)
            d.line([(23, 38), (30, 47)], fill=STICK)  # stick from the blocker down to the ice
            d.rectangle([30, 46, 35, 47], fill=STICK)
            if 0.45 < t < 0.75:  # the glove goes up, a moment too late
                d.rectangle([39, 32, 43, 35], fill=WHITE)
        u = min(1, t / 0.62)
        px, py, r = 31 + 13 * ease(u), 58 - 35 * ease(u), max(1, round(3 - 2 * u))
        if not hit:
            d.ellipse([px - r, py - r / 2, px + r, py + r / 2], fill=PUCK)
        else:
            d.rectangle([44, 22, 45, 23], fill=PUCK)  # in the top corner
    lines = [alert['sub'], tag, alert.get('player', '')]
    return seg(shot, 32) + banner(dict(alert, label='GOAL!'), c, lines)


def penalty(alert):
    c, _ = colors(alert)
    minutes = alert.get('minutes') or 2

    def show(img, t):
        band(img, 6, 16, c, 'PENALTY', max_scale=1)
        small(img, 25, alert.get('player', ''), c)
        small(img, 32, alert.get('sub', ''), WHITE)
        secs = minutes * 60 - int(t * 3)
        small(img, 41, f'{secs // 60}:{secs % 60:02d}', YELLOW)
        small(img, 50, alert.get('sub2', ''), YELLOW)
    return seg(show)


def penalty_shot(alert, scored):
    """Side-on, like the reference: the skater dekes in from the left; the goalie crouches in front of the net and
    either it goes in under the crossbar or he gloves it."""
    c, other = colors(alert)

    def play(img, t):
        d = ImageDraw.Draw(img)
        rink_back(d, 38, 20, boards=10)  # low wall: just enough ice for the players
        nx, ny = 49, 42  # net: post on the left, frame sloping to the back
        d.chord([nx - 14, ny + 12, nx + 2, HI + 6], 90, 270, fill=CREASE)  # crease
        d.line([(nx, ny + 15), (nx - 1, HI)], fill=RINK_RED)  # goal line, running out from the post
        for y in range(ny + 2, ny + 16, 2):
            for x in range(nx + 2, nx + 2 + (y - ny) // 3 + 4, 2):
                d.point((x, y), MESH)
        d.line([(nx, ny), (nx, ny + 15)], fill=NET_RED)
        d.line([(nx, ny), (nx + 5, ny)], fill=NET_RED)
        d.line([(nx + 5, ny), (nx + 11, ny + 15)], fill=NET_RED)
        d.line([(nx, ny + 15), (nx + 11, ny + 15)], fill=NET_RED)
        sprite(d, 36, 43, GOALIE_SIDE, other, sad=scored and t > 0.8)
        d.line([(38, 52), (36, 57)], fill=STICK)
        d.line([(33, 57), (36, 57)], fill=STICK)
        sx = LO + 18 * ease(min(1, t / 0.7))
        sy = 40 + int(math.sin(t * 18) * 1.5)  # dekes
        sprite(d, sx, sy, SKATER + SKATER_LEGS[int(t * 12) % 2], c)
        d.line([(sx + 11, sy + 9), (sx + 15, sy + 16)], fill=STICK)
        d.line([(sx + 15, sy + 16), (sx + 18, sy + 16)], fill=STICK)
        if t < 0.7:
            px, py = sx + 19, sy + 16 + (int(t * 18) % 2)  # puck on the blade, side to side
        elif scored:
            u = ease(min(1, (t - 0.7) / 0.2))
            px, py = sx + 19 + (nx + 4 - sx - 19) * u, sy + 16 - 9 * u  # up over the pad, under the bar
        else:
            px, py = 37, 49  # caught in the glove
        d.rectangle([px, py, px + 1, py], fill=PUCK)
        if t > 0.8 and scored and int(t * 20) % 2:
            d.rectangle([nx + 4, ny - 6, nx + 7, ny - 3], fill=c)  # goal light
    return seg(play, 34) + banner(alert, c if scored else other, [alert.get('sub'), alert.get('player', '')])


# ---------- Soccer ----------

def soccer_ball(d, x, y, r):
    d.ellipse([x - r, y - r, x + r, y + r], fill=WHITE)
    if r >= 3:
        d.regular_polygon((x, y, max(1, r / 2.5)), 5, fill=(20, 20, 20))


def soccer_goal(alert, kind='goal'):
    c, other = colors(alert)

    def shot(img, t):
        d = ImageDraw.Draw(img)
        d.rectangle([12, 14, 52, 38], outline=WHITE)
        for x in range(14, 52, 4):
            d.line([(x, 15), (x, 37)], fill=(90, 90, 90))
        keeper_sad = kind in ('goal', 'pk_goal', 'own_goal') and t > 0.8
        goalie(d, 29, 24, other, sad=keeper_sad)
        if kind == 'pk_save' and t > 0.7:
            tx, ty = 33, 28  # caught
        elif kind == 'pk_miss':
            tx, ty = 58, 6  # over and wide
        elif kind == 'own_goal':
            tx, ty = (40, 40) if t < 0.5 else (20, 22)
        else:
            tx, ty = 47, 18  # top corner
        sx, sy = 32, 58
        x, y = sx + (tx - sx) * ease(t), sy + (ty - sy) * ease(t)
        soccer_ball(d, x, y, 7 - 5 * ease(t))  # shrinks with depth
    out = seg(shot, 30)
    if kind in ('goal', 'pk_goal'):
        def party(img, t):
            fireworks(img, t, [c, YELLOW, WHITE])
            big(img, 27, 'GOAL!', YELLOW, 3)
            small(img, 45, alert.get('sub') or f"{alert['team']['abbr']} SCORES", WHITE)
            small(img, 53, alert.get('player', ''), c)
        return out + seg(party)
    return out + banner(alert, c, [alert['team']['abbr'], alert.get('player', '')])


def card(alert, red, second=False):
    def flip(color):
        def show(img, t):
            d = ImageDraw.Draw(img)
            w = abs(math.cos(min(1, t * 1.5) * math.pi)) * 8 + 1  # turns over as it rises
            y = 52 - 20 * ease(min(1, t * 2))  # stops below the label
            d.rectangle([32 - w, y - 10, 32 + w, y + 10], fill=color if t > 0.33 else (60, 60, 60))
            small(img, 4, 'RED CARD' if color == RED else 'YELLOW CARD', color)
            if t > 0.6:
                small(img, 54, alert.get('player', ''), WHITE)
        return seg(show)
    return (flip(YELLOW) if second else []) + flip(RED if red else YELLOW)


# ---------- Baseball, basketball ----------

def home_run(alert):
    c, _ = colors(alert)

    def fly(img, t):
        d = ImageDraw.Draw(img)
        d.rectangle([LO, 42, HI, HI], fill=FIELD)
        d.rectangle([LO, 32, HI, 41], fill=(0, 70, 120))  # outfield wall, blue so it stands out from the grass
        d.line([(LO, 32), (HI, 32)], fill=YELLOW)  # home run line
        x, y = LO + 4 + 55 * t, 54 - math.sin(t * math.pi * 0.8) * 50
        d.ellipse([x, y, x + 2, y + 2], fill=WHITE)
    def party(img, t):
        fireworks(img, t, [c, YELLOW, WHITE])
        big(img, 30, 'HOME RUN', YELLOW, 2)
        small(img, 44, alert.get('player', ''), c)
        small(img, 51, alert.get('sub', ''), WHITE)
    return seg(fly, 28) + seg(party)


def run_scored(alert):
    c, _ = colors(alert)

    def slide(img, t):
        d = ImageDraw.Draw(img)
        d.rectangle([LO, 40, HI, HI], fill=(150, 100, 60))
        d.polygon([(44, 46), (50, 46), (50, 50), (47, 53), (44, 50)], fill=WHITE)  # home plate
        x = LO + 36 * ease(t)
        runner(d, x, 38 + int(t > 0.7) * 6, c, t)
        if t > 0.7:
            rnd = random.Random(3)
            for _ in range(12):
                d.point((x + rnd.randint(-4, 9), 50 + rnd.randint(-3, 2)), (200, 170, 120))
        big(img, 8, 'RUN SCORES', YELLOW, 1)
        small(img, 18, f"{alert['team']['abbr']} {alert.get('sub', '+1')}", c)
    return seg(slide)


def swish(alert):
    c, _ = colors(alert)

    def shot(img, t):
        d = ImageDraw.Draw(img)
        d.rectangle([40, 10, 41, 30], fill=GRAY)
        d.line([(30, 20), (40, 20)], fill=RED)
        for k in range(4):
            sway = int(math.sin(t * 20 + k) * (1 if t > 0.7 else 0))
            d.line([(31 + k * 3 + sway, 21), (32 + k * 2, 27)], fill=WHITE)
        x, y = 8 + 26 * ease(min(1, t * 1.3)), 50 - math.sin(min(1, t * 1.3) * math.pi * 0.9) * 40
        if t > 0.75:
            y = 20 + (t - 0.75) * 60
        d.ellipse([x, y, x + 4, y + 4], fill=(240, 120, 30))
    return seg(shot, 28)


def win(alert):
    c, other = colors(alert)

    def show(img, t):
        confetti(img, t, [c, team_color(alert['team']['colors'][1:] or alert['team']['colors']), WHITE, YELLOW])
        big(img, 10, 'WIN', c, 5)
        scoreline(img, 44, alert)
    return seg(show) + seg(show)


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


def walk_off(alert):
    c, _ = colors(alert)

    def show(img, t):
        confetti(img, t, [c, YELLOW, WHITE], seed=3)
        big(img, 12, 'WALK-OFF', YELLOW, 2)
        big(img, 30, 'WIN!', c, 3)
    return seg(show)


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
        return kick(alert, alert.get('sub') or 'KICK', 'blocked')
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
    if k == 'walk_off':
        return walk_off(alert)
    if k == 'win':
        return (swish(alert) if alert['sport'] == 'basketball' else []) + win(alert)
    if k == 'close_game':
        return heartbeat(alert)
    if k == 'break':
        return banner(alert, GRAY, [score_text(alert)], flash=False)
    return banner(alert)  # big plays, milestones, big runs, and any kind without its own animation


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
