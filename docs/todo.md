# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

## Waiting on Matt

- **Review the alerts:** https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY
   - **Back for a look (changed 2026-11-03):** every kick (spin, labels, crossbar), every hockey goal (your new goalie), the three cards (the referee's legs), the basketball win, milestone and big run (your shooter, the ball drops through), and both wins (lighter confetti).
- **The slam dunk:** on the review page (your dunker and rim). Say what it's for once you've seen it: the 10-assist alley-oop in 15, another milestone, or nothing.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).

## Next

15. **Rebound, assist and double-double milestones** (planned 2026-11-03; waiting for sign-off, then "do 15").
    - **Today:** 10 rebounds, 10 assists, double-doubles and triple-doubles already fire (Wolves players, once each a game). But they all play the jump shot, then count up to the number.
      - **A bug:** the double-double and triple-double show a big yellow "0", because their label has no number in it.
    - **New art from Matt (prompts in chat, 2026-11-03):** a rebounder (5 frames) and a passer (5 frames), in the dunker's style and size. He saves them to `assets/candidates/rebound/manual/` and `assets/candidates/assist/manual/`.
    - **10 REB, the rebound:**
      - A shot clangs off the front of your rim (the dunk's close-up), and the ball pops up.
      - The rebounder rises in, grabs it overhead with both hands, and comes down chinning it, elbows out.
      - Then the count-up to 10 REB and the card.
    - **10 AST, the alley-oop:**
      - The passer, on the left, lobs it up toward the rim and points.
      - The dunker catches it in the air and throws it down (the slam dunk from its cock-back on).
      - Then the count-up to 10 AST.
    - **Double-double and triple-double, the stat line:**
      - The jump shot drops.
      - Then DOUBLE-DOUBLE (or TRIPLE-DOUBLE) in yellow, with his stats ticking in one under another: 24 PTS, 12 REB (and 10 AST), then his name.
      - The alert carries his stat line from the box score.
    - **Review:** a contact sheet of each, then the review page, before any goes live.

