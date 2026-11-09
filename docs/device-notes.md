# Pixoo device notes (Phase 0 of the alert design)

Measured on Matt's Pixoo-64. The tests (`pixel/devtest.py`, now removed: see git history before to do 46) ran from the console;
their raw results are in `data/device_tests.jsonl`.

## How to film a test (Matt)

1. Prop the phone so the whole Pixoo fills the frame. Use slow motion if the phone has it; normal video works too.
2. Start recording, then press **Run** next to the test in the console. Each test opens with a title card (E1, E2...).
3. Keep filming until the test's last part is done. The display goes back to normal when it's finished.
4. AirDrop the video to the Mac and tell Claude where it landed (usually ~/Downloads). Claude reads it frame by frame with ffmpeg.

You can film several tests in one video: start recording, run them one after another, and stop at the end.

Each test frame shows:

- the test and setting at the top (`E1 PS100`)
- the frame number, big
- a bar that grows by one step per frame
- a white corner on frame 0

So the video gives exact speed, where frames are skipped, and where the loading screen sits.

| Test | Film? | What it answers |
|---|---|---|
| E1 Playback speed | yes, ~40 s | real seconds per frame at PicSpeed 100, 150, 200, 300 and 500 |
| E2 When playback starts | yes | does the animation start the moment the upload finishes? |
| E3 Still cutting in | yes | does a picture replace a playing animation straight away? |
| E4 Loading screen | yes | when the loading screen appears and goes during a 30-frame upload |
| E5 GIF from a web address | yes | can the Pixoo play a GIF the Mac serves, without loading, with per-frame timing? |
| E6 Upload time | no | upload time against frame count |
| E7 Stills per second | yes | are 4 or 6 pictures a second all shown, evenly? |

## Results

### E6 Upload time (2026-11-02, three runs, all frames in one request)

| Frames | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| 8 | 2.90 s | 3.22 s | 3.84 s |
| 16 | 3.39 s | 3.88 s | 2.58 s |
| 24 | 5.31 s | 5.92 s | 11.72 s |
| 32 | 9.55 s | 4.23 s | 9.21 s |

What it shows:

- **Fixed overhead:** even 8 frames take about 3 s, so every upload has roughly 2.5 s of overhead whatever its size.
- **Unstable past 16:** 24 or 32 frames sometimes take twice as long. The Oct 29 figure (30 frames in 4.3 s) was a good run.
- **Implications for the plan:**
  - The loading screen for a 16-frame clip is about 2.6–3.9 s, not 2.2.
  - Going below 16 frames saves little, because the overhead dominates.
  - Going above 16 frames risks long, unpredictable waits.
  - So D4 (16 frames) holds, and card-only alerts matter more: they skip all of this.
- **Check with E4:** does the loading screen cover the whole upload, overhead included?

### Filmed run, 2026-11-02 16:34 (IMG_9606, 120 fps slow motion, 140.8 s, handheld)

Each video frame is 8.3 ms. Pixoo frame changes were found by differencing every video frame, and the key windows checked by eye on 10–20 fps contact sheets.

**E1 Playback speed: it plays at exactly the PicSpeed it's given.** The 0.6 factor in the code is wrong.

| PicSpeed | Measured ms a frame (median of 26–59 frame changes) |
|---|---|
| 100 | 100 |
| 150 | 158 |
| 200 | 200 |
| 300 | 300 |
| 500 | 500 |

So alerts have been asking for 1/0.6 ≈ 1.7× longer frames than meant, playing slower than designed and running past the hand-back.

**E2 / E4 Loading screen: only at the end of an upload, about 0.3–0.5 s.**

- **During the upload:** the previous picture stays up. A playing animation even carries on at first, then freezes on its current frame.
- **E4** (30 frames, 6.5 s request): the title showed until 97.5 s, then the hourglass until 98.0 s, then frame 0.
- **E1 PS100:** the hourglass for about 0.35 s. **E2** and **E3:** about 0.3 s.

**E3 / still cutting in: not reliable.**

- **Cuts in cleanly:** pushed during a clip's first loop (E3), the still replaced it at once, at frame 3.
- **Doesn't take:** pushed just as an animation wrapped from its last frame back to 0, or once it had looped a few times (the E1 → PS150 title at 8.5 s, the E2 title at 64.1 s, the E5 title at 107.1 s), it flashed for one frame and the animation kept playing.
  - **At 8.5 s:** the still only appeared after another full loop (9.95 s).
  - **At 64.1 s:** it never appeared, because the next upload began first.
- A garbled frame (coloured horizontal lines) appeared once at 8.70 s, right after such a flash.
- **This is the replay bug.** The hand-back picture at the end of an alert can be swallowed while the GIF loops on.

