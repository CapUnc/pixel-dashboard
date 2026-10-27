"""Asset factory: Gemini draws every icon, sprite and background in one style; code snaps it to the LED grid,
checks it, and puts it in front of Matt (console Assets page) for approval.

Run from the console, or: uv run python -m pixel.factory <asset id>   (needs GEMINI_API_KEY)
"""
import base64
import io
import json
import logging
import re
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageStat

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / 'assets'
STYLE_REFS = ASSETS / 'style-refs'
CANDIDATES = ASSETS / 'candidates'
APPROVED = ASSETS / 'approved'
MANIFEST = ASSETS / 'manifest.json'
GEMINI = 'https://generativelanguage.googleapis.com/v1beta'
CELL = 16  # each art pixel is drawn as a 16x16 block of real pixels
RETRIES = 3

MASTER_PROMPT = """You are making pixel art for a 64x64 RGB LED display.
Match the style of the attached reference images exactly:
same chunky proportions, shading approach, and level of detail.

GRID
- Draw on the exact grid size given. Each art pixel is a solid
  16x16 block of real pixels, aligned to the grid.
- Every detail must be at least one full grid pixel.
- Hard pixel edges only. No anti-aliasing, blur, gradients,
  glow, dithering, textures, or fine repeating patterns.

BACKGROUND
- Pure black #000000. Black means "LED off" and is treated as
  transparent, so never use black inside the art. Darkest color
  allowed is #404040. Shade with darker versions of each color.
- Plain black only: no white or gray canvas, no grid lines, no
  checkerboard, no border or frame around the art.

COLOR
- Bright, saturated colors only. No dark browns, navy, or maroon.
  Max 12 colors plus black.
- Team-colored parts (jerseys, helmets, pads, socks) use
  placeholder colors:
  - Main team color: magenta #FF00FF, shade #AA00AA
  - Second team color: cyan #00FFFF, shade #00AAAA
  Use these ONLY for team-colored parts.
- "Tintable" assets are drawn only in white and light grays.

SPRITE SHEETS
- Multiple frames go side by side in one row, each in its own
  cell of the exact grid size, with one black grid column
  between cells. Keep the character the same size and position
  in every frame.

STYLE
- Clean 16-bit arcade look, friendly and slightly cartoonish,
  chunky shapes readable from 8 feet away.
- No text, letters, numbers, logos, or real team or brand marks.
  Center the art in its cell.

Reply with only the image."""

# The shared palette every pixel is snapped to, so colors match across all assets. Bright only; #404040 darkest.
PALETTE = [
    (255, 255, 255), (208, 208, 208), (160, 160, 160), (112, 112, 112), (64, 64, 64),       # white and grays
    (255, 0, 255), (170, 0, 170), (0, 255, 255), (0, 170, 170),                            # team placeholders
    (255, 64, 64), (200, 32, 48), (255, 140, 60), (230, 100, 30), (255, 210, 74), (220, 170, 40),  # red, orange, yellow
    (255, 236, 150), (120, 220, 90), (60, 170, 70), (40, 120, 60), (150, 230, 200),         # light yellow, greens
    (90, 160, 255), (50, 110, 220), (150, 200, 255), (160, 110, 240), (120, 70, 200),       # blues, purples
    (255, 190, 150), (230, 150, 110), (190, 120, 80), (150, 95, 60), (255, 120, 170),       # skin, tan, pink
    (47, 211, 176), (255, 122, 89),                                                          # display teal and coral
]
PLACEHOLDERS = {(255, 0, 255), (170, 0, 170), (0, 255, 255), (0, 170, 170)}
TINT_OK = {(255, 255, 255), (208, 208, 208), (160, 160, 160), (112, 112, 112), (64, 64, 64)}


@dataclass
class Asset:
    id: str
    title: str
    grid: tuple  # (width, height) in art pixels
    frames: list  # one short description per frame
    files: list  # where each approved frame goes under assets/approved (what slides load)
    kind: str = 'anim'  # anim: frame 1, then each frame an edit of the one before; sheet: one image, many cells
    team: bool = False  # uses the magenta and cyan placeholders
    tint: bool = False  # white and grays only, recolored by code
    base: str = ''  # approved asset whose character this edits (same body shape and proportions)
    moves: bool = False  # frames intentionally move the outline (leaping, diving): skip the alignment check
    notes: str = ''


