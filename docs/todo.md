# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

Mock-ups for the 2026-11-09 batch are in `exports/plan-2026-11-09/`.

## Waiting on Matt

- **Watch the new clocks on the board:** the disc golf clock (the disc flies into the basket when it comes up) the flip clock (the cards flip when it comes up and each minute) and the book clock (the page turns when it comes up and each minute) are in the rotation. Say if the motion looks right, or film it.
- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **Watch a break in a live game:** at the end of a period or quarter, the summary should show once for 30 seconds, then the normal rotation until play resumes.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).
- **Review group 1 on the review page:** Turnover (new card), Interception (the old Turnover, renamed), 2-point try fails, Fantasy odds flip, and every field goal and extra point (the new end zone). The failed 2-point card shows the trying team's score in yellow, like a scorer; say if that should change.
- **The penalty box, round 2 (to do 35):** look at `exports/plan-2026-11-09/penalty-box-round2.png` and say what to change in the wide shot. It's the only thing left to build in this batch.
- **Review on the review page:** Red card (the walk-off, 33), Second yellow (32), and the four shootout kicks (34). A shootout replay can be played from Settings, Test mode: `usa.1 · 2025-10-27-SEA-at-MIN` and `nhl · 2025-11-01-DAL-at-FLA`.
- **Pushing to GitHub:** the repo has no remote yet. Make an empty private repository and send its address, and everything gets pushed.
- **Review the win screens on the review page (to do 39):** five tiles, one per sport. On the page each is a 6-second loop; on the board it stays up for a minute.
- **Try the new console pieces (to dos 41 to 45):**
  - Teams: follow a team for a week, and watch it drop off by itself after its final.
  - Messages, Calendars: `+ Subscribe` with your Google calendar's "Secret address in iCal format", then switch on This week in Settings to see it.
  - Photos: `Add photos` from your phone.
  - On the NAS move, the photos folder is now mounted writable, so uploads work there too.

## Next

Build in this order, top to bottom. The numbers stay as they are, so "do N" still works.

### Last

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
    - **Round 2 mock-up, ready for Matt (2026-11-09):** `exports/plan-2026-11-09/penalty-box-round2.png` (code `exports/mockup-code/pbox2.py`). Panels: today, the empty rink, him skating in through the open door, him in the box with the door shut. The crowd fills the whole width above the boards, glass with thin posts all along, the box a darker opening behind its own glass with the door in the boards, light grey boards with a blue stripe on top and the yellow along the bottom, two made-up ads (QUIX with a leaf, ZOOP with a check mark).
    - **Next step:** Matt's notes on round 2. Then the close-up's drawings done properly, a contact sheet of the whole thing, and the review page.
    - New `art()` drawings: the front-facing sitting skater and the same with his head down (done properly, not the round 1 stand-ins), and the made-up ads.

### Later

19. **More clock faces, later** (Matt, 2026-11-03: the disc golf and flip clocks first, built; these wait).
    - **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    - **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    - **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
    - **Each:** a slide in `SLIDES` beside `disc_clock` and `flip_clock`, spaced like them (`SPREAD`). An intro if it moves (`ctx.intro`).
