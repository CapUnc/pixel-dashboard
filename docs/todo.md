# To do

Only what's still open. Finished work is in `docs/spec-changes.md` and the git history. Every new feature request is researched first and added here as a plan, then built when Matt says "do N".

Mock-ups for the 2026-11-09 batch are in `exports/plan-2026-11-09/`.

## Waiting on Matt

- **Watch the new clocks on the board:** the disc golf clock (the disc flies into the basket when it comes up) the flip clock (the cards flip when it comes up and each minute) and the book clock (the page turns when it comes up and each minute) are in the rotation. Say if the motion looks right, or film it.
- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **Watch a break in a live game:** at the end of a period or quarter, the summary should show once for 30 seconds, then the normal rotation until play resumes.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).
- **The 2026-11-09 batch is decided.** Every item from 20 to 46 can be built as written, in the order under Next, except the penalty box (35), which is held for last and needs another design round.

## Next

Build in this order, top to bottom. The numbers stay as they are, so "do N" still works.

### 1. Clear out first

_Why here:_ Removes code the later steps would otherwise have to work around (and the stray change to `assets/manifest.json`).

46. **Remove the Art and Device tests sections** (Matt, 2026-11-09: still needed?).
    - **Device tests:** not needed. They were the Phase 0 filmed tests and the overnight GIF test. Both are finished, and their results are written up in `docs/device-notes.md`, which stays.
      - Remove `pixel/devtest.py`, its console section, the `/live.gif` and `/devtest.gif` routes, its hooks in `engine.py` and `__main__.py`, and its block in check.py.
    - **Art (the asset factory):** not needed. Nothing on the board came through it; the approved art in `assets/approved` is loaded directly. Its list is 8 abandoned attempts.
      - Remove the Assets tab, its routes and four actions, `assets/manifest.json` and `assets/candidates/`.
    - **The daily scene goes too (Matt, 2026-11-09).** It borrowed the factory's Gemini code and has been off. Remove the slide, its Settings switch (`daily_scene`), `make_scene` and its feed in `extras.py`, then `pixel/factory.py` whole, `assets/style-refs/`, the factory asserts in check.py, and the factory and daily scene mentions in CLAUDE.md. Gemini stays for the news and MN history text.

### 2. Quick fixes (no art, each a small change)

_Why here:_ No order between them; none depends on another.

20. **Team page says PLAYING NOW during a live game** (Matt, 2026-11-09).
    - Today `team_page` (`slides.py:818`) always shows the next game's start time, because a game in progress isn't "completed" in ESPN's schedule. The team info only refreshes every 3 hours, so a finished game can also linger as "next game".
    - Change: when the team's game feed has `state == 'in'`, the next-game line reads `PLAYING NOW` (yellow) in place of `TODAY 7PM`, and the TV line stays. When the feed says the game is over, skip that game and show the one after it.
21. **3-day schedule says NOW for a live game** (Matt, 2026-11-09).
    - Today `event_calendar` (`slides.py:865`) shows the start time (`7P`) and drops the game 3 hours after the start, finished or not.
    - Change: look up the team's game feed. While it's live the time reads `NOW` (yellow). The game stays in today's column until it's over, then it goes. A finished game is dropped right away.
22. **Fantasy basketball TONIGHT list: no totals** (Matt, 2026-11-09).
    - The `TONIGHT` list (`hoops_matchup`, `slides.py:1336`) has Matt's and the opponent's totals on its second line. They mean little, since each side has a different number of players on tonight.
    - Change: drop that line (`totals()`, `slides.py:1347`) and give the space to the list (an 8th row if it fits). The `TONIGHT` row on the head-to-head slide (`hoops_versus`) goes too, for the same reason.
23. **HOT player: games left after tonight** (Matt, 2026-11-09).
    - Today (`fantasy.py:448`) "games left" counts every game from today on and only drops tonight's once it's final. So a player in his last game of the week reads `1 GAME LEFT`.
    - Change: count only the games after today. `2 GAMES LEFT`, `1 GAME LEFT`, or `LAST GAME` when tonight is his last of the week. Add a check.py assert for all three.
    - While in there: tonight's points leave out the league's −2 for a technical or flagrant foul (`hoops_points`, `fantasy.py:363`, only knows points, rebounds, assists, steals, blocks, turnovers, threes and the double/triple-double bonus). Read `tf` and `ff` from ESPN's box score too, so tonight's numbers match Sleeper's.
