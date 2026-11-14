# Animation timeline

Every time an alert's animation is replaced, the old one is kept here beside the new one, so the changes can be
watched in order. Newest first. Nothing in this folder is loaded by the app.

| Date | What changed | To do | Before and after |
|---|---|---|---|
| 2026-11-14 | Review notes: running back's skin, bigger receiver and cornerback, new shoulder pads, the pick six rebuilt from the interception, the penalty box doorway fixed | 50 to 53 | [2026-11-14-review-notes](2026-11-14-review-notes/README.md) |
| 2026-11-14 | Football: rushing touchdown, receiving touchdown, fumble and interception redone as replays that hide the ending | 49 | [2026-11-14-football-replays](2026-11-14-football-replays/README.md) |
| 2026-11-14 | Hockey: the goal, empty-net goal and penalty shot redone as three-shot replays | 48 | [2026-11-14-basketball-hockey-replays](2026-11-14-basketball-hockey-replays/README.md) |
| 2026-11-10 | Basketball: the dunk, alley-oop, 10 rebounds and 10 assists redone as wide shot, close-up, wide shot | 47 | [2026-11-14-basketball-hockey-replays](2026-11-14-basketball-hockey-replays/README.md) |

## How each entry is laid out

- `before/`: each alert as it was, as a GIF at four times size, card and all.
- `after/`: the same alerts as they were right after the change.
- `README.md`: the pairs side by side, and where the old code is.

An alert that changes twice shows up in two entries: the `after` of the older one is the `before` of the newer one.

## Adding an entry

1. Before changing anything: `uv run python tools/archive.py <date>-<what> before "Sample name" ...`
2. After the new animation is built: the same command with `after`.
3. Add a `README.md` in the new folder (copy one of these) and a row at the top of the table above.
