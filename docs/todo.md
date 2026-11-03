# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

## Waiting on Matt

- **Review the alerts:** https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY (all approved except the three in 16).
- **The new basketball milestones, round 2 (to do 17):** on the review page: the bigger ball, rim D, the alley-oop caught in the cock-back hand, and the rolling-ball DOUBLE-DOUBLE / TRIPLE-DOUBLE with no jump shot. The slam dunk has rim D and the bigger ball too. None of it is live until the service restarts.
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
