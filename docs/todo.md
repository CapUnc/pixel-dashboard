# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

Mock-ups for the 2026-11-09 batch are in `exports/plan-2026-11-09/`.

## Waiting on Matt

- **Watch the new clocks on the board:** the disc golf clock (the disc flies into the basket when it comes up) the flip clock (the cards flip when it comes up and each minute) and the book clock (the page turns when it comes up and each minute) are in the rotation. Say if the motion looks right, or film it.
- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **Watch a break in a live game:** at the end of a period or quarter, the summary should show once for 30 seconds, then the normal rotation until play resumes.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).
- **Review group 1 on the review page:** Turnover (new card), Interception (the old Turnover, renamed), 2-point try fails, Fantasy odds flip, and every field goal and extra point (the new end zone). The failed 2-point card shows the trying team's score in yellow, like a scorer; say if that should change.
- **Try the new console pieces (to dos 41 to 45):**
  - Teams: follow a team for a week, and watch it drop off by itself after its final.
  - Messages, Calendars: `+ Subscribe` with your Google calendar's "Secret address in iCal format", then switch on This week in Settings to see it.
  - Photos: `Add photos` from your phone.
  - On the NAS move, the photos folder is now mounted writable, so uploads work there too.
- **The 2026-11-09 batch is decided.** Every item from 20 to 45 can be built as written, in the order under Next, except the penalty box (35), which is held for last and needs another design round.

## Next

Build in this order, top to bottom. The numbers stay as they are, so "do N" still works.

### 2. The win screen (every sport)

_Why here:_ Before the shootouts, which need it for a shootout win.

