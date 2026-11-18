# To do

Open work only. Finished work is in `docs/changelog.md`. This file is kept by the `todo` skill: requests land in the Inbox, triage turns them into numbered items, and "do N" builds one. Numbers never change and are never reused.

Next number: 92 · Last docs audit: none yet

Mock-ups for the 2026-11-09 batch are in `exports/plan-2026-11-09/`. Mock-ups for the Slide redesigns group are in `exports/slides-2026-11-18/` (made by `exports/mockup-code/slides.py`).

## Waiting on you

Built and ready for you to check, or stuck on your decision. Say "N looks good" to clear a line.

- **Look at the Viking eating the cheese (to do 54):** the GIF is `exports/skol/skol.gif`, the contact sheet `exports/skol/sheet.png`. It is built but not on the board until you say so (it needs a restart). Changed from the plan: the wheel drops away at the end and a fresh one comes up, instead of turning to a fresh edge. It stays up for the day after a Vikings win and comes down after a loss.
- **Look at the 3-day calendar during a game (to do 75):** checked 2026-11-18 after the Wolves and Wild finals: each game stays in its day with W (and the score) where the time was. Not seen yet: NOW on a game that's on, since the calendar didn't come up during the replay.
- **Look at the Teams tab (to do 65):** checked 2026-11-18: one section open at a time, remembered after a reload. Only the look is left for you: it was built without a mock-up, so say if it should change.
- **Try Live games on the Teams tab during a game (to do 64):** pick a team from a game that is on, wait for the restart, and check its live slide comes into the rotation and drops off after the final. I only checked the list, not an actual follow.

- **Look at the new console pages (to do 88, 89, 90):** Settings, Features: Stocks has Manage (prices, add and remove) and News has View Articles. On the Teams tab each league heading has its logo. I checked Stocks and the logos in the browser; the Articles page was empty just after the restart, so check it has headlines. Add and remove a ticker once, on your phone.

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

## Inbox

Raw requests, not sorted yet. Run triage to turn them into items.

## Build list

Built top to bottom. Groups have names, so "do <group>" works as well as "do N".

### Fantasy basketball

The board's matchup total can't be trusted. Worth doing before more of the season goes by. Model: Opus.

#### 62. Fantasy basketball: the total is wrong; redesign so it's useful
- **Effort** 5/5 · **Risk** high · **Model** Opus
- **Ask:** on Friday night the matchup slide showed Matt's total much lower than his real one. Find out why. Then redesign the fantasy basketball slides so the numbers are ones he can trust and use.
- **Where:** `hoops_versus` (the matchup slide, "SO FAR") shows `my_pts` straight from Sleeper's matchup `points` (`fetch_hoops` in `pixel/fantasy.py`). Also `hoops_matchup` (TONIGHT), HOT and LOCK? in `pixel/slides.py`.
- **Done when:** first, a written cause backed by that night's data; then a plan and mock-ups Matt OKs; then the build.
- **Depends on:** nothing. The TONIGHT colours (question 58) can be folded in.
- **Status (2026-11-18):** cause found but not yet proven live. Waiting on the live test below. **No redesign decision until it's in (Matt's call).**
- **Next steps:**
  1. Morning of Thu 11-19 ("check 62"): read week 5's Sleeper matchup for roster 10 and compare Walter and Thomas with their Wednesday box scores (method below).
  2. Fri 11-20: the same for Dosunmu after his Thursday game.
  3. Tell Matt the result, then he picks a direction (options below). Then the plan and mock-ups for his sign-off, then the build.
- **Live test, week 5** (set up with Matt, 2026-11-18). Sleeper at 3 pm Wed 11-18, total 252.3:
  - Ja'Kobe Walter (TOR): locked at 32.2 from Tuesday; plays Wed 11-18, 6:30 pm CT. **The test:** if Sleeper shows his Wednesday game instead of 32.2, the cause is proven. If it stays 32.2, Sleeper follows locks live and Friday's low number has another cause.
  - Meleek Thomas (CLE): not locked, 26.7 from Monday; plays Wed 11-18, 6 pm CT. **The control:** his number should switch to Wednesday's game either way.
  - Ayo Dosunmu (MIN): locked at 41.3 from Tuesday; plays Thu 11-19 vs the Knicks (Matt thought Wednesday). A second test.
  - The games don't need watching live: mid-week the next morning is enough, as long as the new game's score isn't the same as the locked one.
