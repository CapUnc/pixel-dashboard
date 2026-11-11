# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

Mock-ups for the 2026-11-09 batch are in `exports/plan-2026-11-09/`.

## Waiting on Matt

- **Watch the new clocks on the board:** the disc golf clock (the disc flies into the basket when it comes up) the flip clock (the cards flip when it comes up and each minute) and the book clock (the page turns when it comes up and each minute) are in the rotation. Say if the motion looks right, or film it.
- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **Watch a break in a live game:** at the end of a period or quarter, the summary should show once for 30 seconds, then the normal rotation until play resumes.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).
- **Review group 1 on the review page:** Turnover (new card), Interception (the old Turnover, renamed), 2-point try fails, Fantasy odds flip, and every field goal and extra point (the new end zone). The failed 2-point card shows the trying team's score in yellow, like a scorer; say if that should change.
- **Review on the review page:** Penalty (the new penalty box, 35), Red card (the walk-off, 33), Second yellow (32), and the four shootout kicks (34). A shootout replay can be played from Settings, Test mode: `usa.1 · 2025-10-27-SEA-at-MIN` and `nhl · 2025-11-01-DAL-at-FLA`.
- **Review the basketball replays on the review page (to do 47):** Slam dunk, 10 rebounds, 10 assists (the passer's pointing shot now held 1.6 s) and Alley-oop. Still open from the mock-ups: nobody has seen them on the board yet; all three use a full white flash, which may be harsh in a dark room; and rebounds and assists still end on the old count-up, not the card. Contact sheets and a sheet of other teams' colours are in `exports/basketball-47/`.
- **Review the win screens on the review page (to do 39):** five tiles, one per sport. On the page each is a 6-second loop; on the board it stays up for a minute.
- **Try the new console pieces (to dos 41 to 45):**
  - Teams: follow a team for a week, and watch it drop off by itself after its final.
  - Messages, Calendars: `+ Subscribe` with your Google calendar's "Secret address in iCal format", then switch on This week in Settings to see it.
  - Photos: the + beside Photos in Settings, from your phone (http://Matts-Mac-mini.local:8064).
  - On the NAS move, the photos folder is now mounted writable, so uploads work there too.

## Next

Build in this order, top to bottom. The numbers stay as they are, so "do N" still works.

### Later

19. **More clock faces, later** (Matt, 2026-11-03: the disc golf and flip clocks first, built; these wait).
    - **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    - **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    - **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
    - **Each:** a slide in `SLIDES` beside `disc_clock` and `flip_clock`, spaced like them (`SPREAD`). An intro if it moves (`ctx.intro`).
