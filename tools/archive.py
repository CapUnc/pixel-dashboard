"""Save how alerts look right now into the animation timeline (archive/README.md), as GIFs at four times size.

    uv run python tools/archive.py <folder> <before|after> "Sample name" ["Sample name" ...]

Run it with `before` ahead of changing an alert's animation, and with `after` once the new one is built. The GIFs go
to archive/<folder>/<before|after>/<slug>.gif. Name the folder <date>-<what changed>, then add its row to
archive/README.md and a README.md in the folder that shows the pairs."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image  # noqa: E402
from pixel import alerts, anim, gif  # noqa: E402
from pixel.slides import blank  # noqa: E402

out = Path('archive') / sys.argv[1] / sys.argv[2]
assert sys.argv[2] in ('before', 'after'), 'say before or after'
out.mkdir(parents=True, exist_ok=True)
for name in sys.argv[3:]:
    frames, ms, _ = anim.steps(alerts.SAMPLES[name], blank())
    slug = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')
    (out / f'{slug}.gif').write_bytes(gif.make([f.resize((256, 256), Image.NEAREST) for f in frames], ms))
    print(out / f'{slug}.gif')
