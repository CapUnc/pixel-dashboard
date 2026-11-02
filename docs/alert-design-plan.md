# New alert design: plan (group 5)

Status: **plan, waiting for Matt's OK.** Nothing here is built yet. Groups 2 (colours, replay) and 4 (shootout art) slot into
it; see "How groups 2 and 4 fit" near the end.

## 1. What we're designing around

**Facts already measured on this Pixoo:**

| Fact | Number | Source |
|---|---|---|
| Upload, frames in one request | ~0.14 s a frame | Oct 29 test, 10 and 30 frames |
| Upload, one request per frame | ~0.23 s a frame | Oct 29 test |
| Loading screen | the whole upload, then the animation starts | what Matt sees |
| Playback speed | about 0.6 of the `PicSpeed` it's given | measured at 1000 ms only |
| Frames it keeps | about 60; past that it loses the end and loops the start | the pick-six bug |
| After the end | loops forever until a newer picture arrives | every alert |
| Stills (single pictures) | no loading screen, ~0.23 s each, so about 4 a second | slides and scrolling text |

**Today's alerts:** 40–120 frames at 75 ms each (3–9 s), cut down to ≤30 for the device by keeping every 3rd or 4th frame.

- **Holds are wasted upload.** About 30–50 of each long alert's frames are holds: `beat()` is 14 identical frames, and there are 2–3 per alert. Every hold frame costs 0.14 s of loading screen and shows nothing new.
- **Thinning makes it choppy.** After the cut, a frame is up for 225–300 ms, about 3–4 a second.
- **The hand-back depends on a guess.** Handing the screen back depends on the 0.6 factor, which was only measured at 1000 ms. Alerts now play at 300–500, which is probably why the Chargers TD replayed.

## 2. The design

Each alert becomes two parts.

1. **Action clip.** A short animation uploaded to the Pixoo:
   - **Length:** 12–16 frames at a steady 100 ms (10 a second), so 1.2–1.6 s of real motion.
   - **Content:** only the decisive moment, such as the catch, the puck crossing the line, or the ball leaving the park.
   - **No holds inside it.** The clip ends on the key frame, then repeats that frame 3 times as a cushion.
   - **Loading screen:** about 16 × 0.14 ≈ 2.2 s, roughly half of today's.
