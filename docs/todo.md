# To do

Each group can be picked up on its own ("do 1", "do 3b").

- **Done:** 1 (board freezes) and 3 (basketball lineup warnings).
- **In progress:** 5, the alert redesign. Phase 0 device tests are underway, and 2 and 4 build on it.
- **Next:** 6 and 7, two small fantasy fixes added 2026-11-02 beside group 3. They don't depend on the animation work, so either can go any time.

## 1. The board freezes while the console keeps going

**Done 2026-11-02** (1b–1f). The service now runs as a launchd agent, `local.pixel-dashboard`. 1a found the
cause: started under launchd before Python had Local Network access, every push failed with the same
`No route to host`, and the old service had borrowed the permission of the app that started it. 1g (NAS) is
still open.

**What the logs show.** The board isn't freezing on its own. The display service loses its connection to the Pixoo and never gets it back:

- **Last night:** from 21:02 on Nov 1, every push failed with `[Errno 65] No route to host`, every 30 s. Today at 15:59 it was still failing.
- **The Pixoo itself was fine:** a fresh `curl` from another process reached it right away (`GetHttpGifId` answered).
- **Not sleep:** the Mac didn't sleep at 21:02 (`pmset` log).
- **Same pattern earlier:**
  - Oct 28, 08:00 and 15–16
  - Oct 31, 11–15 and 18–19
  - Nov 1, from 21:00 onward
  - Animation uploads also failed at those times ("connection reset by peer" on Oct 31).

This looks like a known macOS problem: a long-running process loses access to the local network (its route to the LAN gets stuck, possibly through Local Network privacy) and only gets it back by restarting. That is why "reset" fixes it.

There's a second way the board can look frozen even while the Pixoo answers: if its picture id gets ahead of ours, it ignores every new picture.

- **1a. Confirm the cause.**
  - Next time it happens, check whether the Pixoo answers a separate process while the service gets Errno 65 (a one-line probe).
  - Check whether the Mac's Wi-Fi reconnected at that moment (`log show --predicate 'subsystem == "com.apple.wifi"'` around the time of the first failure).
- **1b. Self-heal.** After about 2 minutes of `No route to host` or `connection refused`, the service checks the Pixoo from a fresh subprocess.
  - **Fresh subprocess reaches it:** the service restarts itself (`os.execv`). This is the restart you do by hand today, done automatically.
  - **Fresh subprocess can't reach it either:** the Pixoo is really off, so the service just keeps retrying.
- **1c. Run it as a launchd agent** (`~/Library/LaunchAgents`, KeepAlive) instead of a shell `nohup`.
  - It starts at login and restarts if it crashes.
  - The self-heal restart in 1b becomes a clean exit that launchd turns into a restart.
  - Add `caffeinate -i` so the Mac doesn't idle-sleep while it runs.
- **1d. Picture-id drift.**
  - Once a minute, read the Pixoo's id with `Draw/GetHttpGifId` and match our counter to it.
  - After any failed animation upload, run `Draw/ResetHttpGifId`, so the next still is never older than what the Pixoo holds.
- **1e. Console honesty.** When the Pixoo is unreachable, show a red banner ("Pixoo not responding since 9:02 PM") and a Restart button, so the console never quietly shows something the board isn't.
- **1f. Logging.** For each alert, log one line: frames, upload time, hand-back time and the Pixoo's id. The next loop or freeze then leaves evidence.
- **1g. Longer term:** the NAS Docker image. Linux doesn't have the macOS local-network problem.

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
- **2d. The full replay** (the alert played once more before handing back).
  - **Measure:** time the Pixoo's playback at the speed now used. With 30 frames, a long alert is 300 ms a frame, sent as `PicSpeed` 500. The 0.6 factor was measured at 1000 and may not hold at 500. Upload a numbered test animation and film or time it.
  - **Then fix:** either correct the timing per speed, or make the timing not matter (see 5).

## 3. Fantasy basketball lineup warnings

**Done 2026-11-02.** Starters only; counted means Sleeper's `players_points` for him this week is non-zero. On the day it was built: CURRY OUT, and the IR players (Butler, Edwards, Sharpe) left out.

The "OUT" lines come from `hoops_warnings` (`pixel/slides.py`). It lists every rostered player with a game today, starters, bench and IR alike.

- **Sharpe** (IR) showed because he had a game that day.
- **Butler** (also IR, also out) didn't, because his team didn't play that day. Rows only exist for players with a game.

Under Lock-In, being out only costs points when a starter has no game counted yet this week:

- **Locked player:** his points are fixed.
- **Unlocked player who already played:** his last game counts.

- **3a. Starters only.** Never warn about bench, IR or taxi players.
- **3b. Only when it costs points.** Warn about a starter ruled out only if he has played no game yet this lock-in week. This covers your locked player automatically, since locked means he played.
  - First confirm the rule in Sleeper's Lock-In help, and use the week's games the feed already has (the `left` and `dates` maths in `fetch_hoops`).
- **3c. Test it.** Add a test with three players: a locked starter who is out, an IR player who is out, and a starter who is out with no game played. Only the third should warn.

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

## 5. How alerts should work, starting fresh (decide before 2d)

**Planned in detail:** [alert-design-plan.md](alert-design-plan.md) (waiting for Matt's OK and decisions D1–D6).

What the Pixoo does well is play a short animation smoothly once it has it. What it does badly:

- It shows its loading screen while frames upload (about 0.14 s a frame).
- It loops whatever it last received.
- Its timing is approximate, so handing back exactly on time is fragile.

So the design should keep uploads small and make a loop harmless.

| Approach | Loading | Smooth | Looping risk | Feel |
|---|---|---|---|---|
| Today: one long animation (≤30 frames) | ~4 s | choppy on long plays | needs exact timing | most story |
| **Short action + looping card** (recommended) | ~2 s | smooth (12–16 frames at a steady pace) | none: the end loops on purpose | punchy |
| Stills only (2–3 pictures) | none | n/a | none | static |
| Streamed stills (no upload) | none | ~4 fps | none | choppy |

**Recommended: short action clip, then a card that loops on purpose.**

- **5a. A short action clip.** 12–16 frames per sport kind, at one steady speed, covering only the key moment: the catch, the puck crossing the line, the swish. Story beats like the approach and the run-up get cut.
- **5b. A looping card.** It's a separate upload of 4–6 frames, built to loop seamlessly:
  - flashing TOUCHDOWN
  - the player's name
  - the score
  - fireworks or the goal lamp cycling

  Because it's meant to loop, a late hand-back looks right instead of like a replay. It stays up for a fixed number of seconds.
- **5c. One fallback.** If either upload fails, push the card as a still. You always see who scored.
- **5d. Order of work:** football TD, then hockey goal, then the rest. Each gets a contact-sheet review before it goes on the device.