def _anim(id, title, grid, frames, folder, **kw):
    return Asset(id, title, grid, frames, [f'{folder}/{i}' for i in range(len(frames))], 'anim', **kw)


def _sheet(id, title, grid, names, folder, **kw):
    return Asset(id, title, grid, [n.replace('_', ' ') for n in names], [f'{folder}/{n}' for n in names], 'sheet', **kw)


# Build order: base athletes first (Matt approves), then everything else. Numbers follow the spec's asset table.
ASSET_LIST = [
    _anim('base_side', 'Base athlete, side view facing right', (12, 16), ['standing in a ready stance, generic uniform'],
          'base/side', team=True, notes='The body every side-view character is edited from: a plain athlete in a '
          'magenta jersey and cyan shorts, no helmet, no sport equipment, no stick or ball.'),
    _anim('base_front', 'Base athlete, front view', (12, 16), ['standing facing the viewer, generic uniform'],
          'base/front', team=True, notes='The body every front-view character is edited from: a plain athlete in a '
          'magenta jersey and cyan shorts, no helmet, no sport equipment, no stick or ball.'),
    _sheet('01', 'Sport icons', (16, 16), ['football', 'basketball', 'hockey', 'soccer', 'baseball'], 'sport',
           notes='basketball with curved seams; hockey is a puck'),
    _anim('05', 'Football runner, side view facing right', (12, 16),
          ['running', 'running, other leg forward', 'leaping into the end zone', 'celebrating with ball raised'],
          'runner', team=True, base='base_side', moves=True),
    _anim('11', 'Returner close-up', (20, 28), ['sprinting with the ball tucked', 'sprinting, other leg forward'],
          'returner', team=True, base='base_side', notes='Kick and punt return TD, style C (close-up with speed lines).'),
    _anim('29', 'Firework burst', (16, 16), ['a single spark', 'small burst', 'medium burst', 'full burst',
                                              'fading burst', 'scattered sparkles'], 'firework', tint=True, moves=True),
    _sheet('32', 'Weather set A', (16, 16), ['sunny', 'mostly_sunny', 'partly_cloudy', 'cloudy', 'fog', 'windy',
                                             'clear_night', 'partly_cloudy_night'], 'weather'),
    _sheet('33', 'Weather set B', (16, 16), ['light_rain', 'heavy_rain', 'thunderstorm', 'light_snow', 'heavy_snow',
                                             'sleet', 'very_hot', 'very_cold'], 'weather'),
]
# ponytail: the rest of the spec's 62 assets get added here as each animation is built; same two helpers


# ---------- Image cleanup ----------
# Gemini draws finer than the grid it's given and leaves space (sometimes a light background) around the art.
# So: find the art, crop to it, shrink it into the grid keeping its proportions, then snap colors.

MARK = (1, 2, 3)  # temporary background marker


