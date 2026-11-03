# To do

Each group can be picked up on its own ("do 2b", "do 6"). Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

- **Done:** 1 (board freezes) and 3 (basketball lineup warnings).
- **In progress:** 5, the alert redesign. Both rounds of device tests are done, and the plan is being revised around GIFs played from the Mac.
- **Builds on 5:** 2 (colours) and 4 (shootout art).
- **Any time:** 6, 7 and 8, small fantasy fixes that don't depend on the animation work.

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

## 6. Fantasy football: a decided matchup leaves the live view

**What Matt wants:** once a matchup is decided (shown as 100% to win), it's over. Drop the live view and show the result screen in the normal rotation, even while other NFL games are still on.

**Today** (`fantasy_matchup` in `pixel/slides.py`), the live copy stays in the live share while any NFL game is on, decided or not. The result screen only appears once every game has ended.

- **Why it's like that:** a Nov 1 change (`8feedeb`). `_decided()` rounds the win chance, so a big lead at 99.6% counted as "decided" while players were still to play, and Empire dropped out of the live share all Sunday.
- **The real fault was the definition, not the idea.** Checked 2026-11-02 at 4:40 PM: both leagues have zero starters left on either side (Packers Suck 168.1–109.6, Empire 149.5–56.3, win chance exactly 100%). But Monday night's CHI @ SEA is on, so both still show the live view.

**Plan:**

- **6a. Define "decided" by players left, not by rounding.**
  - A matchup is over when neither side has a starter still to play: `me['left'] == 0 and opp['left'] == 0`, where `left` counts starters whose game is pre or in progress.
  - That's exact, so the win chance is then truly 0 or 1. A big lead with players left is not over, however lopsided.
  - This is Matt's case this week: nobody in either matchup plays Monday, so both are over once the last Sunday game ends.
- **6b. Never show 100% unless it's over.** On the live view, cap the displayed chance at 99% (and 1%) while anyone has players left. Then "100%" on screen always means over, matching how Matt reads it.
- **6c. Steady against glitches.**
  - The decision comes from players left, so a win chance wobbling from 100 to 99 can't flip it.
  - To guard against a feed blip (ESPN briefly listing a finished game as live, a Sleeper hiccup), the over/live switch needs the same answer on 2 polls in a row (about 2 minutes at the live poll rate) before it changes, either way.
  - If something genuinely reopens the matchup, such as a stat correction mid-game or a postponed game, it goes back to the live view after those 2 polls.
  - The memory is kept per league and per week in the fantasy feed (like `fantasy_sides` in the engine). It resets each week.
- **6d. What shows where once it's over:**
  - **Live copy (`fantasy{i}_live`):** returns nothing, so the live share goes to games that are still live.
  - **Rotation copy (`fantasy{i}`):** shows `fantasy_result` (WON or LOST, the score, the top scorer) in the normal rotation, even while NFL games are on.
  - **Lead-change alerts:** none for an over matchup.
- **6e. Tests in `check.py`:**
  - a big lead at 99.6% with players left stays live and displays 99%
  - both sides with zero left is over on the second poll (not the first) and shows the result screen while `nfl_live` is True
  - a blip of one poll with players left doesn't flip it back
  - two polls with players left do
- **6f. Check against the live data** the same day: both of Matt's leagues should move to the result screen. Add a `docs/spec-changes.md` row that replaces the Nov 1 rule.

## 7. Fantasy basketball "Tonight" list: start at the bottom, scroll up, rest on the top

**What Matt wants:** the list should start from the bottom, scroll up, and pause at the top, so the eye lands on who's leading, instead of showing the top briefly then scrolling away.

**Today:** `list_slide` (`pixel/slides.py`) pins the header and shows the top of the list for 3 s, then scrolls down one row at a time. Its speed is set so the scroll reaches the bottom by the end of the slide's time, where it holds. The Tonight list (`hoops_matchup`) is sorted most points first, so the leaders get the least time on screen.

**Plan:**

- **7a. An upward option for `list_slide`.**
  - Start showing the bottom of the list for a 1 s pause, then scroll up one row (6 px) at a time.
  - Pace it to reach the top by about halfway through the slide's time (at least one row a second), then hold on the top for the rest.
  - With the default 30 s slides and a list two screens long, that's about 13 s of scrolling and over 15 s resting on the leaders.
  - Rows move by whole rows, as now, so no row is ever cut in half at the top.
- **7b. Use it for Tonight** (`hoops_matchup`, live and pre-game) only. Grocery, This week and standings keep scrolling down.
  - Standings are ranked too, top first, so the same treatment could suit them. That's Matt's call; the default leaves them as they are.
- **7c. Lists that fit on one screen don't move**, as now.
- **7d. Check it.**
  - Render the Tonight slide at elapsed 0, 1, 5, 10, 15 and 25 s as a contact sheet: bottom first, top by halfway, top held.
  - Add a `check.py` test that the scroll is at the bottom at 0 s and at the top from halfway on.
  - Then watch it once in the console live view.

## 8. Fantasy basketball "Tonight" list: mark players whose game is over

**What Matt wants:** points stay white while a player's game is on, then turn green or red once his game is final. Picked 2026-11-02 over a tick, a dimmed row and a live dot. It takes no extra room.

**Today:** each row (`hoops_matchup` in `pixel/slides.py`) is one 6-px line, with the name on the left in teal (Matt) or coral (his opponent) and the points on the right in white, via `_hoops_value`. The row already carries its game's state (`pre`, `in` or `post`), tonight's points and tonight's projection, so no new data is needed.

**Plan:**

- **8a. Colour rule** in `_hoops_value`, for rows with points:
  - **Game on (`in`):** white, as now.
  - **Final (`post`):** **green** if he beat tonight's projection, **red** if he fell short. Use the existing `big_beat()` sign (above or below the projection), so it agrees with HOT and LOCK?.
  - **Final, no projection or exactly on it:** stays white.
  - **Unchanged:** the dim projection before tip-off and the red OUT.
- **8b. Where it shows:** the live Tonight list, and the after-games list. The matchup screen's totals stay as they are.
- **8c. Check it.**
  - Make a contact sheet with sample data mixing live players and finished players above and below projection (the 2026-11-02 mockup: EDWARDS 38 green, GOBERT 24 and GARLAND 12 red, live rows white).
  - Add a `check.py` test for each case: `in` white, `post` above projection green, `post` below red, `post` with no projection white.
- **8d. Fits with group 7** (scroll up, rest on the top). Both touch the Tonight slide, so they're best done together.
