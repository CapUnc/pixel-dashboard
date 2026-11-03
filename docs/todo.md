# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

## Waiting on Matt

- **Review the alerts:** https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY
   - **Back for a look (changed 2026-11-03):** every kick (spin, labels, crossbar), every hockey goal (your new goalie), the three cards (the referee's legs), the basketball win, milestone and big run (your shooter, the ball drops through), and both wins (lighter confetti).
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).

## Next

14. **Slam dunk** (planned 2026-11-03; art first, then waiting for "do 14").
    - **The look:** zoomed in on the rim, so the player is big (waist up, about 44 LEDs tall) and the rim fills half the screen.
      - **The action (about 3 s):** he rises in from below with the ball, cocks it back behind his head, slams it through, and hangs on the rim as it bends and the net snaps. The ball drops out the bottom.
      - **The card:** DUNK! (or ALLEY-OOP!), his name, then the score.
    - **The art:** Matt makes it in Gemini from the prompt in chat: the player (6 frames) and the rim close-up (3 frames). He saves them to `assets/candidates/dunk/manual/`. I clean them on the drawing's own pixel grid, as with the shooter, and the team colours go in from the placeholders. Contact sheet and the review page before it goes live.
    - **When it fires (Matt picks):** the feed types every dunk. There were 2–9 Wolves dunks a game across the five recorded games.
      - **A. The flashy ones (recommended):** Wolves alley-oops and reverse dunks, about 1–2 a game.
      - **B. Every Wolves dunk:** 2–9 a game, more alerts than any other basketball one.
      - **C. Only in crunch time:** any Wolves dunk in the last 5 minutes of a close game.
    - **Check:** a recorded game's dunks replayed, so they fire as picked and never twice.

15. **Rebound, assist and double-double milestones** (planned 2026-11-03; waiting for sign-off, then "do 15").
    - **Today:** 10 rebounds, 10 assists, double-doubles and triple-doubles already fire (Wolves players, once each a game). But they all play the jump shot, then count up to the number.
      - **A bug:** the double-double and triple-double show a big yellow "0", because their label has no number in it.
    - **10 REB, the rebound (no new art):**
      - A shot clangs off the rim (your hoop), and he rises and snatches it overhead with both hands (your shooter's rise frame).
      - He comes down with it at his chest (the gather frame).
      - Then the count-up to 10 REB and the card.
    - **10 AST, the alley-oop (uses the dunk art from 14):**
      - A teammate lobs it up toward the rim, and he catches it in the air and slams it home.
      - Then the count-up to 10 AST.
      - Until 14's art is in, it falls back to the jump shot.
    - **Double-double and triple-double, the stat line:**
      - The jump shot drops.
      - Then DOUBLE-DOUBLE (or TRIPLE-DOUBLE) in yellow, with his stats ticking in one under another: 24 PTS, 12 REB (and 10 AST), then his name.
      - The alert carries his stat line from the box score.
    - **Review:** a contact sheet of each, then the review page, before any goes live.

