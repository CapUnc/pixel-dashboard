"""Contact sheet of an alert sample's frames, for checking an animation before it goes on the review page.

    uv run python tools/sheet.py "10 assists" out.png [first frame] [last frame]

Names are the keys of pixel.alerts.SAMPLES. Frames are the raw timeline (anim.frames_for), 12 to a row, 3x size."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image, ImageDraw  # noqa: E402
from pixel import alerts, anim  # noqa: E402

name, out = sys.argv[1], sys.argv[2]
start, stop = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, None)
fs = anim.frames_for(alerts.SAMPLES[name])[start:stop]
cols = 12
sheet = Image.new('RGB', (cols * 66, (len(fs) + cols - 1) // cols * 66), (60, 60, 60))
for i, (fn, t) in enumerate(fs):
    im = Image.new('RGB', (64, 64))
    fn(im, t)
    ImageDraw.Draw(im).rectangle([0, 0, 63, 63], outline=(0, 0, 0), width=2)
    sheet.paste(im, ((i % cols) * 66, (i // cols) * 66))
sheet.resize((sheet.width * 3, sheet.height * 3), Image.NEAREST).save(out)
print(len(fs), 'frames')
