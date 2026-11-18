# To do

Open work only. Finished work is in `docs/changelog.md`. This file is kept by the `todo` skill: requests land in the Inbox, triage turns them into numbered items, and "do N" builds one. Numbers never change and are never reused.

Next number: 86 · Last docs audit: none yet

Mock-ups for the 2026-11-09 batch are in `exports/plan-2026-11-09/`.

## Waiting on you

Built and ready for you to check, or stuck on your decision. Say "N looks good" to clear a line.

- **Watch the scrolling on the board:** long song titles and names now scroll as one looping GIF, a pixel at a time (to do 13). The Pixoo fetches it fine, but nobody has seen it yet. Say if it looks smooth, or film it in slow motion.
- **Watch a break in a live game:** at the end of a period or quarter, the summary should show once for 30 seconds, then the normal rotation until play resumes.
- **The NAS move:** build the Docker image once, either with Docker Desktop on the Mac or on the NAS. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys).
- **Review group 1 on the review page:** Turnover (new card), Interception (the old Turnover, renamed), 2-point try fails, Fantasy odds flip, and every field goal and extra point (the new end zone). The failed 2-point card shows the trying team's score in yellow, like a scorer; say if that should change.
- **Review on the review page:** Red card (the walk-off, 33), Second yellow (32), and the four shootout kicks (34). A shootout replay can be played from Settings, Test mode: `usa.1 · 2025-10-27-SEA-at-MIN` and `nhl · 2025-11-01-DAL-at-FLA`.
- **Try the new console pieces (to dos 41 to 45):**
  - Teams: follow a team for a week, and watch it drop off by itself after its final.
  - Photos: the + beside Photos in Settings, from your phone (http://Matts-Mac-mini.local:8064).
  - On the NAS move, the photos folder is now mounted writable, so uploads work there too.
- **Check the 2026-11-14 fixes on the board:**
  - Anything you switch on or add in the console (a feature, a calendar, a message, a countdown) should go up on the board straight away.
  - Up next on Home should only list slides that really show.
  - Fantasy standings should start at the bottom and scroll up to first place. They show only on days without NFL games, so nobody has seen it on the board yet.
- **Review the football replays again on the review page (to dos 49 to 52):** Rushing TD, Fumble, Receiving TD, Interception and Pick six all changed from your notes. Things to judge: the new shoulder pads in the last close-up, and the pick six's run back.
- **Review Penalty on the review page (to dos 35 and 53):** the new penalty box, and the doorway no longer covers him as he steps in.
- **Review the last two hockey replays on the review page (to do 48):** Hockey goal and Empty-net goal. The other six are approved. Nobody has seen any of them on the board yet.
- **Look at the Viking eating the cheese (to do 54):** the GIF is `exports/skol/skol.gif`, the contact sheet `exports/skol/sheet.png`. It is built but not on the board until you say so (it needs a restart). Changed from the plan: the wheel drops away at the end and a fresh one comes up, instead of turning to a fresh edge. It stays up for the day after a Vikings win and comes down after a loss.

## Questions answered

Read these, then say "done with N".

#### 57. Should an AI (Haiku) shorten the This week event titles?
**Short answer: not first.** Try simple rules plus a short name you set for repeating events. Add AI only if that isn't enough, and only if you're happy for calendar titles to leave the house.
- **The real problem is room.** After the icon, day and time, a row has about 8 to 10 letters left. `agenda` in `pixel/slides.py` cuts the title to fit (`_fit`).
- **Rules do most of it:** drop filler words ("appointment", "the", "with"), use short forms (DR, APPT, PRAC), and let you give a repeating event a nickname once in the console (Soccer practice → SOCCER).
- **AI would do it well:** ask for a 2-word label for each new title and keep the answer. Titles rarely change, so that's a handful of calls a week and costs next to nothing. If the AI is down, the rules take over.
- **Which AI:** Gemini is already wired in (`gemini_json` in `pixel/extras.py`, with a cheaper fallback model). A Claude model like Haiku would do the job just as well, but it means a second account and key for no gain.
- **A decision for you:** `gemini_json` is written to send out only public text (headlines, history). Calendar titles are private (names, doctors, places). Sending them to Google or Anthropic changes that rule.

#### 58. TONIGHT slide: how to tell a live player from a finished one
**Today:** each row is a name (teal is yours, coral is theirs) and points. The points are white while his game is on. When it's final they turn green (your player) or red (theirs) (`_hoops_value` in `pixel/slides.py`). So colour is doing three jobs at once, which is why it doesn't read. (Earlier, green and red meant beat or missed projection: changelog 2026-11-02, "Tonight list".)
**Options, simplest first:**
1. **Dim the finished rows.** Live rows at full brightness, finished rows at half, points white. "Bright = still playing" reads from across the room, and dim already means "not live" on these slides (projections are dim). Costs no space. **My pick.**
2. **A live dot:** a small blinking dot before a live player's name. Very clear; costs 2 columns of the name.
3. **Live players first,** then a thin line, then finished ones. Gives the order a meaning but breaks "most points first".
4. **His game clock (Q3 4:12) taking turns with his points.** Busy; not recommended.
- **Data:** each row already knows his game's state (not started, on, final) from ESPN, so any option is easy.
- **Mock-ups:** cheap and worth it. One sheet with 1, 2, and 1 and 2 together. Say which you want and it becomes an item (it fits with item 62).

#### 59. How the off-season logic works, and the MNUFC page
**How it works now.** A team's page (dashboard or digest) shows only when all three are true:
1. Its tier isn't Off.
2. Its league is in season: from 7 days before the league's first game to 7 days after its last, playoffs included (`in_season` in `pixel/games.py`, from ESPN's league calendar).
3. The team itself is active: its last game was in the past 10 days, or its next game is in the next 10 days (`team_active` in `pixel/games.py`). This is the 2026-10-27 "Off-season" decision in the changelog.

