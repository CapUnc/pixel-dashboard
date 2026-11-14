# Old alert animations, archived 2026-11-14

These are the animations that the basketball replays (to do 47) and the hockey replays (to do 48) replaced.
Nothing here is loaded by the app.

- `gifs/`: each old alert as the GIF the Pixoo used to get, card and all. Open one to watch it.
  - Basketball: `slam-dunk`, `alley-oop`, `10-rebounds`, `10-assists`.
  - Hockey: `hockey-goal`, `empty-net-goal`, `power-play-goal`, `shorthanded-goal`, `penalty-shot-goal`,
    `penalty-shot-save`, `shootout-goal-hockey`, `shootout-save-hockey`.
- `anim-before.py`: the whole of `pixel/anim.py` as it was before any of these changed (git commit `436e671`).
  The old code is the functions `dunk`, `rebound`, `alley_oop`, `hockey_goal` and `penalty_shot`.

To bring one back, copy its function from `anim-before.py` into `pixel/anim.py` over the new one, along with any
sprite it uses that has since been removed (`_empty_cock`, `HK_GOALIE_SIDE`, `LAMP_SMALL`). Then run
`uv run python check.py`; the asserts for to dos 47 and 48 describe the new animations and will need changing.