24. **Stocks: no TODAY slide when the market didn't open today** (Matt, 2026-11-09).
    - Today the TODAY slide shows the last session's numbers on weekends and holidays.
    - Change: Yahoo's `regularMarketTime` (the last trade) is kept with the data. If it isn't today (Central time), the TODAY slide returns `None` and only the 1 MONTH slide shows. That handles weekends and every market holiday with no holiday list. Side effect: on a weekday before 8:30 AM only the month shows too, which seems right.
25. **League leaders: only players who qualify** (Matt, 2026-11-09).
    - Today `top5_flags` (`games.py:717`) takes ESPN's leader lists as they are, with no minimum. Checked live: Anthony Edwards is 3rd in 3-pointers a game (4.5) after 4 of Minnesota's games. The same lists have a 100% free-throw shooter and a 74.9 efficiency rating.
    - **Change (Matt, 2026-11-09: use an official source, not our own sums):** take the leaders from the leagues themselves, which already leave out players who don't qualify.
      - **NBA and WNBA:** NBA.com's own leader list (`stats.nba.com/stats/leagueLeaders`, `LeagueID` 00 or 10), the one NBA.com's leaders page uses. Checked live: it ranks only the 299 qualified players, and Edwards (4 games) isn't on it. One call per stat (points, rebounds, assists, steals, blocks, threes made), and our team's players in the top 5 get their line, as now.
      - **The percentages (FG%, FT%, 3P%), Matt: qualify them too.** NBA.com refused its percentage lists when tried today. So they're ranked from the same official list of qualified players, keeping only those with the NBA's minimum makes for the games so far (FG 300, 3P 82, FT 125 over 82 games). It's one filter, not a separate calculation. If NBA.com starts serving those lists, use them directly instead.
      - Efficiency rating (PER) and the double-double count go: the NBA doesn't rank them.
      - **NHL:** the NHL's own API (`api-web.nhle.com/v1/skater-stats-leaders/current` and `goalie-stats-leaders/current`). Checked live: the goalie lists already apply the league's minimum games.
      - **NFL:** stays on ESPN. Its leaders are season totals, so qualifying doesn't come into it.
      - NBA.com sometimes refuses requests. If it does, the team page shows no leader lines that time rather than ESPN's unqualified ones.
    - check.py: a saved copy of each list, and our team's flags taken from it.
26. **Weekly schedule slide: a switch, off for now** (Matt, 2026-11-09).
    - The "This week" slide (`agenda`, `slides.py:1800`) has no switch today; it hides only when it has nothing to show.
    - Change: a new `agenda` setting (off) on the console's Features list beside Photos and Stocks, read with `_on(ctx, 'agenda')`.

### 3. Names and the end card (every sport)

_Why here:_ Every alert after this ends on the new card, so it comes before any new alert. 28 before 29 (the card uses `fit_name`), 30 after both (it cleans names at the source and moves soccer cards onto the new card).

