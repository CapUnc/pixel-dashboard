# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

## Waiting on Matt

- **Go live:** every alert on the review page is approved (https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY); the new ones reach the board when the service restarts.
- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).

## Next

18. **Slam dunk alert for Wolves dunks** (Matt's request, 2026-11-03; waiting for "do 18").
    - **What ESPN gives (checked on the Nov 2 game at MIL):**
      - Every dunk is its own play, with a type: "Alley Oop Dunk Shot", "Running Dunk Shot", "Putback Dunk Shot", "Tip Dunk Shot".
      - It's marked as made (`scoringPlay`), with the team and the dunker's player id (the assister second).
      - The Wolves made 3 that night: Gobert twice (one an alley-oop), Beringer once. Missed and blocked dunks are listed too, as not scoring.
    - **Build:**
      - In `detect()` (`pixel/alerts.py`), the basketball branch already reads every new scoring play for big runs. A made play whose type has "Dunk" in it, by our team (the left side, as milestones use), fires the `dunk` alert.
      - The player's name comes from the box score by his id (the short name, as the milestones show it).
      - The label stays SLAM DUNK, so the card after it is unchanged.
      - An alley-oop dunk plays the alley-oop (the passer's lob, then the dunk) instead of the plain dunk. Its card says ALLEY-OOP, with the dunker's name.
      - The sample on the console stays, so it can still be shown by hand.
    - **How often (Matt to pick):** a big night can have 8 or more Wolves dunks, at about 9 s each on the board.
      - Default: every made dunk, but at most one dunk alert every 5 minutes (real time). The rest are skipped, not queued.
      - Other options: every dunk, or only alley-oops.
    - **Check:** a test in `check.py` that feeds the Nov 2 plays through `detect()`. It should give three dunk alerts (Gobert's alley-oop among them), none for the missed, blocked or Milwaukee dunks, and fewer with the 5-minute gap.

