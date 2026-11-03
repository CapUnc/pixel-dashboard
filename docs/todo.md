# To do

Each group can be picked up on its own ("do 2b", "do 6"). Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

- **Done:** 1 (board freezes), 3 (basketball lineup warnings), and 6, 7 and 8 (fantasy fixes).
- **In progress:** 5, the alert redesign. Both rounds of device tests are done, and the plan is being revised around GIFs played from the Mac.
- **Builds on 5:** 2 (colours) and 4 (shootout art).

## 1. The board freezes while the console keeps going (done 2026-11-02)

**Cause:** the service had been started from a shell and borrowed that app's local-network permission. When the permission went away, every push failed with `No route to host`. The Pixoo itself was fine.

**Now:**

- **Background service:** it runs as the launchd agent `local.pixel-dashboard` (`deploy/pixel.plist`). It starts at login, restarts if it stops, and keeps the Mac awake.
- **Self-restart:** after 2 minutes down it restarts itself if a fresh process can reach the Pixoo, and after 10 minutes it restarts anyway.
- **Picture ids:** once a minute it lines its picture id up with the Pixoo's.
- **Logging:** each alert logs its upload and hand-back.
- **Console:** shows "Pixoo not responding" with a Restart button.

**Still open:**

- **1g.** The NAS Docker image (`docs/nas-setup.md`). Linux doesn't have the macOS permission problem.

## 2. Alerts: wrong-looking colours and the full replay

The Chargers receiving TD came from the LAR–LAC game (Nov 1, 3:05 PM).

- **Both teams are blue:** LAC is `0080c6` and LAR is `003594`.
- **The look-alike rule:** when two colours look alike, the rule swaps the team listed second to its alternate colour, gold.
- **The result on the LEDs:** brightened Rams navy, (0, 72, 200), shows as blue-violet next to gold, which reads as Vikings purple and gold. Depending on which side the Chargers were, the receiver may even have been the gold one.

The animation code itself already uses team colours; the problem is which colour each team gets.

- **2a. Reproduce.**
  - Fetch that game's summary from ESPN and run its plays through `alerts.detect`, as `FantasyGames` does.
  - Check the alert's `team` is LAC and `other` is LAR.
  - Render the frames into a strip.
- **2b. Fix the colour picking.**
  - The team that made the play always keeps its main colour; only the other team switches to its alternate.
  - Pick whichever alternate contrasts most.
  - Treat dark blues as blue, not purple: don't brighten navy toward violet.
- **2c. Check every matchup.** Make a sheet of all 32 NFL teams' colours, plus the look-alike pairs as they'd appear on the LEDs, so other bad pairs show up. Repeat for the other leagues.
- **2d. The full replay: explained by the device tests** (`docs/device-notes.md`), and fixed by the new design (group 5).
  - **Speed:** the Pixoo plays an uploaded animation at exactly the speed it's given, so the 0.6 factor made alerts 1.7× slower than planned.
  - **Hand-back:** a picture sent while an uploaded animation loops can be swallowed, which leaves the animation looping.
  - **The fix:** GIFs played from the Mac hand back reliably.

## 3. Fantasy basketball lineup warnings (done 2026-11-02)

**The rule:** "OUT" now shows only for a starter ruled out of today's game who has nothing counted yet this week (Sleeper's `players_points` for him is 0). Locked starters and IR or bench players never warn. `check.py` covers it with three players.

## 4. Shootout art (the reference image)

It will work. The image is about 64 × 32 LED pixels, the skater about 21 tall and the goalie about 18. That's the same scale as the current players, and it fits the bottom half of the screen with room above for SHOOTOUT and the round tally.

- **4a. Build it** as a hand-drawn `art()` letter map, like the other players:
  - **Skater:** the team's colours, its alternate for the pants.
  - **Goalie:** the other team's colours.
  - **Keep from the image:** the mask, the gray boards, the yellow kickplate, the red net and the blue ice chips.
