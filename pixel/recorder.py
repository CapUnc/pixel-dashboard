"""Live game recordings for test mode: one gzipped JSON line per poll, {"t": epoch, "raw": {...}}."""
import gzip
import json
import time
from pathlib import Path

RECORDINGS = Path(__file__).resolve().parent.parent / 'data' / 'recordings'

# Summary sections the display can use; the rest (news, videos, odds...) is dropped to keep files small
SUMMARY_KEYS = ('header', 'boxscore', 'drives', 'plays', 'scoringPlays', 'winprobability', 'leaders', 'keyEvents',
                'shootout')  # soccer's penalty shootout, kick by kick (to do 34)


def trim_summary(summary):
    return {k: summary[k] for k in SUMMARY_KEYS if k in summary}


def append(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, 'at') as f:  # each append is its own gzip member; readers see one stream
        f.write(json.dumps({'t': time.time(), 'raw': raw}) + '\n')


def read(path):
    with gzip.open(path, 'rt') as f:
        return [json.loads(line) for line in f if line.strip()]