28. **Long names fit, everywhere** (Matt, 2026-11-09: a long MNUFC scorer's name was mostly cut off).
    - Today the card centres the name and only shrinks it to the small font. A name too wide even for that, like `N.TRIANTIS` big or `S.GILGEOUS-ALEXANDER` small, runs off both edges. Animations that write the name (the yellow card's name strip, for one) do the same.
    - Change: one shared helper, `fit_name(name, width)`, tries in order:
      1. the full name big (`J.DAVIS`, `K.KAPRIZOV` if it fits);
      2. the last name big (`TRIANTIS`, `KAPRIZOV`);
      3. the full name small (`T.CHANCALAY`);
      4. the last name small;
      5. a hyphenated last name on two lines (`GILGEOUS-` / `ALEXANDER`);
      6. the last name cut to fit, as a last resort.
    - It never scrolls. Every place that draws a player's name in an alert uses it (the card, the yellow and red card strips, any name in an animation). check.py: every sample with the three longest real names fits inside the border.
    - Mock-up: `exports/plan-2026-11-09/card-options.png`, bottom row (`TRIANTIS`, `GILGEOUS-` / `ALEXANDER`, `T.CHANCALAY`).
29. **A new end card: bigger name and score, no sparkles** (Matt, 2026-11-09: lots of empty space in the middle, the moving colours don't look like much).
    - Today (`alert_card`, `anim.py:2262`): the label band, the name, the detail line, then both teams' names and scores small in the bottom corners, with the middle empty. The "moving colours" are five yellow sparkle dashes that blink.
    - **Picked (Matt, 2026-11-09): B, team tiles.** Mock-up `exports/plan-2026-11-09/card-options.png`, bottom row (top row is today, middle row was A).
      - The band (14 px, was 16) stays and still flashes. The name uses to do 28's rule. The name and the detail line are centred between the band and the tiles.
      - Two tiles side by side, each a dark tint of its team's colour with a bright top edge: the team's short name, then its score in the big 15 px digits. The scorer's number is yellow. No sparkles.
      - The gap rule: at least one empty row between any text and a tile's or band's edge. In the tiles: the edge at y 37, the name at y 39, the score at y 45 to 59, and two rows of tile under it. Three-digit scores (112) keep at least 1 px to the tile's sides.
    - Applies to every alert that ends on the card (all sports).
30. **Cards for both teams: already so, plus three soccer fixes found on the way** (Matt, 2026-11-09).
    - **Confirmed:** yellow and red cards (and goals) fire for both teams in any game we follow. Checked by replaying the real games: LAFC's and San Jose's cards all played. Nothing to change there.
    - **Fix 1, names:** soccer and hockey names come through in full (`NECTARIOS TRIANTIS`), football's as `S.BARKLEY`. Detection turns every name into the initial and last name (`N.TRIANTIS`), with accents taken off (`TOMÁS` drew as `TOM S`, since the small font has no accented letters). Then to do 28 fits it.
    - **Fix 2, own goals:** ESPN's own-goal text has no "(Team)" after the name, so the real own goal on Nov 7 played with no name. Read the name from the play's player list instead.
    - **Fix 3, the cards end like everything else:** yellow and red cards still use the old ending (their last frame held 2 s, no score). They move to the new end card after their action, like goals.

### 4. Alerts on the new card

_Why here:_ 27 and 38 are cards themselves (like the 2-point card, `alert_card`), so building them after 29 means one review, not two. The rest are small and independent.

27. **Interception labelled right, and a plain card for other turnovers** (Matt, 2026-11-09).
    - The console sample called "Turnover" is the interception animation. It's renamed "Interception" (the "Fumble" sample stays).
    - Today any turnover that isn't an interception plays the fumble animation, including a turnover on downs or a muffed punt.
    - Change: the fumble animation plays only when ESPN says fumble. Anything else gets a text card that drops in, like the 2-point card: `TURNOVER` with `ON DOWNS`, `MUFFED PUNT`, or nothing, plus the score. A new "Turnover" sample for it.
38. **Failed 2-point try** (Matt, 2026-11-09).
    - Today a failed try plays nothing. The recordings have real ones ("...ATTEMPT FAILS", Detroit and the Giants).
    - Change: a new kind, `two_point_fail`, found the same way as the good one (`point_after`, `alerts.py:58`): `TWO-POINT` with `FAILS`, `FAILED` or `NO GOOD`.
      - Like the good one, it's a card that drops in: `NO GOOD` band in the trying team's colour, the team, `2-PT TRY FAILS`, and the score.
      - A new console sample, and a check.py test replaying the Detroit game.
36. **Hockey overtime goal: the same as a regular goal, and small hockey fixes** (Matt, 2026-11-09).
    - It already is the same animation: an overtime goal is a normal goal with an `OVERTIME` tag that no longer shows anywhere. The "Overtime goal" sample goes from the console, and the win alert follows as now.
    - **Found while checking:**
      - A misconduct penalty (`MISCONDUCT 5`) played a penalty alert, though the code means to skip misconducts. Skip it.
      - A penalty ESPN never renamed from its placeholder ("Penalty Shot Infraction", Boldy's in overtime on Nov 7) never alerted at all. If the placeholder still stands after 2 minutes, play it as a plain `PENALTY`.

37. **Field goals: an end zone in front of the posts** (Matt, 2026-11-09).
    - Today the field-goal view (`uprights()`, `anim.py:529`) is grass right up to the posts.
    - Change, mock-up `exports/plan-2026-11-09/fg-endzone.png` (top row today; middle row a plain end zone; bottom row with the team name in it):
      - The end zone runs from the horizon (y 36) to a white goal line at y 46, in the home team's colour, which is how real stadiums paint it. Grass with yard lines runs from there down.
      - The posts stand at the back of the end zone, as they do in a real stadium.
    - Used by every field goal and extra point, and the blocked kick.
    - **Picked (Matt, 2026-11-09): with the team name.** The home team's name (`VIKINGS`) across the end zone in a light tint of its colour, as in the bottom row, partly behind the post's base. Every NFL name fits in the small font (the longest, `COMMANDERS` and `BUCCANEERS`, are 40 px); college teams use their short name.
40. **Fantasy: better wording than "lead change"** (Matt, 2026-11-09: it's the win chance crossing 50%, not a real lead change).
    - Today: the tug-of-war bar, then a band reading `AHEAD!` or `BEHIND`, then `LEAD CHANGE`, the league name, and `51% TO WIN`. It fires when Matt's win chance crosses 51% or 49%.
    - **Picked (Matt, 2026-11-09):** the band reads `FAVORED!` (teal) or `UNDERDOG` (coral), then `ODDS FLIPPED`, the league name, and `51% TO WIN`. The tug-of-war bar before it stays. "LEAD CHANGE" goes everywhere it appears.
    - The console sample becomes "Fantasy odds flip".

### 5. The win screen (every sport)

_Why here:_ Before the shootouts, which need it for a shootout win.

39. **One win screen for every sport, up for a minute** (Matt, 2026-11-09: like football's).
    - Today every sport's win is football's screen: confetti, the team logo bobbing, `WIN!` and the score, about 5 s. Basketball plays a jump shot through the net first (9.35 s).
    - Change:
      - Basketball drops the shot and uses the same screen.
      - The screen stays up for 60 s: the confetti and the bobbing logo loop (the GIF loops on its own, so this is one short GIF held for a minute), then back to the rotation.
      - The engine sends it with a 60 s hand-back. An alert from another game in that minute plays straight away and ends the win screen early.
      - A soccer shootout win counts (to do 34).
    - Console samples: one "Win" per sport (football, hockey, soccer, baseball, basketball), since the logo and colours differ.

### 6. Soccer animations and recap

_Why here:_ Each needs a contact sheet and Matt's sign-off. 33 first: its walk-off also ends the second yellow (32). 31 before 34, which adds a page to the recap.

33. **Red card: the player walks off** (Matt, 2026-11-09).
    - Today the player stands still the whole time, facing us.
    - Plan, added after the card turns red (about 2 s more, so about 8 s plus the end card):
      1. He turns side-on to face left (a new side pose, 2 frames to turn).
      2. He walks off the left edge, head down, in a 2-pose walk, 24 frames at 75 ms. The ref holds the card up until he's gone.
      3. A short beat on the empty pitch, then the end card (to do 30).
    - Also played at the end of the second yellow (to do 32).
    - New `art()` sprites: a side-on standing pose and two walking poses, in the same style as the standing player. Contact sheet first.
32. **Second yellow: redraw the referee** (Matt, 2026-11-09: three arms, one bare).
    - Why: for the second yellow, the code draws an extra raised arm (a plain grey line, no sleeve) holding the red card, but the ref's hanging left arm is never taken away (`card()`, `anim.py:1431`).
    - Plan (the beats, about 7 s, the same length as today):
      1. The ref walks in, as now.
      2. Right arm up with the yellow card (the existing raise pose), held about 1 s.
      3. Arm down; the left hand goes to his back pocket (a new pose: left arm bent back, right arm hanging).
      4. Left arm up with the red card: a new mirror of the raise pose, sleeve and all, with the right arm hanging. Never two arms up at once.
      5. Then the new end card (to do 30): `SECOND YELLOW` band, the name, `SENT OFF`, the score.
    - Two new `art()` poses (pocket, raise left). Contact sheet to Matt first, then the review page.
31. **Soccer recap, like basketball's** (Matt, 2026-11-09).
    - Today soccer uses the same final screen as basketball (`summary_card`, `slides.py:932`), but ESPN's soccer leaders are `TOTAL SHOTS`, `ACCURATE PASSES` and `DEFENSIVE INTERVENTIONS`. Those names don't fit beside `FINAL`, so they scroll.
    - Change, mock-up `exports/plan-2026-11-09/soccer-recap.png` (top row today, bottom row new, from the real SJ game):
      - The same layout as basketball and football: the two logos, the big score under them, `FINAL` on the left with a short stat name on the right, then two rows. (The first mock-up showed "MIN" and "SJ" as text with the score floating: the mock-up code asked for the wrong league's logos. On the board the logos are there, as in the football final, `exports/plan-2026-11-09/football-final-now.png`.)
      - **GOALS** first: every goal in order, scorer's last name in his team's colour and the minute on the right (`CHANCALAY 57`, `TRIANTIS 90+4`). An own goal reads `GUNN OG`, in the colour of the team it counted for. Two goals a page; more goals get more pages. No goals: this page is skipped.
      - Then **SHOTS** (each team's top shooter) and **SAVES** (each keeper). Accurate passes and defensive interventions are dropped.
      - Source: the scoreboard's `details` list, which has every goal with its minute, scorer and team. It's already in every recording.
    - The pages share the slide's 30 seconds, like basketball's. A 5-goal game is 3 goal pages plus 2: 6 seconds each.
    - A penalty shootout adds its result under the score (`MIN WIN 3-2 ON PENS`), see to do 34.

### 7. Penalty shootouts

_Why here:_ Needs the new card (29), the win screen (39) and the soccer recap (31).

34. **Penalty shootouts, soccer and hockey** (Matt, 2026-11-09).
    - **Today nothing handles them.** Checked with real past games (MNUFC beat Seattle on penalties on 2025-10-28; Florida beat Dallas in an NHL shootout on 2025-11-01):
      - Hockey: each shootout goal would play as a full overtime goal, and misses and saves play nothing.
      - Soccer: each kick might play as a normal penalty alert, and a shootout win plays no win alert at all, because the score is still level.
    - **Where the data is:** soccer, the summary's `shootout` list (each kicker, in order, scored or not). Hockey, the period 5 plays (`shootingPlay`, with `scoringPlay` true on a goal). The recorder must keep soccer's `shootout` list (`recorder.trim_summary`).
    - **Alerts:** two new kinds, `so_goal` and `so_miss`, for both teams' kicks or shots.
      - They reuse the penalty-kick (soccer) and penalty-shot (hockey) animations, cut short: the shot and the result, about 3 s.
      - Then a short card: the shooter, `SCORES` or `SAVED`/`MISSED`, and the shootout dots below (the tally, not the game score).
      - A shot that comes in while one is playing waits its turn, as now. Shots are about 45 s apart, well inside the 180 s limit.
    - **The shootout slide** (mock-up `exports/plan-2026-11-09/shootout.png`):
      - Each team's shots as dots: green for a goal, a red X for a miss, an empty ring for one still to come (5 in soccer, 3 in the NHL). The running count is on the right, and the bottom line says who's next.
      - In sudden death it shows the last 5 rounds.
      - At the end, the bottom line reads `MIN WINS 5-4`.
      - It takes the game's live turns while the shootout is on.
    - **After:**
      - The win alert fires for a shootout win (to do 39).
      - The final screen says `FINAL PENS` (soccer) or `FINAL SO` (hockey), with the shootout score under the game score.
      - The recap adds a page with the dots.
    - **Testing:** no recording has a shootout. Build a replay from those two real games' final data, revealing one shot at a time, and test it in check.py.

### 8. Console

_Why here:_ Independent of the alert work, so these can go ahead while steps 6 and 7 wait on sign-off. 43 comes after the sample changes in 27, 36, 39 and 40; 45 after the This week switch (26).

41. **Follow more teams, for the season or just this week** (Matt, 2026-11-09).
    - Today the followed teams are a fixed list in the code (`TEAMS`, `games.py:35`). The Packers are already there beside the Vikings, so two teams in one league works; there's just no way to add one from the console.
    - **The console** (Teams tab): under each league's teams, a `+ Follow a team` button opens that league's team list (from ESPN). Tap a team, then choose:
      - **Whole season:** stays until you remove it.
      - **This week only (Matt, 2026-11-09): just their next game.** It's followed for that one game, then its final screen stays up as long as a Minnesota team's does (`FINAL_HOURS`, 4 hours today, the same setting for both), then it unfollows itself. So if your teams' final time ever changes, these follow it.
      - Each added team shows with a `SEASON` or `THIS WEEK` badge, the Live/Digest/Off control like the Minnesota teams, and a remove button.
      - **Alerts (Matt, 2026-11-09): only when the added team is set to Live.** Live: alerts, live slides and the final. Digest: the live score now and then, and the final. Off: nothing. A "this week" team starts as Live. (`Engine.take_alerts` checks the tier for added teams. The Minnesota teams keep their alerts at every tier, as now.)
    - **Storage:** a new `follows` list in the settings, each with the league, ESPN id, short name, and an end time (none for the season), changed by its own actions (`follow_add`, `follow_remove`), like `set_tier`.
    - **Running it:** an added team gets everything a listed team does (game feed, team info, team page, the 3-day schedule, live slides, the final). Feeds and slides are set up at start-up, so a follow change saves and then restarts the service (about 5 s, the board shows the last picture meanwhile). Expiry is checked once a minute (the game's end time plus `FINAL_HOURS`) and restarts the same way.
    - **Fixes this needs:** `game_feeds` maps each league to only one Minnesota team (`games.py:639`). If the Vikings reached the Super Bowl, the Super Bowl feed would pick the same game and show it twice. It becomes a set of every followed team in the league.
    - The console look (from the chat mock-up, 2026-11-09): each league's card lists its teams, one row each with the Live / Digest / Off control. Added teams carry a `THIS WEEK` badge and an × to remove. Under them, `+ Follow a team` opens a search box over that league's teams; pick one, then `Whole season` or `This week only`.
42. **The current mix, under the live view** (Matt, 2026-11-09).
    - A box under the live view on Home, updated with the rest of the page (every 2 s):
      - **One line saying what's going on:** "Normal rotation: every slide 30 s, a photo every 3 to 6 slides." Or: "2 live games: they share 50% of the slots, the rotation gets the rest." Or: "Wild at the break: its summary showed once; it gives its share back until play resumes."
      - **A bar split into the shares:** each live game (and live fantasy) as its own coloured piece, then the rotation, with its percentage.
      - **Up next:** the next 6 slides in order, live turns included, so you can see the spacing.
      - **Pinned and test-mode overrides** show here too.
    - **Behind it:** `Engine.state()` gains a `mix` block, read under the engine lock. The scheduler starts remembering which live games had a slide on their last turn (it doesn't keep that today) and works out the next 6 picks without using them up.
    - The look (from the chat mock-up, 2026-11-09): a card titled "Current mix" with the one-line summary, the split bar, a small table of each share, then "Up next" as a row of small tags coloured to match the bar.
43. **Alert samples grouped by sport** (Matt, 2026-11-09).
    - The console's alert list is one long list today. It becomes collapsible groups: Football, Hockey, Soccer, Baseball, Basketball, Fantasy. Each opens to its Play buttons.
    - `state()` sends each sample's sport with its name (every sample already has one). "Close game late" goes under Football; "Fantasy odds flip" (to do 40) under Fantasy. The per-sport "Win" samples (to do 39) go in their sports.
44. **Add photos from the console** (Matt, 2026-11-09).
    - Today the Photos page only edits crops; there's no upload.
    - Change:
      - An `Add photos` button at the top of the Photos page. It takes one or more pictures; on a phone it offers the camera roll.
      - Each is sent as it is to a new `/api/photo_upload`. The server cleans the name, checks it's a picture Pillow can open (up to 25 MB), saves it in the photos folder and rescans. The new photo appears in the list with its automatic crop, ready to adjust.
      - A `Remove` button on each photo, too, so mistakes can go.
    - **iPhone photos:** they're HEIC, which Pillow can't read without one more package (`pillow-heif`). Add it, so HEIC works. Today the folder accepts `.heic` but nothing can actually open one.
    - **NAS:** the compose file mounts the photos folder read-only. Make it writable, or uploads will fail there.
45. **Subscribe to calendars, like on the iPhone** (Matt, 2026-11-09: a Google calendar of events).
    - Today the board reads only iCloud calendars (CalDAV, with the iCloud app password; never tried against the real account).
    - Change: on the Messages tab's Calendars box, `+ Subscribe`, a name and a link. It takes any calendar link (`webcal://` or `https://...ics`).
      - For the Google calendar: in Google Calendar on the web, the calendar's Settings, "Secret address in iCal format". The link is kept in `data/household.json`, never in git.
      - Each subscribed calendar gets the same on/off switch as the iCloud ones, and a remove button.
      - Its events show on the This week slide (to do 26), next 7 days.
    - **Repeating events:** a raw calendar file lists a weekly event once with its repeat rule. Use the `recurring-ical-events` package to expand them (and handle time zones), rather than writing that by hand.
    - Checked every 30 minutes.

### 9. Last

35. **Penalty box: he faces us, then hangs his head, in a better box** (Matt, 2026-11-09).
    - **Do this one last** (Matt, 2026-11-09: it needs more redesign). Round 1 mock-ups, kept for then:
      - `exports/plan-2026-11-09/penalty-box.png`: today's wide shot. Rows from the top: today, A crowd, B inside the box, C both. Columns: side-on as now, facing us, head down.
      - `exports/plan-2026-11-09/penalty-box-close.png`: a close-up after the door shuts, him at double size. Columns: today, A, B, C. Top row facing us, bottom row head down.
      - What they showed: in the wide shot the box is a small window and only the top of his head shows, so a background barely registers. The close-up reads much better. The player drawings there are rough stand-ins.
      - The mock-up code is in `exports/mockup-code/pbox.py`.
    - **Round 1 notes (Matt, 2026-11-09, with two real photos of a penalty box from the ice):**
      - **The close-up is OK** as in the mock-up: the crowd behind and above him, the team stripe, the bench, bottles and stick rack, then his head drops.
      - **The wide shot needs reworking.** In a real rink the crowd is all around the box, not just inside its window. Behind the glass, fans fill the whole width of the picture above the boards. Glass panes with thin posts run the whole length of the boards, not only over the box. The box itself is a darker opening in the boards, behind its own glass, with the door in the boards. (The photos are taken at an angle, so ours stays straight on.)
      - **The boards (the wall) need work:** still mostly the light grey used now, with a **blue stripe along the top** and the **yellow stripe along the bottom**. In place of plain coloured squares, made-up ads: short nonsense brand names in the small font, each with a little made-up logo shape (a leaf, a swoosh, a block letter) in its own colour, spaced along the boards. No real companies.
    - Today: the skater is drawn side-on facing right the whole time, and the inside of the box is a flat dark navy. The card doesn't say how long the penalty is.
    - Plan so far (beats at 75 ms a frame, about 9 s as now; frame counts settle in round 2):
      1. **Wide shot:** the crowd fills the picture above the boards, glass all along, the box a darker opening. The door opens and he skates in from the left, side-on, as now (about 18 frames).
      2. He steps up into the box and the door shuts (about 12 frames).
      3. **Cut to the close-up:** him at double size, facing us, the crowd above, the team stripe, the bench, bottles and stick rack behind him, the penalty clock on the glass counting down from 2:00.
      4. **Head down:** after a short beat, his head drops, helmet tipped forward, shoulders slumped (3 frames to drop, then held).
      5. Then the end card. Its detail line gains the minutes: `TRIPPING 2 MIN`.
    - **Next step:** a round 2 mock-up of the wide shot (the crowd all around, the new boards), then a contact sheet of the whole thing, then the review page.
    - New `art()` drawings: the front-facing sitting skater and the same with his head down (done properly, not the round 1 stand-ins), and the made-up ads.

### Later

19. **More clock faces, later** (Matt, 2026-11-03: the disc golf and flip clocks first, built; these wait).
    - **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    - **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    - **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
    - **Each:** a slide in `SLIDES` beside `disc_clock` and `flip_clock`, spaced like them (`SPREAD`). An intro if it moves (`ctx.intro`).
