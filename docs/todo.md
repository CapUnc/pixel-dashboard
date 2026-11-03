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
   - **Never reviewed:** 25 alerts.
   - **Changed by the 2026-11-03 fixes:** everything you left notes on, now back in To review.
4. **OK the shootout art plan** (8 below) before it's drawn.
5. **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).

## In progress

6. **Overnight GIF-mode test, second run** (started 2026-11-03 at 01:56, stops itself at 9 AM).
   - **What happened first time:** the first run got 674 of 674 pictures through, then stopped on a Wi-Fi drop that hit normal pictures too. Drops now count as outages, not failures.
   - **In the morning:** write up the result in `docs/device-notes.md`. If it's clean, plan option (b) (every slide as a GIF: no HOT flash, smoother scrolling) as its own group.

## Next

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
