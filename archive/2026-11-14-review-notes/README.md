# Matt's review notes, 2026-11-14 (to dos 50 to 53)

Changes from Matt's notes on the review page, the same day the football replays went in.

- **Rushing TD and Fumble (50):** the running back is African American.
- **Receiving TD and Interception (51):** in the opening the receiver and cornerback are drawn like the quarterback,
  at his size. The shoulder pads in the last close-up are one broad flat yoke, squared at the shoulders (this shows in all the
  football close-ups). A first try, two rounded caps, looked wrong and lasted an hour.
- **Pick six (52):** now the interception's replay, then the cornerback runs it back the length of the field.
- **Penalty (53):** the dark doorway no longer covers the player as he steps into the box.

| Alert | Before | After |
|---|---|---|
| fumble | ![before](before/fumble.gif) | ![after](after/fumble.gif) |
| interception | ![before](before/interception.gif) | ![after](after/interception.gif) |
| penalty | ![before](before/penalty.gif) | ![after](after/penalty.gif) |
| pick six | ![before](before/pick-six.gif) | ![after](after/pick-six.gif) |
| receiving td | ![before](before/receiving-td.gif) | ![after](after/receiving-td.gif) |
| rushing td | ![before](before/rushing-td.gif) | ![after](after/rushing-td.gif) |

## The old code

In git, at commit `d08d0f5`: `git show d08d0f5:pixel/football.py` and `git show d08d0f5:pixel/anim.py`. The old pick
six was `td_return` opening with `pass_play`; `td_return` is still there for kick and fumble returns.