- **Method:** league `1411492642612600832`, Matt is roster 10. Sleeper `matchups/<week>` gives `starters` and `starters_points`. Each game's points come from ESPN box scores scored with the league's `scoring_settings` (`nba_today` and `hoops_points` in `pixel/fantasy.py`). Weeks run Monday to Sunday (week 4 = Nov 9 to 15, week 5 = Nov 16 to 22).
- **Findings so far** (checked 2026-11-18):
  - The board shows Sleeper's `points` as is. The old "leave out tonight's points" rule is gone.
  - The log holds no Sleeper numbers, so Friday's exact figure can't be read back.
  - Sleeper's *final* week-4 numbers do follow his locks: Flagg counts 74.0 from Monday (he played 3 more games), Wembanyama 83.7 from Monday, VanVleet 38.4 and Thomas 25.3 from Tuesday, SGA 52.3 from Thursday. Final total 451.1.
  - **Likely cause:** mid-week, Sleeper's public numbers show each starter's latest game, and only apply his locks when the week settles. On Friday night that would have shown Wembanyama 45.4 (not 83.7), VanVleet 26.9 (not 38.4), and Flagg and Thomas at whatever their Friday games had reached (not 74.0 and 25.3). That's about 90 to 120 points low. It fits the 2026-10-28 check too (424.3 shown, 411.1 real).
  - The opponent's number has the same problem, so UP/DOWN can't be trusted mid-week either.
  - Lineup moves count at once: Collier and Watson count 0 in week 4 despite 3 games each, and Wolf counted 0 this week until he was moved in (his 6.9 showed by 3 pm on 11-18).
- **Options discussed with Matt (no pick yet):**
  - **A. Tap to lock in the console.** The board works out his real total from box scores (locked games, plus the latest game for the rest). It's right for his side, but quietly wrong if he forgets a tap. It still can't know the opponent's locks.
  - **B. Show only what he can act on.** No totals mid-week. Show tonight's players against their projections, each starter's best game so far, games left, and LOCK? when a game beats his best. The total comes back once the week is final. LOCK? may nag about a player he's already locked.
  - **C. Sleeper's private app service**, using his login token. It could get both teams' locks, but: the token is his whole account (lineups, drops, chat, any money on Sleeper), it sits in `.env`, the service can change without notice, it's likely against Sleeper's terms, tokens expire, and it isn't confirmed to report locks. Not recommended; only if nothing else gives a total he can trust.
  - **D. Keep the number, labelled "SLEEPER".** The smallest change, but not useful.
  - **Recommended:** prove the cause first, then B, plus A's tap only to quiet LOCK? for players he's already locked.
- **Stale docs, fix in the build:** the console Locks panel was removed on 2026-10-28, but `CLAUDE.md` ("Matt marks locks in the console") and the comment at the top of the basketball part of `pixel/fantasy.py` still say locks are marked in the console.



### Slide redesigns (mock-ups first)

Each one needs Matt's pick from mock-ups before it's built. Model: Opus.

#### 79. Forecast slide: use the empty bottom
- **Effort** 2/5 · **Risk** low · **Model** Sonnet
- **Ask:** the 3-day forecast fills its screen, instead of leaving the bottom quarter empty on dry days.
- **Where:** `forecast` in `pixel/slides.py`; the weather data from `fetch_weather` and `_days` in `pixel/feeds.py`.
- **Matt's pick (question 78, option 1, 2026-11-18):** always show the chance of rain or snow, as a small bar plus the number, so the bottom row is never empty, even at 0%.
- **Mock-up pick (2026-11-18): option A** in `exports/slides-2026-11-18/79-forecast.png`: the chance as a number (blue from 30%, dim under), and under it a 16-pixel bar, a dark track filled in blue. The bottom is never empty. Show the exact number from the forecast (1% shows 1%), not rounded like the mock-up (Matt, 2026-11-18). The code is `forecast_sheet` in `exports/mockup-code/slides.py`.
- **Done when:** it's built and Matt sees it on the board.
- **Depends on:** nothing.

