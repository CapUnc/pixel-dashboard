# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

Mock-ups for the 2026-11-09 batch are in `exports/plan-2026-11-09/`.

## Waiting on Matt

- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **Watch a break in a live game:** at the end of a period or quarter, the summary should show once for 30 seconds, then the normal rotation until play resumes.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).
- **Review group 1 on the review page:** Turnover (new card), Interception (the old Turnover, renamed), 2-point try fails, Fantasy odds flip, and every field goal and extra point (the new end zone). The failed 2-point card shows the trying team's score in yellow, like a scorer; say if that should change.
- **Review on the review page:** Red card (the walk-off, 33), Second yellow (32), and the four shootout kicks (34). A shootout replay can be played from Settings, Test mode: `usa.1 · 2025-10-27-SEA-at-MIN` and `nhl · 2025-11-01-DAL-at-FLA`.
- **Try the new console pieces (to dos 41 to 45):**
  - Teams: follow a team for a week, and watch it drop off by itself after its final.
  - Photos: the + beside Photos in Settings, from your phone (http://Matts-Mac-mini.local:8064).
  - On the NAS move, the photos folder is now mounted writable, so uploads work there too.
- **Check the 2026-11-14 fixes on the board:**
  - Anything you switch on or add in the console (a feature, a calendar, a message, a countdown) should go up on the board straight away.
  - Up next on Home should only list slides that really show.
  - Fantasy standings should start at the bottom and scroll up to first place. They show only on days without NFL games, so nobody has seen it on the board yet.
- **Review the football replays again on the review page (to dos 49 to 52):** Rushing TD, Fumble, Receiving TD, Interception and Pick six all changed from your notes. Things to judge: the new shoulder pads in the last close-up, and the pick six's run back.
- **Review Penalty on the review page (to dos 35 and 53):** the new penalty box, and the doorway no longer covers him as he steps in.
- **Review the last two hockey replays on the review page (to do 48):** Hockey goal and Empty-net goal. The other six are approved. Nobody has seen any of them on the board yet.
- **Look at the Viking eating the cheese (to do 54):** the GIF is `exports/skol/skol.gif`, the contact sheet `exports/skol/sheet.png`. It is built but not on the board until you say so (it needs a restart). Changed from the plan: the wheel drops away at the end and a fresh one comes up, instead of turning to a fresh edge. It stays up for the day after a Vikings win and comes down after a loss.

## Next

Build in this order, top to bottom. The numbers stay as they are, so "do N" still works.

### Later

19. **More clock faces, later** (Matt, 2026-11-03: the disc golf and flip clocks first, built; these wait).
    - **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    - **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    - **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
    - **Each:** a slide in `SLIDES` beside `disc_clock` and `flip_clock`, spaced like them (`SPREAD`). An intro if it moves (`ctx.intro`).
