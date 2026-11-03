"""Put alert samples on Matt's review page (https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY): renders each as the
GIF the Pixoo would get, plus a poster, and adds or replaces its tile in the page's ITEMS list.

    uv run python tools/review.py <review dir> "10 assists=What changed, for Matt" ["Name=note" ...]

<review dir> holds the page: first save the live page there as index.html (the Artifact tool's read action gives
its HTML), with gifs/ and posters/ folders. Then publish index.html with the Artifact tool to the same url, passing
only the new gifs/<slug>.gif and posters/<slug>.png in `files` (the rest are kept). Matt's verdicts are in the
page's database collection `reviews` (doc id = slug, {approved, notes, rev}); an approval counts only while its rev
matches the GIF's hash, so a re-rendered alert goes back to "To review" by itself."""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image  # noqa: E402
from pixel import alerts, anim, gif  # noqa: E402
from pixel.slides import blank  # noqa: E402

root = Path(sys.argv[1])
(root / 'gifs').mkdir(exist_ok=True)
(root / 'posters').mkdir(exist_ok=True)
html = (root / 'index.html').read_text()
m = re.search(r'const ITEMS = (\[.*?\]);\n', html)
items = json.loads(m.group(1))
for arg in sys.argv[2:]:
    name, note = arg.split('=', 1)
    slug = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')
    frames, ms, _ = anim.steps(alerts.SAMPLES[name], blank())
    data = gif.make(frames, ms)
    (root / f'gifs/{slug}.gif').write_bytes(data)
    frames[len(frames) // 3].resize((192, 192), Image.NEAREST).save(root / f'posters/{slug}.png')
    item = {'id': slug, 'name': name, 'gif': f'gifs/{slug}.gif', 'poster': f'posters/{slug}.png', 'frames': len(frames),
            'kb': round(len(data) / 1000, 1), 'seconds': round(sum(ms) / 1000, 1), 'new': True,
            'rev': hashlib.sha1(data).hexdigest()[:10], 'note': note}
    at = next((k for k, i in enumerate(items) if i['id'] == slug), None)
    if at is None:
        items.append(item)
    else:
        items[at] = item  # keeps its place on the page
    print(name, item['kb'], 'KB', item['seconds'], 's', item['rev'])
html = html[:m.start(1)] + json.dumps(items) + html[m.end(1):]
(root / 'index.html').write_text(html)