#### 66. Countdowns: one look for every type
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** redo the countdown slide so any countdown Matt adds, of any type, looks good, leading up and on the day. Christmas is no longer part of it (see 91).
- **Where:** `countdown` in `pixel/slides.py` (today: an icon, the name and the days left; on the day, falling confetti and TODAY!). The text comes from `household.countdown_text`. The console's countdown types are Birthday, Anniversary and Other (`#cdType` in `console/index.html`).
- **Matt's picks (2026-11-18):** see `exports/slides-2026-11-18/66-round4-every-countdown.png` and the `66-anniversary-rings-big`, `66-other-day` and `66-birthday-day-B2` GIFs. The code is `any_countdown`, `b_b2`, `anniv_big` and `other_day` in `exports/mockup-code/slides.py`.
  - **Leading up, every type:** the name on top (it scrolls if too wide), then a tear-off calendar page: a red band with the month, the days left at the 20-pixel size, centred between the band and DAYS (DAY at 1), which sits inside the page under it: 2 empty rows either side of the number. Under the page, two lines: what it is, then the detail. Birthday: BIRTHDAY / TURNS 4. Anniversary: ANNIVERSARY / 9 YEARS. Other: the weekday / the date (SATURDAY / MARCH 6).
  - **Birthday, on the day:** a cake with a candle for each year (flames flicker, confetti), no TODAY: HAPPY 4TH / BIRTHDAY on top, the cake, the name big under it.
  - **Anniversary, on the day:** two linked gold rings with a diamond, bigger than round 3, small hearts floating up the sides, HAPPY 9TH / ANNIVERSARY on top, the names under. The rings sit at rows 20 to 42 so the diamond (16 to 20) clears ANNIVERSARY (Matt, 2026-11-18).
  - **Any other type, on the day (the default):** fireworks over the name, big (two lines if needed), and TODAY! big under it.
  - **An optional emoji for any countdown** (Matt, 2026-11-18), picked like a message's emoji (item 67): on the day the emoji sits in the middle, about 30 pixels, with fireworks bursting around it, the name small on top and TODAY! big under it. This needs an emoji field in the console's countdown form, saved in `data/household.json`.
  - **Console (Matt OK'd, 2026-11-18, `exports/slides-2026-11-18/console-mockup.html`):** the countdown form gains an optional emoji row like the message one, shown only for Other (birthdays have the cake and anniversaries the rings), and a preview with three buttons: 12 days, 1 day, On the day. Each saved countdown shows its picture, type, date and the detail (turns 4, 9 years). The help text says 9 YEARS instead of 10TH ANNIVERSARY.
  - **1 day to go, every type (Matt, 2026-11-18):** the full-size page hops (2 pixels, so its rings clear the name) and shakes a pixel side to side, two hops a second, with DAY inside. Under it: BIRTHDAY / TOMORROW! or ANNIVERSARY / TOMORROW!; for Other, just TOMORROW! (the name on top says what it is). No sparkles. Mock-up: `66-round6-one-day.png` and the `66-one-day-birthday`, `-anniversary` and `-other` GIFs; the code is `one_day` in the mock-up script.
- **Done when:** it's built and seen on the board.
- **Mock-ups:** `66-round4-every-countdown.png`, `66-other-day.gif` and `66-other-day-emoji.gif`. Matt OK'd the layout on 2026-11-18, asking for the number centred and TODAY! with an optional emoji; the sheet now shows those.
- **Depends on (soft):** item 67 for the emoji drawing (shrinking Apple's emoji to LED size). Build 67 first, or share the code.
- **Notes:** countdowns show for the 30 days before.

#### 91. Christmas: its own countdown slide that fills in
- **Effort** 3/5 · **Risk** low · **Model** Sonnet
- **Ask:** take Christmas out of the countdowns and give it its own slide, with its own switch in Settings, Features. It builds a scene day by day: 25 days out an empty snowy night, then the tree grows in, gains lights, then its star, and presents pile up until the day before is the full sparkly tree with presents all over. On Christmas Day: the tree full of twinkling lights, and presents of different shapes and sizes raining down behind it.
- **Where:** `countdown` in `pixel/slides.py` (drop the Christmas entry), a new slide in `SLIDES`, a feature switch next to the others (`engine.py`'s defaults and `FEATURE_SLIDES`, the console's Features list). Christmas Day is today's `holiday` slide (`HAPPY CHRISTMAS` with confetti); it gives way to this one.
- **Mock-up:** `exports/slides-2026-11-18/91-christmas.png`, `91-christmas-25-days.gif` (every day from 25 to 1) and `91-christmas-day.gif`. The code is `xmas_countdown`, `xmas_stage` and `xmas_day` in `exports/mockup-code/slides.py`. The schedule in the mock-up: the tree a layer a day from 24 days out, two lights a day from 20 days, the star from 8 days, a present a day from 14 days (faster near the end), 15 by the day before.
- **Console (Matt OK'd, 2026-11-18, `exports/slides-2026-11-18/console-mockup.html`):** a Christmas countdown row in Settings, Features (Nov 30 to Christmas Day, on by default) with a Preview link. It opens a Christmas preview card: the slide, a slider through the 25 days, and Show on the board, which puts that day up for one turn.
- **Done when:** it's built, the switch turns it on and off, and he sees it on the board (it can be checked early by forcing the slide with a date from the console).
- **Depends on:** nothing.
- **Matt OK'd the mock-up (2026-11-18).** Christmas Day says MERRY (red) / CHRISTMAS (green) on two lines, with the tree 3 rows lower than in the countdown: MERRY CHRISTMAS is 62 pixels wide in the small font, 2 more than the screen.

#### 56. Redesign the This week slide
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** redesign the This week slide so it works with what's really on Matt's calendar: today the long event titles don't fit. Make several mock-ups to choose from, then build the one he picks.
- **Where:** `agenda` in `pixel/slides.py`. It shows one row per event (icon, day, time, the title cut to fit with `_fit`) through `list_slide`. Events come from the `calendar` and `subscribed` feeds (`pixel/household.py`), plus trash day and countdowns. The slide has its own switch (Settings, This week; off for now).
- **Done when:** Matt picks a mock-up made from his real events (on the Mac: the console, or `data/household.json`), it's built, and he checks it on the board.
- **Matt's pick (2026-11-18): option B** in `exports/slides-2026-11-18/56-this-week.png` (`w_b` in `exports/mockup-code/slides.py`):
  - A strip of the next **5** days across the top (not 7), each a letter with a dot for each event; today in teal.
  - One day is lit at a time, with its events listed under the strip: the time in yellow (nothing for all-day ones), the title on up to two lines.
  - **Days with nothing on are skipped.** The lit day steps through the days that have something, splitting the slide's 30 s between them.
  - A day with more events than fit (the mock-up's Sunday had 4) needs a plan at build time: scroll, or split it over two turns.
- **Titles (question 57, Matt 2026-11-18): simple rules first, no AI.** Drop emoji, anything in brackets, and the place after a dash (`short` in the mock-up script); then filler words and short forms as in question 57. AI only if the rules aren't enough, asked again then.
- **Depends on:** nothing.
- **Notes:** the Local Events subscription alone gives about 12 events a week, most of the list.

#### 67. Messages: better pictures, always centred, emoji
- **Effort** 4/5 · **Risk** low · **Model** Opus
- **Ask:** redo how messages look with a picture.
  - The pictures look good.
  - The picture and the text are centred together, however much text there is.
  - He can add an emoji to a message, and it's drawn as the biggest picture that still fits with the text.
- **Matt's pick (2026-11-18): option A** in `exports/slides-2026-11-18/67-messages.png` (`msg(..., cap=40)` in `exports/mockup-code/slides.py`): the emoji as big as fits, up to 40 pixels, with the words under it, the two centred together as one block. Big letters when every line fits in two lines, small ones otherwise.
- **Console (Matt OK'd, 2026-11-18, `exports/slides-2026-11-18/console-mockup.html`):** the Picture list (`#msgPic`) becomes a row of common emoji to tap (None, heart, cake, star, party, pizza, sun, football, hockey, dog, thumbs up) plus an Any emoji box for the phone's emoji keyboard. An emoji typed in the message itself is pulled out and used as the picture. A live preview of the real slide (drawn by the service) sits under it, and each saved message shows its emoji in the list.
- **Centring (Matt's pick, 2026-11-18): A, by weight.** An emoji is centred across by the middle of its colour (brightness-weighted average column), not its box, kept inside the screen. It fixes lopsided ones like the pizza (about 2 pixels). Sheet: `exports/slides-2026-11-18/67-emoji-centring.png`; code: `weight_x` and `centred_x` in the mock-up script. Countdown emoji (66) use the same rule.
- **Where:** `_message` in `pixel/slides.py`. Today a 7×8 icon is blown up 3 times to 21×24 at the top, with the text under it, starting from the top. The console's message form is in `console/index.html` (`#msgText`, `#msgPic`); messages are stored in `data/household.json` (`pixel/household.py`).
- **Done when:** Matt OKs mock-ups of a short, a medium and a long message with an emoji. It's built, and an emoji typed on his phone shows on the board.
- **Depends on:** nothing.
- **Notes:**
  - The board has no emoji font of its own, so emoji are drawn from an emoji image set and shrunk to LED size. On the Mac, Pillow can use Apple's emoji font (at its one size, then shrunk). In Docker on the NAS that font isn't there, so bundle an open set (Twemoji or Noto; check the licence) in `assets/`.
  - Some emoji turn to mush at 20 pixels. Test the common ones (heart, cake, pizza, party, sun), and keep the hand-drawn icons as a fallback.
  - Related: "AI-drawn message pictures" in Long-term ideas.

### Parked

Planned, but Matt said to wait (clock faces: 2026-11-18). Model: Opus.

#### 19. Clock faces: new faces and redos of the disc golf and book clocks
- **Effort** 5/5 · **Risk** low · **Model** Opus
- **Ask:** one task for all the clock face art work (Matt merged 19, 60, 61 and 76 on 2026-11-18, and parked them). Do each part from a contact sheet Matt signs off first:
    1. **Disc golf clock (was 60):** redraw the basket so it looks like a real disc golf basket, give the backdrop more character (ideas: a tree line, a fairway, a tee sign, clouds), and make two looks, day and dusk (darker, orange-pink horizon, the first stars), with dusk used after sunset. Where: `disc_scene` and `disc_clock` in `pixel/slides.py`; sunset from `sun_times` in `pixel/feeds.py`; the frames are cached by `disc_frames(hm, ampm)`, so the cache key needs the look too. Keep a before-and-after sheet.
    2. **Book clock (was 61):** another pass: remove the candle, make the book look more realistic (page thickness on both sides, a curved spine, a shadow under the book, stepped page edges, a ribbon bookmark), and improve the whole picture. Where: `book_scene`, `book_page`, `book_frames` and `book_clock` in `pixel/slides.py`. CH. and the hour are on the left page, PG. and the minutes on the right; the page turns when the slide comes up and each minute. The docstring ("by candlelight") changes too.
    3. **Golf A, the fairway:** the round 2 mock-up in `exports/clock-mockups-2.png`.
    4. **The Shire, picked (2026-11-04): A3 golden hour** in `exports/shire-a3.png`. Bag End's round green door on the left third line, centred on its hill, round lit windows the same distance either side (the left one cut off by the edge), a sandy trail from the step winding off into the hills to the horizon, the chimney smoking, rolling green hills behind in a warm sunset tint, a flower bed in eight colours along the front. The drawing is `bag_end_big('gold')` in `exports/mockup-code/shire3.py` (with its helpers in `clocks.py` there); port it to the 60×60 slide (shift everything 2 px up and left). A possible intro: the smoke drifting up, played once.
    5. **Minneapolis skyline clock (was 76):** a new face inspired by a pixel painting Matt saw on Reddit: a night city seen from a hill, a deep blue sky fading to lavender, a teal band on the horizon, the city as thousands of tiny lit dots with streets as lines of dots, dark green dotted trees along the bottom, and one small light-blue jet. His version: the Minneapolis skyline, a day look and a night look chosen by sunrise and sunset (`sun_times` in `pixel/feeds.py`), and a plane flying across, maybe behind the digits (question 77 covers what's possible). Name it `clock_skyline`. **Waits for Matt's skyline reference image and his go-ahead; he said no mock-ups before then.**
    6. **One more plain face:** Cool 1 neon, Cool 2 sunset or Cool 3 ice, from `exports/clock-mockups.png`.
- **Where:** `pixel/slides.py`: a function per new face, registered in `SLIDES` beside `'clock_disc'` and `'clock_flip'`, with an intro if it moves (`ctx.intro`, via `_intro`; the skyline plane uses it too). Name each new slide `clock_<name>`; `SPREAD` in `pixel/engine.py` is a name pattern, so that alone spaces it out like the other clocks.
- **Done when:** each part has Matt's sign-off on its contact sheet (see `CLAUDE.md`), is built, and he has seen it on the board (disc golf by day and after sunset).
- **Depends on:** part 5 needs Matt's skyline reference image.
- **Notes:** big for one session; it can be built a part at a time ("do 19 part 2"), keeping this one item.


## Long-term ideas

Not planned. Kept so they aren't forgotten. Moved here from the old `docs/future-ideas.md`; these were left out to get a working display first.

- **Career milestones** (all sports): e.g. a player's 10,000th career point. ESPN's live game feed has no career totals, so this needs a second data source. Scrapped for now (Oct 27, 2026).
- **Team-stat top-5 flags**: the team page flags players in their league's top 5; flagging the team itself (top 5 in points per game, etc.) needs standings-wide stats for every team.
- **MLS top-5 flags**: ESPN has no MLS leader list.
- **Boost**: the spec's 2-hour extra screen time for one team or league.
- **AI-drawn message pictures**: messages take none, an icon, or an approved asset for now.
- **Make the app usable by anyone** (Matt, 2026-11-18, a future idea, possibly a big change): build it as if anyone could use it, with nothing personal to Matt hard-coded. It must behave exactly as it does now for him, but he could hand someone the code and they would set it up for themselves from the console settings: for example the Spotify sign-in, the weather location (a zip code), teams, fantasy leagues, calendars, the Pixoo's address and the like. The one exception is Claude access, since he is still developing it with Claude. **Must not make him set anything up again:** his current settings are migrated automatically, so nothing changes for him. First step when it is planned: list everything personal that is hard-coded or only in `.env` (for example the weather point, `games.TEAMS`, the Sleeper leagues, the Pixoo's IP, the Mac's name in the console address) and decide which belong in settings. Needs a plan and his sign-off before it is built; effort and risk are both high.
- **The NAS move** (Matt, 2026-11-18, moved here from Waiting on you): build the Docker image once, either with Docker Desktop on the Mac or on the NAS, so the display can run there. Steps are in `docs/nas-setup.md`. The compose file is ready (host networking so the Pixoo can fetch GIFs, Spotify keys). The photos folder is mounted writable, so uploads work there too. Until then the Mac runs it.
- **The last play after a football score** (question 83, option 2, moved here 2026-11-18 when to do 82 was checked): after a score, a turnover or a break, the live football slide's bottom half is empty because ESPN sends no down. It could show the last play there, e.g. "TD 12 YD PASS" (ESPN sends it with the game data). Needs a mock-up first.
