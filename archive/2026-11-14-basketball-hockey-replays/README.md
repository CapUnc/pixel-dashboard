# Basketball and hockey replays, 2026-11 (to dos 47 and 48)

The basketball replays (to do 47, 2026-11-10) and the hockey replays (to do 48, 2026-11-14) replaced these.

| Alert | Before | After |
|---|---|---|
| 10 assists | ![before](before/10-assists.gif) | ![after](after/10-assists.gif) |
| 10 rebounds | ![before](before/10-rebounds.gif) | ![after](after/10-rebounds.gif) |
| alley oop | ![before](before/alley-oop.gif) | ![after](after/alley-oop.gif) |
| empty net goal | ![before](before/empty-net-goal.gif) | ![after](after/empty-net-goal.gif) |
| hockey goal | ![before](before/hockey-goal.gif) | ![after](after/hockey-goal.gif) |
| penalty shot goal | ![before](before/penalty-shot-goal.gif) | ![after](after/penalty-shot-goal.gif) |
| penalty shot save | ![before](before/penalty-shot-save.gif) | ![after](after/penalty-shot-save.gif) |
| power play goal | ![before](before/power-play-goal.gif) | ![after](after/power-play-goal.gif) |
| shootout goal hockey | ![before](before/shootout-goal-hockey.gif) | ![after](after/shootout-goal-hockey.gif) |
| shootout save hockey | ![before](before/shootout-save-hockey.gif) | ![after](after/shootout-save-hockey.gif) |
| shorthanded goal | ![before](before/shorthanded-goal.gif) | ![after](after/shorthanded-goal.gif) |
| slam dunk | ![before](before/slam-dunk.gif) | ![after](after/slam-dunk.gif) |

## The old code

`anim-before.py` is the whole of `pixel/anim.py` as it was before any of these changed (git commit `436e671`).
The old code is the functions `dunk`, `rebound`, `alley_oop`, `hockey_goal` and `penalty_shot`.

To bring one back, copy its function from `anim-before.py` into `pixel/anim.py` over the new one, along with any
sprite it uses that has since been removed (`_empty_cock`, `HK_GOALIE_SIDE`, `LAMP_SMALL`). Then run
`uv run python check.py`; the asserts for to dos 47 and 48 describe the new animations and will need changing.