39. **One win screen for every sport, up for a minute** (Matt, 2026-11-09: like football's).
    - Today every sport's win is football's screen: confetti, the team logo bobbing, `WIN!` and the score, about 5 s. Basketball plays a jump shot through the net first (9.35 s).
    - Change:
      - Basketball drops the shot and uses the same screen.
      - The screen stays up for 60 s: the confetti and the bobbing logo loop (the GIF loops on its own, so this is one short GIF held for a minute), then back to the rotation.
      - The engine sends it with a 60 s hand-back. An alert from another game in that minute plays straight away and ends the win screen early.
      - A soccer shootout win counts (to do 34).
    - Console samples: one "Win" per sport (football, hockey, soccer, baseball, basketball), since the logo and colours differ.

### 3. Soccer animations and recap

_Why here:_ Each needs a contact sheet and Matt's sign-off. 33 first: its walk-off also ends the second yellow (32). 31 before 34, which adds a page to the recap.

33. **Red card: the player walks off** (Matt, 2026-11-09).
    - Today the player stands still the whole time, facing us.
    - Plan, added after the card turns red (about 2 s more, so about 8 s plus the end card):
      1. He turns side-on to face left (a new side pose, 2 frames to turn).
      2. He walks off the left edge, head down, in a 2-pose walk, 24 frames at 75 ms. The ref holds the card up until he's gone.
      3. A short beat on the empty pitch, then the end card (to do 30).
    - Also played at the end of the second yellow (to do 32).
    - New `art()` sprites: a side-on standing pose and two walking poses, in the same style as the standing player. Contact sheet first.
32. **Second yellow: redraw the referee** (Matt, 2026-11-09: three arms, one bare).
    - Why: for the second yellow, the code draws an extra raised arm (a plain grey line, no sleeve) holding the red card, but the ref's hanging left arm is never taken away (`card()`, `anim.py:1431`).
    - Plan (the beats, about 7 s, the same length as today):
      1. The ref walks in, as now.
      2. Right arm up with the yellow card (the existing raise pose), held about 1 s.
      3. Arm down; the left hand goes to his back pocket (a new pose: left arm bent back, right arm hanging).
      4. Left arm up with the red card: a new mirror of the raise pose, sleeve and all, with the right arm hanging. Never two arms up at once.
      5. Then the new end card (to do 30): `SECOND YELLOW` band, the name, `SENT OFF`, the score.
    - Two new `art()` poses (pocket, raise left). Contact sheet to Matt first, then the review page.
31. **Soccer recap, like basketball's** (Matt, 2026-11-09).
    - Today soccer uses the same final screen as basketball (`summary_card`, `slides.py:932`), but ESPN's soccer leaders are `TOTAL SHOTS`, `ACCURATE PASSES` and `DEFENSIVE INTERVENTIONS`. Those names don't fit beside `FINAL`, so they scroll.
    - Change, mock-up `exports/plan-2026-11-09/soccer-recap.png` (top row today, bottom row new, from the real SJ game):
      - The same layout as basketball and football: the two logos, the big score under them, `FINAL` on the left with a short stat name on the right, then two rows. (The first mock-up showed "MIN" and "SJ" as text with the score floating: the mock-up code asked for the wrong league's logos. On the board the logos are there, as in the football final, `exports/plan-2026-11-09/football-final-now.png`.)
      - **GOALS** first: every goal in order, scorer's last name in his team's colour and the minute on the right (`CHANCALAY 57`, `TRIANTIS 90+4`). An own goal reads `GUNN OG`, in the colour of the team it counted for. Two goals a page; more goals get more pages. No goals: this page is skipped.
      - Then **SHOTS** (each team's top shooter) and **SAVES** (each keeper). Accurate passes and defensive interventions are dropped.
      - Source: the scoreboard's `details` list, which has every goal with its minute, scorer and team. It's already in every recording.
    - The pages share the slide's 30 seconds, like basketball's. A 5-goal game is 3 goal pages plus 2: 6 seconds each.
    - A penalty shootout adds its result under the score (`MIN WIN 3-2 ON PENS`), see to do 34.

### 4. Penalty shootouts

_Why here:_ Needs the new card (29), the win screen (39) and the soccer recap (31).

34. **Penalty shootouts, soccer and hockey** (Matt, 2026-11-09).
    - **Today nothing handles them.** Checked with real past games (MNUFC beat Seattle on penalties on 2025-10-28; Florida beat Dallas in an NHL shootout on 2025-11-01):
      - Hockey: each shootout goal would play as a full overtime goal, and misses and saves play nothing.
      - Soccer: each kick might play as a normal penalty alert, and a shootout win plays no win alert at all, because the score is still level.
    - **Where the data is:** soccer, the summary's `shootout` list (each kicker, in order, scored or not). Hockey, the period 5 plays (`shootingPlay`, with `scoringPlay` true on a goal). The recorder must keep soccer's `shootout` list (`recorder.trim_summary`).
    - **Alerts:** two new kinds, `so_goal` and `so_miss`, for both teams' kicks or shots.
      - They reuse the penalty-kick (soccer) and penalty-shot (hockey) animations, cut short: the shot and the result, about 3 s.
      - Then a short card: the shooter, `SCORES` or `SAVED`/`MISSED`, and the shootout dots below (the tally, not the game score).
      - A shot that comes in while one is playing waits its turn, as now. Shots are about 45 s apart, well inside the 180 s limit.
    - **The shootout slide** (mock-up `exports/plan-2026-11-09/shootout.png`):
      - Each team's shots as dots: green for a goal, a red X for a miss, an empty ring for one still to come (5 in soccer, 3 in the NHL). The running count is on the right, and the bottom line says who's next.
      - In sudden death it shows the last 5 rounds.
      - At the end, the bottom line reads `MIN WINS 5-4`.
      - It takes the game's live turns while the shootout is on.
    - **After:**
      - The win alert fires for a shootout win (to do 39).
      - The final screen says `FINAL PENS` (soccer) or `FINAL SO` (hockey), with the shootout score under the game score.
      - The recap adds a page with the dots.
    - **Testing:** no recording has a shootout. Build a replay from those two real games' final data, revealing one shot at a time, and test it in check.py.

### 6. Last

35. **Penalty box: he faces us, then hangs his head, in a better box** (Matt, 2026-11-09).
    - **Do this one last** (Matt, 2026-11-09: it needs more redesign). Round 1 mock-ups, kept for then:
      - `exports/plan-2026-11-09/penalty-box.png`: today's wide shot. Rows from the top: today, A crowd, B inside the box, C both. Columns: side-on as now, facing us, head down.
      - `exports/plan-2026-11-09/penalty-box-close.png`: a close-up after the door shuts, him at double size. Columns: today, A, B, C. Top row facing us, bottom row head down.
      - What they showed: in the wide shot the box is a small window and only the top of his head shows, so a background barely registers. The close-up reads much better. The player drawings there are rough stand-ins.
      - The mock-up code is in `exports/mockup-code/pbox.py`.
    - **Round 1 notes (Matt, 2026-11-09, with two real photos of a penalty box from the ice):**
      - **The close-up is OK** as in the mock-up: the crowd behind and above him, the team stripe, the bench, bottles and stick rack, then his head drops.
      - **The wide shot needs reworking.** In a real rink the crowd is all around the box, not just inside its window. Behind the glass, fans fill the whole width of the picture above the boards. Glass panes with thin posts run the whole length of the boards, not only over the box. The box itself is a darker opening in the boards, behind its own glass, with the door in the boards. (The photos are taken at an angle, so ours stays straight on.)
      - **The boards (the wall) need work:** still mostly the light grey used now, with a **blue stripe along the top** and the **yellow stripe along the bottom**. In place of plain coloured squares, made-up ads: short nonsense brand names in the small font, each with a little made-up logo shape (a leaf, a swoosh, a block letter) in its own colour, spaced along the boards. No real companies.
    - Today: the skater is drawn side-on facing right the whole time, and the inside of the box is a flat dark navy. The card doesn't say how long the penalty is.
    - Plan so far (beats at 75 ms a frame, about 9 s as now; frame counts settle in round 2):
      1. **Wide shot:** the crowd fills the picture above the boards, glass all along, the box a darker opening. The door opens and he skates in from the left, side-on, as now (about 18 frames).
      2. He steps up into the box and the door shuts (about 12 frames).
      3. **Cut to the close-up:** him at double size, facing us, the crowd above, the team stripe, the bench, bottles and stick rack behind him, the penalty clock on the glass counting down from 2:00.
      4. **Head down:** after a short beat, his head drops, helmet tipped forward, shoulders slumped (3 frames to drop, then held).
      5. Then the end card. Its detail line gains the minutes: `TRIPPING 2 MIN`.
    - **Next step:** a round 2 mock-up of the wide shot (the crowd all around, the new boards), then a contact sheet of the whole thing, then the review page.
    - New `art()` drawings: the front-facing sitting skater and the same with his head down (done properly, not the round 1 stand-ins), and the made-up ads.

### Later

19. **More clock faces, later** (Matt, 2026-11-03: the disc golf and flip clocks first, built; these wait).
    - **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    - **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    - **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
    - **Each:** a slide in `SLIDES` beside `disc_clock` and `flip_clock`, spaced like them (`SPREAD`). An intro if it moves (`ctx.intro`).
