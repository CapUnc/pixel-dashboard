"""Asset factory: Gemini draws every icon, sprite and background in one style; code snaps it to the LED grid,
checks it, and puts it in front of Matt (console Assets page) for approval.

Run from the console, or: uv run python -m pixel.factory <asset id>   (needs GEMINI_API_KEY)
"""
import base64
import io
import json
import logging
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests
from PIL import Image, ImageStat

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
          'base/side', team=True, notes='The body every side-view character is edited from.'),
    _anim('base_front', 'Base athlete, front view', (12, 16), ['standing facing the viewer, generic uniform'],
          'base/front', team=True, notes='The body every front-view character is edited from.'),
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


# ---------- Image cleanup: grid snap, palette snap, black ----------

def snap_grid(img, cols, rows):
    """Median color of each block -> exactly cols x rows art pixels."""
    img = img.convert('RGB').resize((cols * 8, rows * 8), Image.BOX)
    out = Image.new('RGB', (cols, rows))
    for y in range(rows):
        for x in range(cols):
            block = img.crop((x * 8, y * 8, x * 8 + 8, y * 8 + 8))
            out.putpixel((x, y), tuple(int(v) for v in ImageStat.Stat(block).median))
    return out


def snap_palette(img, palette=PALETTE):
    """Every pixel to the nearest shared-palette color; near-black becomes black (LED off, transparent)."""
    out = img.copy()
    for y in range(img.height):
        for x in range(img.width):
            c = img.getpixel((x, y))
            if max(c) < 40:
                out.putpixel((x, y), (0, 0, 0))
            else:
                out.putpixel((x, y), min(palette, key=lambda p: sum((a - b) ** 2 for a, b in zip(p, c))))
    return out


def cells(sheet, asset):
    """Split a sheet into frames: cells of the grid width with one black column between."""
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


def pick_model():
    """A current Gemini image model that takes several reference images; GEMINI_IMAGE_MODEL overrides."""
    if os.environ.get('GEMINI_IMAGE_MODEL'):
        return os.environ['GEMINI_IMAGE_MODEL']
    models = requests.get(f'{GEMINI}/models', headers={'x-goog-api-key': _key()}, timeout=30).json().get('models', [])
    names = [m['name'].split('/')[-1] for m in models if 'generateContent' in m.get('supportedGenerationMethods', [])
             and 'image' in m['name'] and 'imagen' not in m['name']]
    if not names:
        raise RuntimeError('no Gemini image model available to this key')
    return sorted(names, key=lambda n: ('pro' not in n, 'preview' in n, n))[0]


def _png_part(img):
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    return {'inline_data': {'mime_type': 'image/png', 'data': base64.b64encode(buf.getvalue()).decode()}}


def _aspect(cols, rows):
    ratios = {'1:1': 1, '3:4': 3 / 4, '4:3': 4 / 3, '2:3': 2 / 3, '3:2': 3 / 2, '9:16': 9 / 16, '16:9': 16 / 9,
              '21:9': 21 / 9}
    return min(ratios, key=lambda r: abs(ratios[r] - cols / rows))


def gemini_image(model, prompt, images, cols, rows):
    body = {'contents': [{'parts': [{'text': prompt}] + [_png_part(i) for i in images]}],
            'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': _aspect(cols, rows)}}}
    r = requests.post(f'{GEMINI}/models/{model}:generateContent', headers={'x-goog-api-key': _key()}, json=body,
                      timeout=180)
    if not r.ok:  # never echo the request: it carries the key in a header only, but keep logs short anyway
        raise RuntimeError(f'Gemini {r.status_code}: {r.text[:200]}')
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


def generate(asset_id, note=''):
    """Make a candidate for one asset: generate, snap, check, retry. Saves it and records it in the manifest."""
    asset = next(a for a in ASSET_LIST if a.id == asset_id)
    w, h = asset.grid
    version = manifest().get(asset_id, {}).get('version', 0) + 1
    _update(asset_id, status='generating', title=asset.title, version=version, error=None)
    prompts, frames, problems = [], [], []
    try:
        model = pick_model()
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
                frames = cells(snap_palette(snap_grid(raw, cols, h)), asset)
                problems = check(frames, asset)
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
                    frame = snap_palette(snap_grid(raw, w, h))
                    frame_problems = check(frames + [frame], asset) if i else check([frame], asset)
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
        _update(asset_id, status='review', candidate=files, checks=problems or ['passed'], prompts=prompts,
                references=[p.name for p in STYLE_REFS.glob('*')], generated=time.strftime('%Y-%m-%d %H:%M'))
    except Exception as e:
        log.warning('asset %s failed: %s', asset_id, e)
        _update(asset_id, status='error', error=str(e)[:300])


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
