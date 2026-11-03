# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

## Waiting on Matt

1. **Pay the Gemini balance** (aistudio.google.com/billing). Google refuses every request until it's paid, which blocks:
   - the head-on goalie options (2 below)
   - the news headline pick (the news slide falls back to the newest headline)
   - the "This day in MN history" pick, which fails, so that slide has nothing new
2. **Pick a head-on goalie** once Gemini works.
   - The request is ready: `hk_goalie_front` in `pixel/factory.py`, 6 options at today's size and 6 bigger, chosen on the console's Assets page.
   - Then I wire the pick into the hockey goal in each team's colours, with the new glove drawn to match.
3. **Review the alerts:** https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY
   - **Round 2:** 28 approved, 4 with notes (group 10 below).
   - **Still open:** the hockey goals with the new glove, the kicks, the cards and the basketball close-up.
4. **OK the shootout art plan** (8 below) before it's drawn.
5. **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).

## In progress

6. **Overnight GIF-mode test, second run** (started 2026-11-03 at 01:56, stops itself at 9 AM).
   - **What happened first time:** the first run got 674 of 674 pictures through, then stopped on a Wi-Fi drop that hit normal pictures too. Drops now count as outages, not failures.
   - **In the morning:** write up the result in `docs/device-notes.md`. If it's clean, plan option (b) (every slide as a GIF: no HOT flash, smoother scrolling) as its own group.

## Next

10. **Review notes, round 2** (read 2026-11-03; 28 alerts approved). Waiting for "do 10".
    - **10a. Kicks spin end over end** (field goal good, and all kicks with it):
      - **The ball:** stays upright, but tumbles. It goes from tall to nearly round as an end turns toward us, then tall again, about twice a second. This is the "tumbling" option mocked up on 2026-11-02.
      - **Where:** `kicked_ball()` gets a turn parameter; `kick()` passes its time.
      - **Review:** the blocked kick, short and no-reason kicks come back for re-review with it (they're unapproved, without notes).
    - **10b. "52 YD FIELD GOAL" is cut off.**
      - **Cause:** the result card draws the whole label at the largest size that fits, but "52 YD FIELD GOAL" is wider than the screen even at 1×, so it starts off the left edge.
      - **Fix:** FIELD GOAL (or EXTRA POINT) on one line and 52 YARDS on the next, both fitting.
      - **Check:** every kick label against the 60 px width in `check.py`.
    - **10c. Crossbar:** the ball should go above the bar, land on it, and bounce to the side.
      - **New path:** it rises past the bar's height (looking good), drops onto the bar from above with a yellow burst as the bar flashes, then bounces up and off to one side, past an upright, and falls out of view. NO GOOD, HIT CROSSBAR.
      - **The side:** it alternates by the play's id, so it isn't always the same way.
    - **10d. The ball keeps dropping through the basket** (the milestone note, and the shared close-up for the win and big run).
      - **Cause:** today the drop stops with the ball in the net and holds there, a fix from earlier for it appearing to come back out.
      - **Fix:** it falls through the net, which snaps, and out the bottom of the screen. The beat holds on the empty net, still swaying.
      - **Review:** the basketball win (approved) and big run come back for re-review.
    - **10e. The referee's extra legs** when he raises the card (yellow, and every card).
      - **Cause:** the arm-up referee was built by adding a pair of legs under the existing card-raising sprite, which already reaches his waist with its own short legs. So he shows two sets, and his feet sit 3 px off where the walking sprite's were.
      - **Fix:** one set of legs, his feet on the same line as while walking. Sprite sheet first.
    - **The power-play goal note** (the white square) is from before the glove fix. The goal is back in To review with the new glove.

7. **Alert redesign, phases 2–4** (`docs/alert-design-plan.md`).
   - **Already done:** every alert plays as a GIF from the Mac, and the review fixes are in.
   - **Left:** move each family onto the new recipe, with its own timing and the 4-second card, as the Receiving TD and the 2-pt conversion already are:
     - football kicks and plays
     - hockey and soccer
     - baseball, basketball, and the general alerts (win, milestone, big run, close game, fantasy lead change)
   - **Size:** seven old animations are 32–83 KB and start in 1–2 s instead of 0.2 s. Moving them shrinks them.
   - **Review:** each family goes back on the review page.
8. **Shootout art** (plan ready, needs Matt's OK). Redraw the penalty-shot scene at the scale of Matt's reference image:
   - **The skater:** about 21 px tall, full stride, stick low.
   - **The goalie:** three-quarter view, crouched, white mask, chest in team colour, darker pads.
   - **The rink:** blue ice chips, and the top half kept clear for SHOOTOUT and the round tally (✓ ✗ per shooter).
   - **Sign-off:** a sprite sheet before it goes into the alert. The new stick animation (wind-up, shot, follow-through) carries over.
9. **Tonight list colours by team** (planned, waiting for "do 9").
   - **The change:** when a player's game is final, his points turn green if he's on Matt's team and red if he's on the opponent's, instead of today's beat-or-miss against his projection. Live games stay white.
   - **How:** `_hoops_value` gets whose player it is (the row already knows), and the `check.py` colour test is updated.
