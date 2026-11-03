# To do

Each group can be picked up on its own ("do 2b", "do 6"). Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

- **Done:** 1 (board freezes), 3 (basketball lineup warnings), and 6, 7 and 8 (fantasy fixes).
- **In progress:** 5, the alert redesign. Phase 1 is built and waiting for Matt's sign-off; 5a, the overnight GIF-mode test, started 2026-11-02 at 21:21.
- **Waiting on Matt:** the Phase 1 sign-off (review page), 4 (shootout art plan), and 1g (a Docker build on the NAS or the Mac).
- **Any time:** 9, a small change to the Tonight list.
- **Planned, waiting for Matt's OK:** 10, fixes from his notes on the alert review page.

## 1. The board freezes while the console keeps going (done 2026-11-02)

**Cause:** the service had been started from a shell and borrowed that app's local-network permission. When the permission went away, every push failed with `No route to host`. The Pixoo itself was fine.

**Now:**

- **Background service:** it runs as the launchd agent `local.pixel-dashboard` (`deploy/pixel.plist`). It starts at login, restarts if it stops, and keeps the Mac awake.
- **Self-restart:** after 2 minutes down it restarts itself if a fresh process can reach the Pixoo, and after 10 minutes it restarts anyway.
- **Picture ids:** once a minute it lines its picture id up with the Pixoo's.
- **Logging:** each alert logs its upload and hand-back.
- **Console:** shows "Pixoo not responding" with a Restart button.

**Still open:**

- **1g.** The NAS Docker image (`docs/nas-setup.md`). Linux doesn't have the macOS permission problem.
  - **Ready (2026-11-02):** host networking, so the Pixoo can fetch alert GIFs from the container; Spotify keys; steps to hand over from the Mac.
  - **Still to do:** build the image once. There's no Docker on this Mac, so it's either Docker Desktop here or the first build on the NAS.

## 2. Alert colours (done 2026-11-02)

**What happened:** the "Vikings colours" touchdown was Puka Nacua (Rams) against the Chargers. The Rams' navy brightened into a blue-violet, and the Chargers switched to their gold.

**Now:**

- **Navy stays blue:** deep blues get a little green so they read as blue (`_brighten`).
- **The scorer keeps its colour:** the team that made the play always keeps its own. The other team takes its main colour, its alternate, or white (an away jersey), whichever stands apart.
- **Checked across six leagues:** the colour sheets on the Phase 1 review page cover every pairing. Before, about 300 still looked alike; now one does (in the WNBA).

## 3. Fantasy basketball lineup warnings (done 2026-11-02)

**The rule:** "OUT" now shows only for a starter ruled out of today's game who has nothing counted yet this week (Sleeper's `players_points` for him is 0). Locked starters and IR or bench players never warn. `check.py` covers it with three players.

## 4. Shootout art (plan ready, needs Matt's OK before drawing)

**Matt's reference image fits the screen:** it's about 64 × 32 LEDs. Today's penalty-shot animation (`penalty_shot` in `pixel/anim.py`) uses the same layout, but its players are smaller. Compared side by side on 2026-11-02, the redraw would:

- **4a. The skater, about 21 px tall** (today 16):
  - a full forward stride, leaning in, the stick low in both hands with the blade on the ice ahead
  - jersey and helmet in the team colour, pants in its alternate or navy with a dark outline so they don't vanish on black
- **4b. The goalie, three-quarter view facing the shooter, in a wide crouch:**
  - the white mask with dark eyes
  - the chest protector in the team colour, the pads and blocker a darker shade of it
  - Today he's side-on with white pads.
- **4c. The rink:**
  - boards and the yellow kick plate as now, plus blue ice chips
  - the red net with grey mesh dots, thinned to every other dot if it's busy at 1:1
  - the top half left dark for SHOOTOUT and the round tally (✓ ✗ per shooter)
- **4d. The scene** (in the new GIF format, group 5):
  1. He skates in.
  2. Deke.
  3. Shot: goal (lamp) or a glove save.
  4. Beat, then the card (GOAL or SAVED with the tally).
- **Sign-off:** a contact sheet of the sprites and of each beat, before it goes into the alert.

## 5. The alert redesign

**Plan:** [alert-design-plan.md](alert-design-plan.md). Measured device behaviour: [device-notes.md](device-notes.md).

**Status:**

- **Device tests:** both rounds are done (filmed Nov 2).
- **The plan is being revised:** each alert becomes one GIF played from the Mac. That means no loading screen, a start in about 0.2 s, its own timing per frame, and a reliable hand-back.
- **Decisions:** all made. D7 (the HOT flash) is option (c) for now.
- **Phase 1 built** (2026-11-02):
  - **Every alert plays as one GIF from the Mac** (`pixel/gif.py`): no loading screen, no replays, a hand-back on time.
  - **For 20 s after an alert,** slides go as GIFs too, so an alert right behind it starts without the HOT flash.
  - **The card template, the colour rule, and the new Receiving TD.** The other alerts keep their old animation inside a GIF until their family is redesigned. Seven of them are 32–83 KB, so they start in about 1–2 s instead of 0.2 s.
  - **Review page:** https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY
- **Feedback so far:**
  - **Receiving TD:** the cornerback now falls forward. That's done, and on the review page.
  - **Rushing TD:** shove the defender off the screen. Done: he tumbles off past the top-right corner and is never seen on the ground.
  - **Receiving TD:** a deep end zone, so the catch and the pause happen inside it. Done.
  - **Flat players in the Kick return TD and Safety:** done, both are real falls now.
  - **Field goals, extra points and blocked kicks:** the ball should stand up and down, the way a kicked ball looks from behind, not sideways like a pass. It's in the Phase 2 storyboard. How:
    - a `kicked_ball()` drawn as a tall ellipse (about 4 × 7 px close up, shrinking as it flies away) with a short lace, used by `kick()` and `blocked_kick()` instead of the pass ball
    - mocked up 2026-11-02 two ways, exactly upright (as asked, the default) or also tumbling end over end (it goes nearly round when an end points at us); Matt picks at the Phase 2 review
