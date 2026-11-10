"""Build test-mode replays of two real shootouts from ESPN's final data, revealing one kick at a time (to do 34):
MNUFC beat Seattle on penalties (2025-10-27) and Florida beat Dallas in an NHL shootout (2025-11-01).
No live shootout has been recorded yet; these stand in. Writes into data/recordings, so the console can replay them.

    uv run python tools/shootout_replay.py"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pixel import recorder  # noqa: E402
from pixel.feeds import _get  # noqa: E402
from pixel.games import ESPN, recording_path  # noqa: E402

GAMES = [('soccer/usa.1', '760088', '20251027'), ('hockey/nhl', '401802536', '20251101')]


def polls(league, event_id, dates):
    event = next(e for e in _get(f'{ESPN}/{league}/scoreboard?dates={dates}')['events'] if e['id'] == event_id)
    summary = recorder.trim_summary(_get(f'{ESPN}/{league}/summary?event={event_id}'))
    hockey = league.startswith('hockey')
    if hockey:
        so = [p for p in summary['plays'] if (p.get('period') or {}).get('displayValue') == 'SO' and p.get('shootingPlay')]
        kicks = [p['id'] for p in so]
    else:
        kicks = sorted(sh['id'] for t in summary['shootout'] for sh in t['shots'])
    out = []
    for k in range(len(kicks) + 1):
        e, s = copy.deepcopy(event), copy.deepcopy(summary)
        e['status'].update(period=5, displayClock='0:00')
        e['status']['type'].update(state='in', completed=False, shortDetail='SO' if hockey else 'Pens')
        shown = set(kicks[:k])
        if hockey:
            last = summary['plays'].index(so[k - 1]) if k else summary['plays'].index(so[0]) - 1
            s['plays'] = summary['plays'][:last + 1]
            low = min(int(c['score']) for c in e['competitions'][0]['competitors'])
            for c in e['competitions'][0]['competitors']:
                c['score'] = str(low)  # level until the shootout's over
        else:
            for t in s['shootout']:
                t['shots'] = [sh for sh in t['shots'] if sh['id'] in shown]
        out.append({'t': k * 45.0, 'raw': {'event': e, 'summary': s, 'season': None}})
    out.append({'t': len(kicks) * 45.0 + 60, 'raw': {'event': event, 'summary': summary, 'season': None}})
    return event, out


if __name__ == '__main__':
    for league, event_id, dates in GAMES:
        event, ps = polls(league, event_id, dates)
        path = recording_path(league.split('/')[-1], event)
        path.unlink(missing_ok=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        import gzip, json
        with gzip.open(path, 'wt') as f:
            for p in ps:
                f.write(json.dumps(p) + '\n')
        print(path, len(ps), 'polls')
