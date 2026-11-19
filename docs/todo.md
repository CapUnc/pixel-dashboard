# To do

Open work only. Finished work is in `docs/changelog.md`. This file is kept by the `todo` skill: requests land in the Inbox, triage turns them into numbered items, and "do N" builds one. Numbers never change and are never reused.

Next number: 106 · Last docs audit: 2026-11-18, through item 105 (and 62)

## Waiting on you

Built and ready for you to check, or stuck on your decision. Say "N looks good" to clear a line.

- **Watch the TONIGHT list on a game night (to do 62):** under each name a bar fills as his game goes: yellow while it's on, grey once it's over, just a dark line for players still to play (they're now listed at the end). Final points are teal for yours and coral for your opponent's, like the names. Say if the bar is hard to see from the couch, or if the list scrolls too fast.
- **Add your garbage reminder (to do 94):** trash night is gone, so add it on the Messages tab, Reminders: "Garbage pickup tomorrow", the 🗑️, starting this Sunday, weekly on Sunday, never ends. Then check it on the board on Sunday, and in This week (if that's switched on).
- **Look at the 3-day calendar during a game (to do 75):** checked 2026-11-18 after the Wolves and Wild finals: each game stays in its day with W (and the score) where the time was. Not seen yet: NOW on a game that's on, since the calendar didn't come up during the replay.
- **Watch ALL DONE! on the board (to do 105):** start a 1-minute timer on Messages, Timer. When it ends, the bell should swing smoothly and ring, and the confetti tumble down without jumping. Say if it still looks slow, or if the board flickers.
- **Look at the Messages icons (to do 104):** each button has its icon in teal; say if one should change.
- **Look at the new Messages tab (to do 101, 102, 103):** five buttons, each opening its own page, with a back arrow at the top left; the Timer button shows the time left while one runs. The console reads its page from disk, so it's live already.
- **Check the Messages tab after the clean-up (to do 98, 99):** after a restart, it should have no Grocery list card, and Calendars should show only your subscribed calendars and + Subscribe. With This week on, a subscribed calendar's events should still show.
- **Check the TONIGHT list and the slider (to do 93, 100):** on a game night before tip-off, TONIGHT should run from the highest projection down, with anyone OUT last. On the Teams tab, the Big beat or miss slider should show under your basketball league and still save; Settings shouldn't have it.
- **Try Live games on the Teams tab during a game (to do 64):** pick a team from a game that is on, wait for the restart, and check its live slide comes into the rotation and drops off after the final. I only checked the list, not an actual follow.

## Questions answered

Read these, then say "done with N".

#### 58. TONIGHT slide: how to tell a live player from a finished one
**Today:** each row is a name (teal is yours, coral is theirs) and points. The points are white while his game is on. When it's final they turn green (your player) or red (theirs) (`_hoops_value` in `pixel/slides.py`). So colour is doing three jobs at once, which is why it doesn't read. (Earlier, green and red meant beat or missed projection: changelog 2026-11-02, "Tonight list".)
**Options, simplest first:**
1. **Dim the finished rows.** Live rows at full brightness, finished rows at half, points white. "Bright = still playing" reads from across the room, and dim already means "not live" on these slides (projections are dim). Costs no space. **My pick.**
2. **A live dot:** a small blinking dot before a live player's name. Very clear; costs 2 columns of the name.
3. **Live players first,** then a thin line, then finished ones. Gives the order a meaning but breaks "most points first".
4. **His game clock (Q3 4:12) taking turns with his points.** Busy; not recommended.
- **Data:** each row already knows his game's state (not started, on, final) from ESPN, so any option is easy.
- **Mock-ups:** cheap and worth it. One sheet with 1, 2, and 1 and 2 together. Say which you want and it becomes an item (it fits with item 62).
- **Settled 2026-11-18 by to do 62:** you picked a game bar under each name (yellow while on, grey once final) from four new mock-ups, and final points now match the name's colour. Say "done with 58" to clear this.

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

## Inbox

Raw requests, not sorted yet. Run triage to turn them into items.

## Build list

Built top to bottom. Groups have names, so "do <group>" works as well as "do N".

### Spotify

Mock-ups first, so Matt can see what's worth showing. Model: Opus.

#### 95. More from Spotify: what else to show
- **Effort** 4/5 · **Risk** medium · **Model** Opus
- **Ask:** show more from Matt's Spotify on the board than what's playing now. He doesn't know yet which data he wants, so start with mock-ups of the choices (top artists or songs, recently played, the board's own listening log, the ideas below); he picks from those. His account only; his wife's is item 96.
- **Where:** `pixel/spotify.py` (sign-in and the feed; `SCOPES` asks for only `user-read-currently-playing user-read-playback-state` today), the `spotify` slide `now_playing` in `pixel/slides.py`, the console's Spotify row in Settings, Features (Connect / Reconnect).
- **Done when:** Matt picks from the mock-ups; a test call proves Spotify still serves that data to his app; it's built and he sees it on the board.
- **Depends on:** nothing.
- **Open questions:** mock-ups first (Matt asked, 2026-11-18; not needed yet). Which data, and how it looks, comes from those.
- **Notes:** a new permission means signing in once more (the console's Spotify Reconnect). What question 72 found:
  - **What it can see now:** only what's playing and the player's state: two permissions, `user-read-currently-playing` and `user-read-playback-state` (`pixel/spotify.py`).
  - **With more permissions** (signing in once more): top artists and top songs for about the last 4 weeks, 6 months or all time (ranked, no play counts); recently played (the last 50 songs, each with its time); saved songs and playlists.
  - **Not available:** play counts, minutes listened, Wrapped. Since late 2024 Spotify has also closed recommendations, related artists and song audio features (tempo, energy) to new apps.
  - **Play counts anyway:** the board already checks what's playing every few seconds, so it could keep its own listening log: most played this week, listening streaks, "a year ago today you were playing...".
  - **His wife's plays (the later task):** on a Family plan each person has their own account, and Spotify only shows whoever signed in. She doesn't need her own developer app: she signs in to Matt's app once, and the board keeps both sign-ins. Since February 2026 an app in Development Mode needs its owner to have Premium (Matt does) and allows at most 5 users, each added by email on Spotify's developer dashboard first.
  - **Caveat:** the 2026 changes took several data calls away from Development Mode apps. Top songs and recently played weren't on the lists found, but Spotify's own guide couldn't be opened, so the first step of building any of this is a test call.
  - **Ideas:** his top artist this month with the artist's picture; "on repeat" from the board's own log; one song each, his and his wife's top song this week; Now playing saying whose account is playing.
  - Sources: [TechCrunch on the 2026 changes](https://techcrunch.com/2026/02/06/spotify-changes-developer-mode-api-to-require-premium-accounts-limits-test-users/), [Spotify's February 2026 migration guide](https://developer.spotify.com/documentation/web-api/tutorials/february-2026-migration-guide), [Spotify scopes](https://developer.spotify.com/documentation/web-api/concepts/scopes), [Get user's top items](https://developer.spotify.com/documentation/web-api/reference/get-users-top-artists-and-tracks).

### Parked

Planned, but Matt said to wait (clock faces: 2026-11-18; his wife's Spotify, after 95). Model: Opus.

#### 19. Clock faces: new faces and redos of the disc golf and book clocks
- **Effort** 5/5 · **Risk** low · **Model** Opus
- **Ask:** one task for all the clock face art work (Matt merged 19, 60, 61 and 76 on 2026-11-18, and parked them). Do each part from a contact sheet Matt signs off first:
    1. **Disc golf clock (was 60):** redraw the basket so it looks like a real disc golf basket, give the backdrop more character (ideas: a tree line, a fairway, a tee sign, clouds), and make two looks, day and dusk (darker, orange-pink horizon, the first stars), with dusk used after sunset. Where: `disc_scene` and `disc_clock` in `pixel/slides.py`; sunset from `sun_times` in `pixel/feeds.py`; the frames are cached by `disc_frames(hm, ampm)`, so the cache key needs the look too. Keep a before-and-after sheet.
    2. **Book clock (was 61):** another pass: remove the candle, make the book look more realistic (page thickness on both sides, a curved spine, a shadow under the book, stepped page edges, a ribbon bookmark), and improve the whole picture. Where: `book_scene`, `book_page`, `book_frames` and `book_clock` in `pixel/slides.py`. CH. and the hour are on the left page, PG. and the minutes on the right; the page turns when the slide comes up and each minute. The docstring ("by candlelight") changes too.
    3. **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    4. **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    5. **Minneapolis skyline clock (was 76):** a new face inspired by a pixel painting Matt saw on Reddit: a night city seen from a hill, a deep blue sky fading to lavender, a teal band on the horizon, the city as thousands of tiny lit dots with streets as lines of dots, dark green dotted trees along the bottom, and one small light-blue jet. His version: the Minneapolis skyline, a day look and a night look chosen by sunrise and sunset (`sun_times` in `pixel/feeds.py`), and a plane flying across, maybe behind the digits (question 77 covers what's possible). Name it `clock_skyline`. **Waits for Matt's skyline reference image and his go-ahead; he said no mock-ups before then.**
       What's possible (from question 77, answered 2026-11-18; Matt: "Noted"):
       - **Style:** the painting is single dots of light, which is what LEDs are, so it suits the board.
       - **Skyline:** about 15 to 25 pixels tall along the bottom fits under big digits. The tall towers (IDS Center, Capella Tower, Wells Fargo Center) can be told apart by their roof shapes. The reference image decides which buildings, seen from which side.
       - **Day and night** from `sun_times`, no new data. Night: a dark blue sky fading to purple, lit windows as single dots, maybe a few twinkling. Day: a light sky and the buildings in colour. A short dusk look around sunset could come later. Quiet hours blank the board from 1 AM to 8 AM, so the night look shows mostly in the evening.
       - **The plane:** about 10 pixels long and 3 tall: a clear jet shape with a line of lit windows.
       - **Where it flies:** over the digits would hide part of the time for a second. Better: **behind the digits** (digits drawn on top with a dark edge; the recommended one), or **its own lane** above the skyline.
       - **How it moves:** either once each time the slide comes up (an intro, like the disc golf throw), or always flying as one looping animation remade each minute as the time changes (the flip clock already remakes itself each minute).
    6. **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
- **Where:** `pixel/slides.py`: a function per new face, registered in `SLIDES` beside `'clock_disc'` and `'clock_flip'`, with an intro if it moves (`ctx.intro`, via `_intro`; the skyline plane uses it too). Name each new slide `clock_<name>`; `SPREAD` in `pixel/engine.py` is a name pattern, so that alone spaces it out like the other clocks.
- **Done when:** each part has Matt's sign-off on its contact sheet (see `CLAUDE.md`), is built, and he has seen it on the board (disc golf by day and after sunset).
- **Depends on:** part 5 needs Matt's skyline reference image.
- **Notes:** big for one session; it can be built a part at a time ("do 19 part 2"), keeping this one item.

#### 96. Spotify: his wife's listening too
- **Effort** 3/5 · **Risk** high · **Model** Opus
- **Ask:** add Matt's wife's Spotify data to what item 95 shows (for example one song each: his and hers this week; Now playing saying whose account is playing). Mock-ups first. Matt expects this to come after 95, as its own task.
- **Where:** `pixel/spotify.py` keeps one sign-in today (the refresh token in `data/spotify.json`); this needs a second one, and the console needs a way for her to sign in.
- **Done when:** she's added as a user on Matt's Spotify developer dashboard, signs in once from the console, Matt OKs the mock-ups, and both show on the board.
- **Depends on:** 95.
- **Open questions:** mock-ups first. Rated high risk because it holds a second person's account.
- **Notes:** on a Family plan each person has their own account and Spotify only shows whoever signed in. She signs in to Matt's app; no developer app of her own. A Development Mode app needs its owner on Premium (Matt is) and takes at most 5 users, each added by email on the developer dashboard first.

## Long-term ideas

Not planned. Kept so they aren't forgotten. Moved here from the old `docs/future-ideas.md`; these were left out to get a working display first.

- **Career milestones** (all sports): e.g. a player's 10,000th career point. ESPN's live game feed has no career totals, so this needs a second data source. Scrapped for now (Oct 27, 2026).
- **Team-stat top-5 flags**: the team page flags players in their league's top 5; flagging the team itself (top 5 in points per game, etc.) needs standings-wide stats for every team.
- **MLS top-5 flags**: ESPN has no MLS leader list.
- **Boost**: the spec's 2-hour extra screen time for one team or league.
- **AI-drawn message pictures**: messages take an emoji since to do 67 (2026-11-18); a picture drawn to order would be the next step.
- **Make the app usable by anyone** (Matt, 2026-11-18, a future idea, possibly a big change): build it as if anyone could use it, with nothing personal to Matt hard-coded. It must behave exactly as it does now for him, but he could hand someone the code and they would set it up for themselves from the console settings: for example the Spotify sign-in, the weather location (a zip code), teams, fantasy leagues, calendars, the Pixoo's address and the like. The one exception is Claude access, since he is still developing it with Claude. **Must not make him set anything up again:** his current settings are migrated automatically, so nothing changes for him. First step when it is planned: list everything personal that is hard-coded or only in `.env` (for example the weather point, `games.TEAMS`, the Sleeper leagues, the Pixoo's IP, the Mac's name in the console address) and decide which belong in settings. Needs a plan and his sign-off before it is built; effort and risk are both high.
- **The NAS move** (Matt, 2026-11-18, moved here from Waiting on you): build the Docker image once, either with Docker Desktop on the Mac or on the NAS, so the display can run there. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys). The photos folder is mounted writable, so uploads work there too. Until then the Mac runs it.
- **Plex** (was question 71; Matt moved it here 2026-11-18): show what's playing on his Plex server, and dim the board while something plays. Possible with nothing extra to pay for.
  - **Data:** the server's local API, asked every 5 seconds (`/status/sessions` with his Plex token): title, show, season and episode, year, poster, length, position (`viewOffset`; time left is length minus position), playing or paused. Webhooks would push each play and pause at once but need Plex Pass.
  - **Dimming:** the board already sends a brightness with every picture (the `brightness` setting), so "dim while playing, back to normal on pause" is small.
  - **What it could show:** the poster (tall: about 40×60 beside the info, or cropped to fill); the title, S2 E5, a progress bar and "1:12 LEFT"; PAUSED at full brightness when paused.
  - **Other ideas:** hold alerts (or keep only big ones) during a movie; "Recently added" with posters; "Up next"; who's watching what, if others stream from his server.
  - **Needs:** his Plex token and the server's address, with the board's computer on the same network. Rough size: effort 4, risk low.
  - Sources: [Plex webhooks](https://support.plex.tv/articles/115002267687-webhooks/), [Plex forum: current playing media and its position](https://forums.plex.tv/t/return-the-current-playing-media-and-its-position/135039), [Plexopedia: listen for events](https://www.plexopedia.com/plex-media-server/api/server/listen-events/).
- **The last play after a football score** (question 83, option 2, moved here 2026-11-18 when to do 82 was checked): after a score, a turnover or a break, the live football slide's bottom half is empty because ESPN sends no down. It could show the last play there, e.g. "TD 12 YD PASS" (ESPN sends it with the game data). Needs a mock-up first.
- **Grocery list** (was item 98, removed 2026-11-18, never used): an iPhone Shortcut sent the Reminders list "Grocery List" as JSON `{"items": [...]}` to a `/api/grocery` address on the console (guarded by a `SHORTCUT_TOKEN` header), and a GROCERY LIST slide showed it. It was a list slide (`list_slide`) with one row per item. See git history before 2026-11-18 for the code.
