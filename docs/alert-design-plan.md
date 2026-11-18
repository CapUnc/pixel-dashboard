# New alert design: plan (group 5)

Status: **done 2026-11-03.** Every alert plays as one GIF from the Mac, and every play alert ends on the card. What follows is the plan as built. Status before that, 2026-11-02:

- **Device tests (Phase 0):** both rounds done. The full results are in [device-notes.md](device-notes.md).
- **What changed because of them:** an earlier draft planned an uploaded clip followed by a card streamed as stills. The tests showed something better, so each alert is now **one GIF played from the Mac**.
- **Decisions:** all made. D7 is (c) for now, with an overnight test of (b) planned (`docs/todo.md`, 5a).

Groups 2 (colours) and 4 (shootout art) slot into Phases 1 and 3.

## 1. What the Pixoo does (measured)

| | GIF played from the Mac (`Device/PlayTFGif`) | Uploaded animation (`SendHttpGif`) | Stills |
|---|---|---|---|
| Loading screen | **none** | 0.3–0.5 s hourglass at the end of the upload | none |
| Start after the command | **~0.1–0.2 s** for ≤20 KB; 0.4 s at 22 KB (120 frames); 1.1 s at 45 KB (240) | 2.5–12 s upload first | ~0.25–1 s |
| Frame timing | per frame, **40 ms to 1 s**; longer frames are cut to ~1 s | one speed for all frames, exactly as given | about 3–4 a second at best, uneven |
| Size | 240 frames played fully | ~60 frames, then it loses the end | n/a |
| Looping | always loops (ignores "play once") | always loops | n/a |
| A still sent on top | **always takes over at once** (tested early, at the wrap, after loops) | sometimes only flashes and the animation carries on (**the replay bug**) | n/a |
| Entering it | a **25–75 ms red "HOT" heart** when switching from stills; none from GIF to GIF | n/a | n/a |

## 2. The design

**One alert is one GIF**, rendered by `anim`, served by the console at `/alert.gif?n=<id>` and played with `PlayTFGif`. A new address every time, in case the Pixoo caches.

1. **Action:** the decisive moment at 50–100 ms a frame (10–20 frames a second), only as many frames as the motion needs.
2. **Beat:** the key moment held, such as the puck in the net or the catch made. One frame up to 1 s; a longer hold repeats it.
3. **Card:** label, who did it, the detail and the score, as a 2–4 picture cycle repeated to fill 4 s (D1). The label flashes, and sparkles or a lamp move.

**Hand-back:**

- **Why it's needed:** the GIF would loop forever, so we end it.
- **How:** its length is known exactly (timing is kept), so as the last card frame ends, the engine sends the slide as a normal still, which the tests showed always takes over.
- **Retired:** `TEXT_HOLD`, `DEVICE_SPEED`, frame thinning and uploads for alerts.

**Budget:**

- **Size:** keep each alert under about 120 frames and 25 KB, so it starts in about 0.4 s or less.
- **Length:** most alerts run 6–9 s in total (action and beat 2–4 s, card 4 s).

**Fallbacks:**

- **The command fails:** push the card's first picture as a still, so you always see who scored.
- **The Mac's address can't be worked out:** fall back the same way and log it.

**Console:** the live view plays the same frames by their durations, so it matches the board.

### D7: the HOT flash (Matt's call)

Entering GIF mode from normal stills shows the Pixoo's own red heart for about 50 ms, once per alert.

| Option | What you'd see | Work |
|---|---|---|
| (a) **Accept it** | a quick red blink as each alert starts | none |
| (b) **Stay in GIF mode always** | no flash ever (except at start-up) | bigger: every slide is sent as a GIF too |
| (c) **Partly** | a blink on the first alert only; alerts back to back (and the slide right after) go GIF to GIF | small |

- **(a) and (c)** keep slides as stills: 3–4 updates a second for scrolling.
- **(b)** sends a still slide as a one-frame GIF, and scrolling text, lists and the clock's seconds as short looping GIFs. That would make scrolling smoother than today. It needs its own plan and device check (slides change every ~30 s; the clock and live scores need regular refreshes).

