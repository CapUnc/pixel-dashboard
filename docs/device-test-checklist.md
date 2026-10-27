# Testing on the real Pixoo

Once the Pixoo is on Wi-Fi: put its address in `.env` as `PIXOO_IP=` and restart the display.
Every alert has a Play button in the console under **Settings → Test mode → Alerts**.
The filmstrips in `docs/alert-filmstrips/` show 8 frames of each alert as the simulator draws it, to compare against.

## The device itself

- [ ] Animations play smoothly (each alert is sent as one animation; alerts over 60 frames drop every other frame — check those still look fine: kick return TD, receiving TD, rushing TD, hockey and soccer goals, wins).
- [ ] After an alert, the slide underneath comes back without a stale frame.
- [ ] The ticker scrolls at a readable speed and its font matches the slides (ticker and scrolling names use the Pixoo's own text, font 2).
- [ ] Dim colours still show: purple (Vikings), navy-brightened blue (Twins), dark green (Wild).
- [ ] Text at 1x is readable from the couch; 2x banner text from across the room.
- [ ] Brightness setting changes the device.
- [ ] Quiet hours turn the screen off and back on.

## What to look for in each alert

For every alert: the main word is centred on its banner, nothing overlaps, and it's clear within a second what happened.

**Football**
- [ ] Rushing TD: runner crosses into the end zone (team colour) and leaps; three fireworks; TOUCHDOWN, yards, player.
- [ ] Receiving TD: the ball arcs up and down to the receiver in the end zone.
- [ ] Kick return TD: close-up runner, speed lines, yard counter climbing.
- [ ] Pick six: same as the return, labelled PICK SIX.
- [ ] Field goal good: ball shrinks through the uprights, uprights flash, GOOD!
- [ ] Wide left, wide right, short, hits upright, hits crossbar: the ball does what the label says.
- [ ] Missed, no reason: ball drifts just outside the right upright; NO GOOD with no reason line.
- [ ] Blocked kick: defender rises, ball bounces back.
- [ ] Extra point, 2-point conversion, safety.
- [ ] Big play (your player is teal), turnover, red zone (field strip, end zone flashing).

**Hockey**
- [ ] Goal, empty net (no goalie), power play, shorthanded, overtime: goal light flashes in the scoring team's colour.
- [ ] Penalty: penalized team's colour, countdown, "MIN POWER PLAY".
- [ ] Penalty shot goal and save.

**Soccer**
- [ ] Goal and penalty scored: ball shrinks into the top corner, keeper's head drops, fireworks.
- [ ] Penalty saved (keeper holds it), missed (sails over), own goal (deflects in).
- [ ] Yellow card, red card, second yellow (yellow then red): card rises and flips below its label.

**Baseball**
- [ ] Home run clears the blue wall; fireworks; player and distance.
- [ ] Walk-off, run scored (runner slides into home).

**Basketball and any sport**
- [ ] Basketball win: swish, then the WIN slide.
- [ ] Milestone, big run banners.
- [ ] Win slide (confetti in team colours), close game late (heartbeat), score at a break.

**Weather**
- [ ] Severe weather overlay (Settings → Test mode → Load samples): flashing red banner.
- [ ] Minor alert page is calm (no flashing).
- [ ] Radar loop: storms readable, home dot blinking.
