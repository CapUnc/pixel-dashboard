# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

Mock-ups for the 2026-11-09 batch are in `exports/plan-2026-11-09/`.

## Waiting on Matt

- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **Watch a break in a live game:** at the end of a period or quarter, the summary should show once for 30 seconds, then the normal rotation until play resumes.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).
- **Review group 1 on the review page:** Turnover (new card), Interception (the old Turnover, renamed), 2-point try fails, Fantasy odds flip, and every field goal and extra point (the new end zone). The failed 2-point card shows the trying team's score in yellow, like a scorer; say if that should change.
- **Review on the review page:** Penalty (the new penalty box, 35), Red card (the walk-off, 33), Second yellow (32), and the four shootout kicks (34). A shootout replay can be played from Settings, Test mode: `usa.1 · 2025-10-27-SEA-at-MIN` and `nhl · 2025-11-01-DAL-at-FLA`.
- **Try the new console pieces (to dos 41 to 45):**
  - Teams: follow a team for a week, and watch it drop off by itself after its final.
  - Messages, Calendars: `+ Subscribe` with your Google calendar's "Secret address in iCal format", then switch on This week in Settings to see it.
  - Photos: the + beside Photos in Settings, from your phone (http://Matts-Mac-mini.local:8064).
  - On the NAS move, the photos folder is now mounted writable, so uploads work there too.

- **Review the rest of the football replays on the review page (to do 49):** Fumble and Interception have no verdict yet. Your notes on Rushing TD and Receiving TD are to dos 50 and 51.
- **Review the last two hockey replays on the review page (to do 48):** Hockey goal and Empty-net goal. The other six are approved. Nobody has seen any of them on the board yet.

## Next

Build in this order, top to bottom. The numbers stay as they are, so "do N" still works.

50. **Rushing TD: the running back should be African American** (Matt's review note, 2026-11-14).
    - In `pixel/football.py`, `run_replay` draws the runner with the default skin. Give him the darker skin (`DARK`) in all three places: the small player in the wide shots (`toned()`), the big player in the close-up (`figure(..., skin=DARK)`), and the scorer's close-up at the end (`hero(..., skin=DARK)`).
    - The fumble shares the run's opening, so its runner changes too. The defender stays as he is unless you say otherwise.
    - Small change, no new drawings. Re-render Rushing TD and Fumble on the review page.

51. **Receiving TD: bigger receiver and cornerback in the opening, better shoulder pads in the last close-up** (Matt's review note, 2026-11-14).
    - **Opening:** the quarterback is drawn at about 24 pixels tall and the receiver and cornerback at 17, so they look small beside him. Draw the two of them the same way as the quarterback (`figure()` at size 0.6, with running poses) so all three match. Check they still clear each other as they run off.
    - **"Match the other throwing TD animations to it":** the interception shares this opening, so it follows by itself. The pick six follows once to do 52 is built. A passing touchdown already plays this replay. Say if you meant anything else.
    - **Shoulder pads:** in `hero()` the pads are one flat rounded block. Redraw them as two rounded caps that slope down from the neck, with a collar gap, a highlight on top and a shadow underneath, and the sleeves coming out from under them. This changes all four football close-ups (they share `hero()`).
    - Mock-up of the new pads and the new opening first, for sign-off. Then re-render all four tiles.

52. **Pick six: use the new interception replay, then add the return** (Matt's review note, 2026-11-14).
    - Today the pick six (`td_return` in `pixel/anim.py`) opens with the old pass play.
    - New: play the interception replay (`pass_replay(alert, picked=True)`) up to the cornerback coming down with the ball. Then a wide shot of him running it back the other way, the field sliding by, into the far end zone, the goal line lighting up as he crosses. Then his close-up with confetti. The card says TOUCHDOWN, PICK SIX.
    - Up to the catch it stays the same pictures as the receiving touchdown and the interception, so it hides its ending too.
    - The fumble return touchdown could get the same treatment from the fumble replay. Not asked for; say if you want it.
    - Plan and contact sheets first, then the review page. Add an entry to the animation timeline (`tools/archive.py ... before` first).

53. **Penalty: the dark doorway covers the player as he steps into the box** (Matt's review note, 2026-11-14).
    - In `penalty()` in `pixel/anim.py`, once he is inside the box the boards are drawn over him, and `pb_boards()` paints the dark doorway along with them. So the black sits on top of him while the door is still open.
    - Fix: draw the dark doorway first, as background, then the player, then only the boards either side. He is covered only once the door has shut.
    - This is a bug fix to an alert already on the review page. Re-render the Penalty tile after.

### Later

19. **More clock faces, later** (Matt, 2026-11-03: the disc golf and flip clocks first, built; these wait).
    - **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    - **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    - **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
    - **Each:** a slide in `SLIDES` beside `disc_clock` and `flip_clock`, spaced like them (`SPREAD`). An intro if it moves (`ctx.intro`).