**E5 GIF from a web address (`Device/PlayTFGif`, FileType 2, served by the console): works, and it's better in every way.**

- **Fast:** the request takes 0.18 s, and the GIF is playing 0.5 s after the command.
- **No loading screen at all.**
- **Per-frame timing works:** frames 0–4 at 100 ms, frame 5 held exactly 1.0 s, then 6–9 at 100 ms; the loop is 1.9 s, as authored.
- **It replaced a looping uploaded animation at once**, where stills had failed.
- **Dithering:** the GIF's colour table showed slight dithering on the solid bar (Pillow's palette). Using an exact palette should fix it.
- **Back to stills:** after `Draw/ResetHttpGifId`, the next still (the E7 title) showed normally.

**E6** is above (upload time). Uploads are no longer needed if E5's approach is used.

**E7 Stills per second: about 3–4 a second at best, unevenly.**

- **4 a second:** changes came 1.0, 0.9, 0.55, 0.25, 0.25, 0.3, 0.3 s apart. The first pushes were slow (logged 0.69–0.95 s each), the later ones about 0.25–0.3 s.
- **6 a second:** couldn't keep up (logged pushes up to 1.34 s).
- **So** streaming a card as stills would stutter.

## What this changes in the plan

The two-part design (an uploaded clip, then a card streamed as stills) rested on uploads and stills. E5 beats both, so each alert should become **one GIF served from the Mac and played with PlayTFGif**.

- **No loading screen**, and it starts in about 0.5 s.
- **Holds cost nothing.** Every frame has its own duration, so beats and the card can be part of the GIF.
- **Smooth:** real 10–20 frames a second wherever we want it, nothing cut out.
- **Clean start:** it replaces whatever is showing at once.

To check before relying on it (a second filmed batch):

- **E8, hand-back:** after a URL GIF, does a still (with or without `ResetHttpGifId`) replace it at once, every time? What does the GIF's own loop count do: does a GIF marked "play once" stop on its last frame?
- **E9, limits:** the largest GIF it plays (60, 120 and 240 frames; file size), the time to start, and whether a large one shows a loading screen.
- **E10, timing:** frame durations of 40 and 60 ms (is 20 frames a second possible?), and whether long holds (3–4 s) are kept.
- **E11, back to normal:** after a URL GIF, do normal stills and uploaded animations behave as before (ids, flashes)?

### Filmed batch 2, 2026-11-02 20:55 (IMG_9607, 120 fps, 93.8 s): GIFs from a web address

Recording started just after A1, so A1 is in the log only (accepted, still pushed in 0.45 s).

**E8 Hand-back after a URL GIF: reliable.**

| Part | What happened |
|---|---|
| A2, a plain still at 0.95 s | Taken at once as frame 9 was wrapping to 0 (4.05 s), and it stayed |
| A3, a plain still after 3.5 s of loops | Taken at once (12.32 s), and it stayed |
| B, ResetHttpGifId then a still | Taken at once |
| C, a GIF written to play once (no loop block) | **Looped anyway.** The Pixoo ignores the GIF's loop count |
| D, a one-frame URL GIF as the hand-back | Switched instantly, mid-loop at frame 4, **with no flash** |
| D, then a normal still with no reset | Taken at once |

- **The difference from uploads:** after an uploaded animation a still sometimes only flashed (batch 1, E3). After a URL GIF, every still took, at every timing tried.

**The HOT flash.**

- **What it is:** every time a URL GIF starts while normal pictures are showing, the Pixoo shows its own red "HOT" heart on blue for 25–75 ms (one to four screen updates) before frame 0. It happened on all 10 such starts.
- **No flash from GIF to GIF:** going from one URL GIF straight to another (D to D2) had none.
- **No flash from GIF to still:** going from a URL GIF back to a still had none either.
- **So** it only comes from switching *into* URL-GIF playing from normal pictures.

**E9 Size: 60, 120 and 240 frames all play fully, at the timing given, with no loading screen.**

- **Start delay** (from the command to frame 0; the previous picture stays up meanwhile):

  | GIF | Delay |
  |---|---|
  | 10 frames, 2 KB | about 0.1–0.2 s |
  | 120 frames, 22 KB | about 0.4 s |
  | 240 frames, 45 KB | about 1.1 s |