- **4b. Add a dark outline** where a dark colour meets the black background (the navy pants), or they'll vanish on the LEDs.
- **4c. Thin out the net mesh** to every other dot if it looks busy at 1:1.
- **4d. Write the scene** (`penalty_shot` for hockey and shootout rounds):
  1. He skates in.
  2. Deke.
  3. Shot: goal (lamp) or save (glove up).
  4. The round tally at the top (✓ ✗ per shooter).

## 5. The alert redesign

**Plan:** [alert-design-plan.md](alert-design-plan.md). Measured device behaviour: [device-notes.md](device-notes.md).

**Status:**

- **Device tests:** both rounds are done (filmed Nov 2).
- **The plan is being revised:** each alert becomes one GIF played from the Mac. That means no loading screen, a start in about 0.2 s, its own timing per frame, and a reliable hand-back.
- **Decisions:** all made. D7 (the HOT flash) is option (c) for now.
- **Next:** Phase 1 (the framework, card template, colour rule, review page and Receiving TD).

### 5a. Overnight test of option (b): every picture as a GIF

**The question:** can the Pixoo be left in GIF mode all the time? Every picture would go out as a GIF it fetches from the Mac, instead of being sent to it directly. That would remove the HOT flash for good, and allow smoother scrolling later. Today's tests only covered about a dozen GIFs. This would be thousands, all night.

**How:**

- **A test switch,** "GIF mode test", in Console → Settings → Device tests.
  - **While it's on:** `Output.show` sends every changed picture as a one-frame GIF the Pixoo fetches (`PlayTFGif`, a fresh address each time), at the same rate as today (up to 4 a second while text scrolls). That's harsher than (b) would really be, since (b) would put a slide's motion inside one GIF. If this holds, (b) is safe.
  - **Alerts during the test:** still play as now.
- **Overnight**, quiet hours (1–8 AM) would normally stop all pictures. During the test, the rotation keeps being rendered and sent with the screen off. Whether the Pixoo processes pictures with its screen off is checked in the first few minutes.
  - **If it doesn't process them:** run instead with the screen on at the lowest brightness (Matt's call), or during the day.
- **Measured:**
  - **Pixoo side:** the console logs every time the Pixoo fetches a GIF.
  - **Our side:** the service logs every command.
  - **Matching the two gives:**
    - how long each picture takes to be fetched
    - any **missed** picture (no fetch within 3 s)
    - errors and timeouts
    - the longest gap
    - whether the Pixoo ever stops answering
  - **Health check:** once a minute, a quick status request to the Pixoo.
- **Safety:** after 5 misses or errors in 10 minutes, the switch turns itself off and the display goes back to normal pictures, logged. It also turns itself off at 9 AM.
- **Results:** a morning report in `docs/device-notes.md` with counts, timing percentiles, misses, errors and the longest gap.
  - **Matt's part:** a glance at the board at 8 AM to check it woke up and matches the console.
  - **Optional:** 30 s of slow-motion film in the evening to check that no frame ever shows the HOT heart.
- **Decides:**
  - **Clean:** (b) is safe to build as its own project.
  - **Misses or stalls:** keep (c).

## 6. Fantasy football: a decided matchup leaves the live view (done 2026-11-02)

**The rule:** a matchup is over when neither side has a starter left to play, held over 2 polls either way (`fantasy.settled_over`).

- **Once over:** it leaves the live share, and the WON or LOST result screen joins the rotation, even while other NFL games are on. No more lead-change alerts.
- **While anyone has players left:** the live view shows at most 99%.
- **Checked live** on Monday night: Packers Suck and Empire were over on the second poll and showed WON.

## 7. Fantasy basketball "Tonight" list scrolls up (done 2026-11-02)

**How it scrolls** (`list_slide(..., up=True)`): it starts on the bottom of the list, scrolls up after 1 s and rests on the leaders from halfway through the slide's time. Other lists still scroll down.

## 8. Fantasy basketball "Tonight" points show finished games (done 2026-11-02)

**The rule:** points stay white while a player's game is on. Once it's final they're green if he beat tonight's projection and red if he fell short (the sign of `big_beat`, so it matches HOT and LOCK?).