**Decided 2026-11-02: (c) now.** (b) gets an overnight test first (`docs/todo.md`, 5a). If it holds up, it becomes its own project.

## 3. Phase 1: framework, colours, review page, one alert

**`pixel/anim.py`:**

- **One recipe per alert kind:** `recipe(alert) → list of (draw step, duration ms)`, covering the action, the beat and the card cycle.
- **Shared card template:** `card(alert, variant)`. Rows 0–15 are the label band in the team colour, flashing. Rows 17–29 are the player, at 2× if it fits. Rows 31–37 are the detail. Rows 40–59 are the score, with the scorer's score flashing once and an animated accent.
- **Fantasy:** your player gets a small teal **MINE** tag (D5).
- **Turning it into a GIF:** `render_gif(steps, base)` draws over the dimmed slide underneath, with the exact palette from the tests (pixel-perfect). Holds over 1 s are split into repeated frames.

**`pixel/engine.py`:**

- **Playing it:** `Output.play_gif(gif, duration)` stores the GIF for the console route, sends `PlayTFGif` and returns the time the card ends.
- **Ending it:** the engine pushes the slide then (`play_alert` keeps the overlay until that time).
- **Retired:** `Output.play`'s uploads and thinning.

**`pixel/web.py`:** the `/alert.gif` route, with the same exact-palette GIF maker that `devtest` uses (moved into one place).

**Group 2 colour rule**, in the shared `colors()`:

- The team that made the play keeps its main colour; the other team switches to its alternate when the two look alike.
- Navy isn't brightened toward violet.
- An all-teams colour sheet for each league goes on the review page (2c).

**`check.py`:**

- every recipe renders for every sample
- every alert stays within about 120 frames and 25 KB
- no frame is longer than 1 s after splitting
- card text fits within 60 px

**First alert, Receiving TD:**

1. **Action** (about 1.6 s at 50–80 ms):
   - the ball comes in from the top left
   - the receiver at the goal line with the cornerback a step behind
   - the catch
   - the cornerback tipping over (the new fall)
   - a step into the end zone
2. **Beat:** 0.8 s on the catch in the end zone.
3. **Card** (4 s): TOUCHDOWN, J.JEFFERSON, 41 YD PASS, MIN 21–17 GB, sparkles.

**Review:**

- **Review page (an Artifact):** every alert as its real GIF at true speed, with length and size, plus the colour sheets. It's updated as each family is ported, so you can review on your phone.
- **On the Pixoo:** the console's test-alert button plays the new version.
- **Filmed check:** one slow-motion clip per family confirms the start, the hand-back and that nothing replays.

**Exit:** you sign off on the Receiving TD, the card template, the colours and the timing.

## 4. Phases 2–4: every alert, one family at a time

Each family goes storyboard (beats and timing) → contact sheet → review page → Pixoo, filmed once → your OK → next family.

"Card only" alerts are a short entrance (the card sliding in) and then the card. They're signals, not plays (D2).

### Phase 2: football