def background_mask(img):
    """Background pixels: flood-filled in from every edge point that matches the edge color (black, or a light
    canvas Gemini sometimes adds). Returns (mask image, whether the background was light)."""
    work = img.convert('RGB').copy()
    w, h = work.size
    edge = [work.getpixel((x, y)) for x in range(0, w, 8) for y in (0, h - 1)] + \
           [work.getpixel((x, y)) for y in range(0, h, 8) for x in (0, w - 1)]
    light = sorted(sum(c) / 3 for c in edge)[len(edge) // 2] > 128
    for x in range(0, w, 4):
        for y in (0, h - 1):
            if work.getpixel((x, y)) != MARK:
                ImageDraw.floodfill(work, (x, y), MARK, thresh=70)
    for y in range(0, h, 4):
        for x in (0, w - 1):
            if work.getpixel((x, y)) != MARK:
                ImageDraw.floodfill(work, (x, y), MARK, thresh=70)
    mask = Image.new('L', (w, h))
    mask.putdata([255 if c == MARK else 0 for c in work.getdata()])
    return mask, light


def extract(img, cols, rows, bottom=True):
    """The art shrunk into cols x rows, proportions kept, centered (feet on the bottom row when bottom=True).
    Each target pixel is the most common palette color among the art pixels it covers; mostly-background
    blocks become black."""
    img = img.convert('RGB')
    if max(img.size) > 512:
        img = img.resize((round(img.width * 512 / max(img.size)), round(img.height * 512 / max(img.size))), Image.NEAREST)
    mask, _ = background_mask(img)
    art = Image.eval(mask, lambda v: 255 - v)
    box = art.getbbox()
    out = Image.new('RGB', (cols, rows))
    if not box:
        return out
    bw, bh = box[2] - box[0], box[3] - box[1]
    scale = max(bw / cols, bh / rows)
    tw, th = max(1, round(bw / scale)), max(1, round(bh / scale))
    ox = (cols - tw) // 2
    oy = rows - th if bottom else (rows - th) // 2
    for ty in range(th):
        for tx in range(tw):
            x0, y0 = box[0] + int(tx * scale), box[1] + int(ty * scale)
            x1, y1 = max(x0 + 1, box[0] + int((tx + 1) * scale)), max(y0 + 1, box[1] + int((ty + 1) * scale))
            pixels = [img.getpixel((x, y)) for y in range(y0, min(y1, img.height)) for x in range(x0, min(x1, img.width))
                      if art.getpixel((x, y))]
            if len(pixels) * 2 < (x1 - x0) * (y1 - y0):
                continue  # mostly background
            snapped = [nearest(p) for p in pixels]  # most common real color: keeps edges and true colors
            out.putpixel((ox + tx, oy + ty), max(set(snapped), key=snapped.count))
    return out


def nearest(c, palette=PALETTE):
    return min(palette, key=lambda p: sum((a - b) ** 2 for a, b in zip(p, c)))


def snap_grid(img, cols, rows):
    """Median color of each block -> exactly cols x rows art pixels (for art already drawn on the grid)."""
    img = img.convert('RGB').resize((cols * 8, rows * 8), Image.BOX)
    out = Image.new('RGB', (cols, rows))
    for y in range(rows):
        for x in range(cols):
            block = img.crop((x * 8, y * 8, x * 8 + 8, y * 8 + 8))
            out.putpixel((x, y), tuple(int(v) for v in ImageStat.Stat(block).median))
    return out


def snap_palette(img, palette=PALETTE, max_colors=12):
    """Every pixel to the nearest shared-palette color; near-black becomes black (LED off, transparent).
    Then merge the least-used colors into their nearest neighbors until at most max_colors remain."""
    near = lambda c, options: min(options, key=lambda p: sum((a - b) ** 2 for a, b in zip(p, c)))
    out = img.copy()
    out.putdata([(0, 0, 0) if max(c) < 40 else near(c, palette) for c in img.getdata()])
    counts = {}
    for c in out.getdata():
        if c != (0, 0, 0):
            counts[c] = counts.get(c, 0) + 1
    keep = sorted(counts, key=counts.get, reverse=True)
    while len(keep) > max_colors:
        drop = keep.pop()  # least used
        out.putdata([near(c, keep) if c == drop else c for c in out.getdata()])
    return out


def fill_inner_black(frame):
    """Black inside the art (enclosed outlines) would show as holes: make it the darkest allowed gray."""
    w, h = frame.size
    black = {(x, y) for y in range(h) for x in range(w) if frame.getpixel((x, y)) == (0, 0, 0)}
    outside = {(x, y) for (x, y) in black if x in (0, w - 1) or y in (0, h - 1)}
    todo = list(outside)
    while todo:
        x, y = todo.pop()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n in black and n not in outside:
                outside.add(n)
                todo.append(n)
    out = frame.copy()
    for p in black - outside:
        out.putpixel(p, (64, 64, 64))
    return out, len(black - outside)


def clean(raw, cols, rows, bottom=True):
    """Gemini's image -> grid art: extract, snap colors, fill enclosed black. Returns (frame, fixes, problems):
    a light or gridded canvas can't be cleaned reliably, so it's a problem (retried), not a fix."""
    _, light = background_mask(raw.convert('RGB'))
    frame, filled = fill_inner_black(snap_palette(extract(raw, cols, rows, bottom)))
    fixes = [f'{filled} enclosed black pixels made gray'] if filled else []
    return frame, fixes, (['light background instead of black'] if light else [])


def split_sheet(raw, asset):
    """A sheet of icons: find each piece of art left to right; fall back to equal cells if the count is off."""
    img = raw.convert('RGB')
    mask, _ = background_mask(img)
    w, h = img.size
    cols_with_art = [any(mask.getpixel((x, y)) == 0 for y in range(0, h, 2)) for x in range(w)]
    spans, start = [], None
    for x, on in enumerate(cols_with_art + [False]):
        if on and start is None:
            start = x
        elif not on and start is not None:
            if x - start > w // (len(asset.frames) * 6):
                spans.append((start, x))
            start = None
    if len(spans) != len(asset.frames):
        step = w / len(asset.frames)
        spans = [(round(i * step), round((i + 1) * step)) for i in range(len(asset.frames))]
    return [img.crop((a, 0, b, h)) for a, b in spans]


def cells(sheet, asset):
    """Split a grid-snapped sheet into frames: cells of the grid width with one black column between."""
    w, h = asset.grid
    return [sheet.crop((i * (w + 1), 0, i * (w + 1) + w, h)) for i in range(len(asset.frames))]


# ---------- Automatic checks ----------

def black_inside(frame):
    """Black pixels not reachable from the cell's edge through black: holes inside the art."""
    w, h = frame.size
    black = {(x, y) for y in range(h) for x in range(w) if frame.getpixel((x, y)) == (0, 0, 0)}
    seen = {(x, y) for (x, y) in black if x in (0, w - 1) or y in (0, h - 1)}
    todo = list(seen)
    while todo:
        x, y = todo.pop()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n in black and n not in seen:
                seen.add(n)
                todo.append(n)
    return len(black - seen)


def check(frames, asset):
    """Problems found, or [] when the asset passes. Failures retry automatically."""
    problems = []
    colors = {c for f in frames for c in f.getdata()} - {(0, 0, 0)}
    if not colors:
        problems.append('empty image')
    if len(colors) > 12:
        problems.append(f'{len(colors)} colors (max 12)')
    for i, f in enumerate(frames):
        holes = black_inside(f)
        if holes > 2:
            problems.append(f'frame {i + 1}: {holes} black pixels inside the art')
    if asset.team and not colors & PLACEHOLDERS:
        problems.append('no magenta/cyan team placeholder colors')
    if not asset.team and colors & PLACEHOLDERS:
        problems.append('placeholder colors used outside team parts')
    if asset.tint and colors - TINT_OK:
        problems.append('tintable art must be white and grays only')
    if asset.kind == 'anim' and len(frames) > 1 and not asset.moves:
        boxes = [f.getbbox() for f in frames]
        if any(b is None for b in boxes) or max(b[3] for b in boxes) - min(b[3] for b in boxes) > 1 \
                or max(b[0] for b in boxes) - min(b[0] for b in boxes) > 2:
            problems.append("frames' outlines don't line up")
    return problems


# ---------- Gemini ----------

def _key():
    key = os.environ.get('GEMINI_API_KEY')
    if not key:
        raise RuntimeError('GEMINI_API_KEY is not set (add it to .env)')
    return key


def image_models():
    """Gemini image models that take several reference images, best first; GEMINI_IMAGE_MODEL overrides."""
    if os.environ.get('GEMINI_IMAGE_MODEL'):
        return [os.environ['GEMINI_IMAGE_MODEL']]
    models = requests.get(f'{GEMINI}/models', headers={'x-goog-api-key': _key()}, timeout=30).json().get('models', [])
    names = [m['name'].split('/')[-1] for m in models if 'generateContent' in m.get('supportedGenerationMethods', [])
             and 'image' in m['name'] and 'imagen' not in m['name']]
    if not names:
        raise RuntimeError('no Gemini image model available to this key')
    version = lambda n: -float((re.search(r'gemini-(\d+(?:\.\d+)?)', n) or [0, 0])[1])
    return sorted(names, key=lambda n: ('pro' not in n, 'lite' in n, 'preview' in n, version(n)))


def pick_model():
    return image_models()[0]


def _png_part(img):
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    return {'inline_data': {'mime_type': 'image/png', 'data': base64.b64encode(buf.getvalue()).decode()}}


def _aspect(cols, rows):
    ratios = {'1:1': 1, '3:4': 3 / 4, '4:3': 4 / 3, '2:3': 2 / 3, '3:2': 3 / 2, '9:16': 9 / 16, '16:9': 16 / 9,
              '21:9': 21 / 9}
    return min(ratios, key=lambda r: abs(ratios[r] - cols / rows))


BUSY = (429, 500, 503)  # overloaded or rate limited: wait and try again


def gemini_image(model, prompt, images, cols, rows):
    body = {'contents': [{'parts': [{'text': prompt}] + [_png_part(i) for i in images]}],
            'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': _aspect(cols, rows)}}}
    for wait in (10, 30, 60, 120, None):
        r = requests.post(f'{GEMINI}/models/{model}:generateContent', headers={'x-goog-api-key': _key()}, json=body,
                          timeout=180)
        if r.status_code not in BUSY or wait is None:
            break
        log.info('Gemini %s busy (%s), retrying in %ss', model, r.status_code, wait)
        time.sleep(wait)
    if not r.ok:  # never echo the request: it carries the key in a header only, but keep logs short anyway
        raise RuntimeError(f'Gemini {r.status_code}: {r.json().get("error", {}).get("message", r.text)[:200]}')
    for part in r.json()['candidates'][0]['content']['parts']:
        data = part.get('inlineData') or part.get('inline_data')
        if data:
            return Image.open(io.BytesIO(base64.b64decode(data['data'])))
    raise RuntimeError('Gemini returned no image')