2. **Card.** Sent as stills, so there's no loading screen and no looping:
   - **What it is:** a cycle of 2–4 hand-designed pictures streamed at 4 a second for 4 s (Matt's choice, D1).
   - **On it:** the label (TOUCHDOWN, GOAL, NO GOOD), who did it, the detail (41 YD PASS) and the score.
   - **Movement:** the label flashing between two shades, sparkles, a goal lamp turning. At 4 a second a 2–4 picture cycle looks intentional, not choppy.
   - **When it ends:** we decide exactly when, with no guessing about the device.

**Why this fixes each problem:**

- **Loading:** half as long for clip alerts, and none at all for card-only alerts.
- **Smoothness:** clips play every frame at 10 a second instead of 3–4 thinned ones.
- **Replays:**
  - **Small timing slips:** the screen is handed back at the start of the cushion. A slip of up to ~0.3 s lands on the same held frame, so it's invisible.
  - **Big slips are gone:** the long hold that used to sit inside the GIF is now the card, which we drive ourselves.
- **Upload fails:** the card plays on its own, so you always see who scored.

**Card-only alerts** (no clip, so no loading at all): red zone, big play, yellow card, close game late, milestone, big run and fantasy lead change. These are signals more than plays. The full list is in section 5 and is Matt's choice (D2).

## 3. Phase 0: device experiments first (about 1 hour, needs Matt with a phone)

Everything above leans on numbers we only know roughly. Before building anything, we measure them.

**How it works:**

- **The test animations:** each has a big frame number, a moving bar and a corner flash on frame 0. Matt films the Pixoo with his phone's slow-motion camera.
- **Starting a test:** a console button, "Device test N", starts each one, so nobody needs a terminal.
- **Recording results:** they go into `docs/device-notes.md`.

**The tests:**

| # | Question | Test | Decides |
|---|---|---|---|
| E1 | The real playback speed at each `PicSpeed` | 16 numbered frames at `PicSpeed` 100, 150, 200, 300 and 500; count frames per second in the video | A calibration table that replaces the single 0.6 factor; whether 100 ms clips are possible |
| E2 | When playback starts | Log when the upload request returns and compare with the first frame in the video | Hand-back timing |
| E3 | Whether a still replaces a playing clip at once | Push a still partway through a clip | Whether the cushion hand-back is clean |
| E4 | Whether the loading screen appears at the first frame or later | Watch a 30-frame upload | Whether anything can hide the loading screen |
| E5 | Whether the Pixoo can play a GIF from a web address | `Device/PlayTFGif` with a GIF served by the Mac | If yes, and there's no loading screen or per-frame timing works, this could replace uploads entirely, a bigger win |
| E6 | Upload time against frame count | 8, 16 and 24 frames in one request | The clip length budget |
| E7 | Can stills keep up at 4 a second for 4 s | Stream 16 stills; any dropped? | Card frame rate |

**Exit:** the numbers are recorded, and the plan's figures (100 ms, 16 frames, 4 a second, the cushion size) are confirmed or changed.

## 4. Phase 1: framework plus one alert from start to finish

### Code

**`pixel/anim.py`:**

- **One recipe per alert kind:** `recipe(alert) → (clip_fns, card_fns)`.
  - `clip_fns` holds 12–16 drawing steps, or none for card-only alerts.
  - `card_fns` holds 2–4 card pictures.
- **Shared card template:** `card(alert, variant)`, with the layout below.
- **Retired:** `seg()` and `beat()`, and the long 75 ms timelines, once every kind is ported.

**`pixel/engine.py`:**

- **What gets sent:** `Output.play(clip)` sends the clip with nothing thinned and returns the time the cushion starts, using the E1 calibration table.
- **The card:** `play_alert` shows the card pictures in a cycle from that time for `CARD_SECONDS`, by elapsed time. They go out through the normal still path, which is already limited to 4 a second.
- **Retired:** `TEXT_HOLD` and the thinning step.

**Simulator:** plays the clip, then the card, the same way.

**`check.py`:**

- every clip is ≤16 frames plus the cushion
- every card is 2–4 pictures
- every recipe draws without errors for every sample
- every card's text fits within 60 px

### The card template

All sizes are 60 × 60 inside the border.

| Rows | What |
|---|---|
| 0–15 | **Label** on a band in the team colour, text at 2×–3× (TOUCHDOWN at 2×). It flashes between the team colour and white text-on-colour. |
| 17–29 | **Who:** the player in team colour at 2× if it fits, otherwise 1× |
| 31–37 | **Detail:** 41 YD PASS, P2 8:51, 52 YD FIELD GOAL |
| 40–59 | **Score:** both teams' abbreviations and big scores, the scoring team's score flashing once, and an animated accent such as sparkles or the lamp |

- **Fantasy:** when it's Matt's player, a small teal "MINE" tag goes in the top-right corner instead of the old teal recolouring (D5).
- **Score already known:** the card always shows the score after the play.

### The first alert: Receiving TD

1. **Clip (16 frames + 3 cushion):**
   - the ball comes in from the top left
   - the receiver at the goal line, the cornerback a step behind
   - the catch on frame 12
   - the cornerback tipping over (the new fall)
   - the receiver stepping into the end zone
   - frame 15 is the key frame: the catch made, in the end zone
2. **Card:** TOUCHDOWN band, J.JEFFERSON, 41 YD PASS, MIN 21–17 GB, sparkles.

### Review

There are two places to review.

- **Review page (an Artifact):** every alert's clip and card as animated GIFs at true device speed, with total-time and loading-time labels. It updates as each family is ported, so Matt can review on his phone without the Pixoo.
- **On the Pixoo:** the console's test-alert button plays the new version.

**Exit:** Matt signs off on the Receiving TD, its card template and the timing, both on the review page and on the Pixoo.

## 5. Phases 2–4: port every alert, one family at a time

Each family follows the same path: design the storyboard (beats and frame numbers) → contact sheet → review page → Pixoo test → Matt's OK → next family.

Frame counts are motion frames. Every clip also gets the 3-frame cushion.

### Phase 2: football

| Alert | Clip (motion only) | Frames | Card label / accent |
|---|---|---|---|
| Receiving TD | catch at the goal line, defender falls | 16 | TOUCHDOWN / sparkles |
| Rushing TD, 2-pt | runner breaks the tackle (the hit, the defender flies) and crosses the line | 16 | TOUCHDOWN or 2-PT GOOD |
| Kick or punt return TD | returner cuts past the kicker at midfield, open field to the end zone | 14 | TOUCHDOWN |
| Pick six | cornerback jumps the route, catches it, turns the other way | 16 | PICK SIX |
| Field goal or extra point good | ball rises end over end and splits the uprights, which flash | 12 | GOOD! |
| Field goal no good | same kick, the miss shaped by the reason (wide left or right, short, upright, crossbar) | 12 | NO GOOD + reason |
| Blocked kick | hand up, the ball deflects off it | 10 | BLOCKED! |
| Safety | carrier wrapped up in his own end zone | 12 | SAFETY |
| Turnover (INT or fumble) | ball pops loose or is picked off, the defense gets it | 14 | INTERCEPTION or FUMBLE |
| Big play, red zone | card only | 0 | BIG PLAY / RED ZONE |

### Phase 3: hockey and soccer

| Alert | Clip | Frames | Card |
|---|---|---|---|
| Goal (also PP, SH, OT) | wrist shot past the goalie, the net bulges | 14 | GOAL / lamp turning |
| Empty-net goal | puck slides into the empty net | 10 | EMPTY NET |
| Penalty shot or shootout | **group 4 art**: skates in, deke, shot, goal or glove save | 16 | GOAL or SAVED + round tally |
| Penalty | card only (player in the box, door shut) | 0 | PENALTY + time |
| Soccer goal or PK scored | strike, keeper beaten, the net ripples | 14 | GOAL |
| PK saved or missed | keeper dives and saves, or the ball goes over or wide | 12 | SAVED or MISSED |
| Own goal | deflection off a defender into his own net | 12 | OWN GOAL |
| Yellow, red, second yellow | card only (referee raising the card, 2-picture cycle) | 0 | YELLOW, RED or 2ND YELLOW |

### Phase 4: baseball, basketball, general

| Alert | Clip | Frames | Card |
|---|---|---|---|
| Home run | swing and contact, the ball arcs out | 14 | HOME RUN / fireworks |
| Walk-off | contact, then the mob at home plate | 14 | WALK-OFF |
| Run scored | slide into home under the tag, SAFE | 12 | RUN SCORES |
| Basketball win | swish | 10 | the WIN card |
| Win (any sport) | card only, confetti | 0 | WIN |
| Milestone, big run, close game late, fantasy lead change | card only | 0 | as today's text |

**Severe weather stays as it is.** It's a still banner today, and it's already card-like.

## 6. How groups 2 and 4 fit

**Group 2, colours:**

- **New rule:** the scoring team keeps its main colour, the other team switches to its alternate when the two look alike, and dark blues aren't brightened toward violet.
- **Where it goes:** the shared `colors()`, so every clip and card picks it up.
- **When:** in Phase 1, before the first review. It ships with the all-teams colour sheet for 2c, which goes on the same review page.

**Group 2, replay (2d):** handled by E1, E2 and the cushion. The old timing code is retired.

**Group 4, shootout art:**

- **Design:** the art goes through the full plan → contact sheet → sign-off process, building the skater and goalie from Matt's reference image.
- **Where it's used:** the Phase 3 penalty-shot clip and card.

## 7. Decisions for Matt (recommendation first)

| # | Decision | Recommended | Alternatives |
|---|---|---|---|
| D1 | How long the card stays up | 4 s, then back to the slide | 3 s; 6 s |
| D2 | Which alerts are card-only | the list in section 5 | add penalty or yellow cards to clips |
| D3 | Clip speed | 100 ms (10 a second), if E1 confirms it | 125 ms if the device can't keep up |
| D4 | Clip length cap | 16 motion frames (~2.2 s loading) | 12 (~1.7 s) for less loading |
| D5 | Marking your fantasy players now colours are always the teams' | small teal "MINE" tag on the card | nothing; a teal outline on the card |
| D6 | Opponent's fantasy players' plays | dropped, as now | card-only alert |

## 8. Done means

- Every alert kind has a recipe. All clips are ≤16 + 3 frames and all cards 2–4 pictures, enforced by `check.py`.
- No alert replays. That's checked on the Pixoo for every family, filmed once per family.
- The loading screen is ≤2.5 s for clip alerts and never shows for card-only ones.
- Team colours are right in every pairing on the all-teams sheet.
- Matt has signed off on each family on the review page and on the Pixoo.
- The old timeline code is removed, and `docs/spec-changes.md` has a row per phase.

## 9. Order of work

1. Matt's OK on this plan and decisions D1–D6.
2. Phase 0 experiments, with Matt filming. Record the results and adjust the numbers.
3. Phase 1:
   - the framework and the card template
   - the group 2 colour rule
   - the review page
   - Receiving TD
   - Matt's sign-off
4. Phase 2, football: reviewed in two batches (touchdowns, then kicks and turnovers).
5. Phase 3, hockey and soccer, including the group 4 shootout art (its own plan and sign-off first).
6. Phase 4, baseball, basketball and the rest. Then remove the old code.