| Alert | Action and beat | Card |
|---|---|---|
| Receiving TD | catch at the goal line, the cornerback dives at his heels and lands face first (forward, Matt 2026-11-02); beat on the catch | TOUCHDOWN / sparkles |
| Rushing TD | runner lowers his shoulder into a squared-up defender (impact burst, a shake); the defender is launched up and back, spinning, and **leaves the screen past the top-right corner without landing** (Matt, 2026-11-02: he liked the shove, but shouldn't be seen on the ground); the runner carries on alone across the line | TOUCHDOWN or 2-PT GOOD |
| Kick or punt return TD | returner cuts past the kicker, open field, end zone | TOUCHDOWN |
| Pick six | cornerback jumps the route, catches it, turns the other way (the right end zone) | PICK SIX |
| Field goal or extra point good | the ball, **standing up and down** as a kicked ball does from behind (not lying sideways like a pass; Matt 2026-11-02), splits the uprights; the uprights flash | GOOD! |
| Field goal no good | same kick and upright ball, the miss shaped by the reason (wide left or right, short, upright, crossbar) | NO GOOD + reason |
| Blocked kick | the same kick as every field goal (no tell) until a normal-sized defender dives in from off the left edge, gets a hand on it below the bar, the ball pops down and away, he drops out of view. **Built 2026-11-02** in today's format; it moves to the GIF recipe with the rest of the kicks | BLOCKED! |
| Safety | carrier wrapped up in his own end zone | SAFETY |
| Turnover (INT or fumble) | ball picked off or popped loose. On a fumble the defender dives for it (an arc, chest first onto the ball), then pops up with it held high (built 2026-11-02) | INTERCEPTION or FUMBLE |
| 2-pt conversion | card only: ESPN doesn't say if it was a run or a pass. **Built 2026-11-02**: the card drops in, then flashes | 2-PT GOOD / CONVERSION |
| Big play, red zone | card only | BIG PLAY / RED ZONE |

### Phase 3: hockey and soccer

| Alert | Action and beat | Card |
|---|---|---|
| Goal (also PP, SH, OT) | wrist shot past the goalie, the net bulges; beat on the beaten goalie | GOAL / lamp turning |
| Empty-net goal | puck slides into the empty net | EMPTY NET |
| Penalty shot or shootout | **group 4 art**: skates in, deke, shot, goal or glove save | GOAL or SAVED + round tally |
| Penalty | card only (player in the box, door shut) | PENALTY + time |
| Soccer goal or PK scored | strike, keeper beaten, the net ripples | GOAL |
| PK saved or missed | keeper dives and saves, or the ball goes over or wide | SAVED or MISSED |
| Own goal | deflection off a defender into his own net | OWN GOAL |
| Yellow, red, second yellow | card only (referee raising the card) | YELLOW, RED or 2ND YELLOW |

### Phase 4: baseball, basketball, general

| Alert | Action and beat | Card |
|---|---|---|
| Home run | swing, contact, the ball arcs out | HOME RUN / fireworks |
| Walk-off | contact, then the mob at home plate | WALK-OFF |
| Run scored | slide into home under the tag, SAFE | RUN SCORES |
| Basketball win | swish | the WIN card |
| Win (any sport) | card only, confetti | WIN |
| Milestone, big run, close game late, fantasy lead change | card only | as today's text |

**Severe weather stays a still banner.** It's already card-like and may need to stay up for a long time.

## 5. Decisions

| # | Decision | Status |
|---|---|---|
| D1 | The card stays up 4 s, then back to the slide | approved |
| D2 | The card-only list above | approved |
| D3 | Action at 50–100 ms a frame (10–20 frames a second), the card cycle at about 250 ms | approved (revised 2026-11-02) |
| D4 | No frame cap per clip; about 120 frames and 25 KB per alert (start ≤0.4 s) | approved (revised 2026-11-02) |
| D5 | Teal MINE tag for your fantasy players | approved |
| D6 | Your opponent's fantasy players' plays stay dropped | approved |
| D7 | The HOT flash | **(c)**, decided 2026-11-02. (b) is being tested overnight first |

## 6. Done means

- Every alert kind has a recipe within the budget, enforced by `check.py`.
- On the Pixoo: no loading screen, a start within about 0.4 s and no replay. That's checked on film once per family.
- Team colours are right in every pairing on the colour sheets.
- You've signed off on each family on the review page and on the Pixoo.
- The old code is removed (`seg`/`beat` timelines, uploads for alerts, `DEVICE_SPEED`, `TEXT_HOLD`), and the changelog (then `docs/spec-changes.md`, now `docs/changelog.md`) has an entry per phase.

## 7. Order of work

1. Decisions are all made (D7 is (c)). Optionally, run the (b) overnight test (5a) in parallel.
2. Phase 1: the framework, the card template, the colour rule, the review page and Receiving TD. Then your sign-off.
3. Phase 2, football, in two batches: touchdowns, then kicks and turnovers.
4. Phase 3, hockey and soccer. The group 4 shootout art gets its own plan and sign-off first.
5. Phase 4, baseball, basketball and the rest. Then remove the old code.