def upscale(frame):
    """Grid art back up to 16px blocks, as Gemini is told to draw."""
    return frame.resize((frame.width * CELL, frame.height * CELL), Image.NEAREST)


# ---------- Manifest ----------

_lock = threading.Lock()


def manifest():
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}


def _save_manifest(m):
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(m, indent=2))


def _update(asset_id, **changes):
    with _lock:
        m = manifest()
        m.setdefault(asset_id, {}).update(changes)
        _save_manifest(m)


def references(asset):
    """Style references always; the approved base for characters; approved assets join (spec step 6), capped."""
    refs = [Image.open(p).convert('RGB') for p in sorted(STYLE_REFS.glob('*')) if p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp')]
    if not refs:
        raise RuntimeError('no style references in assets/style-refs (the wolf/wizard, goalie and keeper images)')
    m = manifest()
    extra = []
    if asset.base:
        if m.get(asset.base, {}).get('status') != 'approved':
            raise RuntimeError(f'approve the base athlete ({asset.base}) first: characters are edits of it')
        extra.append(Image.open(ROOT / m[asset.base]['approved'][0]).convert('RGB'))
    approved = [a for a, rec in m.items() if rec.get('status') == 'approved' and a != asset.base]
    extra += [Image.open(ROOT / m[a]['approved'][0]).convert('RGB') for a in approved]
    extra = extra[:max(0, 6 - len(refs))]  # cap the references sent per request
    return refs, [upscale(e) if e.width < 100 else e for e in extra]


def brief(asset, frame_text, extra=''):
    w, h = asset.grid
    lines = [f'ASSET: {asset.title}.', f'GRID: {w} x {h} art pixels per cell.',
             'The style reference images set the look only. Their characters are shown in particular moments '
             '(the keeper and goalie are dejected after a goal); do not copy their poses, moods or scenes.']
    if asset.kind == 'sheet':
        lines.append(f'ONE ROW of {len(asset.frames)} cells, left to right: ' + ', '.join(asset.frames) + '.')
    else:
        lines.append(f'Draw: {frame_text}.')
    if asset.base:
        lines.append('Use the same body shape, head size and proportions as the attached base athlete.')
    if asset.tint:
        lines.append('This asset is tintable: white and light grays only.')
    if asset.notes:
        lines.append(asset.notes)
    if extra:
        lines.append(extra)
    return '\n'.join(lines)


def _generate(asset_id, note, model):
    """Make a candidate for one asset with one model: generate, snap, check, retry; save it, record it."""
    asset = next(a for a in ASSET_LIST if a.id == asset_id)
    w, h = asset.grid
    version = manifest().get(asset_id, {}).get('version', 0) + 1
    _update(asset_id, status='generating', title=asset.title, version=version, error=None)
    prompts, frames, problems, fixes = [], [], [], []
    try:
        refs, extra_refs = references(asset)
        _update(asset_id, model=model)
        out_dir = CANDIDATES / asset_id / f'v{version}'
        out_dir.mkdir(parents=True, exist_ok=True)
        if asset.kind == 'sheet':
            cols = len(asset.frames) * (w + 1) - 1
            for attempt in range(RETRIES):
                prompt = f'{MASTER_PROMPT}\n\n{brief(asset, "", note)}'
                raw = gemini_image(model, prompt, refs + extra_refs, cols, h)
                raw.save(out_dir / f'raw{attempt}.png')
                cleaned = [clean(piece, w, h, bottom=False) for piece in split_sheet(raw, asset)]
                frames = [f for f, _, _ in cleaned]
                fixes = sorted({n for _, notes, _ in cleaned for n in notes})
                problems = check(frames, asset) + sorted({p for _, _, bad in cleaned for p in bad})
                prompts.append(prompt)
                if not problems:
                    break
        else:
            for i, text in enumerate(asset.frames):
                for attempt in range(RETRIES):
                    if i == 0:
                        prompt = f'{MASTER_PROMPT}\n\n{brief(asset, text, note)}'
                        images = refs + extra_refs
                    else:  # animation frames are edits of the previous frame, so nothing shifts
                        prompt = (f'{MASTER_PROMPT}\n\nEdit the FIRST attached image, the previous animation frame. '
                                  f'Change it to: {text}. Change only that; keep the size, position, colors and '
                                  f'every other pixel the same.\n\n{brief(asset, text, note)}')
                        images = [upscale(frames[-1])] + refs
                    raw = gemini_image(model, prompt, images, w, h)
                    raw.save(out_dir / f'raw{i}_{attempt}.png')
                    frame, notes, bad = clean(raw, w, h, bottom=not asset.moves)
                    fixes = sorted(set(fixes) | set(notes))
                    frame_problems = (check(frames + [frame], asset) if i else check([frame], asset)) + bad
                    prompts.append(prompt)
                    if not frame_problems or attempt == RETRIES - 1:
                        frames.append(frame)
                        break
            problems = check(frames, asset)
        files = []
        for i, f in enumerate(frames):
            path = out_dir / f'{i}.png'
            f.save(path)
            files.append(str(path.relative_to(ROOT)))
        _update(asset_id, status='review', candidate=files, checks=(problems or ['passed']) + fixes, prompts=prompts,
                references=[p.name for p in STYLE_REFS.glob('*')], generated=time.strftime('%Y-%m-%d %H:%M'))
    except Exception as e:
        log.warning('asset %s failed: %s', asset_id, e)
        _update(asset_id, status='error', error=str(e)[:300])


def generate(asset_id, note=''):
    """Make a candidate for one asset. If the best image model stays overloaded, fall back to the next one
    (the manifest records which model drew it, so it can be redrawn by the best one later)."""
    try:
        models = image_models()
    except Exception as e:
        _update(asset_id, status='error', error=str(e)[:300])
        return
    fallback = next((m for m in models if 'pro' not in m), None)  # a different family, not another build of the busy one
    for model in [models[0]] + ([fallback] if fallback and fallback != models[0] else []):
        _generate(asset_id, note, model)
        error = manifest().get(asset_id, {}).get('error') or ''
        if not any(f'Gemini {code}' in error for code in BUSY):
            return


def approve(asset_id):
    """Copy the candidate's frames to the paths slides load, and record them as the approved version."""
    asset = next(a for a in ASSET_LIST if a.id == asset_id)
    rec = manifest()[asset_id]
    done = []
    for src, name in zip(rec['candidate'], asset.files):
        dest = APPROVED / f'{name}.png'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT / src).read_bytes())
        done.append(str(dest.relative_to(ROOT)))
    _update(asset_id, status='approved', approved=done, approved_version=rec['version'])


def ready():
    """What's missing before the factory can run (shown on the Assets page)."""
    missing = []
    if not os.environ.get('GEMINI_API_KEY'):
        missing.append('GEMINI_API_KEY in .env')
    if not any(p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp') for p in STYLE_REFS.glob('*')):
        missing.append('the three style reference images in assets/style-refs/')
    return missing


def status():
    m = manifest()
    return [{'id': a.id, 'title': a.title, 'grid': a.grid, 'frames': a.frames, 'base': a.base,
             'status': m.get(a.id, {}).get('status', 'not made'), 'candidate': m.get(a.id, {}).get('candidate', []),
             'checks': m.get(a.id, {}).get('checks', []), 'error': m.get(a.id, {}).get('error'),
             'version': m.get(a.id, {}).get('version', 0)} for a in ASSET_LIST]


def generate_in_background(asset_id, note=''):
    threading.Thread(target=generate, args=(asset_id, note), name=f'asset-{asset_id}', daemon=True).start()


if __name__ == '__main__':
    from .__main__ import load_env
    load_env()
    logging.basicConfig(level=logging.INFO)
    generate(sys.argv[1])
    print(json.dumps(manifest().get(sys.argv[1]), indent=2))
