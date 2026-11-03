# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

## Waiting on Matt

- **Review the alerts:** https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY
   - **Back for a look (changed 2026-11-03):** every kick (spin, labels, crossbar), every hockey goal (your new goalie), the three cards (the referee's legs), and the basketball win, milestone and big run (the ball drops through).
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).

## Next

12. **Lighter win animations** (planned 2026-11-03; waiting for "do 12").
    - **The problem:** the two win alerts are the biggest GIFs: the basketball win is 82 KB (about 2 s to start) and the win is 41 KB (about 1 s). Their confetti is placed afresh every frame, so no two frames share anything and the GIF can't compress.
    - **Fix:** the confetti moves on every other frame (half the pictures, the same fall), with about two thirds as many pieces. Both should land under 25 KB and start in about 0.3 s.
    - **Review:** both come back for re-review. Everything else is under 45 KB, starting within about 1 s.

13. **Smoother scrolling inside the GIF** (the part of 11 still open; waiting for "do 13").
    - **Today:** every picture is a GIF, so there's no HOT flash. But scrolling names, lists and the Tonight list still move by the display sending a new picture about 4 times a second.
    - **Fix:**
      - **Text that scrolls** (`marquee`, `draw_scrolls`): render its whole loop ahead as one GIF at 10–20 frames a second and send it once, re-sending only when the slide or its data changes.
      - **Paging lists:** each page becomes one frame of the GIF, at the page's timing.
    - **Check:** filmed in slow motion against today, and a night logged (sent against fetched).

