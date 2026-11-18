"""One-off: draw the console's Messages-button icons with a Gemini image model (to do 104).

Run from the repo root:  uv run python tools/gemini_icons.py [model [names...]]  (names: redraw only those)
Writes exports/messages-icons/<name>.png (white line art on a see-through background, 96 px) and a contact
sheet, sheet.png. Only generic prompts go out. The key is read from .env and never printed.
"""
import base64
import io
import sys
from pathlib import Path

import requests
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'exports' / 'messages-icons'
MODEL = sys.argv[1] if len(sys.argv) > 1 else 'gemini-2.5-flash-image'
STYLE = ('A simple, friendly app icon: bold white line art with rounded ends, uniform stroke, no text, no shading, '
         'no colour, centred with generous margin, on a plain solid black background that fills the whole image edge to edge (no rounded square, no frame, no border). Flat 2D, like an iOS '
         'tab-bar glyph but a little more characterful. Subject: ')
ICONS = {
    'newmessage': 'a speech bubble with a small plus sign inside it',
    'countdowns': 'a desk calendar page with a small party hat or cake candle on it',
    'reminders': 'a bell with a small curved ring line each side',
    'timer': 'a stopwatch with a button on top and one hand',
    'calendars': 'a monthly calendar grid with two binder rings on top',
}


def key():
    for line in (ROOT / '.env').read_text().splitlines():
        if line.startswith('GEMINI_API_KEY='):
            return line.split('=', 1)[1].split('#')[0].strip().strip('"\'')
    raise SystemExit('GEMINI_API_KEY is not in .env')


def draw(name, subject, k):
    r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent',
                      headers={'x-goog-api-key': k}, timeout=120,
                      json={'contents': [{'parts': [{'text': STYLE + subject}]}],
                            'generationConfig': {'responseModalities': ['IMAGE']}})
    if not r.ok:
        raise SystemExit(f'{name}: Gemini said {r.status_code}: {r.text[:300]}')
    for part in r.json()['candidates'][0]['content']['parts']:
        data = part.get('inlineData') or part.get('inline_data')
        if data:
            return Image.open(io.BytesIO(base64.b64decode(data['data']))).convert('L')
    raise SystemExit(f'{name}: no picture came back: {str(r.json())[:300]}')


def see_through(gray, size=96):
    """Brightness becomes opacity, so white lines on black turn into white lines on nothing."""
    gray = gray.resize((size, size), Image.LANCZOS)
    img = Image.new('RGBA', gray.size, (255, 255, 255, 0))
    img.putalpha(gray.point(lambda v: min(255, int(v * 1.3))))
    return img


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    k = key()
    icons = {}
    for name, subject in ICONS.items():
        if len(sys.argv) > 2 and name not in sys.argv[2:]:
            icons[name] = Image.open(OUT / f'{name}.png')  # keep the one already drawn
            continue
        icons[name] = see_through(draw(name, subject, k))
        icons[name].save(OUT / f'{name}.png')
        print('drew', name)
    sheet = Image.new('RGB', (len(icons) * 200 + 20, 260), (17, 18, 20))
    d = ImageDraw.Draw(sheet)
    for i, (name, img) in enumerate(icons.items()):
        big = img.resize((180, 180), Image.LANCZOS)
        sheet.paste(big, (20 + i * 200, 20), big)
        small = img.resize((32, 32), Image.LANCZOS)  # the size on the button
        sheet.paste(small, (20 + i * 200, 215), small)
        d.text((70 + i * 200, 225), name, fill=(150, 150, 160))
    sheet.save(OUT / 'sheet.png')
    print('sheet:', OUT / 'sheet.png')


if __name__ == '__main__':
    main()
