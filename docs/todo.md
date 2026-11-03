# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

## Waiting on Matt

- **Clock faces (to do 19):** the round 2 mock-ups are in `exports/` (`clock-mockups-2.png`, plus `clock-disc.gif` and `clock-flip.gif` for the motion). Say:
  - whether the new Golf A and Disc A work;
  - which Shire face: A, the hobbit hole in the hill, or B, the round door close up with the time on it;
  - which plain face goes with Cool 4 (the flip clock): Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `clock-mockups.png`.
- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).

## Next

19. **More clock faces** (Matt's request, 2026-11-03; mock-ups first, then "do 19").
    - **The faces:** Cool 4 (the flip clock, picked), Golf A (the fairway), Disc A (the bigger basket), a Shire face, and one more plain face. Matt's picks are under Waiting on Matt.
    - **In the rotation:**
      - Each face is its own slide in `SLIDES` (`pixel/slides.py`), so the shuffle shows the time more often, a different look each time.
      - All clock faces are spaced through the pass, as messages already are (`SPREAD` in `pixel/engine.py`), so two clocks never come up back to back.
      - Today's clock stays as one of them.
    - **The motion:** slides are stills today, so this adds an intro.
      - A slide can have intro frames that the board plays once as a GIF when it comes up, the way alerts play (`Display.play`), then the still for the rest of its 30 s.
      - Disc A: the disc flies in on an arc, hits the chains (they swing), drops into the basket and settles. 24 frames at 60 ms, about 1.4 s, as in `clock-disc.gif`.
      - The flip clock:
        - When it comes up, the cards flip from the minute before to now.
        - If the minute changes while it's showing, that card flips again.
        - 8 frames, about 0.5 s each time, as in `clock-flip.gif`.
      - The others are stills.
      - The intro frames have to fetch and start quickly. Alerts take about 0.2 s to start, so that's the target, measured on the real Pixoo before it ships.
    - **Review:** contact sheets, then the faces on the review page, then watched on the board.

