# Pixoo device notes (Phase 0 of the alert design)

Measured on Matt's Pixoo-64. The tests are in `pixel/devtest.py`, run from Console → Settings → Device tests.
Every result is also in `data/device_tests.jsonl`.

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
