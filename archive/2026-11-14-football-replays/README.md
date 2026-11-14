# Football replays, 2026-11-14 (to do 49)

The rushing touchdown, the receiving touchdown, the fumble and the interception were redone from Matt's mock-ups.
Each is now cut like a TV replay and each pair shares its opening, so the ending stays hidden until the reveal.

| Alert | Before | After |
|---|---|---|
| fumble | ![before](before/fumble.gif) | ![after](after/fumble.gif) |
| interception | ![before](before/interception.gif) | ![after](after/interception.gif) |
| receiving td | ![before](before/receiving-td.gif) | ![after](after/receiving-td.gif) |
| rushing td | ![before](before/rushing-td.gif) | ![after](after/rushing-td.gif) |

## The old code

It is in git, in `pixel/anim.py` at commit `4a258c5`: `git show 4a258c5:pixel/anim.py`. The old animations were
`td_run` (rushing touchdown), `td_pass` and the `td_pass` branch of `recipe` (receiving touchdown), and `turnover`
(fumble and interception), all built on `run_play` and `pass_play`. Those two are still in `pixel/anim.py`, because
the pick six and the fumble return still open with them.

To bring one back, copy its function from that commit and point its branch in `frames_for` at it again. The asserts
for to do 49 in `check.py` describe the new replays and will need changing.