The same rules decide whether the team's games show on the 3-day calendar.

**Why MNUFC still shows.** The MLS playoffs keep rule 2 true, so only rule 3 can hide them, and it waits 10 days after their last game. I can't reach ESPN from this machine, so I can't confirm it. The likely cause is that their last game was less than 10 days ago. A second thing to check on the Mac: when a team has no games left, the code falls back to ESPN's "next event" for the team, which might point at a wrong game.

**Does it make sense?** Mostly. The 10 days after a game keep a team from vanishing during a bye week or an international break. But once a season is over there is no next game at all, and then waiting 10 days is too long.

**Suggested change:** when a team has no next game scheduled, treat its season as over and hide it 2 days after its last game. Its final summary has had its 4 hours by then. Keep the 10 days when a next game exists. This changes the 2026-10-27 decision, so it's your call. Say yes and it becomes an item (effort 2, risk low).

#### 70. The Vikings and Packers animation
(Rewritten 2026-11-18: the first answer missed this slide, which was built on the Mac while this list was being triaged.)

It's **the Viking eating the cheese**, the `skol_cheese` slide (to do 54, `pixel/skol.py` and `skol_cheese` in `pixel/slides.py`).
- **It's a normal slide in the rotation,** not an alert. It gets a turn like any other slide in the shuffled pass (30 seconds by default). It's only switched on for Vikings–Packers days.
- **When it can show:** the Vikings' game feed has a game today against Green Bay (GB), home or away. Otherwise the slide is skipped. The day is the game's start date in Minnesota time, so in practice it shows from when the screen comes on in the morning.
  - Before kickoff and during the game, it's in the rotation. While the game is live, the game itself takes 80% of the turns, so the Viking comes up less often then.
  - After the final: a Vikings win keeps it up for the rest of the day. A loss or a tie takes it down straight away.
- **How it plays:** while its turn is up, the board plays it as one looping animation: 36 frames in 3.6 seconds, with SKOL held for the last 1.4 seconds, round and round. An alert can still play over it, and the loop starts again afterwards.
- **Only the Vikings' game counts.** A Packers game against another team doesn't bring it up.
- **You can also show it any time** from the console (Settings, Test mode, Show a slide now: `skol_cheese`), but only on a Vikings–Packers day, because on other days the slide has nothing to show.
- **Separately, the football alerts** (touchdowns, field goals, turnovers, the win screen) play over any slide when something happens in the Vikings' or Packers' games. They're drawn as Vikings vs Packers in every sample, which may be why they come to mind too.

#### 71. Plex
**Yes, it's possible, and it works without paying for anything extra.**
- **What Plex gives:** your Plex server has a local web API. Asking it what's playing (`/status/sessions`, with your Plex token) returns:
  - the title, the show, season and episode, and the year;
  - the poster;
  - the length, and how far in you are (`viewOffset`). Time left is length minus position.
  - whether it's playing or paused.
- **How fast:** asking every 5 seconds catches a play or pause within a few seconds. Plex can also push each play, pause, resume and stop the moment it happens (webhooks), but webhooks need Plex Pass on the server owner's account. Asking every 5 seconds is enough.
- **Dimming:** the board already sends a brightness with every picture (the `brightness` setting). "Dim while playing, back to normal on pause" is a small change.
- **What it could show:**
  - the poster: posters are tall, so about 40×60 beside the info, or cropped to fill the screen;
  - the title, S2 E5, a progress bar and "1:12 LEFT";
  - when paused: full brightness, maybe PAUSED over the poster.