- **Frames of 50 ms:** shown alternately 42 and 58 ms apart (the panel's update ticks), averaging exactly 50 ms. 20 frames a second works.

**E10 Frame timing.**

- **Fast frames:** 40 ms and 60 ms frames are kept on average. Frames 0–19 took 1.0 s, as written.
- **Long holds:** a 3000 ms frame was shown for **about 1 s** (992 and 983 ms, both loops), so the Pixoo caps a frame at about 1 s. Longer holds need the frame repeated, which is cheap.

**E11 Back to normal after a URL GIF:** stills after a reset, then an uploaded 8-frame animation (its brief loading screen), then a still that replaced it in its first loop. All as before.

## Conclusions for the alert design

1. **Alerts become one GIF served by the Mac** (`Device/PlayTFGif`, FileType 2).
   - **Start:** within about 0.2 s for a typical alert (40–100 frames is 10–25 KB), with no loading screen.
   - **Timing:** frames of 40 ms to 1 s, longer holds by repeating a frame.
   - **Size:** up to 240 frames checked. Nothing gets cut out to fit.
2. **Hand-back:** the Pixoo loops every GIF, so we end it ourselves.
   - Each GIF's length is known exactly, because timing is kept.
   - A plain still sent as the final card frame ends takes over reliably.
   - The engine's hold on the last frame (`TEXT_HOLD`) becomes part of the GIF.
3. **The HOT flash: a decision for Matt.**
   - **(a) Accept it:** about a 50 ms red blink as each alert starts.
   - **(b) Avoid it:** play the slides as URL GIFs too, so the Pixoo never leaves GIF mode. Bonus: scrolling text and lists move smoothly inside the GIF instead of 3–4 pushes a second.
   - **(c) Partly avoid it:** keep normal stills, but don't fall back to stills between back-to-back alerts.
4. **Uploads (`SendHttpGif` animations) are retired for alerts.** That also retires `DEVICE_SPEED`, the frame-thinning step and the loading screen. The 0.6 factor was wrong anyway: it plays at exactly the speed given.

### Overnight GIF-mode test (5a), first run, 2026-11-02 21:21

**It stopped itself after 32 minutes,** so it never ran overnight. It was stopped by a Wi-Fi drop, not by GIF mode.

- **Before the drop:** 674 of 674 pictures fetched, at up to 4 a second while text scrolled. Typically 0.10 s, 90th percentile 0.16 s, 99th 0.22 s, worst 0.53 s. No skips, no misses, no errors.
- **The drop, at 21:53:26:** the Pixoo stopped accepting connections. Three commands in a row timed out after 5 s, and the two pictures in flight were never fetched. That made 5 "misses or errors in 10 minutes", which tripped the safety switch.
- **Not GIF-specific:** the normal display hit the same outage at 21:53:49 ("pixoo push failed") and was back at 21:54:20, after 31 s. Similar drops show up on Oct 28 and Oct 31 with normal pictures.
- **So far, GIF mode itself has never missed a picture.** The test now counts a drop like this as an outage, not a failure (`devtest.GifTest`), and needs a full night to answer the question.
- **Also found:** the Pixoo reports the next picture id (one past the last picture). The once-a-minute id check had treated that as drift and "lined up" every minute. It's fixed; one ahead now counts as in step.

### Overnight GIF-mode test (5a), second run, 2026-11-03 01:56–09:00

**Clean.** It ran the whole night and stopped at 9 AM as planned.

- **Pictures:** 3,216 sent as one-frame GIFs (every changed picture, at up to 4 a second while text scrolled, screen off in quiet hours). 3,215 were fetched.
- **Speed:** typically 0.064 s from command to fetch, 90th percentile 0.14 s, 99th 0.23 s, worst 0.71 s.
- **Reliability:** no errors, no Wi-Fi outages, no skips. All 423 health checks answered.
- **The one miss** (02:39:56): the Pixoo took 1.6 s to accept the command, then never fetched that picture. The next one, 4 s later, was fine. On the board that's the previous picture staying up 4 s longer, not a blank or a flash.
- **Longest gap between fetches:** 31.8 s, a still slide doing nothing, which is normal.

**Conclusion:** the Pixoo can stay in GIF mode for good. Option (b) (every picture as a GIF, so no HOT flash ever and smoother motion) is safe to build. Planned as `docs/todo.md` group 11.


## A GIF left looping as the picture (2026-11-03, filmed by Matt)

The book clock's candle was tried as an 8-frame GIF left looping in place of the still: only a 4×6 patch changed between frames, 120–260 ms each. On the board the whole screen jumped between a brighter and a darker picture every few frames (one video frame catches it halfway down the panel, so it's the Pixoo, not the camera). Only one copy of the service was running and the GIF went out once. The candle was dropped. Don't leave a small-change GIF looping as a slide's picture again without filming it first.

## Colours wrong after the first frame (2026-11-03, filmed by Matt)

The penalty shot alert played in washed-out, wrong colours on the board (a dark crowd came out pale lavender, the red card light blue), while the console preview looked right. Pillow gives every frame after the first its own palette (a local colour table), reordered to the colours that frame uses. The Pixoo ignores those and reads every frame with the first frame's palette, so only the first frame (the dimmed slide) came out right. `gif.make` now writes one global palette and none per frame; `check.py` asserts it.