- **Next:** Matt's sign-off on Phase 1, then Phase 2 (football).

### 5a. Overnight test of option (b): every picture as a GIF (running since 2026-11-02 21:21)

**The question:** can the Pixoo be left in GIF mode all the time? Every picture would go out as a GIF it fetches from the Mac, instead of being sent to it directly. That would remove the HOT flash for good, and allow smoother scrolling later. Today's tests only covered about a dozen GIFs. This would be thousands, all night.

**How:**

- **A test switch,** "GIF mode test", in Console → Settings → Device tests.
  - **While it's on:** `Output.show` sends every changed picture as a one-frame GIF the Pixoo fetches (`PlayTFGif`, a fresh address each time), at the same rate as today (up to 4 a second while text scrolls). That's harsher than (b) would really be, since (b) would put a slide's motion inside one GIF. If this holds, (b) is safe.
  - **Alerts during the test:** still play as now.
- **Overnight**, quiet hours (1–8 AM) would normally stop all pictures. During the test, the rotation keeps being rendered and sent with the screen off. Whether the Pixoo processes pictures with its screen off is checked in the first few minutes.
  - **If it doesn't process them:** run instead with the screen on at the lowest brightness (Matt's call), or during the day.
- **Measured:**
  - **Pixoo side:** the console logs every time the Pixoo fetches a GIF.
  - **Our side:** the service logs every command.
  - **Matching the two gives:**
    - how long each picture takes to be fetched
    - any **missed** picture (no fetch within 3 s)
    - errors and timeouts
    - the longest gap
    - whether the Pixoo ever stops answering
  - **Health check:** once a minute, a quick status request to the Pixoo.
- **Safety:** after 5 misses or errors in 10 minutes, the switch turns itself off and the display goes back to normal pictures, logged. It also turns itself off at 9 AM.
- **Results:** a morning report in `docs/device-notes.md` with counts, timing percentiles, misses, errors and the longest gap.
  - **Matt's part:** a glance at the board at 8 AM to check it woke up and matches the console.
  - **Optional:** 30 s of slow-motion film in the evening to check that no frame ever shows the HOT heart.
- **Decides:**
  - **Clean:** (b) is safe to build as its own project.
  - **Misses or stalls:** keep (c).

## 6. Fantasy football: a decided matchup leaves the live view (done 2026-11-02)

**The rule:** a matchup is over when neither side has a starter left to play, held over 2 polls either way (`fantasy.settled_over`).

- **Once over:** it leaves the live share, and the WON or LOST result screen joins the rotation, even while other NFL games are on. No more lead-change alerts.
- **While anyone has players left:** the live view shows at most 99%.
- **Checked live** on Monday night: Packers Suck and Empire were over on the second poll and showed WON.

## 7. Fantasy basketball "Tonight" list scrolls up (done 2026-11-02)

**How it scrolls** (`list_slide(..., up=True)`): it starts on the bottom of the list, scrolls up after 1 s and rests on the leaders from halfway through the slide's time. Other lists still scroll down.

## 8. Fantasy basketball "Tonight" points show finished games (done 2026-11-02)

**The rule:** points stay white while a player's game is on. Once it's final they're green if he beat tonight's projection and red if he fell short (the sign of `big_beat`, so it matches HOT and LOCK?).

## 9. Fantasy basketball "Tonight" points: colour finished games by team, not projection

**What Matt wants:** when a player's game is final, his points turn **green if he's on Matt's team** and **red if he's on the opponent's**. Live games stay white.

This replaces group 8's rule, which coloured finished games by beat or miss against the projection.

**Today:** `_hoops_value` (`pixel/slides.py`) picks the points colour from the projection. `hoops_matchup` already knows whose player each row is: it colours the name teal (Matt) or coral (opponent).

**Plan:**

- **9a. Pass whose player it is into the value colour:**
  - **Final:** `GREEN` for Matt's rows, `RED` for the opponent's.
  - **Live:** white.
  - **Unchanged:** the dim projection before tip-off and the red OUT.
  - **Projection:** no longer decides the colour here. HOT and LOCK? still use it.
- **9b. Tests:** replace group 8's colour test in `check.py` with: Matt's player final is green, the opponent's final is red, a live game is white, and pre-game is dim.
- **9c. Check it:** a contact sheet with live data, mocked up 2026-11-02 against the current version. Add a `docs/spec-changes.md` row that replaces group 8's colour rule.

## 10. Fixes from the alert review notes (planned 2026-11-02, waiting for Matt's OK)

**What it covers:** Matt left notes on 20 alerts on the review page. The plan to fix all of them is [review-fixes-plan.md](review-fixes-plan.md).

**Shared pieces:**

- the upright kicked ball
- a real diving blocker
- one pass-play scene with a run-in, used by the Receiving TD, Pick six and Interception
- the hoop and backboard redesign
- one referee scene for all soccer cards
- a proper hockey goalie glove

**Then per alert:** rushing TD, fumble, crossbar, short, no-reason, blocked kick, big play wording, red zone name, penalty box layering, penalty shot stick, PK save landing, home run bat drop, walk-off celebration.

**Done in 6 batches,** each going back on the review page.

