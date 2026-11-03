# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

## Waiting on Matt

- **Review the alerts:** https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY (all approved except the three in 16).
- **The new basketball milestones:** your notes are in 17. The triple-double has no note, but the stat-line change in 17 covers it too.
- **The slam dunk:** your fix note is in 16. Still to say: what it's for: the 10-assist alley-oop in 15, a real-dunk alert (the feed names every dunk and its type), another milestone, or nothing.
- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).

## Next

16. **Review round 4** (Matt's notes on the review page, 2026-11-03; waiting for "do 16").
    - **Field goal hits upright:** today the ball heads dead centre, then jumps sideways onto the post near the end. Fix: it drifts toward the right upright from the kick, so it plainly looks off line, then clangs off the post and drops.
    - **Walk-off:**
      - **The catcher and umpire:** today the catcher turns into a running player without his gear. Fix: the catcher (in his pads, as drawn on the slide) and the ump slide off quickly, with no running animation.
      - **The teammates:** today they all run in from the left. Fix: two come in from each side, the ones from the right facing left, so they meet face to face around the runner.
    - **Slam dunk:** today his head is right of the net through the slam and the ball dropping, then jumps back left under the net when he hangs on the rim (`dunk()` in `pixel/anim.py`: the slam and release put him at x 17, the hang at x 2, and the poses' heads sit differently).
      - Fix: measure the headband's x in each pose (slam 2, release 6, hang 4 and 5) and set the offsets so it stays in one place, just left of the ring, from the slam to the hang. His hand still meets the ring on the slam, and the hang's hands stay on the rim.
      - If both can't hold with these poses, nudge the hang poses' arms rather than move his head.
      - Review: a contact sheet of the slam to the hang, then the review page.

17. **Review round 5: the new milestones** (Matt's notes on the review page, 2026-11-03; waiting for "do 17").
    - **Proportions (the rebound and the alley-oop):**
      - **The problem:** the ball looks tiny next to the rim and the players, and the rim a little big.
      - **What I measured:** the code draws a 13-pixel ball (`basketball(..., 6)`). The balls in Matt's drawings are about 17 pixels across. The ring is 27 pixels wide.
      - **Fix:**
        - The ball goes to 17 pixels (radius 8), the same as the one in his hands, so it doesn't change size when he catches it.
        - Then a sheet of the rim at 100%, 85% and 75% beside the players and the new ball, so Matt picks the rim size.
        - The chosen size applies to the slam dunk too (it's the same rim).
    - **10 AST, the catch:**
      - **The problem:** he catches the lob with both hands above the rim, then the ball snaps behind his head for the cock-back, and that jump looks odd.
      - **Fix:**
        - He rises already in the cock-back pose with that hand empty (the ball taken out of the drawing, as the slam's empty hand already is).
        - The lob comes in from the left into that hand, and the pose swaps to the one holding the ball.
        - So the catch is the start of the cock-back, with no pose change, and the slam follows.
    - **Double-double and triple-double:**
      - **The problem:** the jump shot shouldn't be there.
      - **Fix:**
        - The jump shot goes; the alert is the text graphic alone.
        - A basketball rolls in from the left along the top line, its seams turning, and the yellow DOUBLE-DOUBLE (or TRIPLE-DOUBLE) appears behind it as it passes. It rolls off the right.
        - Then the stat lines tick in as now (24 PTS, 12 REB), then his name.
        - About 5 s, was 10.
    - **Review:** the proportions sheet first (Matt picks the rim size), then contact sheets, then the review page.

