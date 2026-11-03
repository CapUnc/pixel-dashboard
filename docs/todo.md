# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

## Waiting on Matt

3. **Review the alerts:** https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY
   - **Back for a look (changed 2026-11-03):** every kick (spin, labels, crossbar), every hockey goal (your new goalie), the three cards (the referee's legs), and the basketball win, milestone and big run (the ball drops through).
4. **OK the shootout art plan** (8 below) before it's drawn.
5. **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).

## Next

11. **Option (b): every picture as a GIF** (planned 2026-11-03 after the clean overnight test; waiting for "do 11").
    - **What you get:**
      - no HOT flash ever, because the Pixoo never leaves GIF mode
      - scrolling names, lists and tickers that move smoothly inside one GIF, at a steady speed
      - one way of sending everything
    - **11a. A slide becomes a GIF of its own motion.**
      - **Still slides:** a one-frame GIF.
      - **Slides that move** (scrolling names, the clock's colon, the Tonight list, live clocks): a short looping GIF of that motion, rendered by the slide code at fixed times, instead of 4 pushes a second.
      - **When a new GIF goes out:** only when the slide or its data changes, roughly every 5–30 s, not on every frame.
    - **11b. Output:** `Output.show` sends the slide's GIF via `gif.play` (as the test did) and keeps track of what's playing. Alerts are already GIFs. The old still path stays as the fallback if a GIF fails to start.
    - **11c. Live data:** a live score or clock change renders a fresh GIF, which the overnight test showed takes about 0.06 s.
    - **11d. Check:** an evening filmed, to see no flash and smooth scrolling, plus a night logged (sent against fetched). Then the old "push 4 a second" path is removed.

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