- **Other ideas:**
  - Hold alerts, or keep only the big ones, while a movie plays.
  - A "Recently added" slide: new movies and episodes on your server, with posters.
  - "Up next": the next episode of what you're watching.
  - If others stream from your server: who's watching what.
- **What it needs:**
  - your Plex token (copied once from Plex) and the server's address;
  - the board's computer on the same network as the server.
- **Rough size:** effort 4, risk low.
- Sources: [Plex webhooks](https://support.plex.tv/articles/115002267687-webhooks/), [Plex forum: current playing media and its position](https://forums.plex.tv/t/return-the-current-playing-media-and-its-position/135039), [Plexopedia: listen for events](https://www.plexopedia.com/plex-media-server/api/server/listen-events/).

#### 72. Spotify
**What it can see now:** only what's playing and the player's state. It asks for just two permissions (`user-read-currently-playing` and `user-read-playback-state` in `pixel/spotify.py`).

**With more permissions** (you'd sign in once more):
- **Top artists and top songs** for about the last 4 weeks, 6 months, or all time. Spotify ranks them but gives no play counts.
- **Recently played:** your last 50 songs, with the time each was played.
- **Saved songs and your playlists.**

**What isn't there:** play counts, minutes listened, or Wrapped. Since late 2024, Spotify has also closed recommendations, related artists and song "audio features" (tempo, energy) to new apps.

**A way to get play counts anyway:** the board already checks what's playing every few seconds. It could keep its own listening log. After a few weeks it could show your most played songs this week, listening streaks, or "a year ago today you were playing...".

**Your wife's plays:**
- Each person on a Family plan has their own account, and Spotify only shows the data of whoever signed in.
- She doesn't need her own developer app. She signs in to your app once, and the board keeps both sign-ins.
- Since February 2026, an app in Development Mode (yours) needs its owner to have Premium, which you do. It also allows at most 5 users, each added by email in the app's settings on Spotify's developer dashboard. So you'd add her there first.

**A caveat:** those 2026 changes took several data calls away from Development Mode apps. Top songs and recently played weren't on the lists I found, but I couldn't open Spotify's own guide from here. So the first step of building any of this is a test call.

**Ideas:**
- Your top artist this month, with the artist's picture.
- "On repeat", from the board's own log.
- One song each: yours and your wife's top song this week.
- Now playing says whose account is playing.

Sources: [TechCrunch on the 2026 changes](https://techcrunch.com/2026/02/06/spotify-changes-developer-mode-api-to-require-premium-accounts-limits-test-users/), [Spotify's February 2026 migration guide](https://developer.spotify.com/documentation/web-api/tutorials/february-2026-migration-guide), [Spotify scopes](https://developer.spotify.com/documentation/web-api/concepts/scopes), [Get user's top items](https://developer.spotify.com/documentation/web-api/reference/get-users-top-artists-and-tracks).

#### 77. Minneapolis skyline clock: what's possible
**Yes, it's possible, and the style suits the board.** The painting is made of single dots of light, which is exactly what LEDs are.
- **Skyline:** about 15 to 25 pixels tall along the bottom fits under big digits. The tall towers (IDS Center, Capella Tower, Wells Fargo Center) can be told apart by their roof shapes. Your reference image will decide which buildings, seen from which side.
- **Day and night:** the board already works out sunrise and sunset for home (`sun_times` in `pixel/feeds.py`), so picking the look needs no new data.
  - **Night:** a dark blue sky fading to purple, lit windows as single dots, maybe a few twinkling.
  - **Day:** a light sky and the buildings in colour.
  - A short dusk look around sunset could come later.
  - Quiet hours blank the board from 1 AM to 8 AM, so you'll mostly see the night look in the evening.
- **The plane:** at this size a plane is about 10 pixels long and 3 tall. That's enough for a clear jet shape with a line of lit windows.
- **In front of the digits?** The digits are the biggest thing on the clock, so a plane crossing over them would hide part of the time for a second. Two ways look better:
  - **Behind the digits:** the digits are drawn on top with a dark edge, and the plane slips behind them. It looks layered and the time stays readable. **My pick.**
  - **Its own lane** above the skyline.
- **How it moves:**
  - **Once per showing:** the clock faces play a short animation when they come up, then hold a still picture (`ctx.intro`). A plane crossing once each time the slide comes up works today, like the disc golf throw.
  - **Always flying:** a plane flying the whole time would be one looping animation, the way scrolling text works now. It has to be remade each minute as the time changes, which the flip clock already does.
- **Next:** no mock-ups yet, as you asked. Item 76 starts when you send the skyline reference.

#### 78. 3-day forecast: why the bottom is blank
**It's blank by design, not missing data.** Each column draws the day, the icon, the high (big) and the low. Then it draws the chance of rain or snow, but only when it's 30% or more (`day['pop'] >= 30` in `forecast`, `pixel/slides.py`). On dry days nothing is drawn there, so the bottom quarter stays empty.

**What else the weather data has** (NWS, `pixel/feeds.py`):
- the rain or snow chance for every day (it could always show, 0% included);
- wind speed and direction;
- a short description ("Partly Sunny"), too long for a 20-pixel column, but it could become one word;
- sunrise and sunset (worked out locally).

**Options:**
1. Always show the rain chance, as a small bar plus the number, so the row is never empty.
2. Space the rows evenly down the whole screen, so there's no empty band.
3. Add the wind as a fourth row.

**My pick:** 1 and 2 together. Item 79 holds the change; it needs your pick from a mock-up.

#### 83. Football: what to show when the down and distance go missing
**Why it happens** (item 82): ESPN leaves the down out while nothing is being played: after a score and during the kickoff, timeouts, reviews and TV breaks. The slide then draws nothing in the bottom half.

**Options:**
1. **Keep the last down and field strip, dimmed,** until a new one arrives (for a few minutes at most). No mock-up needed. But after a score or a turnover the old down belongs to the other team's drive, so it has to be dropped then.
2. **Show the last play in that space,** e.g. "TD 12 YD PASS". ESPN sends the last play with the game data; the board already reads it for the win chance. It fills the gap with something true. Needs a mock-up.
3. **Show timeouts left for each team.** ESPN should send these too (to be checked in a recording). Good during breaks.
4. **Switch to a bigger-score layout** while there's no down. Clean, but the slide would jump between two layouts often.

**My pick:** 1 for short gaps, and 2 after a score, a turnover or a break. Option 1 can be built straight away; 2 needs a quick mock-up.

## Inbox

Raw requests, not sorted yet. Run triage to turn them into items.

## Build list

Built top to bottom. Groups have names, so "do <group>" works as well as "do N".

### Quick fixes

Small separate fixes, minutes each. 80 goes first because 69 needs it. Model: Sonnet.

#### 80. Removing a photo says "no such photo"
- **Effort** 1/5 · **Risk** low · **Model** Sonnet
- **Ask:** removing a photo from the console works, with no "no such photo" pop-up. (Matt added one from his phone, then tried to remove it on his computer.)
- **Where:** `remove_photo` in `pixel/extras.py` deletes the file. Then, if the photo had a saved crop, it calls `save_crop(name, None)`. `save_crop` first checks that the photo exists, and it was just deleted, so it raises `ValueError('no such photo')`. It's called from the `photo_remove` action in `pixel/engine.py`.
- **Done when:** add a photo, set a crop, remove it: no error, and both the photo and its crop are gone. An assert in `check.py` for removing a cropped photo.
- **Depends on:** nothing.
- **Notes:** the phone is probably not the cause (the crop is), but check a phone photo's file name anyway (a `.HEIC` turned into `.jpg`).

#### 68. Centre the + next to Photos
- **Effort** 1/5 · **Risk** low · **Model** Haiku
- **Ask:** the + in the round "Add photos" button sits exactly in the middle of its circle.
- **Where:** `console/index.html`, the Photos row in Settings. It's a `<label for="photoAdd">` styled as a 28 px circle holding a text "+" at 20 px. A text glyph sits off-centre because of the font's spacing; draw the + as a small inline SVG instead.
- **Done when:** a screenshot shows it centred, on a phone-sized and a desktop-sized window.
- **Depends on:** nothing.

#### 73. Hide Test mode in a closed section, below Alerts
- **Effort** 1/5 · **Risk** low · **Model** Haiku
- **Ask:** on the console's Settings page, Test mode is closed until clicked, because Matt rarely uses it. It also moves below the Alerts section (today it's above it).
- **Where:** `console/index.html`, the `<section>` with `<h2>Test mode</h2>`, and the Alerts section after it. Use a `<details>` with a visible arrow or button: Matt didn't notice a click-to-open without one (see 81).
- **Done when:** Settings opens with Test mode closed and below Alerts. Once opened, its buttons still work.
- **Depends on:** nothing.

#### 84. Live basketball: three-digit scores cover the stat label
- **Effort** 2/5 · **Risk** low · **Model** Sonnet
- **Ask:** the small stat label between the two big scores (PTS, REB, AST) is always readable, including when both scores have three digits (106-113, seen in a Wolves vs Bulls game).
- **Where:** `live_game` in `pixel/slides.py`, the basketball part: `draw_centered(img, top + 5, cat['label'], GRAY)` sits between scores drawn at size 3, and two three-digit scores leave no gap. Hockey's SHOTS label is placed the same way: check it too.
- **Done when:** the live slide drawn at 106-113 and at 99-99 (from sample data, e.g. a small script calling the slide) shows the label clear of the digits.
- **Depends on:** nothing.
- **Notes:** ways to fix it:
  - Move the label down beside the leaders' names when a score has 3 digits.
  - Draw the scores one size smaller only then.
  - Pick whichever jumps least between 99 and 100.

### Game day fixes

Data around a game that is stale or missing: the team page, the 3-day calendar and the live football slide. Model: Sonnet.

#### 55. A team's record updates when its game ends
- **Effort** 2/5 · **Risk** medium · **Model** Sonnet
- **Ask:** when a followed team's game ends, its team page shows the result straight away: the new record (e.g. 9-5 becomes 10-5), and tonight's game as the last result. Seen on the Timberwolves page: the next game was right, but the record was from before the game.
- **Where:** the team info feed (`info_feeds` and `fetch_team_info` in `pixel/games.py`) refreshes only every 3 hours. `team_page` in `pixel/slides.py` reads `info['record']` and `info['results']` from it. The next game looked right because `upcoming_now` uses the live game feed. Feeds have a `refresh()` (`pixel/feeds.py`).
- **Done when:**
  - Replaying a recorded game to its final (Settings, Test mode) makes the info feed fetch again soon after the final, and the page shows the new record.
  - `check.py` asserts that a game going final asks for an info refresh.
- **Depends on:** nothing.
- **Notes:**
  - ESPN can take a few minutes to update a team's record, so refresh at the final and again about 10 minutes later.
  - The game feed itself carries each team's record at the final (`record` in `parse_game`), which could be used at once.

#### 75. Keep started and finished games on the 3-day calendar
- **Effort** 2/5 · **Risk** low · **Model** Sonnet
- **Ask:** on the 3-day games calendar, a game stays in its day's column after it starts and after it ends. A day that had a game never shows as empty ("-"). Live shows NOW (as today); finished shows the result in place of the time (e.g. "W 112-108").
- **Where:** `event_calendar` in `pixel/slides.py`. Games come from `info['upcoming']` through `upcoming_now`, which drops a game once it's over. Anything that started more than 3 hours ago is also skipped (`when >= ctx.now - timedelta(hours=3)`). Finished games are in `info['results']` (after the 3-hourly refresh) and in the game feed at its final.
- **Done when:** with a replayed game at its final, the calendar still shows it in today's column with its result. `check.py` has an assert for it.
- **Depends on:** nothing (55 makes the results fresher).

#### 82. Live football slide: don't go half blank when the down is missing
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** when ESPN's data has no down and distance (after a score, kickoffs, timeouts, reviews, TV breaks), the live football slide doesn't sit with an empty bottom half. Build the option Matt picks in question 83. Seen in Indiana vs USC (college), Q1 8:18, 7-0.
- **Where:** `live_game` in `pixel/slides.py`, the football part: it draws the down line and `field_strip` only when `game.get('down')`. `pixel/games.py` (around line 464) sets `down` to `None` when ESPN's situation has no down or no `possessionText`. The last play is in the situation as `lastPlay`.
- **Done when:** replaying a recorded game through a score and a timeout never shows an empty bottom half. `check.py` replays one and checks.
- **Depends on:** Matt's pick in question 83.
- **Notes:** first check that game's recording (`data/recordings/`) and `data/logs/pixel.log`, to confirm ESPN left the down out rather than the feed failing (a failing feed shows the stale-data frame instead).

### Fantasy basketball

The board's matchup total can't be trusted. Worth doing before more of the season goes by. Model: Opus.

#### 62. Fantasy basketball: the total is wrong; redesign so it's useful
- **Effort** 5/5 · **Risk** high · **Model** Opus
- **Ask:** on Friday night the matchup slide showed Matt's total much lower than his real one. Find out why. Then redesign the fantasy basketball slides so the numbers are ones he can trust and use.
- **Where:** `hoops_versus` (the matchup slide, "SO FAR") shows `my_pts` straight from Sleeper's matchup `points` (`fetch_hoops` in `pixel/fantasy.py`). Also `hoops_matchup` (TONIGHT), HOT and LOCK? in `pixel/slides.py`.
- **Done when:** first, a written cause backed by that night's data; then a plan and mock-ups Matt OKs; then the build.
- **Depends on:** nothing. The TONIGHT colours (question 58) can be folded in.
- **Notes:**
  - Known cause, from the changelog (2026-10-28, "Locks"): Sleeper's public data ignores Lock-In. It counts each unlocked starter's latest game and says nothing about locks. That day it said 424.3 when his real locked total was 411.1. So the board's total goes wrong whenever his locks differ from his players' latest games, in either direction.
  - An older entry (2026-10-28, "Fantasy basketball, simpler") says totals leave out tonight's points while games are on. Check whether that's still true: it alone would make a Friday-night total low.
  - Stale docs: the console Locks panel was removed then, but `CLAUDE.md` ("Matt marks locks in the console") and a comment at the top of the basketball part of `pixel/fantasy.py` still say locks are marked in the console. Fix both here.
  - Ideas for the redesign:
    - Bring back a simple "I locked him" tap in the console, so the board can work out the real total.
    - Or drop the total and show what he can act on: who's still to play, who's worth locking.
    - Or label it "SLEEPER" so it isn't mistaken for the real number.
  - Data for Friday: `data/logs/pixel.log`, and Sleeper's matchups for that week.

### Console cleanup

The Teams tab, the photos page and a new Live games button, all in the console. 81 goes with 65. Model: Sonnet.

#### 65. Teams tab: two click-open sections with counts
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** the console's Teams tab gets two sections, Fantasy and Teams, each closed until clicked. Closed, each shows how many it follows (leagues, teams). Teams added "this week only" show as a second count with a different icon (e.g. a clock), hidden when there are none.
- **Where:** `console/index.html`, the Teams tab (`data-tab="teams"`): the Fantasy (Sleeper) section and `#leagues`, then the Teams section and `#tiers`. `/api/state` has each team's `week` flag (`pixel/engine.py`, around line 781).
- **Done when:** Matt OKs a mock-up (a screenshot of a quick draft), then the tab works on his phone and Mac.
- **Depends on:** nothing.
- **Open questions:** should a section stay open once he opens it?

#### 81. Make editing team short names obvious
- **Effort** 1/5 · **Risk** low · **Model** Sonnet
- **Ask:** in each fantasy league card on the Teams tab, it's clear how to change the teams' short display names. Today the grey line "Short names (6 letters max)..." is a click-to-open box with nothing to show it opens, so Matt didn't find it.
- **Where:** `console/index.html`, around line 471: a `<details><summary class="muted">` built in the league card's JavaScript.
- **Done when:** the card shows a clear "Edit names" button (or an arrow), and opening it shows the fields as today.
- **Depends on:** nothing. Build with 65.

#### 69. Photos: rename Crops to Manage, and show a grid
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** in Settings, the Photos row's "Crops" link becomes "Manage", because removing is done there too. The Manage page shows the photos in use as a grid of thumbnails. Tapping one opens it to adjust its crop or remove it.
- **Where:** `console/index.html`: the `<a href="#photos">Crops</a>` link in Settings, and the `photos` tab (`loadPhotos()`, `#photoList`). Data from `/api/photos` (`pixel/web.py`); the actions `photo_crop` and `photo_remove` (`pixel/engine.py`).
- **Done when:** on the phone the grid shows every photo, and tapping one lets him crop or remove it. It still works with 30 or more photos.
- **Depends on:** 80.

#### 64. Live games button: follow one game that's on now
- **Effort** 3/5 · **Risk** medium · **Model** Sonnet
- **Ask:** a "Live games" button in the console. Clicking it lists the games on right now. Picking one makes the board follow that game, with its live slide (and alerts), until it's over.
- **Where:** `pixel/engine.py`, `action`. `follow_add` with `length: 'week'` already follows a team for just its next game and drops it after its final (`follow_expired`). `league_teams` and `next_game` find teams and games.
  - New: a list of live games from ESPN's scoreboards (a new `/api/...` in `pixel/web.py`), and a pick that follows one side of the game for this game only.
  - Console: `console/index.html` (the Teams tab, or Home).
- **Done when:** during a live game that isn't followed, picking it puts its live slide in the rotation within a minute, and it drops off after its final.
- **Depends on:** nothing.
- **Open questions:**
  - Which leagues to list: all the board knows (`LEAGUE_SHORT` in `pixel/games.py`), or only the big ones?
  - Should the picked game get the full live share (80% of slots) like a Live team?
  - Should its alerts play?
- **Notes:** `follow_add` restarts the service (a second of black). Say so in the console.

### News and stocks

Both add to a feed in `pixel/extras.py` and a setting in the console. Model: Sonnet.

#### 63. Open the full news article from the console
- **Effort** 2/5 · **Risk** low · **Model** Sonnet
- **Ask:** the console lists the headlines the board is showing on the News slide, each one a link to the full article. (Matt asked about Bring Me The News, one of the five sources; the same works for all.)
- **Where:** `fetch_headlines` in `pixel/extras.py` keeps each RSS item's title and date, but not its link. Keep `link`. Show the list in `console/index.html` (under the News row in Settings, or on Home), from `/api/state` or a new `/api/news` in `pixel/web.py`.
- **Done when:** the console shows the current headlines with links that open the articles.
- **Depends on:** nothing.

#### 74. Follow your own stocks
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:**
  - The S&P 500 and VTI stay exactly as they are now.
  - In Settings, under Stocks, Matt can type a ticker symbol. The service checks it can get prices for it before accepting it, then adds it to the stocks rotation.
  - He can remove one.
- **Where:** `STOCKS` and `fetch_stocks` in `pixel/extras.py` (Yahoo's public chart data, `_chart`), and the `stocks` slides in `pixel/slides.py`. Settings in `console/index.html`, a new action in `pixel/engine.py`, saved in `data/settings.json` (add a default in `DEFAULTS`).
- **Done when:** adding AAPL shows it on a stocks slide after the next refresh. A made-up symbol is refused with a clear message. Removing works.
- **Depends on:** nothing.
- **Open questions:** should his stocks take turns on the same TODAY and 1 MONTH slides, or get a slide of their own? How many at most?
- **Notes:** each symbol costs two Yahoo calls per refresh, and Yahoo's endpoint is unofficial (see the note in `fetch_stocks`).

### Slide redesigns (mock-ups first)

Each one needs Matt's pick from mock-ups before it's built. Model: Opus.

#### 79. Forecast slide: use the empty bottom
- **Effort** 2/5 · **Risk** low · **Model** Sonnet
- **Ask:** the 3-day forecast fills its screen, instead of leaving the bottom quarter empty on dry days.
- **Where:** `forecast` in `pixel/slides.py`; the weather data from `fetch_weather` and `_days` in `pixel/feeds.py`.
- **Done when:** Matt picks from a mock-up sheet of the options in question 78, it's built, and he sees it on the board.
- **Depends on:** Matt's pick in question 78.

#### 66. Birthday countdowns: mock-ups
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** show Matt mock-ups of how the countdown slide could look for birthdays (3 or 4 looks, for the days before and for the day itself), then build the one he picks. Nothing changes on the board until he picks.
- **Where:** `countdown` in `pixel/slides.py` (today: an icon, the name and the days left; on the day, falling confetti and TODAY!). The text comes from `household.countdown_text`; the cake icon is in `pixel/icons.py`.
- **Done when:** the mock-up sheet is made, Matt picks one, and it's built and seen on the board.
- **Depends on:** nothing.
- **Notes:** countdowns show for the 30 days before. Christmas uses the same slide.

#### 56. Redesign the This week slide
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** redesign the This week slide so it works with what's really on Matt's calendar: today the long event titles don't fit. Make several mock-ups to choose from, then build the one he picks.
- **Where:** `agenda` in `pixel/slides.py`. It shows one row per event (icon, day, time, the title cut to fit with `_fit`) through `list_slide`. Events come from the `calendar` and `subscribed` feeds (`pixel/household.py`), plus trash day and countdowns. The slide has its own switch (Settings, This week; off for now).
- **Done when:** Matt picks a mock-up made from his real events (on the Mac: the console, or `data/household.json`), it's built, and he checks it on the board.
- **Depends on:** Matt's answer to question 57 (how to shorten titles).
- **Open questions:** may calendar titles be sent to an AI (question 57)?
- **Notes:** mock-up ideas:
  - one day per page (TODAY, then each day) with bigger text;
  - a week strip with dots on busy days, and today's events listed under it;
  - nicknames for repeating events.

#### 67. Messages: better pictures, always centred, emoji
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** redo how messages look with a picture.
  - The pictures look good.
  - The picture and the text are centred together, however much text there is.
  - He can add an emoji to a message, and it's drawn as the biggest picture that still fits with the text.
- **Where:** `_message` in `pixel/slides.py`. Today a 7×8 icon is blown up 3 times to 21×24 at the top, with the text under it, starting from the top. The console's message form is in `console/index.html` (`#msgText`, `#msgPic`); messages are stored in `data/household.json` (`pixel/household.py`).
- **Done when:** Matt OKs mock-ups of a short, a medium and a long message with an emoji. It's built, and an emoji typed on his phone shows on the board.
- **Depends on:** nothing.
- **Notes:**
  - The board has no emoji font of its own, so emoji are drawn from an emoji image set and shrunk to LED size. On the Mac, Pillow can use Apple's emoji font (at its one size, then shrunk). In Docker on the NAS that font isn't there, so bundle an open set (Twemoji or Noto; check the licence) in `assets/`.
  - Some emoji turn to mush at 20 pixels. Test the common ones (heart, cake, pizza, party, sun), and keep the hand-drawn icons as a fallback.
  - Related: "AI-drawn message pictures" in Long-term ideas.

### Clock faces (mock-ups first)

Art work: contact sheets and Matt's sign-off before anything goes on the board. Model: Opus.

#### 60. Disc golf clock: a real basket, more character, day and dusk
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:**
  - Redraw the basket so it looks more like a real disc golf basket.
  - Give the backdrop more character.
  - Make two looks, day and dusk (darker), with dusk used after sunset.
- **Where:** `disc_scene` and `disc_clock` in `pixel/slides.py`, all drawn in code (a gradient sky, flat green ground, the pole, band, chains and tray). Sunrise and sunset come from `sun_times` in `pixel/feeds.py`. The frames are cached by `disc_frames(hm, ampm)`; the cache key needs the look as well.
- **Done when:** Matt OKs contact sheets of the new basket and both looks. It's built, and he sees it on the board by day and after sunset.
- **Depends on:** nothing.
- **Notes:**
  - Backdrop ideas: a tree line, a fairway, a tee sign, clouds. Dusk: an orange-pink horizon and the first stars.
  - Keep a before-and-after sheet for Matt. The archive rule in `CLAUDE.md` is for alerts, but a comparison helps.

#### 61. Book clock: no candle, a more realistic book
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** another pass at the book clock. Remove the candle, make the book look more realistic, and improve the whole picture.
- **Where:** `book_scene`, `book_page`, `book_frames` and `book_clock` in `pixel/slides.py`. CH. and the hour are on the left page, PG. and the minutes on the right. The page turns when the slide comes up and each minute.
- **Done when:** Matt OKs contact sheets; it's built and seen on the board.
- **Depends on:** nothing.
- **Notes:** ideas for realism: page thickness on both sides, a curved spine, a shadow under the book, stepped page edges, a ribbon bookmark. The docstring ("by candlelight") changes too.

### Parked

Planned, but Matt said to wait (2026-11-03: the disc golf and flip clocks first, now built). Model: Opus.

#### 19. More clock faces
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** three more clock faces for the rotation, each from a mock-up Matt already picked:
    - **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    - **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    - **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
- **Where:** `pixel/slides.py`: a function per face, registered in `SLIDES` beside `'clock_disc'` and `'clock_flip'`. An intro if it moves (`ctx.intro`, via `_intro`).
- **Notes:** name each slide `clock_<name>`. `SPREAD` in `pixel/engine.py` is a name pattern, so that alone spaces it out like the other clocks.
- **Done when:** each face shows in the rotation, spaced like the other clocks, and Matt has signed off its contact sheet (art needs his sign-off first, see `CLAUDE.md`).
- **Depends on:** nothing.

#### 76. Minneapolis skyline clock face
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** a new clock face inspired by a pixel painting Matt saw on Reddit. The painting: a night city seen from a hill, a deep blue sky fading to lavender, a teal band on the horizon, the city as thousands of tiny lit dots with the streets as lines of dots, dark green dotted trees along the bottom, and one small light-blue jet. His version:
  - the Minneapolis skyline;
  - a day look and a night look, chosen by sunrise and sunset;
  - a plane flying across, maybe in front of the digits.
- **Where:** a new slide named `clock_skyline` in `pixel/slides.py` (named `clock_...` so `SPREAD` spaces it like the other clocks); `sun_times` in `pixel/feeds.py`; `_intro` for the plane.
- **Done when:** Matt OKs mock-ups; it's built and seen on the board.
- **Depends on:** Matt's skyline reference image and his go-ahead. **He said to wait for him before any mock-ups.**
- **Notes:** question 77 covers what's possible: sizes, the plane behind the digits, and how it can move.

## Long-term ideas

Not planned. Kept so they aren't forgotten. Moved here from the old `docs/future-ideas.md`; these were left out to get a working display first.

- **Career milestones** (all sports): e.g. a player's 10,000th career point. ESPN's live game feed has no career totals, so this needs a second data source. Scrapped for now (Oct 27, 2026).
- **Team-stat top-5 flags**: the team page flags players in their league's top 5; flagging the team itself (top 5 in points per game, etc.) needs standings-wide stats for every team.
- **MLS top-5 flags**: ESPN has no MLS leader list.
- **Boost**: the spec's 2-hour extra screen time for one team or league.
- **AI-drawn message pictures**: messages take none, an icon, or an approved asset for now.
- **Make the app usable by anyone** (Matt, 2026-11-18, a future idea, possibly a big change): build it as if anyone could use it, with nothing personal to Matt hard-coded. It must behave exactly as it does now for him, but he could hand someone the code and they would set it up for themselves from the console settings: for example the Spotify sign-in, the weather location (a zip code), teams, fantasy leagues, calendars, the Pixoo's address and the like. The one exception is Claude access, since he is still developing it with Claude. **Must not make him set anything up again:** his current settings are migrated automatically, so nothing changes for him. First step when it is planned: list everything personal that is hard-coded or only in `.env` (for example the weather point, `games.TEAMS`, the Sleeper leagues, the Pixoo's IP, the Mac's name in the console address) and decide which belong in settings. Needs a plan and his sign-off before it is built; effort and risk are both high.
